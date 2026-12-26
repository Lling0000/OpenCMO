"""Executor for GitHub user discovery and enrichment tasks."""

from __future__ import annotations

import logging

from opencmo import storage
from opencmo.services.github_service import score_project_leads
from opencmo.storage.github import normalize_login
from opencmo.tools import github_api

logger = logging.getLogger(__name__)


async def run_github_enrich_executor(ctx) -> None:
    task = ctx.task
    payload = task["payload"]
    project_id = task["project_id"]
    if project_id != payload["project_id"]:
        raise ValueError("Invalid discovery project")
    seed = normalize_login(payload.get("seed_username"))
    if not seed:
        await ctx.fail({"message": "Invalid discovery seed"})
        return
    # Existing queued tasks may predate automatic creation of discovery runs.
    run = await storage.create_discovery_run(
        project_id, task["task_id"], seed, payload.get("source", "both"), payload.get("max_hops", 1),
    )
    progress = {"total_discovered": 0, "total_enriched": 0}
    try:
        result = await _discover(ctx, run, progress)
    except github_api.GitHubRateLimitError:
        # The API client has already applied bounded retries. Don't keep calling
        # the same exhausted resource for every remaining user in the batch.
        await storage.update_discovery_run(run["id"], **progress)
        await ctx.fail({"message": "GitHub API rate limit exceeded", "code": "github_rate_limit"})
        return
    except Exception as exc:
        message = "GitHub discovery failed"
        logger.warning("Discovery run %d failed (%s)", run["id"], type(exc).__name__)
        raise RuntimeError(message) from None

    await ctx.complete(result)


async def _discover(ctx, run: dict, progress: dict[str, int]) -> dict:
    project_id = run["project_id"]
    seed = normalize_login(run["seed_username"])
    source = run["source"]
    seen: set[str] = set()

    async def store_users(users: list[dict], origin: str) -> list[str]:
        batch = []
        for user in users:
            login = normalize_login(user.get("login"))
            if login and login != seed and login not in seen:
                seen.add(login)
                batch.append({**user, "login": login, "source": origin, "seed_username": seed})
        if batch:
            progress["total_discovered"] += await storage.batch_upsert_github_leads(project_id, batch)
        return [item["login"] for item in batch]

    async def enrich(logins: list[str]) -> list[dict]:
        profiles = []
        for login in logins:
            try:
                profiles.append(await github_api.enrich_user(login))
            except github_api.GitHubRateLimitError:
                if profiles:
                    progress["total_enriched"] += await storage.batch_update_enrichment(project_id, profiles)
                raise
            except Exception as exc:
                logger.warning("Failed to enrich %s (%s)", login, type(exc).__name__)
        if profiles:
            progress["total_enriched"] += await storage.batch_update_enrichment(project_id, profiles)
        return profiles

    await ctx.emit(phase="discover", status="running", summary=f"Discovering {source} for {seed}...")
    cached = ctx.task["payload"].get("discovered_logins")
    users = []
    if cached is not None:
        users = [{"login": login} for login in cached]
    else:
        if source in ("both", "followers"):
            users.extend(await github_api.fetch_followers(seed))
        if source in ("both", "following"):
            users.extend(await github_api.fetch_following(seed))
    direct = await store_users(users, source)
    await ctx.emit(phase="discover", status="completed", summary=f"Discovered {len(direct)} users from {seed}")

    ranked = []
    for i in range(0, len(direct), 20):
        await ctx.emit(phase="enrich", status="running", summary=f"Enriching {i + 1}-{min(i + 20, len(direct))} of {len(direct)}")
        profiles = await enrich(direct[i:i + 20])
        ranked.extend((p.get("followers", 0), p["login"]) for p in profiles)
    total = progress["total_enriched"]
    await ctx.emit(phase="enrich", status="completed", summary=f"Enriched {total} of {len(direct)} profiles")

    if run["max_hops"] == 2:
        await ctx.emit(phase="hop2", status="running", summary="Starting second-level discovery...")
        # Rank only this seed's direct connections, not unrelated project leads.
        for _, login in sorted(ranked, reverse=True)[:10]:
            try:
                followers = await github_api.fetch_followers(login, max_pages=1)
            except github_api.GitHubRateLimitError:
                raise
            except Exception as exc:
                logger.warning("Failed to fetch followers (%s)", type(exc).__name__)
                continue
            new = await store_users(followers, "hop2")
            await enrich(new[:10])
        extra = progress["total_enriched"] - total
        await ctx.emit(phase="hop2", status="completed", summary=f"Hop2: discovered {len(seen) - len(direct)}, enriched {extra}")

    await ctx.emit(phase="score", status="running", summary="Computing product-aware outreach scores...")
    project = await storage.get_project(project_id)
    if not project:
        raise ValueError("Project not found")
    scored = await score_project_leads(project)
    await ctx.emit(phase="score", status="completed", summary=f"Scored {scored['scored']} leads")
    return {
        **progress,
        "seed_username": seed, "max_hops": run["max_hops"],
    }
