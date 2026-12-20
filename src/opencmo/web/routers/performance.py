"""Performance API router."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from opencmo import storage
from opencmo.tools.performance_tracker import (
    add_manual_tracking,
    audit_x_performance,
    collect_approval_metrics,
    delete_manual_tracking,
    get_manual_tracking,
    get_project_performance,
    list_manual_tracking,
)
from opencmo.web.auth import get_request_account_id

router = APIRouter(prefix="/api/v1")


@router.get("/projects/{project_id}/performance")
async def api_v1_performance(project_id: int, request: Request):
    """Get all published content performance for a project."""
    account_id = await get_request_account_id(request)
    project = await storage.get_project(project_id, account_id=account_id)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    approvals = await get_project_performance(project_id)
    manual = await list_manual_tracking(project_id)
    x_audit = await audit_x_performance(project_id)

    # Compute summary stats
    total_likes = 0
    total_comments = 0
    total_retweets = 0
    total_bookmarks = 0
    total_quotes = 0
    total_impressions = 0
    for item in approvals:
        m = item.get("post_metrics") or {}
        total_likes += m.get("score", 0) + m.get("like_count", 0)
        total_comments += m.get("num_comments", 0) + m.get("reply_count", 0)
        total_retweets += m.get("retweet_count", 0)
        total_bookmarks += m.get("bookmark_count", 0)
        total_quotes += m.get("quote_count", 0)
        total_impressions += m.get("impression_count", 0)

    return JSONResponse({
        "summary": {
            "total_published": len(approvals),
            "total_likes": total_likes,
            "total_comments": total_comments,
            "total_retweets": total_retweets,
            "total_bookmarks": total_bookmarks,
            "total_quotes": total_quotes,
            "total_impressions": total_impressions,
        },
        "x_audit": x_audit,
        "approvals": approvals,
        "manual": manual,
    })


@router.post("/approvals/{approval_id}/refresh-metrics")
async def api_v1_refresh_metrics(approval_id: int, request: Request):
    """Manually trigger metrics refresh for a published approval."""
    account_id = await get_request_account_id(request)
    if not await storage.get_approval(approval_id, account_id=account_id):
        return JSONResponse({"error": "Not found"}, status_code=404)
    metrics = await collect_approval_metrics(approval_id)
    if metrics is None:
        return JSONResponse({"error": "Could not fetch metrics"}, status_code=400)
    return JSONResponse({"ok": True, "metrics": metrics})


@router.post("/projects/{project_id}/manual-tracking")
async def api_v1_add_manual_tracking(project_id: int, request: Request):
    """Add a manually tracked external URL."""
    project = await storage.get_project(project_id)
    if not project:
        return JSONResponse({"error": "Project not found"}, status_code=404)
    body = await request.json()
    url = str(body.get("url", "")).strip()
    if not url:
        return JSONResponse({"error": "url is required"}, status_code=400)
    tracking_id = await add_manual_tracking(
        project_id,
        platform=str(body.get("platform", "other")).strip(),
        url=url,
        title=str(body.get("title", "")).strip(),
        notes=str(body.get("notes", "")).strip(),
    )
    return JSONResponse({"ok": True, "id": tracking_id}, status_code=201)


@router.delete("/manual-tracking/{tracking_id}")
async def api_v1_delete_manual_tracking(tracking_id: int, request: Request):
    """Delete a manually tracked item."""
    account_id = await get_request_account_id(request)
    tracking = await get_manual_tracking(tracking_id)
    if not tracking or not await storage.get_project(tracking["project_id"], account_id=account_id):
        return JSONResponse({"error": "Not found"}, status_code=404)
    ok = await delete_manual_tracking(tracking_id)
    if not ok:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"ok": True})
