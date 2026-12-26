"""Offline GitHub lead pipeline regression tests."""

import asyncio
import json
import sqlite3
from unittest.mock import AsyncMock

import httpx
import pytest
import pytest_asyncio
from fastapi import FastAPI

from opencmo import llm, storage
from opencmo.background import service as background
from opencmo.services import github_service as service
from opencmo.tools import github_api as api
from opencmo.web.routers.github import router

pytestmark = pytest.mark.asyncio


@pytest.fixture(autouse=True)
def isolate(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "github.db")
    monkeypatch.setattr(storage, "_SCHEMA_READY_FOR", None)
    monkeypatch.setattr(api, "_rate_remaining", 5000)
    monkeypatch.setattr(api, "_system_github_token", AsyncMock(return_value=None))
    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", AsyncMock(side_effect=AssertionError))
    monkeypatch.setattr(llm, "chat_completion_messages", AsyncMock(side_effect=AssertionError))


@pytest_asyncio.fixture
async def project():
    return await storage.ensure_project("Project", "https://example.test", "auto")


@pytest_asyncio.fixture
async def client(project):
    app = FastAPI()
    app.include_router(router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
        client.base_url = f"http://test/api/v1/projects/{project}/"
        yield client


async def test_raw_replay_keeps_profile_and_outreach(project):
    original = await storage.upsert_github_lead(
        project,
        {
            "login": " Alice ",
            "followers": 11,
            "github_id": 10,
            "enriched": True,
            "email": "a@example.test",
            "outreach_score": 33,
            "top_languages": ["Go"],
            "source": "followers",
        },
    )
    assert await storage.update_lead_outreach(project, "ALICE", "contacted", "email", "first")
    assert (
        await storage.batch_upsert_github_leads(
            project,
            [
                {},
                {"login": "ALICE"},
                {"login": "alice", "source": "following"},
                {"login": " "},
                None,
            ],
        )
        == 1
    )
    lead = await storage.upsert_github_lead(project, {"login": "Alice", "bio": "new"})
    for key in ("id", "github_id", "followers", "enriched", "email", "outreach_score", "top_languages", "source"):
        assert lead[key] == original[key]
    assert lead["bio"] == "new" and lead["outreach_note"] == "first"
    assert await storage.count_github_leads(project) == 1
    assert (
        await storage.batch_update_enrichment(
            project,
            [
                {"login": "Alice", "followers": 0},
                {"login": "missing"},
                {"login": "ALICE", "name": "A"},
            ],
        )
        == 1
    )
    updated = await storage.get_github_lead(project, "Alice")
    assert updated["name"] == "A" and updated["followers"] == 0


async def test_enrichment_rollback_and_json_recovery(project):
    await storage.batch_upsert_github_leads(project, [{"login": "alice"}, {"login": "bob"}])
    with pytest.raises(ValueError):
        await storage.batch_update_enrichment(
            project,
            [
                {"login": "alice", "name": "rollback"},
                {"login": "bob", "outreach_score": 101},
            ],
        )
    assert (await storage.get_github_lead(project, "alice"))["name"] == ""
    db = await storage.get_db()
    try:
        await db.execute(
            "UPDATE github_leads SET top_languages = 'broken', top_repos_json = '{}' WHERE project_id = ?", (project,)
        )
        await db.commit()
    finally:
        await db.close()
    assert await storage.list_github_leads(project, limit=-1) == []
    assert await storage.get_unenriched_leads(project, limit=-1) == []
    first, second = [await storage.list_github_leads(project, limit=1, offset=i) for i in range(2)]
    assert first[0]["login"] != second[0]["login"]
    assert first[0]["top_languages"] == first[0]["top_repos"] == []


async def test_concurrent_discovery_run_reuse(project):
    runs = await asyncio.gather(*(storage.create_discovery_run(project, "task", "alice") for _ in range(5)))
    assert len({r["id"] for r in runs}) == 1
    assert len(await storage.list_discovery_runs(project)) == 1
    other = await storage.ensure_project("Other", "https://second.test", "auto")
    assert (await storage.create_discovery_run(other, "task", "alice"))["id"] != runs[0]["id"]
    await storage.update_discovery_run(runs[0]["id"], completed_at="datetime('now')", status="completed")
    replay = await storage.create_discovery_run(project, "task", "alice")
    assert replay["status"] == "completed" and replay["completed_at"].startswith("20")


async def test_filtered_counts_and_status(client, project):
    for login in ("alice", "bob", "carol"):
        await storage.upsert_github_lead(
            project,
            {
                "login": login,
                "outreach_score": 20,
                "top_languages": ["Python"],
                "location": "Tokyo",
                "email": "a@example.test" if login == "alice" else "",
            },
        )
    response = await client.get("github-leads?has_email=false&location=tok&language=python&min_score=10&limit=1")
    assert response.json()["total"] == 2
    assert len(response.json()["leads"]) == 1
    assert (await client.get("github-leads?location=%25")).json()["total"] == 0
    assert (await client.patch("github-leads/Alice/status", json={"status": "opted_out"})).status_code == 200
    assert (await client.patch("github-leads/missing/status", json={"status": "replied"})).status_code == 404
    assert (await client.get("http://test/api/v1/projects/999/github-leads")).status_code == 404
    assert (await client.post("github-leads/score")).json()["scored"] == 0


@pytest.mark.parametrize("query", ["limit=-1", "limit=501", "offset=-1", "min_score=101", "status=bad"])
async def test_invalid_filters(client, query):
    assert (await client.get("github-leads?" + query)).status_code == 422


@pytest.mark.parametrize(
    "payload",
    [
        [],
        {},
        {"seed_username": "  "},
        {"seed_username": "a/b"},
        {"seed_username": "a", "max_hops": True},
        {"seed_username": "a", "max_hops": 3},
        {"seed_username": "a", "source": "unknown"},
    ],
)
async def test_invalid_discovery(client, payload):
    assert (await client.post("github-discover", json=payload)).status_code == 422


async def test_discover_replay_and_failure(client, monkeypatch):
    enqueue = AsyncMock(return_value={"task_id": "same", "payload": {"source": "followers", "max_hops": 2}})
    monkeypatch.setattr(background, "enqueue_task", enqueue)
    for name in ("Alice", " alice "):
        response = await client.post("github-discover", json={"seed_username": name})
        assert response.status_code == 202
        assert response.json()["run"]["max_hops"] == 2
    assert len((await client.get("github-discovery-runs")).json()) == 1
    assert enqueue.await_args_list[0].kwargs["dedupe_key"] == enqueue.await_args_list[1].kwargs["dedupe_key"]
    enqueue.side_effect = RuntimeError("private detail")
    response = await client.post("github-discover", json={"seed_username": "alice"})
    assert response.status_code == 503 and "private detail" not in response.text
    assert (await client.patch("github-leads/alice/status", json={})).status_code == 422
    assert (await client.post("github-leads/generate-outreach", json={"logins": "alice"})).status_code == 422


async def test_outreach_once_and_opt_out(client, project, monkeypatch):
    await storage.batch_upsert_github_leads(project, [{"login": "alice"}, {"login": "bob"}])
    await storage.update_lead_outreach(project, "bob", "opted_out")
    generate = AsyncMock(return_value="Draft")
    monkeypatch.setattr(llm, "chat_completion_messages", generate)
    for count in [1, 0]:
        reply = await client.post("github-leads/generate-outreach", json={"logins": ["alice", "Alice", "bob"]})
        assert reply.json()["count"] == count
    assert generate.await_count == 1
    assert (await storage.get_github_lead(project, "alice"))["outreach_status"] == "draft_pending"
    assert len(await storage.list_approvals()) == 1


@pytest.fixture
def transport(monkeypatch):
    get = AsyncMock()
    sleep = AsyncMock()
    monkeypatch.setattr(httpx.AsyncClient, "get", get)
    monkeypatch.setattr(api.asyncio, "sleep", sleep)
    return get, sleep


async def test_transient_retry_and_rate_headers(transport):
    get, sleep = transport
    get.side_effect = [
        httpx.ConnectError("offline"),
        httpx.Response(429, headers={"Retry-After": "2", "X-RateLimit-Remaining": "0"}),
        httpx.Response(200, json={"ok": True}, headers={"X-RateLimit-Remaining": "bad"}),
    ]
    assert await api._github_get("/users/alice") == {"ok": True}
    assert api.get_rate_remaining() == 0
    assert [c.args[0] for c in sleep.await_args_list] == [1, 2]


async def test_rate_reset_long_wait_and_permission_denial(transport, monkeypatch):
    get, sleep = transport
    monkeypatch.setattr(api.time, "time", lambda: 100)
    headers = {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "500"}
    get.side_effect = [httpx.Response(403, headers=headers), httpx.Response(403)]
    with pytest.raises(api.GitHubRateLimitError):
        await api._github_get("/users/alice")
    with pytest.raises(httpx.HTTPStatusError) as exc:
        await api._github_get("/users/alice")
    assert not service._is_rate_limit_error(exc.value)
    assert get.await_count == 2
    sleep.assert_not_awaited()


async def test_exhausted_retries_and_safe_error_contract(transport, caplog):
    get, sleep = transport
    get.return_value = httpx.Response(503, text="private detail")
    with pytest.raises(httpx.HTTPStatusError) as exc:
        await api._github_get("/users/alice", token="fake", params={"q": "private detail"})
    assert get.await_count == 3 and sleep.await_count == 2
    assert "Authorization" not in exc.value.request.headers
    assert "private detail" not in str(exc.value)
    get.side_effect = RuntimeError("private detail")
    assert await api.github_get_with_headers("/users/alice") == (None, {})
    assert "private detail" not in caplog.text


async def test_wrapper_keeps_headers_even_on_failure(transport):
    get, _ = transport
    get.side_effect = [
        httpx.Response(404, headers={"Link": "one"}),
        httpx.Response(200, text="broken", headers={"Link": "two"}),
        httpx.Response(200, json=["ok"]),
        httpx.Response(200, text="bad"),
    ]
    for expected in ["one", "two"]:
        result, headers = await api.github_get_with_headers("/users/alice")
        assert result is None and headers["link"] == expected
    assert (await api.github_get_with_headers("/users/alice"))[0] == ["ok"]
    with pytest.raises(ValueError, match="Invalid GitHub API JSON"):
        await api._github_get("/users/alice")


async def test_pagination_limits_and_malformed_items(monkeypatch):
    get = AsyncMock(return_value=[{"login": "Alice", "id": 1}, None, {}, {"login": "bad/login"}] * 30)
    monkeypatch.setattr(api, "_github_get", get)
    assert await api.fetch_followers("alice", per_page=5000, max_pages=500) == [{"login": "alice", "github_id": 1}]
    assert get.await_count == 10 and get.await_args.kwargs["params"]["per_page"] == 100
    get.return_value = {"items": [None, {"login": "Bob"}, {"login": "bob"}]}
    assert await api.search_users("test") == [{"login": "bob", "github_id": None}]
    assert get.await_count == 11
    get.return_value = {"items": None}
    with pytest.raises(ValueError, match="page"):
        await api.search_users("test")
    with pytest.raises(ValueError):
        await api.fetch_stargazers("alice", "..")


async def test_profile_shapes_and_star_order(monkeypatch):
    get = AsyncMock(
        side_effect=[
            {},
            {"login": "other"},
            {"login": "Alice", "followers": None, "company": {}, "id": 2},
            [
                None,
                {},
                {"name": "one", "language": [], "stargazers_count": "unknown"},
                {"name": "two", "language": "Go", "stargazers_count": 5},
            ],
        ]
    )
    monkeypatch.setattr(api, "_github_get", get)
    for _ in range(2):
        with pytest.raises(ValueError, match="profile"):
            await api.enrich_user("alice")
    profile = await api.enrich_user("alice")
    assert profile["top_languages"] == ["Go"]
    assert profile["total_stars"] == 5 and profile["top_repos"][0]["name"] == "two"
    assert profile["followers"] == 0 and profile["company"] == ""


async def test_automatic_discovery_partial_batch(project, monkeypatch, caplog):
    monkeypatch.setattr(
        api,
        "search_repositories",
        AsyncMock(
            return_value=[
                {"owner_login": "ALICE", "full_name": "alice/repo", "stars": 51},
            ]
        ),
    )
    monkeypatch.setattr(api, "fetch_stargazers", AsyncMock(return_value=[{"login": "alice", "github_id": 3}]))
    monkeypatch.setattr(api, "search_users", AsyncMock(return_value=[{"login": f"user{i}"} for i in range(20)]))

    async def enrich(login):
        if login == "user19":
            raise RuntimeError("private detail")
        return {"login": login, "email": "a@example.test" if login == "alice" else "", "enriched": True}

    monkeypatch.setattr(api, "enrich_user", enrich)
    batch = AsyncMock(wraps=storage.batch_update_enrichment)
    monkeypatch.setattr(storage, "batch_update_enrichment", batch)
    result = await service.auto_discover_from_product(project)
    assert result["discovered"] == 21 and result["enriched"] == 20 and result["contactable"] == 1
    assert result["warnings"] and "private detail" not in caplog.text + json.dumps(result)
    assert batch.await_count == 1
    alice = await storage.get_github_lead(project, "alice")
    assert alice["github_id"] == 3 and alice["outreach_score"] == 20
    assert not (await storage.get_github_lead(project, "user19"))["enriched"]


async def test_discovery_stops_on_rate_limit(project, monkeypatch):
    monkeypatch.setattr(api, "search_repositories", AsyncMock(side_effect=RuntimeError("rate limit")))
    users = AsyncMock()
    monkeypatch.setattr(api, "search_users", users)
    result = await service.auto_discover_from_product(project)
    assert result["discovered"] == 0 and "rate limit" in result["warnings"][0]
    users.assert_not_awaited()


async def test_enqueue_race_reuses_only_matching_active_task(project, monkeypatch):
    enqueue = AsyncMock(side_effect=sqlite3.IntegrityError("concurrent insert"))
    lookup = AsyncMock(return_value={"task_id": "winner"})
    monkeypatch.setattr(background, "enqueue_task", enqueue)
    monkeypatch.setattr(background, "find_active_task_by_dedupe_key", lookup)
    result = await service.enqueue_discovery(project, "Alice", "followers", 1)
    lookup.assert_awaited_once_with(enqueue.await_args.kwargs["dedupe_key"])
    assert result["run"]["task_id"] == "winner"
    lookup.return_value = None
    with pytest.raises(sqlite3.IntegrityError):
        await service.enqueue_discovery(project, "Alice", "following", 1)


async def test_score_does_not_skip_reordered_pages(project):
    db = await storage.get_db()
    try:
        await db.executemany(
            "INSERT INTO github_leads (project_id, login, enriched, email) VALUES (?, ?, 1, ?)",
            [(project, f"user{i}", "a@example.test") for i in range(501)],
        )
        await db.commit()
    finally:
        await db.close()
    result = await service.score_project_leads(await storage.get_project(project))
    assert result["scored"] == 501
    assert result["stats"]["avg_score"] == 20


async def test_agent_discovery_passes_normalized_logins_to_executor(project, monkeypatch):
    from agents.tool_context import ToolContext

    from opencmo.tools import github_discovery as discovery

    tool = discovery.discover_github_users
    args = json.dumps({"project_id": project, "seed_username": "Seed", "source": "both", "max_hops": 1})
    context = ToolContext(context=None, tool_name=tool.name, tool_call_id="test", tool_arguments=args)
    monkeypatch.setattr(discovery, "fetch_followers", AsyncMock(return_value=[{"login": "Alice"}]))
    monkeypatch.setattr(discovery, "fetch_following", AsyncMock(return_value=[{"login": "alice"}, {"login": "seed"}]))
    enqueue = AsyncMock(return_value={"task_id": "job"})
    monkeypatch.setattr(background, "enqueue_task", enqueue)
    result = json.loads(await tool.on_invoke_tool(context, args))
    assert result["stored"] == result["discovered"] == 1
    assert enqueue.await_args.kwargs["payload"]["discovered_logins"] == ["alice"]


async def test_concurrent_drafts_and_optout_during_generation(project):
    from opencmo.storage.github import create_outreach_draft

    lead = await storage.upsert_github_lead(project, {"login": "alice"})
    results = await asyncio.gather(*(create_outreach_draft(lead, "email", "Draft") for _ in range(3)))
    assert sum(result is not None for result in results) == 1
    other = await storage.upsert_github_lead(project, {"login": "bob"})
    await storage.update_lead_outreach(project, "bob", "opted_out")
    assert await create_outreach_draft(other, "email", "Late draft") is None
    assert len(await storage.list_approvals()) == 1
    assert (await storage.get_github_lead(project, "bob"))["outreach_status"] == "opted_out"


async def test_draft_insert_failure_rolls_back_status(project):
    from opencmo.storage.github import create_outreach_draft

    lead = await storage.upsert_github_lead(project, {"login": "alice"})
    db = await storage.get_db()
    try:
        await db.execute(
            "CREATE TRIGGER reject_draft BEFORE INSERT ON approvals BEGIN SELECT RAISE(ABORT, 'rollback'); END"
        )
        await db.commit()
    finally:
        await db.close()
    with pytest.raises(sqlite3.IntegrityError):
        await create_outreach_draft(lead, "email", "Draft")
    assert (await storage.get_github_lead(project, "alice"))["outreach_status"] == "not_contacted"
    assert await storage.list_approvals() == []


async def test_agent_tools_scope_and_validate_before_work(project):
    from agents.tool_context import ToolContext

    from opencmo.tools import github_discovery as discovery

    async def invoke(tool, **kwargs):
        args = json.dumps({"project_id": project, **kwargs})
        context = ToolContext(context=None, tool_name=tool.name, tool_call_id="test", tool_arguments=args)
        return json.loads(await tool.on_invoke_tool(context, args))

    await storage.upsert_github_lead(project, {"login": "alice", "enriched": True, "email": "a@example.test"})
    assert (await invoke(discovery.score_github_leads))["scored"] == 1
    result = await invoke(discovery.list_github_leads_tool, has_email=True)
    assert result["showing"] == 1 and result["leads"][0]["login"] == "alice"
    assert "error" in await invoke(discovery.list_github_leads_tool, limit=-1)
    assert "error" in await invoke(discovery.generate_github_outreach, logins=" , ")
    assert "error" in await invoke(discovery.generate_github_outreach, logins="alice", tone="unknown")
    token = llm.set_current_account_id(9876)
    try:
        for tool, params in [
            (discovery.score_github_leads, {}), (discovery.list_github_leads_tool, {}),
            (discovery.generate_github_outreach, {"logins": "alice"}),
            (discovery.discover_github_users, {"seed_username": "alice"}),
        ]:
            assert await invoke(tool, **params) == {"error": "Project not found"}
    finally:
        llm.reset_current_account_id(token)
    llm.chat_completion_messages.assert_not_awaited()


async def test_status_only_patch_preserves_outreach_details(client, project):
    await storage.upsert_github_lead(project, {"login": "alice"})
    await storage.update_lead_outreach(project, "alice", "contacted", "email", "keep")
    result = await client.patch("github-leads/alice/status", json={"status": "replied"})
    assert result.status_code == 200
    lead = await storage.get_github_lead(project, "alice")
    assert (lead["outreach_status"], lead["outreach_channel"], lead["outreach_note"]) == ("replied", "email", "keep")
    await client.patch("github-leads/alice/status", json={"status": "replied", "note": ""})
    assert (await storage.get_github_lead(project, "alice"))["outreach_note"] == ""


async def test_scoped_github_token_never_falls_back_to_other_account(monkeypatch):
    api._system_github_token.return_value = "system-fixture"
    lookup = AsyncMock(side_effect=["tenant-fixture", None, RuntimeError("unavailable")])
    monkeypatch.setattr(storage, "get_account_setting", lookup)
    token = llm.set_current_account_id(7)
    try:
        assert await api.get_github_token() == "tenant-fixture"
        assert await api.get_github_token() is None
        assert await api.get_github_token() is None
        lookup.assert_awaited_with(7, "GITHUB_TOKEN")
        api._system_github_token.assert_not_awaited()
    finally:
        llm.reset_current_account_id(token)
    assert await api.get_github_token() == "system-fixture"


async def test_admin_token_precedence_and_request_isolation(project):
    import base64

    from starlette.requests import Request

    from opencmo.web.app import byok_middleware

    admin = await storage.get_admin_account_id()
    token = llm.set_current_account_id(admin)
    api._system_github_token.return_value = "system-fixture"
    try:
        assert await api.get_github_token() == "system-fixture"
        await storage.set_account_setting(admin, "GITHUB_TOKEN", "account-fixture")
        assert await api.get_github_token() == "account-fixture"

        async def check_request(request):
            return await api.get_github_token()

        header = base64.b64encode(b'{"GITHUB_TOKEN":"header-fixture"}')
        request = Request({"type": "http", "headers": [(b"x-user-keys", header)]})
        assert await byok_middleware(request, check_request) == "header-fixture"
        assert await api.get_github_token() == "account-fixture"
    finally:
        llm.reset_current_account_id(token)


async def test_duplicates_preserve_richer_values_and_allow_explicit_clears(project):
    await storage.batch_upsert_github_leads(project, [
        {"login": "Alice", "github_id": 10, "source": "followers"},
        {"login": "alice", "github_id": None, "source": " "},
    ])
    await storage.batch_update_enrichment(project, [
        {"login": "Alice", "name": "Alice", "top_languages": ["Go"], "followers": 3},
        {"login": "alice", "name": "", "top_languages": [], "followers": 0},
    ])
    lead = await storage.upsert_github_lead(project, {"login": "alice", "created_at": "2026-01-01"})
    assert (lead["github_id"], lead["source"]) == (10, "followers")
    assert (lead["name"], lead["top_languages"], lead["followers"]) == ("Alice", ["Go"], 0)
    lead = await storage.upsert_github_lead(project, {"login": "alice", "created_at": "  "})
    assert lead["created_at_gh"] == "2026-01-01"
    await storage.batch_update_enrichment(project, [
        {"login": "alice", "enriched": True, "name": "", "created_at": "", "top_languages": []},
    ])
    lead = await storage.get_github_lead(project, "alice")
    assert lead["name"] == lead["created_at_gh"] == "" and lead["top_languages"] == []


@pytest.mark.parametrize("score", [True, False])
async def test_boolean_scores_are_rejected(project, score):
    from opencmo.storage.github import score_enriched_leads, update_lead_score

    await storage.upsert_github_lead(project, {"login": "alice", "enriched": True, "outreach_score": 0})
    assert await update_lead_score(project, "alice", 100)
    with pytest.raises(ValueError, match="Invalid outreach score"):
        await storage.upsert_github_lead(project, {"login": "alice", "outreach_score": score})
    with pytest.raises(ValueError, match="Invalid outreach score"):
        await update_lead_score(project, "alice", score)
    with pytest.raises(ValueError, match="Invalid outreach score"):
        await score_enriched_leads(project, lambda lead: score)
    assert (await storage.get_github_lead(project, "alice"))["outreach_score"] == 100


@pytest.mark.parametrize("hops", [True, False, 1.0])
async def test_invalid_hops_rejected_before_fetch_or_enqueue(project, monkeypatch, hops):
    from agents.tool_context import ToolContext

    from opencmo.tools import github_discovery as discovery

    with pytest.raises(ValueError, match="Invalid GitHub discovery request"):
        await service.enqueue_discovery(project, "seed", "both", hops)
    tool = discovery.discover_github_users
    args = json.dumps({"project_id": project, "seed_username": "seed", "source": "both", "max_hops": hops})
    context = ToolContext(context=None, tool_name=tool.name, tool_call_id="test", tool_arguments=args)
    monkeypatch.setattr(discovery, "fetch_followers", AsyncMock(return_value=[]))
    monkeypatch.setattr(discovery, "fetch_following", AsyncMock(return_value=[]))
    assert "error" in (await tool.on_invoke_tool(context, args)).lower()
    discovery.fetch_followers.assert_not_awaited()
    discovery.fetch_following.assert_not_awaited()
    assert not await storage.list_discovery_runs(project)
