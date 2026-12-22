"""Keenable web search helper, tried first when KEENABLE_API_KEY is set."""

from __future__ import annotations

import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)

KEENABLE_SEARCH_URL = "https://api.keenable.ai/v1/search"


@dataclass
class KeenableResult:
    """A single web search result from Keenable."""
    title: str
    url: str
    snippet: str


def keenable_available() -> bool:
    """Return True if the Keenable API key is configured."""
    from opencmo import llm
    return bool(llm.get_key("KEENABLE_API_KEY"))


async def keenable_search(query: str, *, max_results: int = 5) -> list[KeenableResult] | None:
    """Search the web via Keenable and return structured results.

    Returns None if KEENABLE_API_KEY is not set or the search fails,
    allowing callers to fall back to their existing logic.
    """
    from opencmo import llm

    api_key = llm.get_key("KEENABLE_API_KEY")
    if not api_key:
        return None

    try:
        import httpx

        async with httpx.AsyncClient(timeout=30) as client:
            response = await client.post(
                KEENABLE_SEARCH_URL,
                headers={"X-API-Key": api_key},
                json={
                    "query": query,
                    "mode": "realtime",
                    "max_results": max_results,
                    "snippet_max_length": 1000,
                    "disable_cards": True,
                },
            )
            response.raise_for_status()

        results = [
            KeenableResult(
                title=str(item.get("title") or ""),
                url=str(item.get("url") or ""),
                snippet=str(item.get("snippet") or ""),
            )
            for item in response.json().get("results") or []
            if isinstance(item, dict) and item.get("url")
        ]
        return results[:max_results] or None

    except Exception as exc:
        logger.warning("Keenable search failed (%s)", type(exc).__name__)
        return None
