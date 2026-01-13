"""
Search tools for web research.
Supports Google Custom Search API and DuckDuckGo as fallback.
"""

import asyncio
import hashlib
from abc import ABC, abstractmethod
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
import structlog
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential

from config import settings


logger = structlog.get_logger(__name__)


class SearchResult:
    """Represents a single search result."""

    def __init__(
        self,
        title: str,
        url: str,
        snippet: str,
        domain: Optional[str] = None,
        date: Optional[str] = None,
    ):
        self.title = title
        self.url = url
        self.snippet = snippet
        self.domain = domain or self._extract_domain(url)
        self.date = date

    def _extract_domain(self, url: str) -> str:
        """Extract domain from URL."""
        from urllib.parse import urlparse
        try:
            parsed = urlparse(url)
            return parsed.netloc
        except Exception:
            return ""

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "title": self.title,
            "url": self.url,
            "snippet": self.snippet,
            "domain": self.domain,
            "date": self.date,
        }


class SearchCache:
    """Simple in-memory cache for search results."""

    def __init__(self, ttl_minutes: int = 60):
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.ttl = timedelta(minutes=ttl_minutes)

    def _get_key(self, query: str, language: str) -> str:
        """Generate cache key from query."""
        key_str = f"{query.lower().strip()}:{language}"
        return hashlib.md5(key_str.encode()).hexdigest()

    def get(self, query: str, language: str) -> Optional[List[SearchResult]]:
        """Get cached results if available and not expired."""
        key = self._get_key(query, language)
        if key in self.cache:
            entry = self.cache[key]
            if datetime.utcnow() < entry["expires_at"]:
                logger.debug("Cache hit", query=query)
                return entry["results"]
            else:
                del self.cache[key]
        return None

    def set(self, query: str, language: str, results: List[SearchResult]):
        """Cache search results."""
        key = self._get_key(query, language)
        self.cache[key] = {
            "results": results,
            "expires_at": datetime.utcnow() + self.ttl,
        }

    def clear(self):
        """Clear the cache."""
        self.cache.clear()


class SearchTool(ABC):
    """Abstract base class for search tools."""

    def __init__(self):
        self.cache = SearchCache()

    @abstractmethod
    async def search(
        self,
        query: str,
        language: str = "de",
        max_results: int = 10,
    ) -> List[SearchResult]:
        """Execute a search query."""
        pass

    async def search_with_cache(
        self,
        query: str,
        language: str = "de",
        max_results: int = 10,
    ) -> List[SearchResult]:
        """Search with caching."""
        # Check cache first
        cached = self.cache.get(query, language)
        if cached:
            return cached[:max_results]

        # Execute search
        results = await self.search(query, language, max_results)

        # Cache results
        self.cache.set(query, language, results)

        return results


class GoogleSearchTool(SearchTool):
    """Google Custom Search API implementation."""

    def __init__(self):
        super().__init__()
        self.api_key = settings.google_search_api_key
        self.search_engine_id = settings.google_search_cx
        self.base_url = "https://www.googleapis.com/customsearch/v1"
        self.client = httpx.AsyncClient(timeout=30.0)

    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
    )
    async def search(
        self,
        query: str,
        language: str = "de",
        max_results: int = 10,
    ) -> List[SearchResult]:
        """
        Execute Google Custom Search.

        Args:
            query: Search query
            language: Language code (de, en)
            max_results: Maximum results to return

        Returns:
            List of SearchResult objects
        """
        if not self.api_key or not self.search_engine_id:
            logger.warning("Google Search API not configured")
            return []

        # Map language to Google's lr parameter
        language_map = {
            "de": "lang_de",
            "en": "lang_en",
        }

        params = {
            "key": self.api_key,
            "cx": self.search_engine_id,
            "q": query,
            "num": min(max_results, 10),  # Google API max is 10
            "lr": language_map.get(language, "lang_de"),
        }

        try:
            response = await self.client.get(self.base_url, params=params)
            response.raise_for_status()
            data = response.json()

            results = []
            for item in data.get("items", []):
                result = SearchResult(
                    title=item.get("title", ""),
                    url=item.get("link", ""),
                    snippet=item.get("snippet", ""),
                    domain=item.get("displayLink", ""),
                )
                results.append(result)

            logger.info(
                "Google search completed",
                query=query,
                results_count=len(results),
            )

            return results

        except httpx.HTTPError as e:
            logger.error("Google search failed", error=str(e))
            raise


class DuckDuckGoSearchTool(SearchTool):
    """DuckDuckGo search implementation using duckduckgo-search library."""

    def __init__(self):
        super().__init__()

    async def search(
        self,
        query: str,
        language: str = "de",
        max_results: int = 10,
    ) -> List[SearchResult]:
        """
        Execute DuckDuckGo search.

        Args:
            query: Search query
            language: Language code
            max_results: Maximum results to return

        Returns:
            List of SearchResult objects
        """
        try:
            from duckduckgo_search import DDGS

            # Run in thread pool to avoid blocking
            loop = asyncio.get_event_loop()
            results = await loop.run_in_executor(
                None,
                self._sync_search,
                query,
                language,
                max_results,
            )

            return results

        except ImportError:
            logger.error("duckduckgo-search not installed")
            return []
        except Exception as e:
            logger.error("DuckDuckGo search failed", error=str(e))
            return []

    def _sync_search(
        self,
        query: str,
        language: str,
        max_results: int,
    ) -> List[SearchResult]:
        """Synchronous search implementation."""
        from duckduckgo_search import DDGS

        region_map = {
            "de": "de-de",
            "en": "en-us",
        }

        with DDGS() as ddgs:
            search_results = list(ddgs.text(
                query,
                region=region_map.get(language, "de-de"),
                max_results=max_results,
            ))

        results = []
        for item in search_results:
            result = SearchResult(
                title=item.get("title", ""),
                url=item.get("href", ""),
                snippet=item.get("body", ""),
            )
            results.append(result)

        logger.info(
            "DuckDuckGo search completed",
            query=query,
            results_count=len(results),
        )

        return results


class HybridSearchTool(SearchTool):
    """
    Hybrid search tool that tries Google first, then falls back to DuckDuckGo.
    GDPR note: DuckDuckGo is more privacy-friendly.
    """

    def __init__(self):
        super().__init__()
        self.google = GoogleSearchTool()
        self.duckduckgo = DuckDuckGoSearchTool()
        self.use_fallback = settings.use_duckduckgo_fallback

    async def close(self):
        """Close resources."""
        await self.google.close()

    async def search(
        self,
        query: str,
        language: str = "de",
        max_results: int = 10,
    ) -> List[SearchResult]:
        """
        Search using Google, falling back to DuckDuckGo if needed.
        """
        # Try Google first if configured
        if settings.google_search_api_key and settings.google_search_cx:
            try:
                results = await self.google.search(query, language, max_results)
                if results:
                    return results
            except Exception as e:
                logger.warning("Google search failed, trying fallback", error=str(e))

        # Fall back to DuckDuckGo
        if self.use_fallback:
            return await self.duckduckgo.search(query, language, max_results)

        return []

    async def search_multiple_queries(
        self,
        queries: List[str],
        language: str = "de",
        max_results_per_query: int = 5,
    ) -> Dict[str, List[SearchResult]]:
        """
        Execute multiple search queries in parallel.

        Args:
            queries: List of search queries
            language: Language code
            max_results_per_query: Max results per query

        Returns:
            Dict mapping queries to their results
        """
        async def search_one(query: str) -> tuple[str, List[SearchResult]]:
            results = await self.search_with_cache(
                query, language, max_results_per_query
            )
            return (query, results)

        tasks = [search_one(q) for q in queries]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        output = {}
        for result in results:
            if isinstance(result, tuple):
                query, search_results = result
                output[query] = search_results
            else:
                logger.error("Search query failed", error=str(result))

        return output
