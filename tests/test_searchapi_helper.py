"""Tests for the SearchApi web search helper."""

import json
import logging
from unittest.mock import AsyncMock

import httpx
import pytest

_REDIRECT = "https://www.google.com/goto?url=CAESabc"
_IMAGE = "data:image/png;base64,AAAA"
_PAYLOAD = {
    "search_metadata": {"status": "Success"},
    "knowledge_graph": {"image": _IMAGE},
    "organic_results": [
        {
            "title": "OpenCMO",
            "link": "https://www.aidcmo.com/",
            "domain": "www.aidcmo.com",
            "snippet": "AI CMO command center",
            "favicon": _IMAGE,
            "thumbnail": _IMAGE,
            "sitelinks": {"inline": [{"image": _IMAGE}]},
        },
        {
            "title": "OpenCMO on GitHub",
            "link": _REDIRECT,
            "domain": "www.github.com",
            "source": "GitHub",
            "snippet": "Open-source AI growth tools",
        },
        {"title": "No link"},
        {"title": "OpenCMO review", "link": _REDIRECT, "source": "Example Blog"},
    ],
}


@pytest.fixture
def searchapi(monkeypatch):
    """Answer every httpx request with `state` and record the requests."""
    state = {"status": 200, "json": _PAYLOAD, "requests": []}

    def handler(request: httpx.Request) -> httpx.Response:
        state["requests"].append(request)
        return httpx.Response(state["status"], json=state["json"])

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs),
    )
    monkeypatch.setenv("SEARCHAPI_API_KEY", "test-key")
    return state


@pytest.mark.asyncio
async def test_searchapi_search_returns_none_quietly_without_key(monkeypatch, caplog, searchapi):
    from opencmo.tools.searchapi_helper import searchapi_search

    monkeypatch.delenv("SEARCHAPI_API_KEY")

    with caplog.at_level(logging.WARNING, logger="opencmo"):
        assert await searchapi_search("OpenCMO") is None
    assert searchapi["requests"] == []
    assert caplog.text == ""


@pytest.mark.asyncio
async def test_searchapi_search_skips_unusable_key(monkeypatch, caplog, searchapi):
    from opencmo.tools.searchapi_helper import searchapi_search

    monkeypatch.setenv("SEARCHAPI_API_KEY", "secret\nkey")

    with caplog.at_level(logging.WARNING):
        assert await searchapi_search("OpenCMO") is None
    assert searchapi["requests"] == []
    assert "invalid characters" in caplog.text
    assert "secret" not in caplog.text


@pytest.mark.asyncio
async def test_searchapi_search_sends_query_and_maps_results(searchapi):
    from opencmo.tools.searchapi_helper import SearchApiResult, searchapi_search

    results = await searchapi_search("OpenCMO & AI", max_results=3)

    request = searchapi["requests"][0]
    assert request.method == "GET"
    assert str(request.url).split("?")[0] == "https://www.searchapi.io/api/v1/search"
    assert dict(request.url.params) == {"engine": "google", "q": "OpenCMO & AI"}
    assert request.headers["Authorization"] == "Bearer test-key"
    assert results == [
        SearchApiResult("OpenCMO", "https://www.aidcmo.com/", "AI CMO command center"),
        SearchApiResult("OpenCMO on GitHub (github.com)", _REDIRECT, "Open-source AI growth tools"),
        SearchApiResult("OpenCMO review (Example Blog)", _REDIRECT, ""),
    ]


@pytest.mark.asyncio
async def test_searchapi_search_trims_to_max_results(searchapi):
    from opencmo.tools.searchapi_helper import searchapi_search

    results = await searchapi_search("OpenCMO", max_results=1)

    assert [result.title for result in results] == ["OpenCMO"]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "status, payload, logged",
    [
        (401, {**_PAYLOAD, "error": "Invalid API key: test-key"}, "HTTP 401"),
        (200, {**_PAYLOAD, "error": "Something broke"}, "search status Success"),
        (200, {**_PAYLOAD, "search_metadata": {"status": "Error"}}, "search status Error"),
        (200, {"organic_results": _PAYLOAD["organic_results"]}, "search status None"),
        (200, ["unexpected"], "AttributeError"),
    ],
)
async def test_searchapi_search_failure_is_logged_and_returns_none(caplog, searchapi, status, payload, logged):
    from opencmo.tools.searchapi_helper import searchapi_search

    searchapi.update(status=status, json=payload)

    with caplog.at_level(logging.WARNING, logger="opencmo"):
        assert await searchapi_search("OpenCMO") is None
    assert logged in caplog.text
    assert "test-key" not in caplog.text


@pytest.mark.asyncio
async def test_searchapi_search_without_matches_returns_none_quietly(caplog, searchapi):
    from opencmo.tools.searchapi_helper import searchapi_search

    searchapi["json"] = {
        "search_metadata": {"status": "Success"},
        "error": "Google didn't return any results.",
    }

    with caplog.at_level(logging.WARNING, logger="opencmo"):
        assert await searchapi_search("OpenCMO") is None
    assert caplog.text == ""


@pytest.mark.asyncio
async def test_web_search_direct_uses_searchapi(searchapi):
    from opencmo.graph_expansion import _web_search_direct

    content = await _web_search_direct("OpenCMO")

    assert "## OpenCMO\nhttps://www.aidcmo.com/\nAI CMO command center" in content
    assert "## OpenCMO on GitHub (github.com)" in content
    assert "data:image" not in content
    assert len(searchapi["requests"]) == 1


@pytest.mark.asyncio
async def test_web_search_direct_prefers_tapline(monkeypatch, searchapi):
    from opencmo.graph_expansion import _web_search_direct
    from opencmo.tools import tapline_helper

    monkeypatch.setattr(
        tapline_helper,
        "tapline_search",
        AsyncMock(return_value=[tapline_helper.TaplineResult(title="T", url="https://t.example/", snippet="s")]),
    )

    assert await _web_search_direct("OpenCMO") == "## T\nhttps://t.example/\ns"
    assert searchapi["requests"] == []


@pytest.mark.asyncio
async def test_research_topic_does_not_crawl_google_redirects(monkeypatch, searchapi):
    from opencmo.tools import crawl
    from opencmo.tools.blog_writer import _research_topic_impl

    fetch = AsyncMock(return_value=("# Article\n\n## Section", "test"))
    monkeypatch.setattr(crawl, "fetch_url_content", fetch)

    data = json.loads(await _research_topic_impl("ai marketing", "opencmo"))

    assert [article["url"] for article in data["competing_articles"]] == ["https://www.aidcmo.com/"]
    assert [call.args[0] for call in fetch.await_args_list] == ["https://www.aidcmo.com/"]
    assert searchapi["requests"][0].url.params["q"] == "ai marketing opencmo"


@pytest.mark.asyncio
async def test_web_search_tool_reports_searchapi_as_provider(monkeypatch, searchapi):
    from agents.tool_context import ToolContext

    from opencmo.tools import search

    traces = []
    monkeypatch.setattr(search, "get_cached", lambda *_: None)
    monkeypatch.setattr(search, "set_cached", lambda *_: None)
    monkeypatch.setattr(search, "record_trace", lambda **trace: traces.append(trace))

    arguments = json.dumps({"query": "OpenCMO"})
    context = ToolContext(context=None, tool_name="web_search", tool_call_id="call", tool_arguments=arguments)
    output = await search.web_search.on_invoke_tool(context, arguments)

    assert output.startswith("### OpenCMO\nhttps://www.aidcmo.com/\n\nAI CMO command center")
    assert "data:image" not in output
    assert [trace["provider"] for trace in traces] == ["searchapi"]
    assert traces[0]["metadata"] == {"result_count": 3}
