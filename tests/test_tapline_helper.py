"""Tests for the Tapline web search helper."""

import httpx
import pytest

_SEARCH_PAYLOAD = {
    "results": [
        {
            "title": "OpenCMO",
            "url": "https://www.aidcmo.com/",
            "description": "AI CMO command center",
        },
        {
            "title": "OpenCMO on GitHub",
            "url": "https://github.com/Lling0000/OpenCMO",
            "description": "Open-source AI growth tools",
        },
    ]
}


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self._status_code = status_code

    def raise_for_status(self) -> None:
        if self._status_code >= 400:
            request = httpx.Request("GET", "https://api.tapline.sh/v1/brave-search/search")
            raise httpx.HTTPStatusError(
                "error",
                request=request,
                response=httpx.Response(self._status_code, request=request),
            )

    def json(self) -> dict:
        return self._payload


class _FakeAsyncClient:
    def __init__(self, calls: list[dict], response: _FakeResponse, **_: object):
        self._calls = calls
        self._response = response

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_: object) -> None:
        return None

    async def get(self, url: str, *, params: dict, headers: dict):
        self._calls.append({"url": url, "params": params, "headers": headers})
        return self._response


def _patch_httpx(monkeypatch, response: _FakeResponse) -> list[dict]:
    calls: list[dict] = []
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kwargs: _FakeAsyncClient(calls, response, **kwargs),
    )
    return calls


@pytest.mark.asyncio
async def test_tapline_search_returns_none_without_key(monkeypatch):
    from opencmo.tools.tapline_helper import tapline_available, tapline_search

    monkeypatch.delenv("TAPLINE_API_KEY", raising=False)
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD))

    assert tapline_available() is False
    assert await tapline_search("OpenCMO") is None
    assert calls == []


@pytest.mark.asyncio
async def test_tapline_search_parses_brave_results(monkeypatch):
    from opencmo.tools.tapline_helper import tapline_search

    monkeypatch.setenv("TAPLINE_API_KEY", "test-key")
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD))

    results = await tapline_search("OpenCMO", max_results=1)

    assert results is not None
    assert len(results) == 1
    assert results[0].title == "OpenCMO"
    assert results[0].url == "https://www.aidcmo.com/"
    assert results[0].snippet == "AI CMO command center"
    assert calls[0]["url"] == "https://api.tapline.sh/v1/brave-search/search"
    assert calls[0]["params"] == {"query": "OpenCMO"}
    assert calls[0]["headers"]["X-API-Key"] == "test-key"
    assert calls[0]["headers"]["User-Agent"] == "opencmo-web-search"


@pytest.mark.asyncio
async def test_tapline_search_returns_none_on_http_error(monkeypatch):
    from opencmo.tools.tapline_helper import tapline_search

    monkeypatch.setenv("TAPLINE_API_KEY", "test-key")
    _patch_httpx(monkeypatch, _FakeResponse({}, status_code=401))

    assert await tapline_search("OpenCMO") is None


@pytest.mark.asyncio
async def test_web_search_direct_uses_tapline_when_tavily_is_not_configured(monkeypatch):
    from opencmo.graph_expansion import _web_search_direct

    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    monkeypatch.delenv("TAVILY_MCP_URL", raising=False)
    monkeypatch.delenv("TAVILY_MCP_TOKEN", raising=False)
    monkeypatch.setenv("TAPLINE_API_KEY", "test-key")
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD))

    content = await _web_search_direct("OpenCMO")

    assert "## OpenCMO\nhttps://www.aidcmo.com/\nAI CMO command center" in content
    assert len(calls) == 1
