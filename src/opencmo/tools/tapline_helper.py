"""Tapline web search helper (Brave results) for when TAPLINE_API_KEY is set."""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

TAPLINE_SEARCH_URL = "https://api.tapline.sh/v1/brave-search/search"
TAPLINE_USER_AGENT = "opencmo-web-search"


@dataclass
class TaplineResult:
    """A single web search result from Tapline."""
    title: str
    url: str
    snippet: str


def tapline_available() -> bool:
    """Return True if the Tapline API key is configured."""
    from opencmo import llm
    return bool(llm.get_key("TAPLINE_API_KEY"))


async def tapline_search(query: str, *, max_results: int = 5) -> list[TaplineResult] | None:
    """Search the web via Tapline and return structured results.

    Returns None if TAPLINE_API_KEY is not set or the search fails,
    allowing callers to fall back to their existing logic.
    """
    from opencmo import llm

    api_key = llm.get_key("TAPLINE_API_KEY")
    if not api_key:
        return None

    try:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.get(
                TAPLINE_SEARCH_URL,
                params={"query": query},
                headers={"X-API-Key": api_key, "User-Agent": TAPLINE_USER_AGENT},
            )
            response.raise_for_status()

        results = [
            TaplineResult(
                title=str(item.get("title") or ""),
                url=str(item.get("url") or ""),
                snippet=str(item.get("description") or ""),
            )
            for item in response.json().get("results") or []
            if isinstance(item, dict) and item.get("url")
        ]
        return results[:max_results] or None

    except Exception as exc:
        logger.warning("Tapline search failed (%s)", type(exc).__name__)
        return None
