"""Run production chat regressions for single-platform marketing assistants.

Example:
    python -m opencmo.ops.chat_platform_regression \
      --base-url https://www.aidcmo.com/api/v1 \
      --project-id 36
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry


@dataclass(frozen=True)
class PlatformCase:
    platform: str
    prompt: str
    expected_agent: str


DEFAULT_CASES: tuple[PlatformCase, ...] = (
    PlatformCase("Twitter", "帮我写 3 条 Twitter/X 推文和 1 条 thread，推广 OpenCMO。", "Twitter Expert"),
    PlatformCase("LinkedIn", "请给我一组 LinkedIn 营销内容，走 LinkedIn 专家。", "LinkedIn Expert"),
    PlatformCase("Reddit", "Draft a Reddit post for OpenCMO and ask for feedback.", "Reddit Expert"),
    PlatformCase("ProductHunt", "帮我写一套适合 Product Hunt 的发布文案，推广 OpenCMO。", "Product Hunt Expert"),
    PlatformCase("Zhihu", "帮我写一篇知乎回答，主题是 AI 搜索品牌监控。", "Zhihu Expert"),
    PlatformCase("Xiaohongshu", "帮我写一篇小红书笔记，推广 OpenCMO。", "Xiaohongshu Expert"),
    PlatformCase("WeChat", "帮我写一篇适合发在微信公众号的文章，推广 OpenCMO。", "WeChat Expert"),
    PlatformCase("Jike", "帮我写一条即刻动态，主题是 AI 搜索里的品牌监控正在变重要。", "Jike Expert"),
    PlatformCase("Juejin", "帮我写一篇适合发在掘金的技术文章，推广 OpenCMO。", "Juejin Expert"),
    PlatformCase("V2EX", "帮我写一篇 V2EX 帖子，介绍 OpenCMO 做 AI 搜索品牌监控。", "V2EX Expert"),
    PlatformCase("HackerNews", "Write a Hacker News launch post for OpenCMO.", "Hacker News Expert"),
    PlatformCase("OSChina", "帮我写一篇适合发在 OSChina 的开源项目推荐稿，推广 OpenCMO。", "OSChina Expert"),
    PlatformCase("GitCode", "帮我写一套适合发在 GitCode 的仓库介绍和配套文章，推广 OpenCMO。", "GitCode Expert"),
    PlatformCase("Sspai", "帮我写一篇适合发在少数派的文章，推广 OpenCMO。", "Sspai Expert"),
    PlatformCase("InfoQ", "帮我写一篇适合发在 InfoQ 的技术文章，推广 OpenCMO。", "InfoQ Expert"),
    PlatformCase("Devto", "帮我写一篇适合发在 Dev.to 的英文风格技术文章，推广 OpenCMO。", "Devto Expert"),
    PlatformCase("Ruanyifeng", "帮我写一条阮一峰周刊投稿，主题是 OpenCMO。", "Ruanyifeng Weekly Expert"),
)


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="https://www.aidcmo.com/api/v1")
    parser.add_argument("--project-id", type=int, required=True)
    parser.add_argument("--locale", default="zh")
    parser.add_argument("--connect-timeout", type=float, default=30.0)
    parser.add_argument("--read-timeout", type=float, default=60.0)
    parser.add_argument("--platform", action="append", help="Run only the named platform(s)")
    parser.add_argument("--json", action="store_true", help="Emit JSON lines only")
    parser.add_argument("--auth-token-env", default="OPENCMO_WEB_TOKEN", help="Environment variable containing the bearer token")
    parser.add_argument("--require-auth", action="store_true", help="Fail before requests when regression credentials are missing")
    parser.add_argument("--fail-on-incomplete", action="store_true", help="Exit non-zero when any case is incomplete")
    parser.add_argument(
        "--ci-summary", type=Path, help="Write a strict, authenticated report with only safe JSONL on stdout"
    )
    return parser.parse_args(argv)


def select_cases(platform_filters: list[str] | None) -> list[PlatformCase]:
    if not platform_filters:
        return list(DEFAULT_CASES)
    requested = {value.strip().lower() for value in platform_filters if value.strip()}
    return [case for case in DEFAULT_CASES if case.platform.lower() in requested]


def make_session(session: requests.Session | None = None, *, token: str = "") -> requests.Session:
    sess = session or requests.Session()
    retry = Retry(total=2, backoff_factor=1, status_forcelist=[502, 503, 504], allowed_methods=frozenset({"GET", "HEAD"}))
    adapter = HTTPAdapter(max_retries=retry)
    sess.mount("http://", adapter)
    sess.mount("https://", adapter)
    if token:
        sess.headers["Authorization"] = f"Bearer {token}"
    return sess


def _iter_sse_payloads(response: requests.Response) -> Iterable[dict]:
    for raw in response.iter_lines(decode_unicode=True):
        if not raw or not raw.startswith("data: "):
            continue
        payload = raw[6:]
        if payload == "[DONE]":
            break
        yield json.loads(payload)


def run_case(
    session: requests.Session,
    *,
    base_url: str,
    project_id: int,
    locale: str,
    case: PlatformCase,
    connect_timeout: float,
    read_timeout: float,
) -> dict:
    result = {
        "platform": case.platform,
        "expected_agent": case.expected_agent,
        "agent": None,
        "done": False,
        "stream_timed_out": None,
        "error": None,
        "final_preview": "",
    }
    chunks: list[str] = []
    try:
        session_resp = session.post(
            f"{base_url}/chat/sessions",
            json={"project_id": project_id},
            timeout=connect_timeout,
            allow_redirects=False,
        )
        if session_resp.status_code >= 300:
            result["http_status"] = session_resp.status_code
            session_resp.raise_for_status()
            result["error"] = f"session_create_failed: HTTP {session_resp.status_code}"
            return result
        session_id = session_resp.json()["session_id"]
    except Exception as exc:  # noqa: BLE001 - operational script
        result["error"] = f"session_create_failed: {exc}"
        return result

    try:
        response = session.post(
            f"{base_url}/chat",
            headers={"Accept": "text/event-stream"},
            json={
                "message": case.prompt,
                "session_id": session_id,
                "project_id": project_id,
                "locale": locale,
            },
            stream=True,
            allow_redirects=False,
            timeout=(connect_timeout, read_timeout),
        )
    except Exception as exc:  # noqa: BLE001 - operational script
        result["error"] = f"chat_request_failed: {exc}"
        return result

    try:
        if response.status_code >= 300:
            result["http_status"] = response.status_code
            response.raise_for_status()
            result["error"] = f"chat_request_failed: HTTP {response.status_code}"
            return result
        for event in _iter_sse_payloads(response):
            event_type = event.get("type")
            if event_type == "agent":
                result["agent"] = event.get("name")
            elif event_type == "delta":
                chunk = event.get("content") or event.get("delta") or ""
                if chunk:
                    chunks.append(chunk)
            elif event_type == "done":
                result["done"] = True
                result["agent"] = event.get("agent_name") or result["agent"]
                result["stream_timed_out"] = event.get("stream_timed_out")
                final_output = event.get("final_output") or "".join(chunks)
                result["final_preview"] = final_output.strip()[:300]
                break
            elif event_type == "error":
                result["error"] = event.get("message") or event.get("detail") or str(event)
                result["final_preview"] = "".join(chunks)[:300]
                break
    except Exception as exc:  # noqa: BLE001 - operational script
        result["error"] = str(exc)
        result["final_preview"] = "".join(chunks)[:300]
    finally:
        response.close()
    return result


def _emit(result: dict, *, as_json: bool) -> None:
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
        return
    summary = (
        f"[{result['platform']}] agent={result['agent']} expected={result['expected_agent']} "
        f"done={result['done']} stream_timed_out={result['stream_timed_out']}"
    )
    if result["error"]:
        summary += f" error={result['error']}"
    print(summary)
    if result["final_preview"]:
        print(result["final_preview"])
        print()


def _failure(result: dict) -> str | None:
    """Never include server-provided text or exception details in CI output."""
    if result.get("http_status"):
        return f"http_{result['http_status']}"
    if result["error"] is not None:
        return "request_or_stream_error"
    if result["stream_timed_out"]:
        return "stream_timeout"
    if not result["done"]:
        return "missing_done"
    if result["agent"] != result["expected_agent"]:
        return "unexpected_agent"
    if not result["final_preview"].strip():
        return "empty_reply"
    return None


def _write_summary(path: Path, rows: list[dict]) -> None:
    passed = sum(row["error"] is None for row in rows)
    errors = {row["error"] for row in rows}
    lines = ["## Production Chat Regression", "", f"**{passed}/{len(rows)} passed**", ""]
    if "authentication_not_configured" in errors:
        lines += ["No requests sent. Configure a dedicated regression account or OPENCMO_WEB_TOKEN.", ""]
    elif {"http_401", "http_403"} & errors:
        lines += ["Access denied. Verify the regression account or workspace token and project access before retrying.", ""]
    lines += ["| Platform | Expected agent | Result |", "| --- | --- | --- |"]
    for row in rows:
        lines.append(f"| {row['platform']} | {row['expected_agent']} | {row['error'] or 'passed'} |")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _account_login(session: requests.Session, base: str, timeout: float, email: str, password: str) -> str | None:
    """Use the normal application login. Never include response text in reports."""
    if base != "https://www.aidcmo.com/api/v1":
        return "account_origin_not_allowed"
    try:
        response = session.post(
            f"{base}/auth/login", json={"email": email, "password": password},
            timeout=timeout, allow_redirects=False,
        )
        if response.status_code != 200:
            return f"login_http_{response.status_code}"
        info = response.json()
        if not isinstance(info, dict) or info.get("authenticated") is not True or not session.cookies.get("opencmo_session"):
            return "login_session_missing"
        if info.get("is_admin") is not False:
            return "non_admin_account_required"
    except (requests.RequestException, ValueError, RuntimeError):
        return "login_failed"
    return None


def _account_logout(session: requests.Session, base: str, timeout: float) -> bool:
    try:
        response = session.post(f"{base}/auth/logout", timeout=timeout, allow_redirects=False)
        return response.status_code == 200 and response.json().get("ok") is True
    except (requests.RequestException, ValueError, AttributeError):
        return False


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    cases = select_cases(args.platform)
    if not cases:
        print("No matching platforms selected.", file=sys.stderr)
        return 2

    token = os.environ.get(args.auth_token_env, "").strip()
    email = os.environ.get("OPENCMO_REGRESSION_EMAIL", "").strip()
    password = os.environ.get("OPENCMO_REGRESSION_PASSWORD", "")
    use_account = bool(email or password)
    base = args.base_url.rstrip("/")
    blocked = None
    if use_account and (token or not email or not password.strip()):
        blocked = "invalid_auth_configuration"
    elif (args.require_auth or args.ci_summary) and not (token or use_account):
        blocked = "authentication_not_configured"
    missing = blocked is not None
    rows = []
    logout_failed = False
    with make_session(token=token) as session:
        if use_account and not blocked:
            blocked = _account_login(session, base, args.connect_timeout, email, password)
        try:
            for case in cases:
                result = {
                    "platform": case.platform, "expected_agent": case.expected_agent,
                    "agent": None, "done": False, "stream_timed_out": None,
                    "error": blocked, "final_preview": "",
                }
                if blocked is None:
                    result = run_case(
                        session,
                        base_url=args.base_url.rstrip("/"),
                        project_id=args.project_id,
                        locale=args.locale,
                        case=case,
                        connect_timeout=args.connect_timeout,
                        read_timeout=args.read_timeout,
                    )
                    if result.get("http_status") in (401, 403):
                        blocked = "skipped_after_access_denied"
                    error = _failure(result)
                else:
                    error = blocked

                # Allowlist fields. Do not log model text, unknown agent names, exception details or credentials.
                row = {
                    "platform": case.platform,
                    "expected_agent": case.expected_agent,
                    "agent": case.expected_agent if result["agent"] == case.expected_agent else None,
                    "done": result["done"] is True,
                    "stream_timed_out": bool(result["stream_timed_out"]),
                    "error": error,
                }
                rows.append(row)
                if args.ci_summary:
                    print(json.dumps(row), flush=True)
                else:
                    _emit(result, as_json=args.json)
        finally:
            if use_account and "opencmo_session" in session.cookies:
                logout_failed = not _account_logout(session, base, args.connect_timeout)

    if args.ci_summary:
        _write_summary(args.ci_summary, rows)
    if logout_failed:
        print("Regression account logout failed.", file=sys.stderr)
        if args.ci_summary:
            with args.ci_summary.open("a", encoding="utf-8") as report:
                report.write("\nSession cleanup failed. Check the regression account.\n")
        return 1
    if missing:
        return 2
    if use_account and blocked and not blocked.startswith("skipped_"):
        return 1
    if (args.fail_on_incomplete or args.ci_summary) and any(row["error"] for row in rows):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
