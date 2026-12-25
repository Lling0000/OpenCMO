"""Exercise the optional Firecrawl search provider without live APIs."""

from __future__ import annotations

import json

import httpx
import pytest
from agents.tool_context import ToolContext

from opencmo import llm
from opencmo.tools import firecrawl_search as backend
from opencmo.tools.search import web_search
from opencmo.tools.tavily_helper import TavilyResult


async def invoke(query="market research"):
    arguments = json.dumps({"query": query})
    context = ToolContext(context=None, tool_name="web_search", tool_call_id="search-test",
                          tool_arguments=arguments)
    return await web_search.on_invoke_tool(context, arguments)


@pytest.fixture(autouse=True)
def search_settings(monkeypatch):
    monkeypatch.delenv("OPENCMO_SEARCH_PROVIDER", raising=False)
    monkeypatch.delenv("FIRECRAWL_API_KEY", raising=False)
    token = llm.set_current_account_settings({})
    try:
        yield
    finally:
        llm.reset_current_account_settings(token)


@pytest.fixture
def firecrawl_transport(monkeypatch):
    state = {"requests": [], "status": 200, "payload": {"success": True, "data": {"web": [
        {"title": "Market research", "url": "https://example.org/market",
         "description": "A description.", "markdown": "# Market research\n\nA useful signal."},
        {"title": "No markdown", "url": "https://example.org/plain", "description": "Only a description."},
    ]}}}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        return httpx.Response(state["status"], json=state["payload"])

    class MockClient(httpx.AsyncClient):
        def __init__(self, *args, **kwargs):
            kwargs["transport"] = httpx.MockTransport(handler)
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(backend.httpx, "AsyncClient", MockClient)
    return state


@pytest.mark.asyncio
async def test_firecrawl_keyless_returns_sources_and_markdown(monkeypatch, firecrawl_transport):
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "firecrawl")
    out = await invoke()
    assert "### Market research\nhttps://example.org/market\n\n# Market research" in out
    assert "### No markdown\nhttps://example.org/plain\n\nOnly a description." in out
    [request] = firecrawl_transport["requests"]
    assert str(request.url) == backend.SEARCH_URL
    assert "Authorization" not in request.headers
    assert json.loads(request.content) == {
        "query": "market research",
        "limit": 5,
        "sources": ["web"],
        "scrapeOptions": {"formats": [{"type": "markdown"}]},
    }


@pytest.mark.asyncio
async def test_firecrawl_sends_the_key_when_configured(monkeypatch, firecrawl_transport):
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "Firecrawl")
    monkeypatch.setenv("FIRECRAWL_API_KEY", "fc-test")
    await invoke()
    [request] = firecrawl_transport["requests"]
    assert request.headers["Authorization"] == "Bearer fc-test"


@pytest.mark.asyncio
@pytest.mark.parametrize(("provider", "expected"), [
    (None, "### Tavily result\nhttps://example.org/tavily\n\nFrom Tavily."),
    ("auto", "### Tavily result\nhttps://example.org/tavily\n\nFrom Tavily."),
    ("parallel", "parallel result"),
])
async def test_firecrawl_is_not_called_unless_selected(monkeypatch, firecrawl_transport, provider, expected):
    if provider is not None:
        monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", provider)
    monkeypatch.delenv("OPENCMO_DEEP_SEARCH_CACHE", raising=False)

    async def fake_parallel(query):
        return "parallel result"

    async def fake_tavily(*args, **kwargs):
        return [TavilyResult(title="Tavily result", url="https://example.org/tavily", snippet="From Tavily.")]

    async def unexpected(*args, **kwargs):
        raise AssertionError("fallback search should not run")

    monkeypatch.setattr("opencmo.tools.parallel_search.parallel_search", fake_parallel)
    monkeypatch.setattr("opencmo.tools.tavily_helper.tavily_search", fake_tavily)
    monkeypatch.setattr("opencmo.tools.tapline_helper.tapline_search", unexpected)
    assert await invoke() == expected
    assert firecrawl_transport["requests"] == []


@pytest.mark.asyncio
async def test_firecrawl_failure_does_not_switch_provider(monkeypatch, firecrawl_transport):
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "firecrawl")
    firecrawl_transport["status"] = 429
    assert await invoke() == "Firecrawl web search failed. Please try again later."


@pytest.mark.asyncio
async def test_firecrawl_empty_results(monkeypatch, firecrawl_transport):
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "firecrawl")
    firecrawl_transport["payload"] = {"success": True, "data": {"web": []}}
    assert await invoke() == "No search results found."


@pytest.mark.asyncio
async def test_firecrawl_success_false_is_a_failure(monkeypatch, firecrawl_transport):
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "firecrawl")
    firecrawl_transport["payload"] = {"success": False, "error": "Search failed", "data": {"web": []}}
    assert await invoke() == "Firecrawl web search failed. Please try again later."
