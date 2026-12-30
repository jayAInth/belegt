"""Open web pages politely and turn them into plain text snapshots."""

import asyncio
import io
import re
import time
import warnings
from collections import defaultdict
from dataclasses import dataclass
from typing import Protocol
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpcore
import httpx
from protego import Protego
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .config import user_agent
from .netguard import BlockedAddress, GuardedBackend, check_url, guarded_client
from .store import Snapshot, Store

with warnings.catch_warnings():
    warnings.simplefilter("ignore")  # it warns about optional proxy support that is not used here
    import trafilatura

HTML_TYPES = {"text/html", "application/xhtml+xml"}
TEXT_TYPES = {"text/plain"}
PDF_TYPES = {"application/pdf"}


class FetchProblem(Exception):
    """A page could not be used. `reason` is a short machine-readable code."""

    def __init__(self, reason: str, detail: str = "") -> None:
        super().__init__(detail or reason)
        self.reason = reason


class PageFetcher(Protocol):
    async def fetch(self, url: str) -> Snapshot: ...


@dataclass(frozen=True)
class FetchLimits:
    max_bytes: int = 5_000_000
    max_chars: int = 200_000
    max_pdf_pages: int = 60
    max_redirects: int = 5
    seconds_per_page: float = 30.0
    min_delay: float = 2.0
    max_crawl_delay: float = 60.0
    snapshot_max_age: float = 24 * 3600


def clean_text(text: str) -> str:
    text = text.replace("\u00ad", "").replace("\u200b", "").replace("\r\n", "\n")
    # Words split at a line end, as in PDFs: "Unter-\nnehmen".
    text = re.sub(r"(?<=[a-zäöüß])- ?\n(?=[a-zäöüß])", "", text)
    text = re.sub(r"[ \t\u00a0\u202f\u2009]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text).strip()


def html_to_text(html: str | bytes, url: str) -> tuple[str, str, str]:
    """Return (title, publisher, text) of the main content."""
    text = trafilatura.extract(
        html, url=url, include_comments=False, include_tables=True, favor_recall=True
    )
    meta = trafilatura.extract_metadata(html, default_url=url)
    title = (meta.title if meta else "") or ""
    publisher = (meta.sitename if meta else "") or ""
    return title.strip(), publisher.strip(), clean_text(text or "")


def pdf_to_text(data: bytes, max_pages: int) -> tuple[str, str]:
    try:
        reader = PdfReader(io.BytesIO(data))
        title = str((reader.metadata.title if reader.metadata else "") or "")
        text = "\n\n".join(page.extract_text() or "" for page in reader.pages[:max_pages])
    except (PyPdfError, ValueError, KeyError, RecursionError) as exc:
        raise FetchProblem("unreadable_pdf", str(exc)) from exc
    return title.strip(), clean_text(text)


class WebFetcher:
    """Fetches one URL at a time per host, honouring robots.txt and crawl delays."""

    def __init__(
        self,
        store: Store,
        limits: FetchLimits | None = None,
        backend: GuardedBackend | None = None,
        agent: str | None = None,
    ) -> None:
        self.store = store
        self.limits = limits or FetchLimits()
        self.agent = agent or user_agent()
        self._client = guarded_client(
            backend,
            headers={"User-Agent": self.agent, "Accept-Language": "de,en;q=0.5"},
            timeout=httpx.Timeout(15.0),
        )
        self._robots: dict[str, Protego | None] = {}
        self._host_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._robots_locks: dict[str, asyncio.Lock] = defaultdict(asyncio.Lock)
        self._last_request: dict[str, float] = {}

    async def aclose(self) -> None:
        await self._client.aclose()

    async def fetch(self, url: str) -> Snapshot:
        url = url.split("#")[0]
        cached = self.store.recent_snapshot(url, self.limits.snapshot_max_age)
        if cached:
            return cached
        try:
            final_url, content_type, body, charset = await self._follow(url)
        except BlockedAddress as exc:
            raise FetchProblem("blocked_address", str(exc)) from exc
        except TimeoutError as exc:
            raise FetchProblem("timeout", f"no answer within the time limit: {url}") from exc
        except (httpx.HTTPError, httpcore.NetworkError) as exc:
            raise FetchProblem("network_error", f"{type(exc).__name__}: {url}") from exc

        if content_type in PDF_TYPES:
            title, text = await asyncio.to_thread(pdf_to_text, body, self.limits.max_pdf_pages)
            publisher = ""
        else:
            # Without a charset header the HTML parser reads it from the document itself.
            decoded = body.decode(charset, errors="replace") if charset else body
            if content_type in HTML_TYPES:
                title, publisher, text = await asyncio.to_thread(html_to_text, decoded, final_url)
            else:
                title, publisher = "", ""
                text = clean_text(body.decode(charset or "utf-8", errors="replace"))
        text = text[: self.limits.max_chars]
        if len(text) < 200:
            raise FetchProblem("no_text", f"no readable text found: {url}")
        host = urlsplit(final_url).hostname or ""
        return self.store.save_snapshot(
            url, final_url, title or host, publisher or host, content_type, text
        )

    async def _follow(self, url: str) -> tuple[str, str, bytes, str | None]:
        current = url
        for _ in range(self.limits.max_redirects + 1):
            check_url(current)
            robots = await self._robots_for(current)
            if robots is None:
                raise FetchProblem("robots_unavailable", f"robots.txt not readable: {current}")
            if not robots.can_fetch(current, self.agent):
                raise FetchProblem("robots_disallowed", f"robots.txt forbids: {current}")
            delay = max(self.limits.min_delay, float(robots.crawl_delay(self.agent) or 0))
            if delay > self.limits.max_crawl_delay:
                raise FetchProblem("crawl_delay_too_long", f"site asks for {delay:.0f} s")
            response, body = await self._get(current, delay, self.limits.max_bytes)
            if response.is_redirect:
                current = urljoin(current, response.headers["location"])
                continue
            if response.status_code != 200:
                raise FetchProblem("http_error", f"HTTP {response.status_code}: {current}")
            content_type = response.headers.get("content-type", "").split(";")[0].strip().lower()
            if content_type not in HTML_TYPES | TEXT_TYPES | PDF_TYPES:
                raise FetchProblem("unsupported_type", f"{content_type or 'no type'}: {current}")
            return current, content_type, body, response.charset_encoding
        raise FetchProblem("too_many_redirects", url)

    async def _get(self, url: str, delay: float, max_bytes: int) -> tuple[httpx.Response, bytes]:
        host = urlsplit(url).netloc.lower()
        async with self._host_locks[host]:
            wait = self._last_request.get(host, -1e9) + delay - time.monotonic()
            if wait > 0:
                await asyncio.sleep(wait)
            try:
                # Covers the whole transfer, so a slow drip cannot hold the run.
                async with asyncio.timeout(self.limits.seconds_per_page):
                    async with self._client.stream("GET", url) as response:
                        body = bytearray()
                        if not response.is_redirect:
                            # Counts decompressed bytes, so a small zip bomb stops here too.
                            async for chunk in response.aiter_bytes(65536):
                                body += chunk
                                if len(body) > max_bytes:
                                    raise FetchProblem(
                                        "too_large", f"over {max_bytes} bytes: {url}"
                                    )
                        return response, bytes(body)
            finally:
                self._last_request[host] = time.monotonic()

    async def _robots_for(self, url: str) -> Protego | None:
        """Rules for the URL's site. None means "do not fetch" (RFC 9309, 2.3.1.4)."""
        parts = urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc.lower()}"
        async with self._robots_locks[origin]:
            if origin not in self._robots:
                self._robots[origin] = await self._load_robots(
                    urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))
                )
        return self._robots[origin]

    async def _load_robots(self, url: str) -> Protego | None:
        for _ in range(self.limits.max_redirects + 1):
            check_url(url)
            try:
                response, body = await self._get(url, 0, 500_000)
            except (httpx.HTTPError, TimeoutError):
                return None
            if response.is_redirect:
                url = urljoin(url, response.headers["location"])
                continue
            if response.status_code >= 500 or response.status_code == 429:
                return None
            if response.status_code >= 400:
                return Protego.parse("")
            return Protego.parse(body.decode("utf-8", errors="replace"))
        return Protego.parse("")
