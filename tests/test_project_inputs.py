"""Validate project identifiers and monitor creation before any writes."""

from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from opencmo import storage
from opencmo.web.auth import reject_cross_account_project
from opencmo.web.routers import monitors


@pytest.mark.asyncio
@pytest.mark.parametrize("segment", ["0", "-1", "+1", "1.0", " 1", "9" * 5000, str(2**63)])
async def test_invalid_project_ids_stop_before_database(segment, monkeypatch):
    lookup = AsyncMock()
    monkeypatch.setattr(storage, "get_project", lookup)
    request = Request({"type": "http", "path": f"/api/v1/projects/{segment}/seo", "headers": []})
    response = await reject_cross_account_project(request)
    assert response.status_code == 404
    lookup.assert_not_awaited()


@pytest.mark.parametrize("url", [
    None, 123, "https://[", "https://example.test:", "https://user@example.test",
    "https://example.test:65536", "https://example.test/\x00", "https://example.test\\path",
])
def test_invalid_monitor_url(url):
    assert monitors._normalize_monitor_url(url) == ("", "invalid_url")


def test_normalize_authority_only():
    assert monitors._normalize_monitor_url("Demo.EXAMPLE:443/Path#Part") == ("https://demo.example:443/Path#Part", "")
    for url in ("http://[2606:4700:4700::1111]:8080", "https://1.1.1.1"):
        assert monitors._normalize_monitor_url(url) == (url, "")


@pytest.mark.parametrize("host", [
    "169.254.169.254", "[fe80::1]", "10.0.0.1", "192.168.1.1", "[fd00::1]", "[::ffff:127.0.0.1]",
    "127.1", "0x7f.0.0.1", "0177.0.0.1", "app.localhost", "１２７.0.0.1",
])
def test_private_monitor_hosts_never_allowed(monkeypatch, host):
    monkeypatch.setenv("OPENCMO_ALLOW_LOOPBACK_MONITORS", "1")
    assert monitors._normalize_monitor_url(f"http://{host}/") == ("", "invalid_url")


@pytest.mark.parametrize("url", ["http://localhost:3000", "http://[::1]:8080", "http://127.0.0.1"])
def test_loopback_monitors_require_opt_in(monkeypatch, url):
    monkeypatch.delenv("OPENCMO_ALLOW_LOOPBACK_MONITORS", raising=False)
    assert monitors._normalize_monitor_url(url) == ("", "invalid_url")
    monkeypatch.setenv("OPENCMO_ALLOW_LOOPBACK_MONITORS", "1")
    assert monitors._normalize_monitor_url(url) == (url, "")


@pytest.mark.parametrize("raw", [
    b"{", b"[]", b'{"url":"example.test","keywords":[1]}', b'{"url":"example.test","keywords":"one"}',
    b'{"url":"example.test","job_type":"unknown"}', b'{"url":"example.test","brand":null}',
])
def test_invalid_monitor_metadata_rejected_before_creation(monkeypatch, raw):
    lookup = AsyncMock()
    monkeypatch.setattr(storage, "find_project_by_identity", lookup)
    app = FastAPI()
    app.include_router(monitors.router)
    response = TestClient(app).post("/api/v1/monitors", content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 400
    lookup.assert_not_awaited()


@pytest.mark.parametrize("expr", [None, False, [], "", "invalid", "61 * * * *", "*/0 * * * *", "* * * * * *"])
def test_invalid_cron_rejected_before_writes(monkeypatch, expr):
    from opencmo import service

    monkeypatch.setattr(monitors, "get_request_account_id", AsyncMock(return_value=3))
    monkeypatch.setattr(storage, "find_project_by_identity", AsyncMock())
    monkeypatch.setattr(storage, "get_scheduled_job", AsyncMock(return_value={"id": 1}))
    monkeypatch.setattr(service, "update_monitor", AsyncMock())
    app = FastAPI()
    app.include_router(monitors.router)
    with TestClient(app) as client:
        assert client.post("/api/v1/monitors", json={"url": "example.test", "cron_expr": expr}).status_code == 400
        assert client.patch("/api/v1/monitors/1", json={"enabled": True, "cron_expr": expr}).status_code == 400
    storage.find_project_by_identity.assert_not_awaited()
    service.update_monitor.assert_not_awaited()


def test_valid_monitor_schedule_round_trip(monkeypatch, tmp_path):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "monitor.db")
    monkeypatch.setenv("OPENCMO_ENABLE_SCHEDULER", "0")
    monkeypatch.setattr(monitors, "_enqueue_scan_task", AsyncMock(return_value=None))
    app = FastAPI()
    app.include_router(monitors.router)
    with TestClient(app) as client:
        result = client.post("/api/v1/monitors", json={"url": "example.test", "cron_expr": "0 9 * * 1"})
        assert result.status_code == 201
        url = f"/api/v1/monitors/{result.json()['monitor_id']}"
        assert client.patch(url, json={"cron_expr": "*/15 * * * *"}).status_code == 200
        assert client.patch(url, json={"cron_expr": "invalid"}).status_code == 400
        assert client.get("/api/v1/monitors").json()[0]["cron_expr"] == "*/15 * * * *"


def test_legacy_invalid_schedule_can_be_disabled_and_repaired(monkeypatch):
    from opencmo import service

    monkeypatch.setattr(monitors, "get_request_account_id", AsyncMock(return_value=3))
    monkeypatch.setattr(storage, "get_scheduled_job", AsyncMock(return_value={"id": 1, "cron_expr": "invalid"}))
    monkeypatch.setattr(service, "update_monitor", AsyncMock(return_value=True))
    app = FastAPI()
    app.include_router(monitors.router)
    with TestClient(app) as client:
        assert client.patch("/api/v1/monitors/1", json={"enabled": True}).status_code == 400
        service.update_monitor.assert_not_awaited()
        assert client.patch("/api/v1/monitors/1", json={"enabled": False}).status_code == 200
        repaired = {"enabled": True, "cron_expr": "0 9 * * *"}
        assert client.patch("/api/v1/monitors/1", json=repaired).status_code == 200
