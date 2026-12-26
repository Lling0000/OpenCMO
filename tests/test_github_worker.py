"""Exercise real worker state transitions against local SQLite with fake GitHub calls."""

from datetime import datetime
from unittest.mock import AsyncMock, call

import httpx
import pytest
import pytest_asyncio

from opencmo import storage
from opencmo.background import service
from opencmo.background.executors.github_enrich import run_github_enrich_executor
from opencmo.background.worker import BackgroundWorker
from opencmo.services.github_service import enqueue_discovery
from opencmo.tools import github_api

pytestmark = pytest.mark.asyncio


@pytest_asyncio.fixture
async def project(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "worker.db")
    monkeypatch.setattr(github_api, "fetch_followers", AsyncMock(return_value=[]))
    monkeypatch.setattr(github_api, "fetch_following", AsyncMock(return_value=[]))
    monkeypatch.setattr(github_api, "enrich_user", AsyncMock(side_effect=AssertionError))
    return await storage.ensure_project("Demo", "https://example.test", "devtools")


async def run_worker(task_id):
    worker = BackgroundWorker()
    worker.register_executor("github_enrich", run_github_enrich_executor)
    task = await service.claim_next_task(worker_id=worker.worker_id)
    assert task["task_id"] == task_id
    await worker._execute_task(task)
    return await service.get_task(task_id)


async def test_worker_completes_only_matching_run_and_scores_direct_hops(project):
    await storage.upsert_github_lead(project, {"login": "other", "followers": 500, "enriched": True})
    first = await enqueue_discovery(project, "seed", "both", 2, ["Alice", "alice", "bob"])
    second = await enqueue_discovery(project, "newer", "both", 1)
    github_api.fetch_followers.side_effect = [[{"login": "alice"}, {"login": "Chris"}], [{"login": "chris"}, {"login": "seed"}]]

    async def profile(login):
        return {"login": login, "email": f"{login}@example.test", "followers": 50 if login == "bob" else 1}

    github_api.enrich_user.side_effect = profile
    task = await run_worker(first["task_id"])
    assert task["status"] == "completed"
    github_api.fetch_following.assert_not_awaited()
    assert github_api.fetch_followers.await_args_list == [call("bob", max_pages=1), call("alice", max_pages=1)]
    assert github_api.enrich_user.await_count == 3
    runs = await storage.list_discovery_runs(project)
    assert [r["task_id"] for r in runs] == [second["task_id"], first["task_id"]]
    assert runs[0]["status"] == "running" and runs[0]["completed_at"] is None
    assert runs[1]["status"] == "completed" and datetime.fromisoformat(runs[1]["completed_at"])
    assert runs[1]["total_enriched"] == runs[1]["total_discovered"] == 3
    assert (await storage.get_github_lead(project, "chris"))["outreach_score"] > 0
    assert await storage.delete_project(project)
    assert not await storage.list_discovery_runs(project) and not await storage.count_github_leads(project)


async def test_rate_limit_stops_batch_and_sanitizes_failure(project):
    queued = await enqueue_discovery(project, "seed", "both", 1)
    github_api.fetch_followers.return_value = [{"login": "alice"}, {"login": "bob"}]
    github_api.enrich_user.side_effect = github_api.GitHubRateLimitError(
        "private detail", response=httpx.Response(429), request=httpx.Request("GET", "https://example.test")
    )
    task = await run_worker(queued["task_id"])
    run, = await storage.list_discovery_runs(project)
    assert task["status"] == run["status"] == "failed"
    assert task["error"]["message"] == run["error"] == "GitHub API rate limit exceeded"
    assert run["completed_at"] and github_api.enrich_user.await_count == 1


async def test_retry_then_cancel_never_leaves_a_running_discovery(project):
    queued = await enqueue_discovery(project, "seed", "following", 1)
    github_api.fetch_following.side_effect = RuntimeError("private detail")
    task = await run_worker(queued["task_id"])
    assert task["status"] == "queued" and task["attempt_count"] == 1
    run, = await storage.list_discovery_runs(project)
    assert run["status"] == "running" and run["completed_at"] is None
    await service.request_cancel(task["task_id"])
    run, = await storage.list_discovery_runs(project)
    assert run["status"] == "cancelled" and run["completed_at"]


async def test_parallel_task_lifecycle_does_not_require_executor(project):
    task = await service.enqueue_task(kind="github_enrich", project_id=project, dedupe_key=None,
                                      payload={"project_id": project, "seed_username": "seed"})
    assert await service.fail_task(task["task_id"], error={"message": "private detail"})
    assert not await service.complete_task(task["task_id"], result={"total_discovered": 20})
    run, = await storage.list_discovery_runs(project)
    assert run["status"] == "failed" and run["total_discovered"] == 0
    assert "private detail" not in run["error"]


async def test_mixed_case_seed_excluded_from_directly_queued_discovery(project, monkeypatch):
    queued = await service.enqueue_task(
        kind="github_enrich", project_id=project, dedupe_key=None,
        payload={"project_id": project, "seed_username": "Alice", "source": "followers"},
    )
    create_run = AsyncMock(wraps=storage.create_discovery_run)
    monkeypatch.setattr(storage, "create_discovery_run", create_run)
    github_api.fetch_followers.return_value = [{"login": "ALICE"}, {"login": "Bob"}]
    github_api.enrich_user.side_effect = lambda login: {"login": login}

    task = await run_worker(queued["task_id"])
    assert task["status"] == "completed"
    create_run.assert_awaited_once_with(project, queued["task_id"], "alice", "followers", 1)
    github_api.fetch_followers.assert_awaited_once_with("alice")
    github_api.enrich_user.assert_awaited_once_with("bob")
    assert await storage.get_github_lead(project, "alice") is None
    assert await storage.count_github_leads(project) == 1


async def test_missing_seed_fails_cleanly_without_fetching(project):
    task = await service.enqueue_task(kind="github_enrich", project_id=project, dedupe_key=None,
                                      payload={"project_id": project})
    failed = await run_worker(task["task_id"])
    run, = await storage.list_discovery_runs(project)
    assert run["seed_username"] == ""
    assert failed["status"] == run["status"] == "failed"
    github_api.fetch_followers.assert_not_awaited()
    github_api.fetch_following.assert_not_awaited()


@pytest.mark.parametrize("hops", [1, 2])
async def test_rate_limit_records_partial_enrichment(project, hops):
    queued = await enqueue_discovery(project, "seed", "both", hops, ["alice", "bob"])
    github_api.fetch_followers.return_value = [{"login": "chris"}, {"login": "dan"}]
    limited = github_api.GitHubRateLimitError(
        "private detail", response=httpx.Response(429), request=httpx.Request("GET", "https://example.test")
    )
    profiles = [{"login": name} for name in ["alice", "bob", "chris"]]
    github_api.enrich_user.side_effect = [*profiles[:2 * hops - 1], limited]
    task = await run_worker(queued["task_id"])
    run, = await storage.list_discovery_runs(project)
    assert task["status"] == run["status"] == "failed"
    assert run["total_discovered"] == 2 * hops
    assert run["total_enriched"] == 2 * hops - 1
    assert (await storage.get_github_lead(project, "alice" if hops == 1 else "chris"))["enriched"]
    assert not (await storage.get_github_lead(project, "bob" if hops == 1 else "dan"))["enriched"]


async def test_worker_restores_admin_context_for_system_token(project, monkeypatch):
    from opencmo import llm

    admin = await storage.get_admin_account_id()
    monkeypatch.setenv("GITHUB_TOKEN", "system-fixture")
    token = llm.set_current_account_id(admin)
    try:
        queued = await enqueue_discovery(project, "seed", "followers", 1)
    finally:
        llm.reset_current_account_id(token)

    async def followers(seed):
        assert llm.get_current_account_id() == admin
        assert await github_api.get_github_token() == "system-fixture"
        return []

    github_api.fetch_followers.side_effect = followers
    task = await run_worker(queued["task_id"])
    github_api.fetch_followers.assert_awaited_once_with("seed")
    assert task["status"] == "completed"
