"""Exercise the capacity CLI with real SQLite and embedded Qdrant only."""

import asyncio
import json
import os
import sqlite3
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import pytest
from qdrant_client import AsyncQdrantClient

from opencmo import storage
from opencmo.rag import capacity, providers

pytestmark = pytest.mark.asyncio


@pytest.fixture
def args(tmp_path, monkeypatch):
    monkeypatch.delenv("OPENCMO_QDRANT_API_KEY", raising=False)
    monkeypatch.setattr(capacity.shutil, "disk_usage", lambda path: SimpleNamespace(free=2**40))
    return SimpleNamespace(
        db=tmp_path / "benchmark.db", output=tmp_path / "results" / "report.json",
        documents=2, chunks_per_doc=5, dimensions=8, queries=3, concurrency=2,
        qdrant_url="http://capacity.invalid", grpc_port=6334, optimizer_wait=0,
    )


@pytest.mark.parametrize("field,value", [
    ("documents", 0), ("chunks_per_doc", -1), ("queries", 0), ("concurrency", 0),
    ("concurrency", 1.5), ("dimensions", False), ("optimizer_wait", -1),
    ("grpc_port", 0), ("grpc_port", 65536),
])
async def test_validate_before_side_effects(args, field, value):
    setattr(args, field, value)
    with pytest.raises(ValueError):
        await capacity.run(args)
    assert not args.db.exists() and not args.output.parent.exists()


async def test_reject_database_and_report_collisions(args, monkeypatch):
    args.output = args.db
    with pytest.raises(ValueError, match="isolated"):
        await capacity.run(args)
    args.output = args.db.with_suffix(".json")
    monkeypatch.setattr(capacity.shutil, "disk_usage", lambda path: SimpleNamespace(free=1))
    with pytest.raises(ValueError, match="disk space"):
        await capacity.run(args)
    args.db.write_bytes(b"existing")
    with pytest.raises(ValueError, match="isolated"):
        await capacity.run(args)
    assert args.db.read_bytes() == b"existing"


async def test_close_on_setup_failure(args, monkeypatch):
    client = AsyncMock()
    vectors = AsyncMock()
    vectors.ensure.side_effect = RuntimeError("unavailable")
    monkeypatch.setattr(capacity, "AsyncQdrantClient", lambda **kwargs: client)
    monkeypatch.setattr(providers, "VectorStore", lambda: vectors)
    monkeypatch.delenv("OPENCMO_QDRANT_URL", raising=False)
    original = storage._DB_PATH
    with pytest.raises(RuntimeError, match="unavailable"):
        await capacity.run(args)
    assert not any(path.exists() for path in capacity._sqlite_files(args.db))
    assert storage._DB_PATH == original
    assert "OPENCMO_QDRANT_URL" not in os.environ
    client.close.assert_awaited_once()
    vectors.close.assert_awaited_once()


async def test_offline_end_to_end(args, monkeypatch):
    original = storage._DB_PATH
    monkeypatch.setenv("OPENCMO_QDRANT_URL", "http://original.invalid")
    client = AsyncQdrantClient(":memory:")
    monkeypatch.setattr(capacity, "AsyncQdrantClient", lambda **kwargs: client)
    monkeypatch.setattr(providers.VectorStore, "client", lambda self: client)
    monkeypatch.setattr(providers.VectorStore, "release", AsyncMock())
    # Simulate a clock with coarser resolution than the entire run.
    monkeypatch.setattr(capacity, "time", SimpleNamespace(monotonic=Mock(return_value=10.0)))
    backup = args.db.with_suffix(".db.backup")
    backup.write_bytes(bytes(1024 * 1024))
    await capacity.run(args)
    report = json.loads(args.output.read_text())
    assert report["queries"] == 2
    assert report["child_chunks"] == 10
    assert report["chunks_per_second"] == report["retrieval_p95_ms"] == report["retrieval_p50_ms"] == 0
    assert [row["hits"] for row in report["latencies"]] == [{"dense": 10, "bm25": 5, "entity": 5}] * 2
    # Concurrent readers can leave WAL and shared memory files after the last
    # connection closes. Count those when present, but never the adjacent backup.
    sidecars = [args.db.with_name(args.db.name + suffix) for suffix in ("-shm", "-wal", "-journal")]
    assert report["sqlite_bytes"] == args.db.stat().st_size + sum(p.stat().st_size for p in sidecars if p.exists())
    assert backup.stat().st_size == 1024 * 1024
    assert os.environ["OPENCMO_QDRANT_URL"] == "http://original.invalid"
    assert storage._DB_PATH == original
    with sqlite3.connect(args.db) as db:
        assert db.execute("SELECT count(*) FROM rag_chunks WHERE level='parent'").fetchone() == (4,)


async def test_gather_drains_pending_requests_on_error():
    stopped = asyncio.Event()

    async def pending():
        try:
            await asyncio.Event().wait()
        finally:
            stopped.set()

    async def broken():
        raise RuntimeError("unavailable")

    with pytest.raises(RuntimeError):
        await capacity._gather(pending(), broken())
    assert stopped.is_set()


async def test_empty_reservation_removed_and_stale_schema_reset_on_retry(args, monkeypatch):
    original = storage._DB_PATH
    monkeypatch.setattr(storage, "_SCHEMA_READY_FOR", args.db)
    monkeypatch.setattr(providers, "VectorStore", AsyncMock)
    monkeypatch.setattr(capacity, "AsyncQdrantClient", Mock(side_effect=RuntimeError("setup failed")))
    with pytest.raises(RuntimeError, match="setup failed"):
        await capacity.run(args)
    assert not args.db.exists()
    assert storage._DB_PATH == original and storage._SCHEMA_READY_FOR == args.db

    async def initialize(*unused):
        assert storage._SCHEMA_READY_FOR is None
        await storage.ensure_db()

    monkeypatch.setattr(capacity, "AsyncQdrantClient", lambda **kwargs: AsyncMock())
    monkeypatch.setattr(capacity, "_benchmark", initialize)
    await capacity.run(args)
    with sqlite3.connect(args.db) as db:
        assert db.execute("SELECT count(*) FROM users").fetchone() is not None
    assert storage._DB_PATH == original and storage._SCHEMA_READY_FOR == args.db
