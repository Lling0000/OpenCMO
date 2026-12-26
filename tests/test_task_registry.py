"""Offline lifecycle and concurrency tests for the in-memory scan registry."""

import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, Mock

import pytest

from opencmo import monitoring
from opencmo.web import task_registry as registry

pytestmark = pytest.mark.asyncio
RESULT = {"run_id": 7, "summary": "Done", "findings": [1], "recommendations": [2, 3]}


@pytest.fixture(autouse=True)
def isolated_registry():
    registry.clear_all()
    yield
    registry.clear_all()


async def test_deduplication_progress_and_snapshot(monkeypatch):
    callbacks = []

    async def run(task_id, project, monitor, kind, job, *, analyze_url, locale, on_progress):
        assert (project, monitor, kind, job, analyze_url, locale) == (3, 2, "full", 9, "https://example.org", "zh")
        callbacks.append(on_progress)
        for i in range(4):
            on_progress({"step": i})
        return RESULT

    monkeypatch.setattr(monitoring, "run_monitoring_workflow", run)
    monkeypatch.setattr(registry, "MAX_PROGRESS_EVENTS", 2)
    record = registry.submit_scan(2, 3, "full", 9, analyze_url="https://example.org", locale="zh")
    assert record.status == "pending" and registry.is_monitor_active(2)
    assert registry.submit_scan(2, 3, "full", 9) is None
    await asyncio.gather(*registry._running)
    assert record.status == "completed" and record.run_id == 7
    assert record.findings_count == 1 and record.recommendations_count == 2
    assert datetime.fromisoformat(record.completed_at) >= datetime.fromisoformat(record.created_at)
    callbacks[0]({"step": 5})
    record.to_dict()["progress"][0]["step"] = -1
    assert record.progress == [{"step": 2}, {"step": 3}]
    assert not registry.is_monitor_active(2)
    assert not registry._running


async def test_eviction_preserves_active_and_bounds_history(monkeypatch):
    gates = [asyncio.Event() for _ in range(4)]

    async def run(task_id, project, monitor, *args, **kwargs):
        await gates[monitor].wait()
        return RESULT

    monkeypatch.setattr(monitoring, "run_monitoring_workflow", run)
    monkeypatch.setattr(registry, "MAX_TASKS", 2)
    records = [registry.submit_scan(i, 1, "full", i) for i in range(3)]
    await asyncio.sleep(0)
    assert registry.list_tasks() == records[::-1]
    assert all(r.status == "running" for r in records)
    gates[1].set()
    await asyncio.sleep(0)
    assert registry.get_task(records[1].task_id) is None
    assert registry.get_task(records[0].task_id) is records[0]
    gates[2].set()
    await asyncio.sleep(0)
    last = registry.submit_scan(3, 1, "full", 3)
    assert registry.list_tasks() == [last, records[0]]
    gates[0].set()
    gates[3].set()
    await asyncio.gather(*registry._running)
    assert all(record.status == "completed" for record in records + [last])


@pytest.mark.parametrize("started", [False, True])
async def test_cancellation_releases_monitor_even_before_start(monkeypatch, started):
    async def wait(*args, **kwargs):
        await asyncio.Event().wait()

    monkeypatch.setattr(monitoring, "run_monitoring_workflow", wait)
    record = registry.submit_scan(1, 1, "full", 1)
    task, = registry._running
    if started:
        await asyncio.sleep(0)
    task.cancel()
    await asyncio.gather(task, return_exceptions=True)
    assert record.status == "cancelled" and record.completed_at
    assert not registry.is_monitor_active(1)


async def test_stale_completion_cannot_release_new_scan(monkeypatch):
    gate = asyncio.Event()

    async def run(*args, **kwargs):
        await gate.wait()
        return RESULT

    monkeypatch.setattr(monitoring, "run_monitoring_workflow", run)
    old = registry.submit_scan(1, 1, "full", 1)
    task, = registry._running
    await asyncio.sleep(0)
    registry.clear_all()
    new = registry.submit_scan(1, 1, "full", 1)
    await asyncio.gather(task, return_exceptions=True)
    assert old.status == "cancelled"
    assert registry.is_monitor_active(1) and registry.list_tasks() == [new]
    gate.set()
    await asyncio.gather(*registry._running)


async def test_failure_is_safe_and_retryable(monkeypatch, caplog):
    workflow = AsyncMock(side_effect=[RuntimeError("private detail"), {"run_id": 3}, RESULT])
    monkeypatch.setattr(monitoring, "run_monitoring_workflow", workflow)
    for status in ["failed", "failed", "completed"]:
        record = registry.submit_scan(1, 1, "full", 1)
        await asyncio.gather(*registry._running)
        assert record.status == status and record.completed_at
        assert not registry.is_monitor_active(1)
        if status == "failed":
            assert record.error and record.run_id is None
            assert "private detail" not in str(record.to_dict()) + caplog.text


async def test_scheduling_failure_rolls_back_reservation(monkeypatch):
    with monkeypatch.context() as patch:
        patch.setattr(asyncio.get_running_loop(), "create_task", Mock(side_effect=RuntimeError("closed")))
        with pytest.raises(RuntimeError, match="closed"):
            registry.submit_scan(1, 1, "full", 1)
    assert not registry.is_monitor_active(1) and not registry.list_tasks()


async def test_unexpected_base_exception_releases_monitor_and_allows_retry(monkeypatch):
    class ScanAborted(BaseException):
        pass

    workflow = AsyncMock(side_effect=[ScanAborted("internal detail"), RESULT])
    monkeypatch.setattr(monitoring, "run_monitoring_workflow", workflow)
    record = registry.submit_scan(1, 1, "full", 1)
    task, = registry._running
    await asyncio.wait({task})
    assert record.status == "failed" and record.error == "Scan failed" and record.completed_at
    assert not registry._running and not registry.is_monitor_active(1)
    retry = registry.submit_scan(1, 1, "full", 1)
    await asyncio.gather(*registry._running)
    assert retry.status == "completed"
