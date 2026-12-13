"""Optional agent search through WebRouter's anonymous MCP backends."""

import logging

logger = logging.getLogger(__name__)

_KEYLESS_CHAIN = ("you-mcp", "exa-mcp", "parallel-mcp")
_MAX_RESULTS = 5
_TIMEOUT_SECONDS = 30


async def webrouter_search(query: str) -> str:
    """Return linked excerpts from the first keyless backend that answers."""
    try:
        from web_router import AsyncWebRouter, WebRouterError
    except ModuleNotFoundError as exc:
        if exc.name != "web_router":
            raise
        return "WebRouter web search requires Python 3.11+ and the OpenCMO webrouter extra."

    try:
        async with AsyncWebRouter(
            "auto",
            use_environment=False,
            provider_config={"auto": {"chain": _KEYLESS_CHAIN}},
        ) as router:
            response = await router.search(query, max_results=_MAX_RESULTS, timeout=_TIMEOUT_SECONDS)
    except WebRouterError:
        logger.warning("WebRouter keyless web search failed")
        return "WebRouter web search failed. Please try again later."

    parts = [
        f"### {result.title}\n{result.url}\n\n{result.description}"
        for result in response.results[:_MAX_RESULTS]
        if result.url
    ]
    return "\n\n---\n\n".join(parts) if parts else "No search results found."
