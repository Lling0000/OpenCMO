"""X Content Calendar storage — CRUD for content_calendar_items."""

from __future__ import annotations

import json

from opencmo.storage._db import get_db


def _safe_json_loads(raw: object, default: object) -> object:
    if isinstance(raw, (dict, list)):
        return raw
    if not isinstance(raw, str) or not raw.strip():
        return default
    try:
        return json.loads(raw)
    except (ValueError, TypeError):
        return default


def _row_to_item(row) -> dict:
    return {
        "id": row[0],
        "project_id": row[1],
        "run_id": row[2],
        "day_index": row[3],
        "scheduled_at": row[4],
        "channel": row[5],
        "post_format": row[6],
        "tier": row[7],
        "hook_id": row[8],
        "post_type": row[9],
        "content": _safe_json_loads(row[10], {}),
        "reply_link": row[11],
        "lever": row[12],
        "end_cta": row[13],
        "visual_spec": row[14],
        "xcheck": _safe_json_loads(row[15], {}),
        "status": row[16],
        "approval_id": row[17],
        "created_at": row[18],
        "updated_at": row[19],
    }


async def create_calendar_items(
    project_id: int,
    items: list[dict],
    *,
    run_id: int | None = None,
) -> list[dict]:
    """Insert scheduled content calendar items and return persisted records."""
    if not items:
        return []

    inserted_ids: list[int] = []
    db = await get_db()
    try:
        for item in items:
            raw_content = item.get("content", item.get("content_json", {}))
            if isinstance(raw_content, str):
                content_json = json.dumps({"text": raw_content}, ensure_ascii=False)
            else:
                content_json = json.dumps(raw_content, ensure_ascii=False)

            raw_xcheck = item.get("xcheck", item.get("xcheck_json", {}))
            if isinstance(raw_xcheck, str):
                xcheck_json = raw_xcheck
            else:
                xcheck_json = json.dumps(raw_xcheck or {}, ensure_ascii=False)

            cursor = await db.execute(
                """INSERT INTO content_calendar_items (
                       project_id, run_id, day_index, scheduled_at, channel,
                       post_format, tier, hook_id, post_type, content_json,
                       reply_link, lever, end_cta, visual_spec, xcheck_json,
                       status, approval_id
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    project_id,
                    run_id if run_id is not None else item.get("run_id"),
                    int(item.get("day_index", 0) or 0),
                    str(item.get("scheduled_at") or ""),
                    str(item.get("channel") or "twitter"),
                    str(item.get("post_format") or "single"),
                    str(item.get("tier") or "B"),
                    str(item.get("hook_id") or ""),
                    str(item.get("post_type") or ""),
                    content_json,
                    str(item.get("reply_link") or ""),
                    str(item.get("lever") or ""),
                    str(item.get("end_cta") or ""),
                    str(item.get("visual_spec") or ""),
                    xcheck_json,
                    str(item.get("status") or "draft"),
                    item.get("approval_id"),
                ),
            )
            inserted_ids.append(cursor.lastrowid)
        await db.commit()

        placeholders = ", ".join("?" for _ in inserted_ids)
        cursor = await db.execute(
            f"""SELECT id, project_id, run_id, day_index, scheduled_at, channel,
                       post_format, tier, hook_id, post_type, content_json,
                       reply_link, lever, end_cta, visual_spec, xcheck_json,
                       status, approval_id, created_at, updated_at
                FROM content_calendar_items
                WHERE project_id = ? AND id IN ({placeholders})
                ORDER BY day_index ASC, scheduled_at ASC, id ASC""",
            (project_id, *inserted_ids),
        )
        rows = await cursor.fetchall()
        return [_row_to_item(r) for r in rows]
    finally:
        await db.close()


async def list_calendar_items(
    project_id: int,
    *,
    status: str | None = None,
    channel: str | None = None,
    limit: int = 100,
) -> list[dict]:
    """List content calendar items for a project ordered by day and schedule."""
    db = await get_db()
    try:
        clauses = ["project_id = ?"]
        params: list = [project_id]
        if status:
            clauses.append("status = ?")
            params.append(status)
        if channel:
            clauses.append("channel = ?")
            params.append(channel)
        where = " AND ".join(clauses)
        params.append(limit)
        cursor = await db.execute(
            f"""SELECT id, project_id, run_id, day_index, scheduled_at, channel,
                       post_format, tier, hook_id, post_type, content_json,
                       reply_link, lever, end_cta, visual_spec, xcheck_json,
                       status, approval_id, created_at, updated_at
                FROM content_calendar_items
                WHERE {where}
                ORDER BY day_index ASC, scheduled_at ASC, id ASC
                LIMIT ?""",
            tuple(params),
        )
        rows = await cursor.fetchall()
        return [_row_to_item(r) for r in rows]
    finally:
        await db.close()


async def get_calendar_item(project_id: int, item_id: int) -> dict | None:
    """Fetch a single calendar item strictly scoped to project_id."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, project_id, run_id, day_index, scheduled_at, channel,
                      post_format, tier, hook_id, post_type, content_json,
                      reply_link, lever, end_cta, visual_spec, xcheck_json,
                      status, approval_id, created_at, updated_at
               FROM content_calendar_items
               WHERE id = ? AND project_id = ?""",
            (item_id, project_id),
        )
        row = await cursor.fetchone()
        return _row_to_item(row) if row else None
    finally:
        await db.close()


async def mark_calendar_item_queued(
    project_id: int,
    item_id: int,
    approval_id: int,
) -> dict | None:
    """Mark a calendar item as queued with its linked approval_id (project-scoped)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """UPDATE content_calendar_items
               SET status = 'queued', approval_id = ?, updated_at = datetime('now')
               WHERE id = ? AND project_id = ?""",
            (approval_id, item_id, project_id),
        )
        await db.commit()
        if cursor.rowcount == 0:
            return None
    finally:
        await db.close()
    return await get_calendar_item(project_id, item_id)
