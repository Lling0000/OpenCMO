"""Exercise agent search with the installed WebRouter SDK and offline MCP responses."""

import json
import sys

import httpx
import pytest
from agents.tool_context import ToolContext

from opencmo.tools.search import web_search

QUERY = "AI market research"
SOURCE_URL = "https://example.org/market?category=ai&lang=zh#growth"
HOSTS = ["api.you.com", "mcp.exa.ai", "search.parallel.ai"]


async def invoke():
    arguments = json.dumps({"query": QUERY})
    context = ToolContext(context=None, tool_name="web_search", tool_call_id="search-test", tool_arguments=arguments)
    return await web_search.on_invoke_tool(context, arguments)


@pytest.fixture
def keyless_requests(monkeypatch):
    pytest.importorskip("web_router")
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "webrouter")
    for name in ("YOU_API_KEY", "EXA_API_KEY", "PARALLEL_API_KEY", "TAVILY_API_KEY", "TAPLINE_API_KEY"):
        monkeypatch.setenv(name, "unused-fixture-key")

    def install(responses):
        calls = []

        def handle(request):
            host = request.url.host
            assert request.method == "POST"
            assert "authorization" not in request.headers
            assert "unused-fixture-key" not in str(request.headers)
            payload = json.loads(request.content)
            assert payload["method"] == "tools/call"
            assert QUERY in json.dumps(payload["params"]["arguments"])
            calls.append(host)
            return responses[host]

        class FixtureClient(httpx.AsyncClient):
            def __init__(self, *args, **kwargs):
                super().__init__(*args, **kwargs, transport=httpx.MockTransport(handle))

        monkeypatch.setattr(httpx, "AsyncClient", FixtureClient)
        return calls

    return install


def mcp_response(data):
    return httpx.Response(200, json={
        "jsonrpc": "2.0",
        "id": 1,
        "result": {"content": [{"type": "text", "text": json.dumps(data)}]},
    })


@pytest.mark.asyncio
@pytest.mark.parametrize("empty", [False, True])
async def test_webrouter_recovers_with_results_from_another_provider(keyless_requests, empty):
    calls = keyless_requests({
        HOSTS[0]: mcp_response({"results": {"web": [], "news": []}}) if empty else httpx.Response(503),
        HOSTS[1]: mcp_response({"results": [{
            "title": "Market report", "url": SOURCE_URL, "summary": "A useful market signal.",
        }]}),
    })

    assert await invoke() == f"### Market report\n{SOURCE_URL}\n\nA useful market signal."
    assert calls == HOSTS[:2]


@pytest.mark.asyncio
async def test_webrouter_exhaustion_stays_keyless(keyless_requests):
    calls = keyless_requests({host: httpx.Response(503, text="fixture provider error") for host in HOSTS})

    assert await invoke() == "WebRouter web search failed. Please try again later."
    assert calls == HOSTS


@pytest.mark.asyncio
async def test_webrouter_missing_extra_does_not_break_other_modes(monkeypatch):
    monkeypatch.setitem(sys.modules, "web_router", None)
    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "webrouter")
    assert "requires Python 3.11+ and the OpenCMO webrouter extra" in await invoke()

    monkeypatch.setenv("OPENCMO_SEARCH_PROVIDER", "none")
    assert await invoke() == "Web search is disabled."
