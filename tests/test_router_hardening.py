"""Offline contracts for project and knowledge routers without application middleware."""

from unittest.mock import AsyncMock, Mock, call

import httpx
import pytest
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient

from opencmo import storage
from opencmo.web.routers import graph, knowledge, projects

DOCUMENTS = "/api/v1/knowledge/documents"
PROJECT = "/api/v1/projects/7"


@pytest.fixture
def client(monkeypatch, tmp_path):
    app = FastAPI()
    app.include_router(projects.router)
    app.include_router(knowledge.router)

    @app.middleware("http")
    async def account(request, call_next):
        request.state.current_account = {"id": 3}
        return await call_next(request)

    def lookup(project_id, *, account_id):
        if project_id == 7 and account_id == 3:
            return {"id": 7, "account_id": 3, "brand_name": "Example"}
        return None

    monkeypatch.setattr(storage, "get_project", AsyncMock(side_effect=lookup))
    monkeypatch.setattr(knowledge, "fetch_public_url", AsyncMock(side_effect=AssertionError("unexpected fetch")))
    monkeypatch.setattr(knowledge.ingestion, "create_document", AsyncMock(return_value={"document_id": "doc"}))
    monkeypatch.setattr(knowledge.store, "document", AsyncMock(return_value={"scope": "project", "project_id": 7}))
    monkeypatch.setenv("OPENCMO_RAG_STORAGE_PATH", str(tmp_path))
    with TestClient(app) as test_client:
        yield test_client


@pytest.mark.parametrize(("method", "route"), [
    ("GET", ""), ("DELETE", ""), ("POST", "/pause"), ("POST", "/resume"), ("GET", "/summary"),
    ("GET", "/next-actions"), ("GET", "/seo/history"), ("GET", "/seo/chart"), ("GET", "/geo/history"),
    ("GET", "/geo/chart"), ("POST", "/geo/ask"), ("GET", "/geo/platforms"), ("GET", "/community/history"),
    ("GET", "/community/discussions"), ("GET", "/community/chart"), ("GET", "/serp/latest"), ("GET", "/serp/chart"),
    ("POST", "/knowledge/backfill-reports"), ("POST", "/knowledge/search"),
])
def test_project_ownership_before_work(client, method, route, monkeypatch):
    monkeypatch.setattr(storage, "update_expansion", AsyncMock())
    monkeypatch.setattr(storage, "list_scheduled_jobs", AsyncMock())
    result = client.request(method, f"/api/v1/projects/8{route}", json={"query": "report"})
    assert result.status_code == 404
    storage.get_project.assert_awaited_once_with(8, account_id=3)
    storage.update_expansion.assert_not_awaited()
    storage.list_scheduled_jobs.assert_not_awaited()


@pytest.mark.parametrize("body", [None, [], 4, {"query": 1}, {"query": ["question"]}])
def test_geo_ask_requires_string(client, body):
    assert client.post(PROJECT + "/geo/ask", json=body).status_code == 400


def test_resume_failure_leaves_jobs_paused(client, monkeypatch):
    failure = JSONResponse({"error": "Not found"}, status_code=404)
    monkeypatch.setattr(graph, "api_v1_expansion_start", AsyncMock(return_value=failure))
    monkeypatch.setattr(storage, "list_scheduled_jobs", AsyncMock())
    response = client.post(PROJECT + "/resume")
    assert response.status_code == 404
    storage.list_scheduled_jobs.assert_not_awaited()


def test_overview_scopes_pending_approvals(client, monkeypatch):
    monkeypatch.setattr(storage, "list_projects", AsyncMock(return_value=[]))
    monkeypatch.setattr(projects, "count_pending_approvals", AsyncMock(return_value=1))
    assert client.get("/api/v1/overview").json()["pending_approvals"] == 1
    projects.count_pending_approvals.assert_awaited_once_with(3)


@pytest.mark.parametrize(("filename", "mime", "data", "status"), [
    ("notes.txt", "text/plain", b"", 400),
    ("folder/notes.txt", "text/plain", b"abc", 400),
    (r"folder\notes.txt", "text/plain", b"abc", 400),
    ("notes.bin", "application/octet-stream", b"abc", 400),
    ("notes.txt", "application/pdf", b"abc", 400),
    ("notes.pdf", "text/plain", b"abc", 400),
    ("notes.txt", "text/plain", b"abcd", 413),
    ("notes.MD", "text/markdown; charset=utf-8", b"abc", 202),
])
def test_upload_validation(client, monkeypatch, filename, mime, data, status):
    monkeypatch.setattr(knowledge, "MAX_BYTES", 3)
    result = client.post(DOCUMENTS, files={"file": (filename, data, mime)}, data={"project_id": "7"})
    assert result.status_code == status, result.text
    if status != 202:
        knowledge.ingestion.create_document.assert_not_awaited()
    else:
        call = knowledge.ingestion.create_document.await_args
        assert call.args == (3,) and call.kwargs["project_id"] == 7
        assert call.kwargs["mime"] == "text/markdown"


@pytest.mark.parametrize("body", [
    [], {"project_id": True}, {"project_id": 2**63}, {"title": "  "}, {"external_use": "false"},
    {"scope": "unknown"}, {"url": "https://example.test"}, {"text": " "},
])
def test_invalid_import(client, body):
    if isinstance(body, dict):
        body = {"project_id": 7, "title": "Notes", "text": "content", **body}
    response = client.post(DOCUMENTS, json=body)
    assert response.status_code == 400
    assert "content" not in response.text
    knowledge.ingestion.create_document.assert_not_awaited()


def test_project_validation_precedes_fetch(client):
    body = {"project_id": 8, "title": "Notes", "url": "https://example.test"}
    assert client.post(DOCUMENTS, json=body).status_code == 404
    knowledge.fetch_public_url.assert_not_awaited()


@pytest.mark.parametrize(("scope", "status"), [("project", 404), ("account", 202)])
def test_replacement_preserves_scope(client, scope, status):
    knowledge.store.document.return_value = {"scope": scope, "project_id": 9}
    body = {"project_id": 7, "title": "Notes", "text": "content", "document_id": "doc"}
    assert client.post(DOCUMENTS, json=body).status_code == status
    knowledge.store.document.assert_awaited_once_with(3, "doc")
    if status == 202:
        args = knowledge.ingestion.create_document.await_args.kwargs
        assert args["project_id"] == 9 and args["scope"] == "account"
    else:
        knowledge.ingestion.create_document.assert_not_awaited()


def test_fetch_failure_has_stable_error(client):
    knowledge.fetch_public_url.side_effect = httpx.ConnectError("upstream details")
    result = client.post(DOCUMENTS, json={"title": "Notes", "url": "https://example.test", "project_id": 7})
    assert result.status_code == 400
    assert result.json() == {"error": "import_failed"}


@pytest.mark.parametrize("version", [None, {"id": "v", "original_path": "4/doc/v.txt"},
                                     {"id": "v", "original_path": "3/doc/missing.txt"}])
def test_unavailable_original(client, tmp_path, monkeypatch, version):
    other = tmp_path / "4/doc/v.txt"
    other.parent.mkdir(parents=True)
    other.write_text("other")
    monkeypatch.setattr(knowledge.store, "one", AsyncMock(return_value=version))
    assert client.get(DOCUMENTS + "/doc/versions/v/original").status_code == 404
    assert client.post(DOCUMENTS + "/doc/reindex").status_code == 404
    knowledge.ingestion.create_document.assert_not_awaited()


def test_download_original(client, tmp_path, monkeypatch):
    original = tmp_path / "3/doc/v.txt"
    original.parent.mkdir(parents=True)
    original.write_text("notes")
    monkeypatch.setattr(knowledge.store, "one", AsyncMock(return_value={"id": "v", "original_path": "3/doc/v.txt"}))
    assert client.get(DOCUMENTS + "/doc/versions/v/original").content == b"notes"


@pytest.mark.parametrize("body", [[], {"scope": []}, {"title": 1}, {"title": " "}, {"tags": [1]}])
def test_invalid_patch(client, body):
    knowledge.store.document.return_value = {"scope": "project", "project_id": 7, "title": "Old", "tags_json": "[]", "external_use": 0}
    assert client.patch(DOCUMENTS + "/doc", json=body).status_code == 400


@pytest.mark.parametrize("url", ["file:///example", "example.test", "https://example.test/a b"])
def test_invalid_url_rejected_before_fetch(client, url):
    result = client.post(DOCUMENTS, json={"title": "Notes", "url": url, "project_id": 7})
    assert result.status_code == 400
    knowledge.fetch_public_url.assert_not_awaited()


@pytest.mark.parametrize(("code", "status"), [
    ("document_quota_exceeded", 409), ("project_not_found", 404), ("document_not_found", 404),
])
def test_ingestion_status(client, code, status):
    knowledge.ingestion.create_document.side_effect = ValueError(code)
    result = client.post(DOCUMENTS, json={"title": "Notes", "text": "notes", "scope": "account"})
    assert result.status_code == status
    assert result.json() == {"error": code}


def test_oversized_json_import(client, monkeypatch):
    monkeypatch.setattr(knowledge, "MAX_BYTES", 3)
    result = client.post(DOCUMENTS, json={"title": "Notes", "text": "資料", "scope": "account"})
    assert result.status_code == 413
    knowledge.ingestion.create_document.assert_not_awaited()


def test_document_list_rejects_sqlite_offset_overflow(client, monkeypatch):
    monkeypatch.setattr(knowledge.store, "rows", AsyncMock())
    assert client.get(DOCUMENTS, params={"offset": 2**63}).status_code == 400
    knowledge.store.rows.assert_not_awaited()


def test_provider_errors_are_not_serialized(client, monkeypatch):
    from opencmo.tools import geo_ask

    result = geo_ask.GeoAskPlatformResult("vendor", False, 0, None, "", "error", "private detail", 1)
    response = geo_ask.GeoAskResponse("query", [result], 1, "en")
    monkeypatch.setattr(geo_ask, "ask_platforms", AsyncMock(return_value=response))
    answer = client.post(PROJECT + "/geo/ask", json={"query": "query"})
    assert answer.status_code == 200 and "private detail" not in answer.text
    assert answer.json()["results"][0]["error"] == "Provider unavailable"
    monkeypatch.setattr(knowledge, "get_settings", AsyncMock(return_value=knowledge.RagSettings()))
    monkeypatch.setattr(knowledge.providers, "embed", AsyncMock(side_effect=RuntimeError("private detail")))
    response = client.post("/api/v1/knowledge/settings/test", json={})
    assert response.status_code == 400 and response.json()["error"] == "provider_test_failed"


@pytest.mark.asyncio
async def test_account_and_project_approval_totals_across_pages(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "approvals.db")
    account = await storage.get_admin_account_id()
    _, other = await storage.create_user_with_account("example@example.test", "test-password")
    first = await storage.ensure_project("First", "https://first.example", "auto", account_id=account)
    second = await storage.ensure_project("Second", "https://second.example", "auto", account_id=account)
    foreign = await storage.ensure_project("Third", "https://third.example", "auto", account_id=other["id"])
    db = await storage.get_db()
    try:
        await db.executemany(
            "INSERT INTO approvals(project_id,channel,approval_type,content,status) VALUES (?,'test','test','body',?)",
            [(first, "pending")] * 201 + [(second, "pending"), (foreign, "pending"), (first, "approved")],
        )
        await db.commit()
    finally:
        await db.close()
    assert await projects.count_pending_approvals(account, foreign) == 0
    app = FastAPI()
    app.include_router(projects.router)
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as session:
        overview = (await session.get("/api/v1/overview")).json()
        assert overview["pending_approvals"] == 202 and overview["project_count"] == 2
        listing = (await session.get("/api/v1/projects")).json()
        assert {p["id"]: p["pending_approvals"] for p in listing} == {first: 201, second: 1}
        summary = (await session.get(f"/api/v1/projects/{first}/summary")).json()
        assert summary["pending_approvals"] == 201
        assert (await session.get(f"/api/v1/projects/{foreign}/summary")).status_code == 404


@pytest.mark.parametrize("expansion_status", [202, 409])
def test_pause_resume_reconciles_only_target_jobs(client, monkeypatch, expansion_status):
    from opencmo import scheduler

    jobs = [{"id": 1, "project_id": 7, "enabled": True}, {"id": 2, "project_id": 8, "enabled": False}]
    monkeypatch.setattr(storage, "list_scheduled_jobs", AsyncMock(return_value=jobs))
    monkeypatch.setattr(storage, "update_scheduled_job", AsyncMock())
    monkeypatch.setattr(storage, "get_expansion", AsyncMock(return_value={"desired_state": "running"}))
    monkeypatch.setattr(storage, "update_expansion", AsyncMock())
    monkeypatch.setattr(scheduler, "sync_job_record", Mock())
    response = JSONResponse({}, status_code=expansion_status)
    monkeypatch.setattr(graph, "api_v1_expansion_start", AsyncMock(return_value=response))
    assert client.post(PROJECT + "/pause").json()["status"] == "paused"
    storage.update_expansion.assert_awaited_once_with(7, desired_state="paused")
    assert not jobs[0]["enabled"]
    assert client.post(PROJECT + "/resume").json()["status"] == "running"
    if expansion_status == 409:
        storage.update_expansion.assert_awaited_with(7, desired_state="running")
    assert jobs[0]["enabled"] and not jobs[1]["enabled"]
    assert storage.list_scheduled_jobs.await_args_list == [call(account_id=3)] * 2
    assert storage.update_scheduled_job.await_args_list == [call(1, enabled=False), call(1, enabled=True)]
    assert scheduler.sync_job_record.call_count == 2


def test_overview_and_priorities_from_partial_scans(client, monkeypatch):
    from datetime import datetime, timezone

    latest = {
        "seo": {"score": .5, "scanned_at": "invalid"},
        "geo": {"score": 45, "scanned_at": "2001-01-01T00:00:00Z"},
        "community": {"total_hits": 0},
        "serp": [{"keyword": "test", "position": None, "checked_at": "2025-01-01T10:00:00+08:00"}],
    }
    clock = Mock()
    clock.now.return_value = datetime(2025, 1, 2, 1, tzinfo=timezone.utc)
    clock.fromisoformat = datetime.fromisoformat
    monkeypatch.setattr(projects, "datetime", clock)
    monkeypatch.setattr(projects, "count_pending_approvals", AsyncMock(return_value=0))
    monkeypatch.setattr(storage, "list_projects", AsyncMock(return_value=[{"id": 7, "brand_name": "Demo"}]))
    monkeypatch.setattr(storage, "get_latest_scans", AsyncMock(return_value=latest))
    monkeypatch.setattr(storage, "list_campaign_runs", AsyncMock(return_value=[{"created_at": "2025-01-01"}]))
    monkeypatch.setattr(storage, "get_latest_monitoring_summary", AsyncMock(return_value={"findings_count": 2}))
    monkeypatch.setattr(storage, "list_tracked_keywords", AsyncMock(return_value=[{"keyword": "test"}]))
    monkeypatch.setattr(storage, "list_competitors", AsyncMock(return_value=[]))
    result = client.get("/api/v1/overview").json()
    assert result["projects_updated_today"] == 1 and result["urgent_findings"] == 2
    assert result["avg_seo_score"] == 50 and result["avg_geo_score"] == 45
    assert result["recent_campaigns"][0]["brand_name"] == "Demo"
    actions = client.get(PROJECT + "/next-actions").json()["actions"]
    assert [a["domain"] for a in actions if a["priority"] == "high"] == ["seo", "community", "serp"]
    storage.get_latest_scans.return_value = {}
    actions = client.get(PROJECT + "/next-actions").json()["actions"]
    assert [a["domain"] for a in actions] == ["seo", "geo", "community", "serp", "graph"]


def test_history_aligns_dates_and_recovers_previous_share_of_voice(client, monkeypatch):
    monkeypatch.setattr(storage, "list_tracked_keywords", AsyncMock(return_value=[{"keyword": "a"}, {"keyword": "b"}]))
    monkeypatch.setattr(storage, "get_serp_history", AsyncMock(side_effect=[
        [{"checked_at": "2025-02-01", "position": 5}, {"checked_at": "2025-01-01", "position": 9}],
        [{"checked_at": "2025-02-01", "position": 2, "error": "incomplete"}],
    ]))
    chart = client.get(PROJECT + "/serp/chart").json()
    assert chart["labels"] == ["2025-01-01", "2025-02-01"]
    assert chart["positions"] == {"a": [9, 5], "b": [None, None]}
    row = {"geo_score": 10, "visibility_score": 10, "position_score": 0, "sentiment_score": None}
    monkeypatch.setattr(storage, "get_geo_history", AsyncMock(return_value=[
        {**row, "scanned_at": "2025-02-01", "share_of_voice_json": "broken"},
        {**row, "scanned_at": "2025-01-01", "share_of_voice_json": '{"total_mentions":2}'},
    ]))
    assert client.get(PROJECT + "/geo/chart").json()["share_of_voice"] == {"total_mentions": 2}


def test_knowledge_search_and_refresh_keep_authenticated_account(client, monkeypatch):
    from opencmo.rag.types import RetrievalResult

    monkeypatch.setattr(knowledge, "retrieve", AsyncMock(return_value=RetrievalResult("test")))
    monkeypatch.setattr(knowledge.ingestion, "enqueue", AsyncMock(return_value={"task_id": "task"}))
    monkeypatch.setattr(knowledge.store, "execute", AsyncMock())
    url = PROJECT + "/knowledge/search"
    assert client.post(url, json={"query": " "}).status_code == 400
    assert client.post(url, json={"query": "info", "date_from": "2026-01-01", "date_to": "2025-01-01"}).status_code == 400
    knowledge.retrieve.assert_not_awaited()
    assert client.post(url, json={"query": "info"}).json()["retrieval_id"] == "test"
    request = knowledge.retrieve.await_args.args[0]
    assert (request.account_id, request.project_id) == (3, 7)
    knowledge.store.document.return_value = {"scope": "project", "project_id": 7, "title": "Old", "tags_json": "[]", "external_use": 0}
    assert client.patch(DOCUMENTS + "/doc", json={"title": "New"}).status_code == 200
    assert knowledge.store.execute.await_args.args[1][-2:] == ("doc", 3)
    knowledge.ingestion.enqueue.assert_awaited_once_with(3, "refresh", project_id=7, document_id="doc")


@pytest.mark.parametrize("field,url", [
    ("embedding_base_url", "https://127。0。0。1:8443"),
    ("rerank_base_url", "https://100.100.100.200"),
])
def test_private_provider_rejected_before_test_or_save(client, monkeypatch, field, url):
    monkeypatch.setattr(knowledge, "get_settings", AsyncMock(return_value=knowledge.RagSettings()))
    monkeypatch.setattr(knowledge.providers, "embed", AsyncMock())
    monkeypatch.setattr(knowledge.providers, "rerank", AsyncMock())
    monkeypatch.setattr(storage, "set_account_setting", AsyncMock())
    for path in ("/api/v1/knowledge/settings/test", "/api/v1/knowledge/settings"):
        assert client.post(path, json={field: url}).status_code == 400
    knowledge.providers.embed.assert_not_awaited()
    knowledge.providers.rerank.assert_not_awaited()
    storage.set_account_setting.assert_not_awaited()


def test_library_settings_hide_keys_and_scope_rebuild(client, monkeypatch):
    settings = knowledge.RagSettings()
    monkeypatch.setattr(knowledge, "get_settings", AsyncMock(return_value=settings))
    monkeypatch.setattr(storage, "set_account_setting", AsyncMock())
    monkeypatch.setattr(knowledge.store, "active_profile", AsyncMock(return_value=None))
    monkeypatch.setattr(knowledge.ingestion, "enqueue", AsyncMock(return_value={"task_id": "task"}))
    url = "/api/v1/knowledge/settings"
    assert client.post(url, json={"embedding_base_url": "https://user@example.test"}).status_code == 400
    storage.set_account_setting.assert_not_awaited()
    assert client.post("/api/v1/knowledge/rebuild").status_code == 400
    result = client.post(url, json={"enabled": True, "embedding_api_key": "fixture-only"})
    assert result.json()["embedding_api_key_set"] is True and "fixture-only" not in result.text
    assert knowledge.ingestion.enqueue.await_args.args == (3, "rebuild")
    assert "fixture-only" not in str(knowledge.ingestion.enqueue.await_args)


@pytest.mark.parametrize("filename, status", [("notes.markdown", 202), ("notes.exe", 400)])
def test_multipart_without_part_content_type_checks_extension(client, filename, status):
    data = (
        '--boundary\r\nContent-Disposition: form-data; name="project_id"\r\n\r\n7\r\n'
        f'--boundary\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n\r\n'
        '# Notes\r\n--boundary--\r\n'
    )
    response = client.post(DOCUMENTS, content=data, headers={"content-type": "multipart/form-data; boundary=boundary"})
    assert response.status_code == status
    if status == 202:
        imported = knowledge.ingestion.create_document.await_args.kwargs
        assert imported["mime"] == "text/markdown" and imported["data"] == b"# Notes"
    else:
        knowledge.ingestion.create_document.assert_not_awaited()


@pytest.mark.parametrize("method, path", [
    ("POST", DOCUMENTS), ("PATCH", DOCUMENTS + "/doc"), ("POST", "/api/v1/knowledge/settings"),
    ("POST", "/api/v1/knowledge/settings/test"), ("POST", PROJECT + "/geo/ask"),
])
def test_recursion_limit_returns_bad_request(client, method, path):
    response = client.request(
        method, path, content=b"[" * 10000 + b"]" * 10000, headers={"content-type": "application/json"},
    )
    assert response.status_code == 400
    knowledge.ingestion.create_document.assert_not_awaited()
    knowledge.fetch_public_url.assert_not_awaited()


def test_unsupported_url_encoding_has_specific_error(client):
    knowledge.fetch_public_url.side_effect = ValueError("unsupported_content_encoding")
    result = client.post(DOCUMENTS, json={"title": "Notes", "url": "https://example.test", "project_id": 7})
    assert result.status_code == 400 and result.json() == {"error": "unsupported_content_encoding"}
    knowledge.ingestion.create_document.assert_not_awaited()
