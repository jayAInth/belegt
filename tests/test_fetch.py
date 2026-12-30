"""The fetcher against a scripted web: one function answers every request."""

import asyncio
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from belegt.fetch import FetchLimits, FetchProblem, WebFetcher, clean_text, pdf_to_text
from belegt.netguard import BlockedAddress
from belegt.passages import select
from belegt.store import Store

HTML = "<html><head><title>Titel</title></head><body><article><p>" + (
    "Ein Absatz mit genug Text für die Prüfung. " * 12 + "</p></article></body></html>"
)
FAST = FetchLimits(min_delay=0)
Answer = Callable[[httpx.Request], httpx.Response]


def page(body: str = HTML, **headers: str) -> httpx.Response:
    return httpx.Response(
        200, headers={"content-type": "text/html; charset=utf-8"} | headers, text=body
    )


def fetcher(answer: Answer, limits: FetchLimits = FAST, robots: Any = 404) -> WebFetcher:
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        if request.url.path == "/robots.txt":
            if isinstance(robots, int):
                return httpx.Response(robots)
            return httpx.Response(200, text=robots)
        return answer(request)

    web = WebFetcher(Store(":memory:"), limits)
    web._client = httpx.AsyncClient(transport=httpx.MockTransport(handle))
    web.seen = seen  # type: ignore[attr-defined]
    return web


async def reason(web: WebFetcher, url: str = "https://a.example/x") -> str:
    with pytest.raises(FetchProblem) as caught:
        await web.fetch(url)
    return caught.value.reason


async def test_stores_a_snapshot_and_reuses_it() -> None:
    web = fetcher(lambda r: page())
    first = await web.fetch("https://a.example/x#teil")
    assert first.title == "Titel" and "genug Text" in first.text
    assert await web.fetch("https://a.example/x") == first
    assert web.seen.count("https://a.example/x") == 1  # type: ignore[attr-defined]


async def test_robots_rules() -> None:
    assert await reason(fetcher(lambda r: page(), robots="User-agent: *\nDisallow: /x")) == (
        "robots_disallowed"
    )
    assert await reason(fetcher(lambda r: page(), robots=503)) == "robots_unavailable"
    assert (await fetcher(lambda r: page(), robots=404).fetch("https://a.example/x")).text


async def test_crawl_delay_is_waited_for_or_refused() -> None:
    rules = "User-agent: *\nCrawl-delay: 0.3"
    web = fetcher(lambda r: page(), robots=rules)
    loop = asyncio.get_running_loop()
    start = loop.time()
    await asyncio.gather(*(web.fetch(f"https://a.example/{i}") for i in range(3)))
    assert loop.time() - start >= 0.85
    assert await reason(fetcher(lambda r: page(), robots="User-agent: *\nCrawl-delay: 900")) == (
        "crawl_delay_too_long"
    )


async def test_redirect_target_is_checked_again() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(302, headers={"location": "https://b.example/geheim"})

    def robots(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/robots.txt":
            rules = "User-agent: *\nDisallow: /geheim" if request.url.host == "b.example" else ""
            return httpx.Response(200, text=rules)
        return answer(request)

    web = fetcher(answer)
    web._client = httpx.AsyncClient(transport=httpx.MockTransport(robots))
    assert await reason(web) == "robots_disallowed"


@pytest.mark.parametrize("target", ["file:///etc/passwd", "http://b.example:22/"])
async def test_redirect_to_a_refused_url(target: str) -> None:
    web = fetcher(lambda r: httpx.Response(302, headers={"location": target}))
    assert await reason(web) == "blocked_address"


async def test_redirect_to_a_private_address() -> None:
    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.host == "169.254.169.254":
            raise BlockedAddress("non-public address")  # what the real backend raises
        return httpx.Response(302, headers={"location": "http://169.254.169.254/latest"})

    assert await reason(fetcher(answer)) == "blocked_address"


async def test_limits_and_errors() -> None:
    loop = fetcher(lambda r: httpx.Response(302, headers={"location": str(r.url) + "1"}))
    assert await reason(loop) == "too_many_redirects"
    small = FetchLimits(min_delay=0, max_bytes=100)
    assert await reason(fetcher(lambda r: page(), small)) == "too_large"
    assert await reason(fetcher(lambda r: httpx.Response(500))) == "http_error"
    image = httpx.Response(200, headers={"content-type": "image/png"}, content=b"x" * 500)
    assert await reason(fetcher(lambda r: image)) == "unsupported_type"
    assert await reason(fetcher(lambda r: page("<html><body>leer</body></html>"))) == "no_text"

    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("down")

    assert await reason(fetcher(refuse)) == "network_error"


async def test_slow_transfer_is_cut_off() -> None:
    class Drip(httpx.AsyncByteStream):
        async def __aiter__(self) -> Any:
            while True:
                yield b"x"
                await asyncio.sleep(0.05)

    def answer(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "text/html"}, stream=Drip())

    limits = FetchLimits(min_delay=0, seconds_per_page=0.2)
    assert await reason(fetcher(answer, limits)) == "timeout"


def test_broken_pdf() -> None:
    with pytest.raises(FetchProblem) as caught:
        pdf_to_text(b"%PDF-1.7 broken", 5)
    assert caught.value.reason == "unreadable_pdf"


def test_clean_text_joins_words_split_at_line_ends() -> None:
    assert clean_text("Unter-\nnehmen und Bau-\nPreise") == "Unternehmen und Bau-\nPreise"


def test_passages_find_compounds_and_respect_the_limit() -> None:
    filler = "\n".join(
        f"Allgemeiner Abschnitt {i} über Verwaltung und Formulare. " * 8 for i in range(30)
    )
    text = f"Kopf der Seite\n{filler}\nEs gibt viele Schnellladepunkte an Autobahnen.\n{filler}"
    chosen = select("Wie viele Ladepunkte?", {"S1": text}, 3000)["S1"]
    assert "Schnellladepunkte" in chosen
    assert chosen.startswith("Kopf der Seite")
    assert len(chosen) < 3200
