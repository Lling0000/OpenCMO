"""Social alert rules and webhook delivery audit storage."""

from __future__ import annotations

import json
from typing import Any

from opencmo.storage._db import get_db


def _safe_json_list(raw: str | None) -> list[str]:
    if not raw:
        return []
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, list):
            return [str(item) for item in parsed if str(item).strip()]
    except (ValueError, TypeError):
        pass
    return []


def _safe_json_dict(raw: str | None) -> dict[str, Any]:
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        if isinstance(parsed, dict):
            return parsed
    except (ValueError, TypeError):
        pass
    return {}


def _row_to_rule(row: tuple) -> dict[str, Any]:
    labels_json = row[6] or "[]"
    return {
        "id": row[0],
        "project_id": row[1],
        "name": row[2],
        "channel_type": row[3],
        "webhook_url": row[4],
        "secret": row[5],
        "labels_json": labels_json,
        "labels": _safe_json_list(labels_json),
        "min_relevance": int(row[7] if row[7] is not None else 60),
        "spike_multiplier": float(row[8] if row[8] is not None else 2.0),
        "enabled": bool(row[9]),
        "created_at": row[10],
        "last_triggered_at": row[11],
    }


def _row_to_delivery(row: tuple) -> dict[str, Any]:
    payload_json = row[4] or "{}"
    return {
        "id": row[0],
        "rule_id": row[1],
        "project_id": row[2],
        "trigger_kind": row[3],
        "payload_json": payload_json,
        "payload": _safe_json_dict(payload_json),
        "status": row[5],
        "error": row[6],
        "created_at": row[7],
    }


async def list_alert_rules(project_id: int, enabled_only: bool = False) -> list[dict[str, Any]]:
    """List social alert rules for a project."""
    db = await get_db()
    try:
        clause = "AND enabled = 1" if enabled_only else ""
        cursor = await db.execute(
            f"""SELECT id, project_id, name, channel_type, webhook_url, secret,
                       labels_json, min_relevance, spike_multiplier, enabled,
                       created_at, last_triggered_at
                FROM social_alert_rules
                WHERE project_id = ? {clause}
                ORDER BY id DESC""",
            (project_id,),
        )
        rows = await cursor.fetchall()
        return [_row_to_rule(r) for r in rows]
    finally:
        await db.close()


async def get_alert_rule(project_id: int, rule_id: int) -> dict[str, Any] | None:
    """Fetch a single social alert rule scoped strictly to project_id."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, project_id, name, channel_type, webhook_url, secret,
                      labels_json, min_relevance, spike_multiplier, enabled,
                      created_at, last_triggered_at
               FROM social_alert_rules
               WHERE id = ? AND project_id = ?""",
            (rule_id, project_id),
        )
        row = await cursor.fetchone()
        return _row_to_rule(row) if row else None
    finally:
        await db.close()


async def create_alert_rule(
    project_id: int,
    *,
    name: str,
    webhook_url: str,
    channel_type: str = "webhook",
    secret: str = "",
    labels: list[str] | None = None,
    min_relevance: int = 60,
    spike_multiplier: float = 2.0,
    enabled: bool = True,
) -> dict[str, Any]:
    """Create a social alert rule and return the created row dict."""
    clean_labels = [str(lbl).strip() for lbl in (labels or []) if str(lbl).strip()]
    labels_json = json.dumps(clean_labels, ensure_ascii=False)
    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO social_alert_rules (
                   project_id, name, channel_type, webhook_url, secret,
                   labels_json, min_relevance, spike_multiplier, enabled
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                name.strip(),
                (channel_type or "webhook").strip().lower(),
                webhook_url.strip(),
                secret or "",
                labels_json,
                int(min_relevance),
                float(spike_multiplier),
                1 if enabled else 0,
            ),
        )
        await db.commit()
        rule_id = int(cursor.lastrowid)
    finally:
        await db.close()
    rule = await get_alert_rule(project_id, rule_id)
    assert rule is not None
    return rule


async def update_alert_rule_triggered(rule_id: int, triggered_at: str | None = None) -> None:
    """Update last_triggered_at timestamp on a social alert rule."""
    db = await get_db()
    try:
        if triggered_at:
            await db.execute(
                "UPDATE social_alert_rules SET last_triggered_at = ? WHERE id = ?",
                (triggered_at, rule_id),
            )
        else:
            await db.execute(
                "UPDATE social_alert_rules SET last_triggered_at = datetime('now') WHERE id = ?",
                (rule_id,),
            )
        await db.commit()
    finally:
        await db.close()


async def delete_alert_rule(project_id: int, rule_id: int) -> bool:
    """Delete an alert rule scoped strictly by (id, project_id). Returns True if deleted."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "DELETE FROM social_alert_rules WHERE id = ? AND project_id = ?",
            (rule_id, project_id),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def record_alert_delivery(
    rule_id: int,
    project_id: int,
    trigger_kind: str,
    payload: dict[str, Any] | str,
    status: str,
    error: str = "",
) -> int:
    """Insert an audit row into social_alert_deliveries. Returns delivery id."""
    payload_json = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO social_alert_deliveries (
                   rule_id, project_id, trigger_kind, payload_json, status, error
               ) VALUES (?, ?, ?, ?, ?, ?)""",
            (rule_id, project_id, trigger_kind, payload_json, status, error),
        )
        await db.commit()
        return int(cursor.lastrowid)
    finally:
        await db.close()


async def list_alert_deliveries(
    project_id: int,
    *,
    rule_id: int | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    """List alert delivery audit rows for a project (optionally filtered by rule_id)."""
    db = await get_db()
    try:
        if rule_id is not None:
            cursor = await db.execute(
                """SELECT id, rule_id, project_id, trigger_kind, payload_json, status, error, created_at
                   FROM social_alert_deliveries
                   WHERE project_id = ? AND rule_id = ?
                   ORDER BY id DESC
                   LIMIT ?""",
                (project_id, rule_id, limit),
            )
        else:
            cursor = await db.execute(
                """SELECT id, rule_id, project_id, trigger_kind, payload_json, status, error, created_at
                   FROM social_alert_deliveries
                   WHERE project_id = ?
                   ORDER BY id DESC
                   LIMIT ?""",
                (project_id, limit),
            )
        rows = await cursor.fetchall()
        return [_row_to_delivery(r) for r in rows]
    finally:
        await db.close()


async def has_recent_alert_delivery(
    rule_id: int,
    trigger_kind: str,
    *,
    cooldown_minutes: int = 60,
) -> bool:
    """Return True if a delivery for this rule & trigger_kind succeeded within cooldown_minutes."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT COUNT(*)
               FROM social_alert_deliveries
               WHERE rule_id = ?
                 AND trigger_kind = ?
                 AND status = 'sent'
                 AND created_at > datetime('now', ?)""",
            (rule_id, trigger_kind, f"-{int(cooldown_minutes)} minutes"),
        )
        row = await cursor.fetchone()
        return bool(row and row[0] > 0)
    finally:
        await db.close()
