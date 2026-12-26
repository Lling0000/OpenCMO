"""GitHub leads storage — discovery runs and lead management."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from contextlib import asynccontextmanager

from opencmo.storage._db import get_db


def normalize_login(value: object) -> str:
    if not isinstance(value, str):
        return ""
    value = value.strip()
    if not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?", value) or "--" in value:
        return ""
    return value.lower()


def _read_list(value, item_type: type) -> list:
    try:
        items = json.loads(value)
    except (ValueError, TypeError, RecursionError):
        return []
    return [item for item in items if isinstance(item, item_type)] if isinstance(items, list) else []


@asynccontextmanager
async def _transaction():
    db = await get_db()
    try:
        # Serialize lookup and write even with the legacy case-sensitive unique key.
        await db.execute("BEGIN IMMEDIATE")
        yield db
        await db.commit()
    except BaseException:
        await db.rollback()
        raise
    finally:
        await db.close()


def _lead_row_to_dict(row) -> dict:
    return {
        "id": row[0],
        "project_id": row[1],
        "login": row[2],
        "github_id": row[3],
        "name": row[4],
        "bio": row[5],
        "company": row[6],
        "location": row[7],
        "email": row[8],
        "blog": row[9],
        "twitter_username": row[10],
        "hireable": bool(row[11]) if row[11] is not None else None,
        "followers": row[12],
        "following": row[13],
        "public_repos": row[14],
        "created_at_gh": row[15],
        "top_languages": _read_list(row[16], str),
        "total_stars": row[17],
        "top_repos": _read_list(row[18], dict),
        "source": row[19],
        "seed_username": row[20],
        "outreach_score": row[21],
        "outreach_status": row[22],
        "outreach_channel": row[23],
        "outreach_note": row[24],
        "enriched": bool(row[25]),
        "created_at": row[26],
        "updated_at": row[27],
    }


_LEAD_COLUMNS = (
    "id, project_id, login, github_id, name, bio, company, location, email, blog,"
    " twitter_username, hireable, followers, following, public_repos, created_at_gh,"
    " top_languages, total_stars, top_repos_json, source, seed_username,"
    " outreach_score, outreach_status, outreach_channel, outreach_note,"
    " enriched, created_at, updated_at"
)


# ---------------------------------------------------------------------------
# Lead CRUD
# ---------------------------------------------------------------------------


def _valid_score(score: object) -> bool:
    return type(score) in (int, float) and 0 <= score <= 100


def _profile_fields(lead: dict) -> dict:
    fields = {}
    for key in ("name", "bio", "company", "location", "email", "blog", "twitter_username", "created_at_gh"):
        value = lead.get(key)
        if isinstance(value, str) and (value.strip() or lead.get("enriched")):
            fields[key] = value.strip()
    created = lead.get("created_at")
    if "created_at_gh" not in lead and isinstance(created, str) and (created.strip() or lead.get("enriched")):
        fields["created_at_gh"] = created.strip()
    if lead.get("hireable") is not None:
        fields["hireable"] = int(bool(lead["hireable"]))
    for key in ("followers", "following", "public_repos", "total_stars"):
        value = lead.get(key)
        if type(value) is int and 0 <= value < 2**63:
            fields[key] = value
    for key, column in (("top_languages", "top_languages"), ("top_repos", "top_repos_json")):
        if isinstance(lead.get(key), list) and (lead[key] or lead.get("enriched")):
            fields[column] = json.dumps(lead[key], ensure_ascii=False, allow_nan=False)
    if lead.get("enriched"):
        fields["enriched"] = 1
    if lead.get("outreach_score") is not None:
        score = lead["outreach_score"]
        if not _valid_score(score):
            raise ValueError("Invalid outreach score")
        fields["outreach_score"] = score
    return fields


def _github_id(lead: dict) -> int | None:
    value = lead.get("github_id", lead.get("id"))
    return value if type(value) is int and 0 < value < 2**63 else None


async def _upsert(db, project_id: int, login: str, lead: dict, *, raw: bool) -> None:
    # Only supplied, allowlisted fields may overwrite an existing profile.
    fields = {} if raw else _profile_fields(lead)
    if (github_id := _github_id(lead)) is not None:
        fields["github_id"] = github_id
    updates = [f"{key} = excluded.{key}" for key in fields]
    for key in ("source", "seed_username"):
        fields[key] = lead.get(key) or ""
        updates.append(f"{key} = COALESCE(NULLIF({key}, ''), excluded.{key})")
    await db.execute(
        f"""INSERT INTO github_leads (project_id, login, {", ".join(fields)})
            VALUES (?, COALESCE((SELECT login FROM github_leads
                      WHERE project_id = ? AND login = ? COLLATE NOCASE LIMIT 1), ?),
                    {", ".join("?" for _ in fields)})
            ON CONFLICT(project_id, login) DO UPDATE SET
                {", ".join(updates)}, updated_at = datetime('now')""",
        (project_id, project_id, login, login, *fields.values()),
    )


async def upsert_github_lead(project_id: int, lead_data: dict) -> dict:
    login = normalize_login(lead_data.get("login"))
    if not login:
        raise ValueError("Invalid GitHub username")
    async with _transaction() as db:
        await _upsert(db, project_id, login, lead_data, raw=False)
        cursor = await db.execute(
            f"SELECT {_LEAD_COLUMNS} FROM github_leads WHERE project_id = ? AND login = ? COLLATE NOCASE",
            (project_id, login.strip()),
        )
        return _lead_row_to_dict(await cursor.fetchone())


def _unique_leads(leads: list[dict]) -> dict[str, dict]:
    result = {}
    for lead in leads:
        if isinstance(lead, dict) and (login := normalize_login(lead.get("login"))):
            merged = result.setdefault(login, {})
            for key, value in lead.items():
                if value is None:
                    continue
                if not lead.get("enriched") and (
                    (isinstance(value, str) and not value.strip()) or (isinstance(value, list) and not value)
                ):
                    continue
                merged[key] = value
    return result


async def batch_upsert_github_leads(project_id: int, leads: list[dict]) -> int:
    """Return the number of distinct valid leads written in this transaction."""
    unique = _unique_leads(leads)
    async with _transaction() as db:
        for login, lead in unique.items():
            await _upsert(db, project_id, login, lead, raw=True)
    return len(unique)


async def get_github_lead(project_id: int, login: str) -> dict | None:
    """Return a single GitHub lead."""
    db = await get_db()
    try:
        cursor = await db.execute(
            f"SELECT {_LEAD_COLUMNS} FROM github_leads WHERE project_id = ? AND login = ? COLLATE NOCASE",
            (project_id, login.strip()),
        )
        row = await cursor.fetchone()
        return _lead_row_to_dict(row) if row else None
    finally:
        await db.close()


def _lead_filters(
    project_id: int,
    *,
    status: str | None = None,
    min_score: float | None = None,
    has_email: bool | None = None,
    has_twitter: bool | None = None,
    language: str | None = None,
    location: str | None = None,
    enriched: bool | None = None,
) -> tuple[str, list]:
    conditions = ["project_id = ?"]
    params: list = [project_id]

    if status:
        conditions.append("outreach_status = ?")
        params.append(status)
    if min_score is not None:
        conditions.append("outreach_score >= ?")
        params.append(min_score)
    if has_email is not None:
        conditions.append("email != ''" if has_email else "email = ''")
    if has_twitter is not None:
        conditions.append("twitter_username != ''" if has_twitter else "twitter_username = ''")
    if language:
        conditions.append("instr(lower(top_languages), lower(?)) > 0")
        params.append(language)
    if location:
        conditions.append("instr(lower(location), lower(?)) > 0")
        params.append(location)
    if enriched is not None:
        conditions.append("enriched = ?")
        params.append(1 if enriched else 0)

    where = " AND ".join(conditions)
    return where, params


async def list_github_leads(
    project_id: int,
    *,
    status: str | None = None,
    min_score: float | None = None,
    has_email: bool | None = None,
    has_twitter: bool | None = None,
    language: str | None = None,
    location: str | None = None,
    enriched: bool | None = None,
    limit: int = 200,
    offset: int = 0,
) -> list[dict]:
    """List GitHub leads with optional filters, highest score first."""
    where, params = _lead_filters(
        project_id,
        status=status,
        min_score=min_score,
        has_email=has_email,
        has_twitter=has_twitter,
        language=language,
        location=location,
        enriched=enriched,
    )
    params.extend([max(0, min(limit, 5000)), max(0, min(offset, 2**63 - 1))])
    db = await get_db()
    try:
        cursor = await db.execute(
            f"SELECT {_LEAD_COLUMNS} FROM github_leads WHERE {where}"
            " ORDER BY outreach_score DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
            params,
        )
        rows = await cursor.fetchall()
        return [_lead_row_to_dict(r) for r in rows]
    finally:
        await db.close()


async def count_github_leads(
    project_id: int,
    *,
    status: str | None = None,
    min_score: float | None = None,
    has_email: bool | None = None,
    has_twitter: bool | None = None,
    language: str | None = None,
    location: str | None = None,
    enriched: bool | None = None,
) -> int:
    where, params = _lead_filters(
        project_id,
        status=status,
        min_score=min_score,
        has_email=has_email,
        has_twitter=has_twitter,
        language=language,
        location=location,
        enriched=enriched,
    )
    db = await get_db()
    try:
        cursor = await db.execute(
            f"SELECT COUNT(*) FROM github_leads WHERE {where}",
            params,
        )
        row = await cursor.fetchone()
        return row[0] if row else 0
    finally:
        await db.close()


async def update_lead_outreach(
    project_id: int,
    login: str,
    status: str,
    channel: str | None = None,
    note: str | None = None,
) -> bool:
    """Update a lead's outreach status."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """UPDATE github_leads
               SET outreach_status = ?, outreach_channel = COALESCE(?, outreach_channel),
                   outreach_note = COALESCE(?, outreach_note),
                   updated_at = datetime('now')
               WHERE project_id = ? AND login = ? COLLATE NOCASE""",
            (status, channel, note, project_id, login.strip()),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def update_lead_score(project_id: int, login: str, score: float) -> bool:
    """Update a lead's outreach score."""
    if not _valid_score(score):
        raise ValueError("Invalid outreach score")
    db = await get_db()
    try:
        cursor = await db.execute(
            "UPDATE github_leads SET outreach_score = ?, updated_at = datetime('now') WHERE project_id = ? AND login = ? COLLATE NOCASE",
            (score, project_id, login.strip()),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def batch_update_enrichment(project_id: int, enriched_leads: list[dict]) -> int:
    """Write profile updates and optional scores together, counting only matching leads."""
    count = 0
    async with _transaction() as db:
        for login, lead in _unique_leads(enriched_leads).items():
            fields = _profile_fields(lead)
            fields["enriched"] = 1
            if (github_id := _github_id(lead)) is not None:
                fields["github_id"] = github_id
            updates = ", ".join(f"{key} = ?" for key in fields)
            cursor = await db.execute(
                f"UPDATE github_leads SET {updates}, updated_at = datetime('now') "
                "WHERE project_id = ? AND login = ? COLLATE NOCASE",
                (*fields.values(), project_id, login),
            )
            count += cursor.rowcount
    return count


async def get_unenriched_leads(project_id: int, limit: int = 50) -> list[dict]:
    """Fetch leads that haven't been enriched yet."""
    db = await get_db()
    try:
        cursor = await db.execute(
            f"SELECT {_LEAD_COLUMNS} FROM github_leads WHERE project_id = ? AND enriched = 0 ORDER BY id LIMIT ?",
            (project_id, max(0, min(limit, 5000))),
        )
        rows = await cursor.fetchall()
        return [_lead_row_to_dict(r) for r in rows]
    finally:
        await db.close()


async def delete_github_leads(project_id: int) -> int:
    """Delete all leads for a project."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "DELETE FROM github_leads WHERE project_id = ?",
            (project_id,),
        )
        await db.commit()
        return cursor.rowcount
    finally:
        await db.close()


# ---------------------------------------------------------------------------
# Discovery runs
# ---------------------------------------------------------------------------


def _run_row_to_dict(row) -> dict:
    return {
        "id": row[0],
        "project_id": row[1],
        "task_id": row[2],
        "seed_username": row[3],
        "source": row[4],
        "max_hops": row[5],
        "total_discovered": row[6],
        "total_enriched": row[7],
        "status": row[8],
        "error": row[9],
        "created_at": row[10],
        "completed_at": row[11],
    }


_RUN_COLUMNS = (
    "id, project_id, task_id, seed_username, source, max_hops,"
    " total_discovered, total_enriched, status, error, created_at, completed_at"
)


async def create_discovery_run(
    project_id: int,
    task_id: str,
    seed_username: str,
    source: str = "both",
    max_hops: int = 1,
) -> dict:
    """Create a new discovery run record."""
    async with _transaction() as db:
        if task_id:
            cursor = await db.execute(
                f"SELECT {_RUN_COLUMNS} FROM github_discovery_runs WHERE project_id = ? AND task_id = ? LIMIT 1",
                (project_id, task_id),
            )
            if row := await cursor.fetchone():
                return _run_row_to_dict(row)
        cursor = await db.execute(
            """INSERT INTO github_discovery_runs
                   (project_id, task_id, seed_username, source, max_hops)
               VALUES (?, ?, ?, ?, ?)""",
            (project_id, task_id, seed_username, source, max_hops),
        )
        cursor = await db.execute(
            f"SELECT {_RUN_COLUMNS} FROM github_discovery_runs WHERE id = ?",
            (cursor.lastrowid,),
        )
        return _run_row_to_dict(await cursor.fetchone())


async def update_discovery_run(run_id: int, **fields) -> bool:
    """Update fields on a discovery run."""
    if not fields:
        return False
    allowed = {
        "total_discovered",
        "total_enriched",
        "status",
        "error",
        "completed_at",
    }
    updates = []
    params: list = []
    for key, val in fields.items():
        if key == "completed_at" and val == "datetime('now')":
            updates.append("completed_at = datetime('now')")
        elif key in allowed:
            updates.append(f"{key} = ?")
            params.append(val)
    if not updates:
        return False
    params.append(run_id)
    db = await get_db()
    try:
        cursor = await db.execute(
            f"UPDATE github_discovery_runs SET {', '.join(updates)} WHERE id = ?",
            params,
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


async def list_discovery_runs(project_id: int, limit: int = 20) -> list[dict]:
    """List discovery runs for a project, newest first."""
    db = await get_db()
    try:
        cursor = await db.execute(
            f"SELECT {_RUN_COLUMNS} FROM github_discovery_runs WHERE project_id = ? ORDER BY created_at DESC, id DESC LIMIT ?",
            (project_id, max(0, min(limit, 5000))),
        )
        rows = await cursor.fetchall()
        return [_run_row_to_dict(r) for r in rows]
    finally:
        await db.close()


async def get_github_lead_stats(project_id: int) -> dict:
    """Return aggregated stats for the GitHub leads of a project."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT
                   COUNT(*) AS total,
                   SUM(CASE WHEN enriched = 1 THEN 1 ELSE 0 END) AS enriched_count,
                   SUM(CASE WHEN email != '' THEN 1 ELSE 0 END) AS has_email,
                   SUM(CASE WHEN twitter_username != '' THEN 1 ELSE 0 END) AS has_twitter,
                   ROUND(AVG(CASE WHEN enriched = 1 THEN outreach_score END), 1) AS avg_score
               FROM github_leads WHERE project_id = ?""",
            (project_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return {"total": 0, "enriched": 0, "has_email": 0, "has_twitter": 0, "avg_score": 0}
        return {
            "total": row[0] or 0,
            "enriched": row[1] or 0,
            "has_email": row[2] or 0,
            "has_twitter": row[3] or 0,
            "avg_score": row[4] or 0,
        }
    finally:
        await db.close()


async def score_enriched_leads(project_id: int, score_lead: Callable[[dict], float]) -> int:
    """Score a consistent snapshot in bounded batches, independent of score order."""
    count = last_id = 0
    async with _transaction() as db:
        while True:
            cursor = await db.execute(
                f"SELECT {_LEAD_COLUMNS} FROM github_leads "
                "WHERE project_id = ? AND enriched = 1 AND id > ? ORDER BY id LIMIT 500",
                (project_id, last_id),
            )
            rows = await cursor.fetchall()
            if not rows:
                break
            scores = [(score_lead(_lead_row_to_dict(row)), row[0]) for row in rows]
            if any(not _valid_score(score) for score, _ in scores):
                raise ValueError("Invalid outreach score")
            await db.executemany(
                "UPDATE github_leads SET outreach_score = ?, updated_at = datetime('now') WHERE id = ?",
                scores,
            )
            last_id = rows[-1][0]
            count += len(rows)
    return count


async def create_outreach_draft(lead: dict, channel: str, message: str) -> int | None:
    """Recheck the selected recipient after generation and queue the draft atomically."""
    project_id, login = lead["project_id"], lead["login"]
    async with _transaction() as db:
        cursor = await db.execute(
            """UPDATE github_leads SET outreach_status = 'draft_pending',
                   outreach_channel = ?, updated_at = datetime('now')
               WHERE id = ? AND project_id = ? AND login = ?
                 AND outreach_status = ? AND outreach_status NOT IN ('draft_pending', 'opted_out')
                 AND email = ? AND twitter_username = ?""",
            (channel, lead["id"], project_id, login, lead["outreach_status"], lead["email"], lead["twitter_username"]),
        )
        if not cursor.rowcount:
            return None
        payload = {
            "login": login,
            "channel": channel,
            "recipient_email": lead["email"],
            "recipient_twitter": lead["twitter_username"],
        }
        preview = {"recipient": f"@{login}", "name": lead["name"], "channel": channel}
        cursor = await db.execute(
            """INSERT INTO approvals (
                   project_id, channel, approval_type, title, target_label, target_url,
                   agent_name, content, payload_json, preview_json
               ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                project_id,
                f"github_{channel}",
                f"github_outreach_{channel}",
                f"GitHub outreach to {lead['name'] or login}",
                f"@{login}",
                f"https://github.com/{login}",
                "GitHub Outreach Expert",
                message,
                json.dumps(payload),
                json.dumps(preview),
            ),
        )
        return cursor.lastrowid
