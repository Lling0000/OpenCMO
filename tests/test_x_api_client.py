"""Tests for pure async httpx X API v2 client."""

from __future__ import annotations

import asyncio
from unittest.mock import patch

import httpx
import pytest

from opencmo.tools import x_api_client
from opencmo.tools.x_api_client import (
    XApiClient,
    XApiError,
    build_oauth1_header,
    get_client_status,
    get_rate_limit_snapshot,
)


def _mock_async_client_factory(handler):
    real_async_client = httpx.AsyncClient

    class _MockAsyncClient:
        def __init__(self, *args, **kwargs):
            self._client = real_async_client(transport=httpx.MockTransport(handler))

        async def __aenter__(self):
            await self._client.__aenter__()
            return self._client

        async def __aexit__(self, exc_type, exc, tb):
            return await self._client.__aexit__(exc_type, exc, tb)

    return _MockAsyncClient


def test_search_recent_tweets_note_tweet_and_rate_limits(monkeypatch):
    monkeypatch.setenv("X_BEARER_TOKEN", "x-bearer-secret-token-9999")
    monkeypatch.delenv("TWITTER_BEARER_TOKEN", raising=False)

    captured_requests: list[httpx.Request] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        captured_requests.append(request)
        return httpx.Response(
            200,
            headers={
                "x-rate-limit-limit": "180",
                "x-rate-limit-remaining": "179",
                "x-rate-limit-reset": "2000000000",
            },
            json={
                "data": [
                    {
                        "id": "101",
                        "text": "Truncated preview...",
                        "note_tweet": {"text": "Full long-form note_tweet body with benchmarks 3x faster"},
                        "author_id": "u1",
                        "conversation_id": "101",
                        "created_at": "2026-12-19T12:00:00Z",
                        "lang": "en",
                        "public_metrics": {
                            "like_count": 50,
                            "retweet_count": 10,
                            "reply_count": 5,
                            "quote_count": 4,
                            "bookmark_count": 22,
                            "impression_count": 8500,
                        },
                    }
                ],
                "includes": {
                    "users": [
                        {"id": "u1", "username": "alice_dev", "verified": True}
                    ]
                },
                "meta": {"result_count": 1, "next_token": "nxt_2"},
            },
        )

    with patch("opencmo.tools.x_api_client.httpx.AsyncClient", _mock_async_client_factory(_handler)):
        resp = asyncio.run(x_api_client.search_recent_tweets("OpenCMO", max_results=20))

    assert len(captured_requests) == 1
    req = captured_requests[0]
    assert req.headers["Authorization"] == "Bearer x-bearer-secret-token-9999"
    assert "note_tweet" in req.url.params["tweet.fields"]

    assert len(resp.tweets) == 1
    t = resp.tweets[0]
    assert t.text == "Full long-form note_tweet body with benchmarks 3x faster"
    assert t.author_username == "alice_dev"
    assert t.author_verified is True
    assert t.quote_count == 4
    assert t.bookmark_count == 22
    assert t.impression_count == 8500
    assert resp.next_token == "nxt_2"

    snap = get_rate_limit_snapshot()
    assert "/tweets/search/recent" in snap
    assert snap["/tweets/search/recent"]["limit"] == 180
    assert snap["/tweets/search/recent"]["remaining"] == 179

    status = get_client_status()
    assert status["bearer_configured"] is True
    assert status["bearer_masked"] == "x-be...9999"
    assert "secret-token" not in status["bearer_masked"]


def test_get_tweet_counts_and_detail(monkeypatch):
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "bearer-12345678")

    def _handler(request: httpx.Request) -> httpx.Response:
        if "/tweets/counts/recent" in str(request.url):
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"start": "2026-12-18T00:00:00Z", "end": "2026-12-19T00:00:00Z", "tweet_count": 14},
                        {"start": "2026-12-19T00:00:00Z", "end": "2026-12-20T00:00:00Z", "tweet_count": 29},
                    ],
                    "meta": {"total_tweet_count": 43},
                },
            )
        if "/tweets/999" in str(request.url):
            return httpx.Response(404, json={"title": "Not Found Error", "detail": "No tweet"})
        if "/tweets/555" in str(request.url):
            return httpx.Response(
                200,
                headers={"x-rate-limit-limit": "300", "x-rate-limit-remaining": "299", "x-rate-limit-reset": "2000000000"},
                json={
                    "data": {
                        "id": "555",
                        "text": "Detailed tweet text",
                        "author_id": "u2",
                        "public_metrics": {"like_count": 7, "bookmark_count": 3, "quote_count": 1, "impression_count": 300},
                    },
                    "includes": {"users": [{"id": "u2", "username": "bob"}]},
                },
            )
        return httpx.Response(500)

    with patch("opencmo.tools.x_api_client.httpx.AsyncClient", _mock_async_client_factory(_handler)):
        counts = asyncio.run(x_api_client.get_tweet_counts("OpenCMO"))
        assert counts.total_tweet_count == 43
        assert len(counts.buckets) == 2

        detail = asyncio.run(x_api_client.get_tweet_detail("555"))
        assert detail is not None
        assert detail.author_username == "bob"
        assert detail.bookmark_count == 3

        missing = asyncio.run(x_api_client.get_tweet_detail("999"))
        assert missing is None

        invalid = asyncio.run(x_api_client.get_tweet_detail("https://x.com/i/status/555"))
        assert invalid is None

    snap = get_rate_limit_snapshot()
    assert "/tweets/:id" in snap
    assert "/tweets/555" not in snap


def test_oauth1_post_tweet_and_get_mentions(monkeypatch):
    from opencmo import llm

    token = llm.set_request_keys({
        "TWITTER_API_KEY": "ckey1234",
        "TWITTER_API_SECRET": "csec5678",
        "TWITTER_ACCESS_TOKEN": "atok1234",
        "TWITTER_ACCESS_SECRET": "asec5678",
    })

    seen_calls: list[tuple[str, str, str]] = []

    def _handler(request: httpx.Request) -> httpx.Response:
        seen_calls.append((request.method, str(request.url), request.headers.get("Authorization", "")))
        if request.url.path.endswith("/users/me"):
            return httpx.Response(200, json={"data": {"id": "777", "username": "opencmo_bot"}})
        if request.url.path.endswith("/users/777/mentions"):
            return httpx.Response(
                200,
                headers={"x-rate-limit-limit": "180", "x-rate-limit-remaining": "178", "x-rate-limit-reset": "2000000000"},
                json={
                    "data": [{"id": "m1", "text": "@opencmo_bot nice launch!", "author_id": "u9"}],
                    "includes": {"users": [{"id": "u9", "username": "fan1"}]},
                    "meta": {"result_count": 1},
                },
            )
        if request.method == "POST" and request.url.path.endswith("/tweets"):
            return httpx.Response(201, json={"data": {"id": "p1", "text": "Hello X!"}})
        return httpx.Response(404)

    try:
        with patch("opencmo.tools.x_api_client.httpx.AsyncClient", _mock_async_client_factory(_handler)):
            mentions = asyncio.run(x_api_client.get_mentions())
            assert len(mentions.tweets) == 1
            assert mentions.tweets[0].author_username == "fan1"

            posted = asyncio.run(
                x_api_client.post_tweet("Hello X!", in_reply_to_tweet_id="m1", quote_tweet_id="q1")
            )
            assert posted["id"] == "p1"
            assert "@elliotarledge" not in posted["text"]
    finally:
        llm.reset_request_keys(token)

    assert all(auth.startswith("OAuth ") and "oauth_signature=" in auth for _, _, auth in seen_calls)
    snap = get_rate_limit_snapshot()
    assert "/users/:id/mentions" in snap
    assert "/users/777/mentions" not in snap


def test_oauth1_header_deterministic_signature():
    hdr = build_oauth1_header(
        "POST",
        "https://api.x.com/2/tweets",
        consumer_key="ck",
        consumer_secret="cs",
        access_token="at",
        access_secret="as",
        nonce="fixednonce",
        timestamp="1700000000",
    )
    assert 'oauth_consumer_key="ck"' in hdr
    assert 'oauth_signature_method="HMAC-SHA1"' in hdr
    assert 'oauth_signature="' in hdr


def test_rate_limit_429_raises_x_api_error(monkeypatch):
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "bearer-12345678")

    def _handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            headers={
                "x-rate-limit-limit": "15",
                "x-rate-limit-remaining": "0",
                "x-rate-limit-reset": "9999999999",
            },
            json={"title": "Too Many Requests", "detail": "Rate limit exceeded"},
        )

    with patch("opencmo.tools.x_api_client.httpx.AsyncClient", _mock_async_client_factory(_handler)):
        with pytest.raises(XApiError) as exc_info:
            asyncio.run(XApiClient().search_recent_tweets("OpenCMO"))
        assert exc_info.value.status_code == 429
        assert exc_info.value.error_code == "rate_limited"
        assert exc_info.value.reset_seconds is not None and exc_info.value.reset_seconds > 0
