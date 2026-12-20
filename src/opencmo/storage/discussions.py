"""Community discussion tracking and snapshots."""

from __future__ import annotations

from opencmo.storage._db import get_db


async def upsert_tracked_discussion(project_id: int, hit: dict) -> int:
    """Upsert a tracked discussion from a DiscussionHit dict. Returns discussion id."""
    intent_label = str(hit.get("intent_label") or "")
    sentiment = str(hit.get("sentiment") or "")
    try:
        relevance_score = float(hit.get("relevance_score") or 0.0)
    except (TypeError, ValueError):
        relevance_score = 0.0
    metrics = hit.get("metrics") if isinstance(hit.get("metrics"), dict) else {}
    is_breakout = 1 if (hit.get("is_breakout") or metrics.get("breakout")) else 0
    canonical_story_key = str(hit.get("canonical_story_key") or "")
    simhash = str(hit.get("simhash") or "")
    intent_summary = str(hit.get("intent_summary") or "")

    db = await get_db()
    try:
        await db.execute(
            """INSERT INTO tracked_discussions (
                   project_id, platform, detail_id, title, url,
                   intent_label, sentiment, relevance_score, is_breakout,
                   canonical_story_key, simhash, intent_summary
               )
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
               ON CONFLICT(project_id, platform, detail_id)
               DO UPDATE SET
                   last_checked_at = datetime('now'),
                   title = excluded.title,
                   url = excluded.url,
                   intent_label = CASE
                       WHEN excluded.intent_label != '' THEN excluded.intent_label
                       ELSE tracked_discussions.intent_label
                   END,
                   sentiment = CASE
                       WHEN excluded.sentiment != '' THEN excluded.sentiment
                       ELSE tracked_discussions.sentiment
                   END,
                   relevance_score = CASE
                       WHEN excluded.relevance_score > 0 THEN excluded.relevance_score
                       ELSE tracked_discussions.relevance_score
                   END,
                   is_breakout = CASE
                       WHEN excluded.is_breakout != 0 THEN excluded.is_breakout
                       ELSE tracked_discussions.is_breakout
                   END,
                   canonical_story_key = CASE
                       WHEN excluded.canonical_story_key != '' THEN excluded.canonical_story_key
                       ELSE tracked_discussions.canonical_story_key
                   END,
                   simhash = CASE
                       WHEN excluded.simhash != '' THEN excluded.simhash
                       ELSE tracked_discussions.simhash
                   END,
                   intent_summary = CASE
                       WHEN excluded.intent_summary != '' THEN excluded.intent_summary
                       ELSE tracked_discussions.intent_summary
                   END""",
            (
                project_id,
                hit["platform"],
                hit["detail_id"],
                hit["title"],
                hit["url"],
                intent_label,
                sentiment,
                relevance_score,
                is_breakout,
                canonical_story_key,
                simhash,
                intent_summary,
            ),
        )
        await db.commit()
        cursor = await db.execute(
            "SELECT id FROM tracked_discussions WHERE project_id = ? AND platform = ? AND detail_id = ?",
            (project_id, hit["platform"], hit["detail_id"]),
        )
        row = await cursor.fetchone()
        return row[0]
    finally:
        await db.close()


async def save_discussion_snapshot(
    discussion_id: int,
    raw_score: int,
    comments_count: int,
    engagement_score: int,
) -> int:
    """Save a discussion engagement snapshot. Returns snapshot id."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO discussion_snapshots
               (discussion_id, raw_score, comments_count, engagement_score)
               VALUES (?, ?, ?, ?)""",
            (discussion_id, raw_score, comments_count, engagement_score),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def get_tracked_discussions(project_id: int) -> list[dict]:
    """Return tracked discussions with latest snapshot for a project."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT td.id, td.platform, td.detail_id, td.title, td.url,
                      td.first_seen_at, td.last_checked_at,
                      ds.raw_score, ds.comments_count, ds.engagement_score,
                      td.intent_label, td.sentiment, td.relevance_score,
                      td.is_breakout, td.canonical_story_key, td.simhash,
                      td.intent_summary
               FROM tracked_discussions td
               LEFT JOIN discussion_snapshots ds ON ds.discussion_id = td.id
                 AND ds.id = (SELECT MAX(id) FROM discussion_snapshots WHERE discussion_id = td.id)
               WHERE td.project_id = ?
               ORDER BY ds.engagement_score DESC NULLS LAST""",
            (project_id,),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": r[0], "platform": r[1], "detail_id": r[2], "title": r[3],
                "url": r[4], "first_seen_at": r[5], "last_checked_at": r[6],
                "raw_score": r[7], "comments_count": r[8], "engagement_score": r[9],
                "intent_label": r[10] or "",
                "sentiment": r[11] or "",
                "relevance_score": float(r[12] or 0.0),
                "is_breakout": bool(r[13]),
                "canonical_story_key": r[14] or "",
                "simhash": r[15] or "",
                "intent_summary": r[16] or "",
            }
            for r in rows
        ]
    finally:
        await db.close()


async def list_buying_leads(
    project_id: int,
    min_relevance: float = 50,
    limit: int = 50,
    intent_labels: tuple[str, ...] | list[str] | None = None,
) -> list[dict]:
    """Return high-relevance tracked discussions (default intent_label='lead')."""
    labels = tuple(intent_labels) if intent_labels else ("lead",)
    placeholders = ", ".join("?" for _ in labels)
    db = await get_db()
    try:
        cursor = await db.execute(
            f"""SELECT td.id, td.platform, td.detail_id, td.title, td.url,
                       td.first_seen_at, td.last_checked_at,
                       ds.raw_score, ds.comments_count, ds.engagement_score,
                       td.intent_label, td.sentiment, td.relevance_score,
                       td.is_breakout, td.canonical_story_key, td.simhash,
                       td.intent_summary
                FROM tracked_discussions td
                LEFT JOIN discussion_snapshots ds ON ds.discussion_id = td.id
                  AND ds.id = (SELECT MAX(id) FROM discussion_snapshots WHERE discussion_id = td.id)
                WHERE td.project_id = ?
                  AND td.intent_label IN ({placeholders})
                  AND td.relevance_score >= ?
                ORDER BY td.relevance_score DESC, ds.engagement_score DESC NULLS LAST, td.last_checked_at DESC
                LIMIT ?""",
            (project_id, *labels, float(min_relevance), int(limit)),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": r[0], "platform": r[1], "detail_id": r[2], "title": r[3],
                "url": r[4], "first_seen_at": r[5], "last_checked_at": r[6],
                "raw_score": r[7], "comments_count": r[8], "engagement_score": r[9],
                "intent_label": r[10] or "",
                "sentiment": r[11] or "",
                "relevance_score": float(r[12] or 0.0),
                "is_breakout": bool(r[13]),
                "canonical_story_key": r[14] or "",
                "simhash": r[15] or "",
                "intent_summary": r[16] or "",
            }
            for r in rows
        ]
    finally:
        await db.close()


async def get_discussion_snapshots(discussion_id: int) -> list[dict]:
    """Return all snapshots for a discussion (time series)."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, checked_at, raw_score, comments_count, engagement_score
               FROM discussion_snapshots WHERE discussion_id = ? ORDER BY checked_at""",
            (discussion_id,),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": r[0], "checked_at": r[1], "raw_score": r[2],
                "comments_count": r[3], "engagement_score": r[4],
            }
            for r in rows
        ]
    finally:
        await db.close()
