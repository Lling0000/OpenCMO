"""Async GitHub REST API client with rate-limit awareness."""

from __future__ import annotations

import asyncio
import logging
import os
import re
import time
from typing import Any

import httpx

from opencmo.storage.github import normalize_login

logger = logging.getLogger(__name__)

_API_BASE = "https://api.github.com"
_SEM = asyncio.Semaphore(10)
_rate_remaining = 5000
_MAX_ATTEMPTS = 3
_MAX_WAIT = 5


class GitHubRateLimitError(httpx.HTTPStatusError):
    """The current GitHub request exhausted its rate budget."""


async def _get_github_token() -> str | None:
    """Allow system credentials only for the admin account and unscoped CLI."""
    from opencmo import llm, storage

    account = llm.get_current_account_id()
    request_token = (llm.get_request_keys().get("GITHUB_TOKEN") or "").strip()
    if request_token:
        return request_token
    if account is None:
        return await _system_github_token()
    try:
        value = await storage.get_account_setting(account, "GITHUB_TOKEN")
        if value and value.strip():
            return value.strip()
        if account == await storage.get_admin_account_id():
            return await _system_github_token()
        return None
    except Exception:
        return None


async def _system_github_token() -> str | None:
    """Public repo stats and unscoped CLI calls use the system configuration."""
    try:
        from opencmo.storage.settings import get_setting

        val = await get_setting("GITHUB_TOKEN")
        if isinstance(val, str) and val.strip():
            return val.strip()
    except Exception:
        pass
    return (os.environ.get("GITHUB_TOKEN") or "").strip() or None


def _integer(value: Any) -> int | None:
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
        value = int(value)
    if type(value) is int and 0 <= value < 2**63:
        return value
    return None


def _retry_delay(headers: httpx.Headers, attempt: int) -> float:
    retry_after = _integer(headers.get("retry-after"))
    if retry_after is not None:
        return retry_after
    if headers.get("x-ratelimit-remaining") == "0":
        reset = _integer(headers.get("x-ratelimit-reset"))
        if reset is not None:
            return max(0, reset - time.time())
    return 2**attempt


async def _request(path: str, token: str | None, params: dict | None) -> httpx.Response:
    global _rate_remaining
    if not path.startswith("/") or path.startswith("//") or "?" in path or "#" in path:
        raise ValueError("Invalid GitHub API path")
    if token is None:
        token = await _get_github_token()
    headers = {"Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    async with httpx.AsyncClient(timeout=30) as client:
        for attempt in range(_MAX_ATTEMPTS):
            try:
                async with _SEM:
                    response = await client.get(f"{_API_BASE}{path}", headers=headers, params=params)
            except httpx.TransportError:
                if attempt + 1 == _MAX_ATTEMPTS:
                    raise httpx.RequestError("GitHub API request failed") from None
                await asyncio.sleep(2**attempt)
                continue
            except Exception:
                raise httpx.RequestError("GitHub API request failed") from None

            remaining = _integer(response.headers.get("x-ratelimit-remaining"))
            if remaining is not None:
                _rate_remaining = remaining
            status = response.status_code
            limited = status == 429 or (status == 403 and (remaining == 0 or "retry-after" in response.headers))
            if 200 <= status < 300:
                return response
            delay = _retry_delay(response.headers, attempt)
            transient = limited or status in {500, 502, 503, 504}
            if transient and attempt + 1 < _MAX_ATTEMPTS and delay <= _MAX_WAIT:
                await asyncio.sleep(delay)
                continue
            # Keep the caller's status/response-header contract without exposing
            # the Authorization header, query, or upstream body to worker logs.
            error = GitHubRateLimitError if limited else httpx.HTTPStatusError
            request = httpx.Request("GET", _API_BASE)
            raise error(
                "GitHub API rate limit exceeded" if limited else f"GitHub API returned HTTP {status}",
                request=request,
                response=httpx.Response(status, headers=response.headers, request=request),
            )
    raise AssertionError("No GitHub request attempted")


async def _github_get(path: str, *, token: str | None = None, params: dict | None = None) -> dict | list:
    response = await _request(path, token, params)
    try:
        payload = response.json()
    except (ValueError, RecursionError):
        raise ValueError("Invalid GitHub API JSON") from None
    if not isinstance(payload, (dict, list)):
        raise ValueError("Invalid GitHub API response")
    return payload


def _page_size(value: int) -> int:
    return min(100, max(1, value))


async def _github_get_paginated(
    path: str,
    *,
    per_page: int = 100,
    max_pages: int = 3,
    search: dict | None = None,
) -> list[dict]:
    """Bound network work even if the server returns oversized pages."""
    per_page = _page_size(per_page)
    token = await _get_github_token() or ""
    result = []
    for page in range(1, min(max_pages, 10) + 1):
        params = {**(search or {}), "per_page": per_page, "page": page}
        items = await _github_get(path, token=token, params=params)
        if search is not None:
            items = items.get("items") if isinstance(items, dict) else None
        if not isinstance(items, list):
            raise ValueError("Invalid GitHub API page")
        result.extend(item for item in items[:per_page] if isinstance(item, dict))
        if len(items) < per_page:
            break
    return result


def _login(value: str) -> str:
    login = normalize_login(value)
    if not login:
        raise ValueError("Invalid GitHub username")
    return login


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""


def _users(items: list[dict]) -> list[dict]:
    users = {}
    for item in items:
        login = normalize_login(item.get("login"))
        if login:
            users.setdefault(login, {"login": login, "github_id": _integer(item.get("id"))})
    return list(users.values())


async def fetch_user_profile(login: str) -> dict:
    login = _login(login)
    raw = await _github_get(f"/users/{login}")
    if not isinstance(raw, dict) or normalize_login(raw.get("login")) != login:
        raise ValueError("Invalid GitHub profile")
    return {
        "login": login,
        "github_id": _integer(raw.get("id")),
        **{
            key: _text(raw.get(key))
            for key in (
                "name",
                "bio",
                "company",
                "location",
                "email",
                "blog",
                "twitter_username",
            )
        },
        "hireable": raw.get("hireable") if isinstance(raw.get("hireable"), bool) else None,
        **{key: _integer(raw.get(key)) or 0 for key in ("followers", "following", "public_repos")},
        "created_at_gh": _text(raw.get("created_at")),
    }


def _repo_fields(repo: dict) -> dict:
    topics = repo.get("topics")
    return {
        "description": _text(repo.get("description")),
        "language": _text(repo.get("language")),
        "stars": _integer(repo.get("stargazers_count")) or 0,
        "topics": [t for t in topics if isinstance(t, str)] if isinstance(topics, list) else [],
    }


async def fetch_user_repos(login: str, per_page: int = 30) -> list[dict]:
    per_page = _page_size(per_page)
    raw = await _github_get(
        f"/users/{_login(login)}/repos",
        params={"sort": "pushed", "per_page": per_page, "direction": "desc"},
    )
    if not isinstance(raw, list):
        raise ValueError("Invalid GitHub repositories")
    return [
        {"name": _text(r.get("name")), "updated_at": _text(r.get("pushed_at")), **_repo_fields(r)}
        for r in raw[:per_page]
        if isinstance(r, dict) and _text(r.get("name"))
    ]


async def fetch_followers(login: str, per_page: int = 100, max_pages: int = 3) -> list[dict]:
    return _users(
        await _github_get_paginated(
            f"/users/{_login(login)}/followers",
            per_page=per_page,
            max_pages=max_pages,
        )
    )


async def fetch_following(login: str, per_page: int = 100, max_pages: int = 3) -> list[dict]:
    return _users(
        await _github_get_paginated(
            f"/users/{_login(login)}/following",
            per_page=per_page,
            max_pages=max_pages,
        )
    )


async def enrich_user(login: str) -> dict:
    """Fetch profile + repos, compute top languages and stars."""
    profile = await fetch_user_profile(login)
    repos = await fetch_user_repos(login)
    languages: dict[str, int] = {}
    for repo in repos:
        lang = repo["language"]
        if lang:
            languages[lang] = languages.get(lang, 0) + 1
    top_repos = sorted(repos, key=lambda r: -r["stars"])[:5]
    return {
        **profile,
        "top_languages": sorted(languages, key=languages.get, reverse=True)[:5],
        "total_stars": min(sum(r["stars"] for r in repos), 2**63 - 1),
        "top_repos": [{key: r[key] for key in ("name", "description", "language", "stars")} for r in top_repos],
        "enriched": True,
    }


async def search_repositories(
    query: str,
    *,
    language: str | None = None,
    sort: str = "stars",
    per_page: int = 30,
    max_pages: int = 2,
) -> list[dict]:
    if language:
        query += f" language:{language}"
    items = await _github_get_paginated(
        "/search/repositories",
        search={"q": query, "sort": sort},
        per_page=per_page,
        max_pages=max_pages,
    )
    repos = {}
    for item in items:
        full_name = _text(item.get("full_name"))
        owner = item.get("owner")
        login = normalize_login(owner.get("login")) if isinstance(owner, dict) else ""
        if login and full_name:
            repos.setdefault(full_name.lower(), {"full_name": full_name, "owner_login": login, **_repo_fields(item)})
    return list(repos.values())


async def search_users(
    query: str,
    *,
    sort: str = "followers",
    per_page: int = 30,
    max_pages: int = 2,
) -> list[dict]:
    return _users(
        await _github_get_paginated(
            "/search/users",
            search={"q": query, "sort": sort},
            per_page=per_page,
            max_pages=max_pages,
        )
    )


async def fetch_stargazers(owner: str, repo: str, per_page: int = 100, max_pages: int = 2) -> list[dict]:
    if not re.fullmatch(r"[a-zA-Z0-9._-]{1,100}", repo) or repo in {".", ".."}:
        raise ValueError("Invalid GitHub repository")
    return _users(
        await _github_get_paginated(
            f"/repos/{_login(owner)}/{repo}/stargazers",
            per_page=per_page,
            max_pages=max_pages,
        )
    )


def get_rate_remaining() -> int:
    """Last observed remaining count, which may belong to a different resource."""
    return _rate_remaining


async def get_github_token() -> str | None:
    return await _get_github_token()


async def github_get_with_headers(path: str, params: dict | None = None) -> tuple[Any | None, dict[str, str]]:
    """Marketing site fallback returns None with available response headers on failures."""
    headers = {}
    try:
        response = await _request(path, await _system_github_token() or "", params)
        headers = dict(response.headers)
        return response.json(), headers
    except httpx.HTTPStatusError as exc:
        headers = dict(exc.response.headers)
    except Exception:
        logger.warning("GitHub stats request failed")
    return None, headers
