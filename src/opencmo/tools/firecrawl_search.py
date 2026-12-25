"""Optional Firecrawl Search for the agents' web_search tool."""

from __future__ import annotations

import httpx

SEARCH_URL = "https://api.firecrawl.dev/v2/search"
_TIMEOUT_SECONDS = 30
_MAX_RESULTS = 5
_CONTENT_CHARS = 1500


async def firecrawl_search(query: str, api_key: str | None = None) -> str:
    """Search the web with Firecrawl and return sources with Markdown excerpts.

    Uses the keyless tier when no Firecrawl API key is given.
    """
    payload = {
        "query": query[:500],
        "limit": _MAX_RESULTS,
        "sources": ["web"],
        "scrapeOptions": {"formats": [{"type": "markdown"}]},
    }
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    async with httpx.AsyncClient(timeout=_TIMEOUT_SECONDS) as client:
        response = await client.post(SEARCH_URL, json=payload, headers=headers)
        response.raise_for_status()
        body = response.json()
    if body.get("success") is False:
        raise RuntimeError(f"Firecrawl search failed: {body.get('error') or 'success=false'}")
    data = body.get("data") or {}

    web = data.get("web") if isinstance(data, dict) else None
    parts = []
    for item in web or []:
        if not isinstance(item, dict) or not item.get("url"):
            continue
        body = (item.get("markdown") or item.get("description") or "").strip()
        parts.append(f"### {item.get('title') or item['url']}\n{item['url']}\n\n{body[:_CONTENT_CHARS]}".rstrip())
    return "\n\n---\n\n".join(parts) if parts else "No search results found."
