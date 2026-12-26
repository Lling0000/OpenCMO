"""GitHub leads API router."""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field

from opencmo import storage
from opencmo.services import github_service
from opencmo.storage.github import normalize_login
from opencmo.web.routers.projects import _require_project

router = APIRouter(prefix="/api/v1", dependencies=[Depends(_require_project)])


def _login(value: str) -> str:
    normalized = normalize_login(value)
    if not normalized:
        raise ValueError("Invalid GitHub username")
    return normalized


Login = Annotated[str, AfterValidator(_login)]
Status = Literal["not_contacted", "draft_pending", "contacted", "replied", "opted_out"]
Channel = Literal["email", "twitter_dm", "github_issue"]


class DiscoveryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    seed_username: Login
    source: Literal["both", "followers", "following"] = "both"
    max_hops: int = Field(default=1, ge=1, le=2, strict=True)


class OutreachUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Status
    channel: Channel | Literal[""] = ""
    note: str = Field(default="", max_length=4000)


class OutreachRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    logins: list[Login] = Field(min_length=1, max_length=100)
    channel: Channel = "email"


@router.get("/projects/{project_id}/github-leads")
async def api_v1_github_leads(
    project_id: int,
    status: Status | None = None,
    min_score: Annotated[float | None, Query(ge=0, le=100)] = None,
    has_email: bool | None = None,
    has_twitter: bool | None = None,
    language: Annotated[str | None, Query(max_length=100)] = None,
    location: Annotated[str | None, Query(max_length=200)] = None,
    enriched: bool | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
    offset: Annotated[int, Query(ge=0, le=2**63 - 1)] = 0,
):
    filters = {
        "status": status,
        "min_score": min_score,
        "has_email": has_email,
        "has_twitter": has_twitter,
        "language": language,
        "location": location,
        "enriched": enriched,
    }
    leads = await storage.list_github_leads(project_id, **filters, limit=limit, offset=offset)
    total = await storage.count_github_leads(project_id, **filters)
    return JSONResponse({"leads": leads, "total": total})


@router.get("/projects/{project_id}/github-leads/stats")
async def api_v1_github_lead_stats(project_id: int):
    return JSONResponse(await storage.get_github_lead_stats(project_id))


@router.post("/projects/{project_id}/github-discover")
async def api_v1_github_discover(project_id: int, body: DiscoveryRequest):
    try:
        result = await github_service.enqueue_discovery(project_id, body.seed_username, body.source, body.max_hops)
    except Exception:
        raise HTTPException(503, "GitHub discovery unavailable") from None
    return JSONResponse(result, status_code=202)


@router.get("/projects/{project_id}/github-discovery-runs")
async def api_v1_github_runs(project_id: int):
    runs = await storage.list_discovery_runs(project_id)
    return JSONResponse(runs)


@router.patch("/projects/{project_id}/github-leads/{login}/status")
async def api_v1_update_lead_status(project_id: int, login: Login, body: OutreachUpdate):
    ok = await storage.update_lead_outreach(project_id, login, **body.model_dump(exclude_unset=True))
    if not ok:
        return JSONResponse({"error": "Lead not found"}, status_code=404)
    return JSONResponse({"ok": True})


@router.post("/projects/{project_id}/github-leads/generate-outreach")
async def api_v1_generate_outreach(project_id: int, body: OutreachRequest):
    try:
        result = await github_service.generate_outreach_batch(project_id, body.logins, body.channel)
    except Exception:
        raise HTTPException(503, "GitHub outreach unavailable") from None
    if not result.get("ok"):
        raise HTTPException(400, "Could not generate outreach")
    return JSONResponse(result)


@router.post("/projects/{project_id}/github-leads/score")
async def api_v1_score_leads(project: dict = Depends(_require_project)):
    return JSONResponse(await github_service.score_project_leads(project))


@router.delete("/projects/{project_id}/github-leads")
async def api_v1_delete_leads(project_id: int):
    deleted = await storage.delete_github_leads(project_id)
    return JSONResponse({"ok": True, "deleted": deleted})
