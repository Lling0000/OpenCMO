"""In-memory task registry for tracking async scan jobs.

Pure memory state — intentionally not persisted.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import RLock

logger = logging.getLogger(__name__)
MAX_TASKS = 100
MAX_PROGRESS_EVENTS = 200


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class TaskRecord:
    task_id: str
    monitor_id: int
    project_id: int
    job_type: str
    status: str = "pending"  # pending | running | completed | failed | cancelled
    created_at: str = field(default_factory=_now)
    completed_at: str | None = None
    error: str | None = None
    progress: list = field(default_factory=list)
    run_id: int | None = None
    summary: str = ""
    findings_count: int = 0
    recommendations_count: int = 0

    def to_dict(self) -> dict:
        with _lock:
            return {**vars(self), "progress": [event.copy() for event in self.progress]}


# Operations are synchronous, including when separate request loops submit work.
# Never hold the lock across an await.
_lock = RLock()
_tasks: OrderedDict[str, TaskRecord] = OrderedDict()
_active_monitors: dict[int, str] = {}
_running: set[asyncio.Task] = set()


def _finish(record: TaskRecord, status: str, *, error: str | None = None, **result) -> None:
    with _lock:
        if record.completed_at is not None:
            return
        record.status = status
        record.error = error
        record.summary = error or result.get("summary", "")
        record.run_id = result.get("run_id")
        record.findings_count = result.get("findings_count", 0)
        record.recommendations_count = result.get("recommendations_count", 0)
        record.completed_at = _now()
        if _active_monitors.get(record.monitor_id) == record.task_id:
            del _active_monitors[record.monitor_id]
        _trim_history()


def _trim_history() -> None:
    # Preserve every live scan, even if all available slots are in use.
    if len(_tasks) > MAX_TASKS:
        for key, item in list(_tasks.items()):
            if item.completed_at is not None:
                del _tasks[key]
                if len(_tasks) <= MAX_TASKS:
                    break


async def _run_and_update(
    record: TaskRecord, job_id: int, *, analyze_url: str | None, locale: str,
) -> None:
    with _lock:
        record.status = "running"
    try:
        from opencmo.monitoring import run_monitoring_workflow

        def on_progress(event: dict):
            with _lock:
                if record.status == "running":
                    record.progress.append(event.copy())
                    del record.progress[:-MAX_PROGRESS_EVENTS]

        result = await run_monitoring_workflow(
            record.task_id,
            record.project_id,
            record.monitor_id,
            record.job_type,
            job_id,
            analyze_url=analyze_url,
            locale=locale,
            on_progress=on_progress,
        )
        _finish(
            record, "completed", run_id=result["run_id"], summary=result["summary"],
            findings_count=len(result["findings"]), recommendations_count=len(result["recommendations"]),
        )
    except asyncio.CancelledError:
        _finish(record, "cancelled")
        raise
    except Exception as exc:
        logger.warning("Scan %s failed (%s)", record.task_id, type(exc).__name__)
        _finish(record, "failed", error="Scan failed")


def submit_scan(
    monitor_id: int, project_id: int, job_type: str, job_id: int,
    *, analyze_url: str | None = None, locale: str = "en",
) -> TaskRecord | None:
    """Submit an async scan task. Returns None if monitor already running (409).

    If analyze_url is provided, AI analysis runs first to extract brand/category/keywords
    before the scan begins.
    """
    loop = asyncio.get_running_loop()
    with _lock:
        if monitor_id in _active_monitors:
            return None

        task_id = uuid.uuid4().hex
        record = TaskRecord(task_id, monitor_id, project_id, job_type)
        _tasks[task_id] = record
        _active_monitors[monitor_id] = task_id
        coro = _run_and_update(record, job_id, analyze_url=analyze_url, locale=locale)
        try:
            task = loop.create_task(coro)
        except BaseException:
            coro.close()
            del _tasks[task_id]
            del _active_monitors[monitor_id]
            raise

        def finished(done: asyncio.Task) -> None:
            with _lock:
                _running.discard(done)
                # Cancellation before the coroutine starts bypasses its try block.
                if done.cancelled():
                    _finish(record, "cancelled")
                elif done.exception() is not None:
                    # Retrieve failures outside Exception without exposing their details.
                    _finish(record, "failed", error="Scan failed")

        _running.add(task)
        task.add_done_callback(finished)
        _trim_history()
        return record


def get_task(task_id: str) -> TaskRecord | None:
    with _lock:
        return _tasks.get(task_id)


def list_tasks() -> list[TaskRecord]:
    with _lock:
        return list(reversed(_tasks.values()))


def is_monitor_active(monitor_id: int) -> bool:
    with _lock:
        return monitor_id in _active_monitors


def clear_all() -> None:
    """Cancel outstanding scans and clear the registry (for testing)."""
    with _lock:
        for task in _running:
            if not task.done() and not task.get_loop().is_closed():
                task.get_loop().call_soon_threadsafe(task.cancel)
        _running.clear()
        _tasks.clear()
        _active_monitors.clear()
