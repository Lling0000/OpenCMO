"""Pure async httpx client for X (Twitter) API v2.

Supports Bearer Token read endpoints (recent search, counts, tweet detail),
OAuth 1.0a HMAC-SHA1 signed user endpoints (mentions, post_tweet),
per-endpoint x-rate-limit-* tracking, and masked key status inspection.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import logging
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import quote

import httpx

logger = logging.getLogger(__name__)

_X_API_BASE = "https://api.x.com/2"
_DEFAULT_TIMEOUT = 15.0

_TWEET_FIELDS = "created_at,public_metrics,author_id,conversation_id,note_tweet,lang"
_EXPANSIONS = "author_id"
_USER_FIELDS = "username,verified,public_metrics"


# ---------------------------------------------------------------------------
# Typed data models & errors
# ---------------------------------------------------------------------------


@dataclass
class XRateLimitStatus:
    endpoint: str
    limit: int
    remaining: int
    reset_epoch: int
    reset_seconds: int


@dataclass
class XTweet:
    id: str
    text: str
    author_id: str = ""
    author_username: str = ""
    author_verified: bool = False
    created_at: str = ""
    conversation_id: str = ""
    lang: str = ""
    like_count: int = 0
    retweet_count: int = 0
    reply_count: int = 0
    quote_count: int = 0
    bookmark_count: int = 0
    impression_count: int = 0
    url: str = ""
    raw_metrics: dict[str, int] = field(default_factory=dict)


@dataclass
class XCountBucket:
    start: str
    end: str
    tweet_count: int


@dataclass
class XSearchResponse:
    tweets: list[XTweet] = field(default_factory=list)
    next_token: str | None = None
    result_count: int = 0
    rate_limit: XRateLimitStatus | None = None


@dataclass
class XCountsResponse:
    buckets: list[XCountBucket] = field(default_factory=list)
    total_tweet_count: int = 0
    rate_limit: XRateLimitStatus | None = None


class XApiError(Exception):
    """Structured error from X API v2."""

    def __init__(
        self,
        status_code: int,
        error_code: str,
        message: str,
        reset_seconds: int | None = None,
    ) -> None:
        self.status_code = status_code
        self.error_code = error_code
        self.message = message
        self.reset_seconds = reset_seconds
        super().__init__(f"X API {status_code} ({error_code}): {message}")


# ---------------------------------------------------------------------------
# In-memory per-endpoint rate-limit tracker & secret masking
# ---------------------------------------------------------------------------

_RATE_LIMITS: dict[str, XRateLimitStatus] = {}


def _mask_key(key: str | None) -> str:
    """Mask an API credential without leaking secrets."""
    if not key:
        return ""
    s = key.strip()
    if len(s) <= 8:
        return "***"
    return f"{s[:4]}...{s[-4:]}"


def _parse_rate_limit_headers(
    endpoint: str,
    headers: httpx.Headers | dict[str, str],
    now_epoch: float | None = None,
) -> XRateLimitStatus | None:
    lower_headers = {k.lower(): v for k, v in headers.items()}
    limit_raw = lower_headers.get("x-rate-limit-limit")
    remaining_raw = lower_headers.get("x-rate-limit-remaining")
    reset_raw = lower_headers.get("x-rate-limit-reset")

    if limit_raw is None and remaining_raw is None and reset_raw is None:
        return None

    now = int(now_epoch if now_epoch is not None else time.time())
    try:
        limit = int(limit_raw) if limit_raw is not None else 0
    except (TypeError, ValueError):
        limit = 0
    try:
        remaining = int(remaining_raw) if remaining_raw is not None else 0
    except (TypeError, ValueError):
        remaining = 0
    try:
        reset_epoch = int(reset_raw) if reset_raw is not None else 0
    except (TypeError, ValueError):
        reset_epoch = 0

    reset_seconds = max(0, reset_epoch - now) if reset_epoch else 0
    status = XRateLimitStatus(
        endpoint=endpoint,
        limit=limit,
        remaining=remaining,
        reset_epoch=reset_epoch,
        reset_seconds=reset_seconds,
    )
    _RATE_LIMITS[endpoint] = status
    return status


def get_rate_limit_snapshot() -> dict[str, dict[str, Any]]:
    """Return a JSON-serializable snapshot of tracked X endpoint rate limits."""
    now = int(time.time())
    snapshot: dict[str, dict[str, Any]] = {}
    for endpoint, st in _RATE_LIMITS.items():
        reset_seconds = max(0, st.reset_epoch - now) if st.reset_epoch else st.reset_seconds
        snapshot[endpoint] = {
            "endpoint": st.endpoint,
            "limit": st.limit,
            "remaining": st.remaining,
            "reset_epoch": st.reset_epoch,
            "reset_seconds": reset_seconds,
        }
    return snapshot


def _get_bearer_token(explicit: str | None = None) -> str:
    if explicit:
        return explicit.strip()
    from opencmo import llm
    return (llm.get_key("TWITTER_BEARER_TOKEN") or llm.get_key("X_BEARER_TOKEN") or "").strip()


def _get_oauth1_creds() -> tuple[str, str, str, str]:
    from opencmo import llm
    api_key = (llm.get_key("TWITTER_API_KEY") or "").strip()
    api_secret = (llm.get_key("TWITTER_API_SECRET") or "").strip()
    access_token = (llm.get_key("TWITTER_ACCESS_TOKEN") or "").strip()
    access_secret = (llm.get_key("TWITTER_ACCESS_SECRET") or "").strip()
    return api_key, api_secret, access_token, access_secret


def get_client_status() -> dict[str, Any]:
    """Return masked credential availability and rate-limit snapshot."""
    bearer = _get_bearer_token()
    api_key, api_secret, access_token, access_secret = _get_oauth1_creds()
    return {
        "bearer_configured": bool(bearer),
        "bearer_masked": _mask_key(bearer),
        "oauth1_configured": bool(api_key and api_secret and access_token and access_secret),
        "api_key_masked": _mask_key(api_key),
        "access_token_masked": _mask_key(access_token),
        "rate_limits": get_rate_limit_snapshot(),
    }


# ---------------------------------------------------------------------------
# Pure-stdlib OAuth 1.0a HMAC-SHA1 signing
# ---------------------------------------------------------------------------


def _pct_encode(value: str) -> str:
    return quote(str(value), safe="")


def build_oauth1_header(
    method: str,
    url: str,
    *,
    consumer_key: str,
    consumer_secret: str,
    access_token: str,
    access_secret: str,
    query_params: dict[str, str] | None = None,
    nonce: str | None = None,
    timestamp: str | None = None,
) -> str:
    """Build an RFC 5849 OAuth 1.0a HMAC-SHA1 Authorization header."""
    oauth_params: dict[str, str] = {
        "oauth_consumer_key": consumer_key,
        "oauth_nonce": nonce or secrets.token_hex(16),
        "oauth_signature_method": "HMAC-SHA1",
        "oauth_timestamp": timestamp or str(int(time.time())),
        "oauth_token": access_token,
        "oauth_version": "1.0",
    }

    all_params: list[tuple[str, str]] = []
    for k, v in oauth_params.items():
        all_params.append((_pct_encode(k), _pct_encode(v)))
    if query_params:
        for k, v in query_params.items():
            all_params.append((_pct_encode(k), _pct_encode(v)))

    all_params.sort(key=lambda pair: (pair[0], pair[1]))
    param_string = "&".join(f"{k}={v}" for k, v in all_params)

    base_url = url.split("?", 1)[0]
    base_string = "&".join([
        method.upper(),
        _pct_encode(base_url),
        _pct_encode(param_string),
    ])

    signing_key = f"{_pct_encode(consumer_secret)}&{_pct_encode(access_secret)}"
    digest = hmac.new(
        signing_key.encode("utf-8"),
        base_string.encode("utf-8"),
        hashlib.sha1,
    ).digest()
    signature = base64.b64encode(digest).decode("ascii")
    oauth_params["oauth_signature"] = signature

    header_parts = ", ".join(
        f'{_pct_encode(k)}="{_pct_encode(v)}"'
        for k, v in sorted(oauth_params.items())
    )
    return f"OAuth {header_parts}"


# ---------------------------------------------------------------------------
# Response parsing helpers
# ---------------------------------------------------------------------------


def _parse_users_map(includes: dict[str, Any] | None) -> dict[str, dict[str, Any]]:
    users_map: dict[str, dict[str, Any]] = {}
    if not includes:
        return users_map
    for u in includes.get("users") or []:
        uid = str(u.get("id") or "")
        if uid:
            users_map[uid] = u
    return users_map


def _parse_tweet(item: dict[str, Any], users_map: dict[str, dict[str, Any]]) -> XTweet:
    tweet_id = str(item.get("id") or "")
    note_tweet = item.get("note_tweet")
    if isinstance(note_tweet, dict) and note_tweet.get("text"):
        text = str(note_tweet["text"])
    else:
        text = str(item.get("text") or "")

    author_id = str(item.get("author_id") or "")
    user = users_map.get(author_id, {})
    username = str(user.get("username") or "")
    verified = bool(user.get("verified", False))

    metrics = item.get("public_metrics") or {}
    like_count = int(metrics.get("like_count") or 0)
    retweet_count = int(metrics.get("retweet_count") or 0)
    reply_count = int(metrics.get("reply_count") or 0)
    quote_count = int(metrics.get("quote_count") or 0)
    bookmark_count = int(metrics.get("bookmark_count") or 0)
    impression_count = int(metrics.get("impression_count") or 0)

    url = f"https://x.com/{username}/status/{tweet_id}" if username and tweet_id else (
        f"https://x.com/i/status/{tweet_id}" if tweet_id else ""
    )

    return XTweet(
        id=tweet_id,
        text=text,
        author_id=author_id,
        author_username=username,
        author_verified=verified,
        created_at=str(item.get("created_at") or ""),
        conversation_id=str(item.get("conversation_id") or ""),
        lang=str(item.get("lang") or ""),
        like_count=like_count,
        retweet_count=retweet_count,
        reply_count=reply_count,
        quote_count=quote_count,
        bookmark_count=bookmark_count,
        impression_count=impression_count,
        url=url,
        raw_metrics={
            "like_count": like_count,
            "retweet_count": retweet_count,
            "reply_count": reply_count,
            "quote_count": quote_count,
            "bookmark_count": bookmark_count,
            "impression_count": impression_count,
        },
    )


def _extract_error(resp: httpx.Response, rate_limit: XRateLimitStatus | None) -> XApiError:
    status = resp.status_code
    reset_seconds = rate_limit.reset_seconds if rate_limit else None
    error_code = f"http_{status}"
    message = resp.text[:300] if resp.text else f"HTTP {status}"
    try:
        payload = resp.json()
        if isinstance(payload, dict):
            if payload.get("errors") and isinstance(payload["errors"], list):
                first = payload["errors"][0]
                if isinstance(first, dict):
                    error_code = str(first.get("type") or first.get("title") or error_code)
                    message = str(first.get("detail") or first.get("message") or message)
            elif payload.get("detail") or payload.get("title"):
                error_code = str(payload.get("title") or error_code)
                message = str(payload.get("detail") or payload.get("title") or message)
    except Exception:
        pass
    if status == 429:
        error_code = "rate_limited"
    elif status == 401:
        error_code = "unauthorized"
    elif status == 403:
        error_code = "forbidden"
    return XApiError(status_code=status, error_code=error_code, message=message, reset_seconds=reset_seconds)


# ---------------------------------------------------------------------------
# Async X API v2 Client
# ---------------------------------------------------------------------------


class XApiClient:
    """Pure async httpx client for X API v2."""

    def __init__(self, bearer_token: str | None = None, timeout: float = _DEFAULT_TIMEOUT) -> None:
        self._bearer_token = bearer_token
        self._timeout = timeout

    async def _request(
        self,
        method: str,
        endpoint: str,
        *,
        params: dict[str, str] | None = None,
        json_body: dict[str, Any] | None = None,
        auth_mode: str = "bearer",
        rate_limit_bucket: str | None = None,
    ) -> tuple[dict[str, Any], XRateLimitStatus | None]:
        url = f"{_X_API_BASE}{endpoint}"
        headers: dict[str, str] = {"Accept": "application/json"}

        if auth_mode == "oauth1":
            api_key, api_secret, access_token, access_secret = _get_oauth1_creds()
            if not (api_key and api_secret and access_token and access_secret):
                raise XApiError(
                    status_code=401,
                    error_code="missing_oauth1_credentials",
                    message="TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, and TWITTER_ACCESS_SECRET are required.",
                )
            headers["Authorization"] = build_oauth1_header(
                method,
                url,
                consumer_key=api_key,
                consumer_secret=api_secret,
                access_token=access_token,
                access_secret=access_secret,
                query_params=params,
            )
        else:
            token = _get_bearer_token(self._bearer_token)
            if not token:
                raise XApiError(
                    status_code=401,
                    error_code="missing_bearer_token",
                    message="TWITTER_BEARER_TOKEN or X_BEARER_TOKEN is not configured.",
                )
            headers["Authorization"] = f"Bearer {token}"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            resp = await client.request(
                method,
                url,
                params=params,
                json=json_body,
                headers=headers,
            )

        rate_limit = _parse_rate_limit_headers(rate_limit_bucket or endpoint, resp.headers)
        if resp.status_code >= 400:
            raise _extract_error(resp, rate_limit)

        data = resp.json() if resp.content else {}
        return (data if isinstance(data, dict) else {}), rate_limit

    async def search_recent_tweets(
        self,
        query: str,
        *,
        max_results: int = 25,
        sort_order: str = "relevancy",
        start_time: str | None = None,
        end_time: str | None = None,
        next_token: str | None = None,
        since_id: str | None = None,
    ) -> XSearchResponse:
        params: dict[str, str] = {
            "query": query,
            "max_results": str(min(max(10, int(max_results)), 100)),
            "sort_order": sort_order,
            "tweet.fields": _TWEET_FIELDS,
            "expansions": _EXPANSIONS,
            "user.fields": _USER_FIELDS,
        }
        if start_time:
            params["start_time"] = start_time
        if end_time:
            params["end_time"] = end_time
        if next_token:
            params["next_token"] = next_token
        if since_id:
            params["since_id"] = since_id

        data, rate_limit = await self._request("GET", "/tweets/search/recent", params=params)
        users_map = _parse_users_map(data.get("includes"))
        tweets = [_parse_tweet(item, users_map) for item in (data.get("data") or [])]
        meta = data.get("meta") or {}
        return XSearchResponse(
            tweets=tweets,
            next_token=meta.get("next_token"),
            result_count=int(meta.get("result_count") or len(tweets)),
            rate_limit=rate_limit,
        )

    async def get_tweet_counts(
        self,
        query: str,
        *,
        granularity: str = "day",
        start_time: str | None = None,
        end_time: str | None = None,
    ) -> XCountsResponse:
        params: dict[str, str] = {
            "query": query,
            "granularity": granularity,
        }
        if start_time:
            params["start_time"] = start_time
        if end_time:
            params["end_time"] = end_time

        data, rate_limit = await self._request("GET", "/tweets/counts/recent", params=params)
        buckets = [
            XCountBucket(
                start=str(b.get("start") or ""),
                end=str(b.get("end") or ""),
                tweet_count=int(b.get("tweet_count") or 0),
            )
            for b in (data.get("data") or [])
        ]
        meta = data.get("meta") or {}
        total = int(meta.get("total_tweet_count") or sum(b.tweet_count for b in buckets))
        return XCountsResponse(buckets=buckets, total_tweet_count=total, rate_limit=rate_limit)

    async def get_tweet_detail(self, tweet_id: str) -> XTweet | None:
        clean_id = str(tweet_id).strip()
        if not clean_id or not clean_id.isdigit():
            return None
        params = {
            "tweet.fields": _TWEET_FIELDS,
            "expansions": _EXPANSIONS,
            "user.fields": _USER_FIELDS,
        }
        try:
            data, _ = await self._request(
                "GET",
                f"/tweets/{clean_id}",
                params=params,
                rate_limit_bucket="/tweets/:id",
            )
        except XApiError as exc:
            if exc.status_code == 404:
                return None
            raise
        item = data.get("data")
        if not isinstance(item, dict):
            return None
        users_map = _parse_users_map(data.get("includes"))
        return _parse_tweet(item, users_map)

    async def get_mentions(
        self,
        user_id: str | None = None,
        *,
        max_results: int = 20,
        next_token: str | None = None,
    ) -> XSearchResponse:
        uid = str(user_id).strip() if user_id else ""
        if not uid:
            me_data, _ = await self._request("GET", "/users/me", auth_mode="oauth1")
            uid = str((me_data.get("data") or {}).get("id") or "")
            if not uid:
                raise XApiError(
                    status_code=404,
                    error_code="user_not_found",
                    message="Could not resolve authenticated X user_id from /2/users/me.",
                )

        params: dict[str, str] = {
            "max_results": str(min(max(5, int(max_results)), 100)),
            "tweet.fields": _TWEET_FIELDS,
            "expansions": _EXPANSIONS,
            "user.fields": _USER_FIELDS,
        }
        if next_token:
            params["next_token"] = next_token

        data, rate_limit = await self._request(
            "GET",
            f"/users/{uid}/mentions",
            params=params,
            auth_mode="oauth1",
            rate_limit_bucket="/users/:id/mentions",
        )
        users_map = _parse_users_map(data.get("includes"))
        tweets = [_parse_tweet(item, users_map) for item in (data.get("data") or [])]
        meta = data.get("meta") or {}
        return XSearchResponse(
            tweets=tweets,
            next_token=meta.get("next_token"),
            result_count=int(meta.get("result_count") or len(tweets)),
            rate_limit=rate_limit,
        )

    async def post_tweet(
        self,
        text: str,
        *,
        in_reply_to_tweet_id: str | None = None,
        quote_tweet_id: str | None = None,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"text": text}
        if in_reply_to_tweet_id:
            body["reply"] = {"in_reply_to_tweet_id": str(in_reply_to_tweet_id)}
        if quote_tweet_id:
            body["quote_tweet_id"] = str(quote_tweet_id)

        data, rate_limit = await self._request(
            "POST", "/tweets", json_body=body, auth_mode="oauth1",
        )
        tweet_data = data.get("data") or {}
        tweet_id = str(tweet_data.get("id") or "")
        return {
            "id": tweet_id,
            "text": str(tweet_data.get("text") or text),
            "url": f"https://x.com/i/status/{tweet_id}" if tweet_id else "",
            "rate_limit": rate_limit,
        }


# ---------------------------------------------------------------------------
# Module-level convenience wrappers
# ---------------------------------------------------------------------------


async def search_recent_tweets(
    query: str,
    *,
    max_results: int = 25,
    sort_order: str = "relevancy",
    start_time: str | None = None,
    end_time: str | None = None,
    next_token: str | None = None,
    since_id: str | None = None,
    bearer_token: str | None = None,
) -> XSearchResponse:
    return await XApiClient(bearer_token=bearer_token).search_recent_tweets(
        query,
        max_results=max_results,
        sort_order=sort_order,
        start_time=start_time,
        end_time=end_time,
        next_token=next_token,
        since_id=since_id,
    )


async def get_tweet_counts(
    query: str,
    *,
    granularity: str = "day",
    start_time: str | None = None,
    end_time: str | None = None,
    bearer_token: str | None = None,
) -> XCountsResponse:
    return await XApiClient(bearer_token=bearer_token).get_tweet_counts(
        query,
        granularity=granularity,
        start_time=start_time,
        end_time=end_time,
    )


async def get_tweet_detail(
    tweet_id: str,
    *,
    bearer_token: str | None = None,
) -> XTweet | None:
    return await XApiClient(bearer_token=bearer_token).get_tweet_detail(tweet_id)


async def get_mentions(
    user_id: str | None = None,
    *,
    max_results: int = 20,
    next_token: str | None = None,
) -> XSearchResponse:
    return await XApiClient().get_mentions(
        user_id=user_id,
        max_results=max_results,
        next_token=next_token,
    )


async def post_tweet(
    text: str,
    *,
    in_reply_to_tweet_id: str | None = None,
    quote_tweet_id: str | None = None,
) -> dict[str, Any]:
    return await XApiClient().post_tweet(
        text,
        in_reply_to_tweet_id=in_reply_to_tweet_id,
        quote_tweet_id=quote_tweet_id,
    )
