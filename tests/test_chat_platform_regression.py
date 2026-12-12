from __future__ import annotations

import json
import shutil
import subprocess
import textwrap
from pathlib import Path

import pytest
import requests

from opencmo.ops.chat_platform_regression import (
    DEFAULT_CASES,
    PlatformCase,
    _iter_sse_payloads,
    main,
    run_case,
    select_cases,
)


def test_select_cases_returns_all_by_default():
    cases = select_cases(None)
    assert cases == list(DEFAULT_CASES)


def test_select_cases_filters_case_insensitively():
    cases = select_cases(["twitter", "InfoQ"])
    assert [case.platform for case in cases] == ["Twitter", "InfoQ"]


def test_iter_sse_payloads_parses_data_lines_and_stops_on_done():
    class FakeResponse:
        def iter_lines(self, decode_unicode=True):
            assert decode_unicode is True
            yield "data: " + json.dumps({"type": "agent", "name": "Twitter Expert"})
            yield ""
            yield "data: " + json.dumps({"type": "done", "final_output": "ok"})
            yield "data: " + json.dumps({"type": "delta", "content": "ignored"})

    events = list(_iter_sse_payloads(FakeResponse()))
    assert events == [
        {"type": "agent", "name": "Twitter Expert"},
        {"type": "done", "final_output": "ok"},
        {"type": "delta", "content": "ignored"},
    ]


def test_run_case_returns_error_when_session_creation_fails():
    class FailingSession:
        def post(self, *_args, **_kwargs):
            raise RuntimeError("boom")

    result = run_case(
        FailingSession(),
        base_url="https://example.com/api/v1",
        project_id=36,
        locale="zh",
        case=PlatformCase("Twitter", "write", "Twitter Expert"),
        connect_timeout=5,
        read_timeout=5,
    )

    assert result["platform"] == "Twitter"
    assert result["done"] is False
    assert result["error"].startswith("session_create_failed:")


def test_main_requires_auth_before_any_request(monkeypatch, capsys):
    monkeypatch.delenv("OPENCMO_WEB_TOKEN", raising=False)

    def unexpected_request(*_args, **_kwargs):
        pytest.fail("Missing authentication must not make network requests")

    monkeypatch.setattr(requests.Session, "request", unexpected_request)
    assert main(["--project-id", "36", "--platform", "Twitter", "--json", "--require-auth"]) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["done"] is False
    assert "authentication_not_configured" in result["error"]


@pytest.mark.parametrize(
    ("status", "events", "expected_exit", "expected_error"),
    [
        (200, [{"type": "agent", "name": "Twitter Expert"}, {"type": "done", "final_output": "ok"}], 0, None),
        (401, [], 1, "401 Client Error"),
        (200, [{"type": "agent", "name": "Wrong Expert"}, {"type": "done"}], 1, None),
        (200, [{"type": "agent", "name": "Twitter Expert"}], 1, None),
        (200, [{"type": "agent", "name": "Twitter Expert"}, {"type": "done", "stream_timed_out": True}], 1, None),
        (200, [{"type": "error", "message": "model unavailable"}], 1, "model unavailable"),
    ],
)
def test_main_authenticated_session_and_stream_results(monkeypatch, capsys, status, events, expected_exit, expected_error):
    """Use real requests preparation to verify the session header on both POSTs."""
    token = "test-only-workspace-credential"
    monkeypatch.setenv("OPENCMO_WEB_TOKEN", token)
    calls = []

    def send(_adapter, request, **_kwargs):
        calls.append(request)
        assert request.headers["Authorization"] == f"Bearer {token}"
        response = requests.Response()
        response.url = request.url
        response.request = request
        response.status_code = 200 if request.url.endswith("/chat/sessions") else status
        response.encoding = "utf-8"
        response._content = (
            b'{"session_id": "test-session"}' if request.url.endswith("/chat/sessions") else
            "\n".join("data: " + json.dumps(event) for event in events).encode()
        )
        response._content_consumed = True
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    exit_code = main([
        "--base-url", "https://example.com/api/v1", "--project-id", "36", "--platform", "Twitter",
        "--json", "--require-auth", "--fail-on-incomplete",
    ])
    assert exit_code == expected_exit
    output = capsys.readouterr().out
    assert token not in output
    result = json.loads(output)
    assert len(calls) == 2
    assert calls[1].headers["Accept"] == "text/event-stream"
    if expected_error:
        assert expected_error in result["error"]
    else:
        assert result["error"] is None


def test_ci_missing_secret_writes_report_without_requests(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("OPENCMO_WEB_TOKEN", "   ")
    monkeypatch.setattr(requests.Session, "request", lambda *_a, **_k: pytest.fail("unexpected network access"))
    path = tmp_path / "summary.md"
    assert main(["--project-id", "36", "--ci-summary", str(path)]) == 2
    rows = [json.loads(line) for line in capsys.readouterr().out.splitlines()]
    assert len(rows) == len(DEFAULT_CASES)
    assert all(row["error"] == "authentication_not_configured" for row in rows)
    assert "No requests sent" in path.read_text()


@pytest.mark.parametrize(
    ("session_status", "chat_status", "events", "expected", "call_count"),
    [
        (401, 200, [], "http_401", 1),
        (200, 403, [], "http_403", 2),
        (302, 200, [], "http_302", len(DEFAULT_CASES)),
        (200, 200, [{"type": "done", "agent_name": "private", "final_output": "private"}], "unexpected_agent", 2 * len(DEFAULT_CASES)),
        (200, 200, [{"type": "error", "message": "private"}], "request_or_stream_error", 2 * len(DEFAULT_CASES)),
        (200, 200, [{"type": "done", "stream_timed_out": True}], "stream_timeout", 2 * len(DEFAULT_CASES)),
        (200, 200, [{"type": "delta", "content": "private"}], "missing_done", 2 * len(DEFAULT_CASES)),
        (200, 200, [{"type": "done", "final_output": "  "}], "empty_reply", 2 * len(DEFAULT_CASES)),
        (200, 200, [{"type": "done", "final_output": "private"}], None, 2 * len(DEFAULT_CASES)),
    ],
)
def test_ci_reports_only_safe_fields(monkeypatch, tmp_path, capsys, session_status, chat_status,
                                    events, expected, call_count):
    monkeypatch.setenv("OPENCMO_WEB_TOKEN", "private")
    calls = []

    def send(_adapter, request, **_kwargs):
        calls.append(request)
        response = requests.Response()
        response.url = request.url
        response.request = request
        response.encoding = "utf-8"
        response._content_consumed = True
        if request.url.endswith("/chat/sessions"):
            response.status_code = session_status
            response._content = b'{"session_id":"private"}'
            if session_status == 302:
                response.headers["Location"] = "https://redirect.invalid/"
        else:
            response.status_code = chat_status
            case = DEFAULT_CASES[len(calls) // 2 - 1]
            data = [{"type": "agent", "name": case.expected_agent}, *events]
            response._content = "\n".join("data: " + json.dumps(event) for event in data).encode()
        return response

    monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", send)
    path = tmp_path / "summary.md"
    assert main(["--project-id", "36", "--ci-summary", str(path)]) == int(expected is not None)
    output = capsys.readouterr()
    report = path.read_text()
    assert "private" not in output.out + output.err + report
    rows = [json.loads(line) for line in output.out.splitlines()]
    assert [r["platform"] for r in rows] == [c.platform for c in DEFAULT_CASES]
    assert rows[0]["error"] == expected
    assert all("final_preview" not in row for row in rows)
    assert len(calls) == call_count
    if call_count <= 2:
        assert all(row["error"] == "skipped_after_access_denied" for row in rows[1:])
        assert "Access denied" in report
    assert f"{0 if expected else len(DEFAULT_CASES)}/{len(DEFAULT_CASES)} passed" in report


@pytest.mark.skipif(not shutil.which("bash"), reason="workflow runs on Ubuntu")
@pytest.mark.parametrize(("url", "exit_code"), [("https://unexpected.invalid", 2), ("https://test.invalid", 42)])
def test_workflow_rejects_other_hosts_and_preserves_script_failure(tmp_path, url, exit_code):
    workflow = (Path(__file__).parents[1] / ".github/workflows/prod-chat-regression.yml").read_text()
    run_step = workflow.split("- name: Run production platform regression", 1)[1].split("\n      - name:", 1)[0]
    script = textwrap.dedent(run_step.split("run: |\n", 1)[1])
    result = subprocess.run(
        ["bash", "-e", "-c", "python() { echo partial; return 42; }\n" + script],
        env={
            "RUNNER_TEMP": str(tmp_path), "DEFAULT_BASE_URL": "https://test.invalid",
            "BASE_URL": url, "PROJECT_ID": "36", "LOCALE": "zh",
        },
        check=False,
    )
    assert result.returncode == exit_code
    assert (tmp_path / "prod-chat-regression.jsonl").exists() == (exit_code == 42)


@pytest.fixture(autouse=True)
def isolated_auth_environment(monkeypatch):
    for name in ("OPENCMO_REGRESSION_EMAIL", "OPENCMO_REGRESSION_PASSWORD", "OPENCMO_WEB_TOKEN"):
        monkeypatch.delenv(name, raising=False)


@pytest.mark.parametrize("scenario, code, count", [
    ("ok", 0, 2 * len(DEFAULT_CASES) + 2),
    ("bad_login", 1, 1), ("no_session", 1, 1), ("admin", 1, 2),
    ("logout_failure", 1, 2 * len(DEFAULT_CASES) + 2),
    ("partial_config", 2, 0), ("ambiguous", 2, 0), ("other_host", 1, 0),
])
def test_dedicated_account_isolated(monkeypatch, tmp_path, capsys, scenario, code, count):
    monkeypatch.setenv("OPENCMO_REGRESSION_EMAIL", "private@example.invalid")
    if scenario != "partial_config":
        monkeypatch.setenv("OPENCMO_REGRESSION_PASSWORD", "private-test")
    if scenario == "ambiguous":
        monkeypatch.setenv("OPENCMO_WEB_TOKEN", "private-token")
    calls = []

    def post(session, url, **kwargs):
        calls.append(url)
        assert kwargs["allow_redirects"] is False
        assert "Authorization" not in session.headers
        assert url.startswith("https://www.aidcmo.com/api/v1/")
        response = requests.Response()
        response.status_code = 200
        response.encoding = "utf-8"
        response._content_consumed = True
        if url.endswith("/auth/login"):
            assert kwargs["json"] == {"email": "private@example.invalid", "password": "private-test"}
            if scenario == "bad_login":
                response.status_code = 401
            elif scenario != "no_session":
                session.cookies.set("opencmo_session", "private-cookie")
            response._content = json.dumps({"authenticated": True, "is_admin": scenario == "admin"}).encode()
        elif url.endswith("/auth/logout"):
            response.status_code = 500 if scenario == "logout_failure" else 200
            response._content = b'{"ok": true}'
        elif url.endswith("/chat/sessions"):
            assert session.cookies.get("opencmo_session") == "private-cookie"
            response._content = b'{"session_id": "private-session"}'
        else:
            assert url.endswith("/chat")
            case = DEFAULT_CASES[(len(calls) - 3) // 2]
            events = [{"type": "agent", "name": case.expected_agent}, {"type": "done", "final_output": "private-output"}]
            response._content = "\n".join("data: " + json.dumps(event) for event in events).encode()
        return response

    monkeypatch.setattr(requests.Session, "post", post)
    path = tmp_path / "summary.md"
    args = ["--project-id", "36", "--ci-summary", str(path)]
    if scenario == "other_host":
        args.extend(["--base-url", "https://unexpected.invalid"])
    assert main(args) == code
    assert len(calls) == count
    if count > 1:
        assert calls[-1].endswith("/auth/logout")
    captured = capsys.readouterr()
    assert "private" not in (captured.out + captured.err + path.read_text())
    assert len(captured.out.splitlines()) == len(DEFAULT_CASES)
