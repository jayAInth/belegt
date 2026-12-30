"""Find candidate pages. Search results are only links: facts come from opened pages."""

import os
from dataclasses import dataclass
from typing import Protocol

import httpx


class SearchError(Exception):
    pass


@dataclass(frozen=True)
class Hit:
    url: str
    title: str = ""


class SearchProvider(Protocol):
    name: str

    async def search(self, query: str, count: int) -> list[Hit]: ...


class BraveSearch:
    """Brave Search API. Needs BRAVE_API_KEY."""

    name = "brave"
    endpoint = "https://api.search.brave.com/res/v1/web/search"

    def __init__(self, api_key: str, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self._key = api_key
        self._transport = transport

    async def search(self, query: str, count: int) -> list[Hit]:
        params: dict[str, str | int] = {
            "q": query,
            "count": min(count, 20),
            "country": "DE",
            "search_lang": "de",
        }
        headers = {"X-Subscription-Token": self._key, "Accept": "application/json"}
        async with httpx.AsyncClient(transport=self._transport, timeout=15) as client:
            try:
                response = await client.get(self.endpoint, params=params, headers=headers)
                response.raise_for_status()
                results = (response.json().get("web") or {}).get("results") or []
            except httpx.HTTPStatusError as exc:
                raise SearchError(f"search failed: HTTP {exc.response.status_code}") from exc
            except (httpx.HTTPError, ValueError) as exc:
                raise SearchError(f"search failed: {type(exc).__name__}") from exc
        return [Hit(r["url"], r.get("title", "")) for r in results if r.get("url")]


def provider_from_env() -> SearchProvider | None:
    key = os.environ.get("BRAVE_API_KEY", "").strip()
    return BraveSearch(key) if key else None
