"""SearchApi web search helper (Google results) for when SEARCHAPI_API_KEY is set."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

SEARCHAPI_SEARCH_URL = "https://www.searchapi.io/api/v1/search"
SEARCHAPI_NO_RESULTS = "Google didn't return any results."
GOOGLE_REDIRECT_PREFIX = "https://www.google.com/goto?"


@dataclass
class SearchApiResult:
    """A single web search result from SearchApi."""
    title: str
    url: str
    snippet: str


def _to_result(item: dict) -> SearchApiResult:
    title = str(item.get("title") or "")
    url = str(item["link"])
    # Google returns some links as redirects, so name the site they point to.
    site = str(item.get("domain") or item.get("source") or "").removeprefix("www.")
    if site and url.startswith(GOOGLE_REDIRECT_PREFIX):
        title = f"{title} ({site})"
    return SearchApiResult(title=title, url=url, snippet=str(item.get("snippet") or ""))


async def searchapi_search(query: str, *, max_results: int = 5) -> list[SearchApiResult] | None:
    """Search Google via SearchApi and return structured results.

    Returns None if SEARCHAPI_API_KEY is not set, the search fails or nothing
    is found, allowing callers to fall back to their existing logic.
    """
    from opencmo import llm

    api_key = (llm.get_key("SEARCHAPI_API_KEY") or "").strip()
    if not api_key:
        return None
    if not re.fullmatch(r"[!-~]+", api_key):
        logger.warning("SearchApi search skipped: SEARCHAPI_API_KEY contains invalid characters")
        return None

    try:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                SEARCHAPI_SEARCH_URL,
                params={"engine": "google", "q": query},
                headers={"Authorization": f"Bearer {api_key}"},
            )
        if response.status_code != 200:
            logger.warning("SearchApi search failed (HTTP %s)", response.status_code)
            return None

        data = response.json()
        # A 200 can still carry a failed search.
        error = data.get("error")
        status = (data.get("search_metadata") or {}).get("status")
        if status != "Success" or (error and error != SEARCHAPI_NO_RESULTS):
            logger.warning("SearchApi search failed (search status %s)", status)
            return None

        results = [_to_result(item) for item in data.get("organic_results") or [] if item.get("link")]
        return results[:max_results] or None

    except Exception as exc:
        logger.warning("SearchApi search failed (%s)", type(exc).__name__)
        return None
