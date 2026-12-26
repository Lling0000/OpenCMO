"""GitHub user discovery and outreach tools for the agent framework."""

from __future__ import annotations

import json
import logging

from agents import function_tool
from pydantic import StrictInt

from opencmo import llm, storage
from opencmo.services.github_service import enqueue_discovery, generate_outreach_batch, score_project_leads
from opencmo.tools.github_api import (
    fetch_followers,
    fetch_following,
    normalize_login,
)

logger = logging.getLogger(__name__)


async def _project(project_id: int) -> dict | None:
    if not 0 < project_id < 2**63:
        return None
    account_id = llm.get_current_account_id() or await storage.get_admin_account_id()
    return await storage.get_project(project_id, account_id=account_id)


@function_tool
async def discover_github_users(
    seed_username: str,
    source: str = "both",
    max_hops: StrictInt = 1,
    project_id: int = 0,
) -> str:
    """Discover GitHub users from a seed user's followers and following lists.

    Fetches the social graph, stores raw leads, and kicks off background
    enrichment. Use list_github_leads afterwards to browse the results.

    Args:
        seed_username: The GitHub username to start from (e.g. "helallao").
        source: Which list to fetch: "followers", "following", or "both".
        max_hops: Discovery depth — 1 = direct only, 2 = also explore top leads' networks.
        project_id: The project to associate leads with.
    """
    seed_username = normalize_login(seed_username)
    if (
        not seed_username or source not in ("both", "followers", "following")
        or type(max_hops) is not int or max_hops not in (1, 2)
    ):
        return json.dumps({"error": "Invalid GitHub discovery request"})
    if not await _project(project_id):
        return json.dumps({"error": "Project not found"})

    users = []
    try:
        if source in ("both", "followers"):
            users.extend(await fetch_followers(seed_username))
        if source in ("both", "following"):
            users.extend(await fetch_following(seed_username))
    except Exception:
        return json.dumps({"error": "GitHub discovery failed"})

    unique = {}
    for user in users:
        login = normalize_login(user.get("login"))
        if login and login != seed_username:
            unique[login] = {**user, "login": login, "source": source, "seed_username": seed_username}
    count = await storage.batch_upsert_github_leads(project_id, list(unique.values()))
    try:
        result = await enqueue_discovery(project_id, seed_username, source, max_hops, list(unique))
    except Exception:
        logger.warning("Could not enqueue GitHub enrichment")
        return json.dumps({"error": "Could not enqueue enrichment", "stored": count})

    return json.dumps(
        {
            "discovered": len(unique),
            "stored": count,
            "seed_username": seed_username,
            "source": source,
            "max_hops": max_hops,
            "task_id": result["task_id"],
            "note": "Enrichment is running in the background. Use list_github_leads to check results.",
        }
    )


@function_tool
async def list_github_leads_tool(
    project_id: int,
    min_score: float = 0,
    has_email: bool = False,
    language: str = "",
    location: str = "",
    limit: int = 50,
) -> str:
    """List discovered GitHub leads with optional filters.

    Args:
        project_id: The project to list leads for.
        min_score: Minimum outreach score (0-100).
        has_email: If true, only return leads with a public email.
        language: Filter by primary programming language.
        location: Filter by location substring.
        limit: Max results to return.
    """
    if not await _project(project_id):
        return json.dumps({"error": "Project not found"})
    if not 1 <= limit <= 500 or not 0 <= min_score <= 100:
        return json.dumps({"error": "Invalid lead filters"})
    leads = await storage.list_github_leads(
        project_id,
        min_score=min_score if min_score > 0 else None,
        has_email=has_email or None,
        language=language or None,
        location=location or None,
        enriched=True,
        limit=limit,
    )
    stats = await storage.get_github_lead_stats(project_id)

    # Summarize for the agent
    rows = []
    for lead in leads:
        rows.append(
            {
                "login": lead["login"],
                "name": lead["name"],
                "bio": lead["bio"][:100],
                "email": lead["email"],
                "twitter": lead["twitter_username"],
                "location": lead["location"],
                "languages": lead["top_languages"][:3],
                "stars": lead["total_stars"],
                "score": lead["outreach_score"],
                "status": lead["outreach_status"],
            }
        )

    return json.dumps({"stats": stats, "leads": rows, "showing": len(rows)})


@function_tool
async def score_github_leads(project_id: int) -> str:
    """Score all enriched GitHub leads for outreach priority.

    Uses product-aware scoring: tech stack match, keyword relevance,
    reachability (email/twitter/blog), and activity metrics.
    Leads without any contact info get score 0.

    Args:
        project_id: The project whose leads to score.
    """
    project = await _project(project_id)
    if not project:
        return json.dumps({"error": "Project not found"})
    return json.dumps(await score_project_leads(project))


@function_tool
async def generate_github_outreach(
    project_id: int,
    logins: str,
    channel: str = "email",
    tone: str = "friendly-professional",
) -> str:
    """Generate personalized outreach messages for selected GitHub leads.

    Messages are created as approval queue items for human review before sending.

    Args:
        project_id: The project context for the outreach.
        logins: Comma-separated GitHub usernames to generate outreach for.
        channel: Outreach channel: "email", "twitter_dm", or "github_issue".
        tone: Message tone: "friendly-professional", "casual-dev", or "technical".
    """
    login_list = [login.strip() for login in logins.split(",") if login.strip()]
    if not login_list:
        return json.dumps({"error": "No logins provided"})

    if not await _project(project_id):
        return json.dumps({"error": "Project not found"})
    if tone not in ("friendly-professional", "casual-dev", "technical"):
        return json.dumps({"error": "Invalid outreach tone"})
    result = await generate_outreach_batch(project_id, login_list, channel, tone)
    if not result["ok"]:
        return json.dumps(result)
    return json.dumps(
        {
            "generated": result["count"],
            "approvals": result["approvals"],
            "note": "Outreach messages created in the approval queue for human review.",
        }
    )
