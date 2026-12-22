"""Tests for the Keenable web search helper."""

from unittest.mock import AsyncMock

import httpx
import pytest

_SEARCH_PAYLOAD = {
    "results": [
        {
            "title": "OpenCMO",
            "url": "https://www.aidcmo.com/",
            "snippet": "AI CMO command center",
        },
        {
            "title": "OpenCMO on GitHub",
            "url": "https://github.com/Lling0000/OpenCMO",
            "snippet": "Open-source AI growth tools",
        },
    ]
}


class _FakeResponse:
    def __init__(self, payload: dict, status_code: int = 200):
        self._payload = payload
        self._status_code = status_code

    def raise_for_status(self) -> None:
        if self._status_code >= 400:
            request = httpx.Request("POST", "https://api.keenable.ai/v1/search")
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

    async def post(self, url: str, *, headers: dict, json: dict):
        self._calls.append({"url": url, "headers": headers, "json": json})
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
async def test_keenable_search_returns_none_without_key(monkeypatch):
    from opencmo.tools.keenable_helper import keenable_available, keenable_search

    monkeypatch.delenv("KEENABLE_API_KEY", raising=False)
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD))

    assert keenable_available() is False
    assert await keenable_search("OpenCMO") is None
    assert calls == []


@pytest.mark.asyncio
async def test_keenable_search_parses_results(monkeypatch):
    from opencmo.tools.keenable_helper import keenable_search

    monkeypatch.setenv("KEENABLE_API_KEY", "test-key")
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD))

    results = await keenable_search("OpenCMO", max_results=1)

    assert results is not None
    assert len(results) == 1
    assert results[0].title == "OpenCMO"
    assert results[0].url == "https://www.aidcmo.com/"
    assert results[0].snippet == "AI CMO command center"
    assert calls[0]["url"] == "https://api.keenable.ai/v1/search"
    assert calls[0]["json"]["query"] == "OpenCMO"
    assert calls[0]["json"]["max_results"] == 1
    assert calls[0]["headers"]["X-API-Key"] == "test-key"


@pytest.mark.asyncio
async def test_keenable_search_returns_none_on_http_error(monkeypatch):
    from opencmo.tools.keenable_helper import keenable_search

    monkeypatch.setenv("KEENABLE_API_KEY", "test-key")
    _patch_httpx(monkeypatch, _FakeResponse({}, status_code=401))

    assert await keenable_search("OpenCMO") is None


@pytest.mark.asyncio
@pytest.mark.parametrize(("status", "expected"), [(200, "OpenCMO"), (500, "Tavily source")])
async def test_web_search_direct_tries_keenable_then_tavily(monkeypatch, status, expected):
    from opencmo.graph_expansion import _web_search_direct
    from opencmo.tools import tavily_helper

    tavily = AsyncMock(
        return_value=[tavily_helper.TavilyResult("Tavily source", "https://t.example", "Snippet")]
    )
    monkeypatch.setattr(tavily_helper, "tavily_search", tavily)
    monkeypatch.setenv("KEENABLE_API_KEY", "test-key")
    calls = _patch_httpx(monkeypatch, _FakeResponse(_SEARCH_PAYLOAD, status_code=status))

    content = await _web_search_direct("OpenCMO")

    assert content.startswith(f"## {expected}\n")
    assert len(calls) == 1
    assert tavily.await_count == (0 if status == 200 else 1)
