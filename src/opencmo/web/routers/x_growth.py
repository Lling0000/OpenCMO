"""X Growth, Social Intelligence, Alerts & Content Calendar API router."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from opencmo import storage
from opencmo.services import x_campaign_service
from opencmo.storage import x_calendar
from opencmo.storage.brand_kit import calibrate_brand_voice
from opencmo.tools import performance_tracker, trend_research, x_api_client, x_checker
from opencmo.tools.community_providers import PROVIDER_REGISTRY
from opencmo.tools.social_intelligence import (
    VALID_INTENT_LABELS,
    classify_discussions_batch,
    detect_discussion_spike,
    validate_external_https_url,
)
from opencmo.web.auth import get_request_account_id

router = APIRouter(prefix="/api/v1")


async def _get_owned_project(project_id: int, request: Request) -> dict | None:
    account_id = await get_request_account_id(request)
    return await storage.get_project(project_id, account_id=account_id)


async def _safe_json_body(request: Request) -> dict[str, Any]:
    raw = await request.body()
    if not raw:
        return {}
    import json

    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise ValueError("JSON body must be an object")
    return parsed


def _mask_alert_rule(rule: dict[str, Any]) -> dict[str, Any]:
    secret = str(rule.get("secret") or "")
    masked = dict(rule)
    masked.pop("secret", None)
    masked["secret_configured"] = bool(secret)
    masked["secret_masked"] = "***" if secret else ""
    return masked


@router.get("/providers/status")
async def api_v1_providers_status():
    """Return community provider availability and masked X API rate-limit status."""
    providers = [
        {
            "name": p.name,
            "status": p.status,
            "is_enabled": bool(p.is_enabled),
            "capabilities": sorted(p.capabilities),
        }
        for p in PROVIDER_REGISTRY
    ]
    return JSONResponse({
        "providers": providers,
        "x_api": x_api_client.get_client_status(),
    })


@router.post("/projects/{project_id}/trends/discover")
async def api_v1_trends_discover(project_id: int, request: Request):
    """Run multi-platform trend discovery for a project topic."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    topic = str(body.get("topic") or project["brand_name"]).strip()
    if not topic:
        return JSONResponse({"error": "topic is required"}, status_code=400)

    try:
        time_window_days = max(1, min(int(body.get("time_window_days", 30)), 365))
    except (TypeError, ValueError):
        return JSONResponse({"error": "time_window_days must be an integer"}, status_code=400)

    platforms = str(body.get("platforms") or "all").strip() or "all"
    mode = str(body.get("mode") or "discovery").strip().lower()
    if mode not in {"discovery", "summary", "comparative"}:
        return JSONResponse({"error": "mode must be discovery, summary, or comparative"}, status_code=400)

    briefing = await trend_research._research_trend_impl(
        topic,
        time_window_days=time_window_days,
        platforms=platforms,
        mode=mode,
    )
    return JSONResponse({
        "ok": True,
        "project_id": project_id,
        "topic": topic,
        "time_window_days": time_window_days,
        "platforms": platforms,
        "mode": mode,
        "briefing": briefing,
    })


@router.get("/projects/{project_id}/x/volume")
async def api_v1_x_volume(
    project_id: int,
    request: Request,
    query: str = "",
    granularity: str = "day",
):
    """Fetch recent X post volume buckets for a project or custom query."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    clean_granularity = (granularity or "day").strip().lower()
    if clean_granularity not in {"minute", "hour", "day"}:
        return JSONResponse({"error": "granularity must be minute, hour, or day"}, status_code=400)

    search_query = (query or project["brand_name"]).strip()
    if not search_query:
        return JSONResponse({"error": "query is required"}, status_code=400)

    try:
        counts = await x_api_client.get_tweet_counts(search_query, granularity=clean_granularity)
    except x_api_client.XApiError as exc:
        return JSONResponse({
            "ok": False,
            "query": search_query,
            "granularity": clean_granularity,
            "error": exc.message,
            "error_code": exc.error_code,
            "buckets": [],
            "total_tweet_count": 0,
        })

    return JSONResponse({
        "ok": True,
        "query": search_query,
        "granularity": clean_granularity,
        "total_tweet_count": counts.total_tweet_count,
        "buckets": [
            {"start": b.start, "end": b.end, "tweet_count": b.tweet_count}
            for b in counts.buckets
        ],
    })


@router.get("/projects/{project_id}/community/leads")
async def api_v1_community_leads(
    project_id: int,
    request: Request,
    min_relevance: float = 50,
    limit: int = 50,
    intent_label: str | None = None,
):
    """List classified high-relevance community leads for a project."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    clamped_limit = max(1, min(int(limit), 200))
    labels: tuple[str, ...] | None = None
    if intent_label:
        requested = [lbl.strip().lower() for lbl in intent_label.split(",") if lbl.strip()]
        if requested == ["all"]:
            labels = tuple(lbl for lbl in VALID_INTENT_LABELS if lbl != "noise")
        else:
            invalid = [lbl for lbl in requested if lbl not in VALID_INTENT_LABELS]
            if invalid:
                return JSONResponse({"error": f"Invalid intent_label: {', '.join(invalid)}"}, status_code=400)
            labels = tuple(requested)

    leads = await storage.list_buying_leads(
        project_id,
        min_relevance=min_relevance,
        limit=clamped_limit,
        intent_labels=labels,
    )
    return JSONResponse({
        "project_id": project_id,
        "count": len(leads),
        "leads": leads,
    })


@router.post("/projects/{project_id}/community/classify")
async def api_v1_community_classify(project_id: int, request: Request):
    """Classify stored or provided community hits and persist intent metadata."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    raw_hits = body.get("hits")
    if raw_hits is None:
        hits: list[dict[str, Any]] = await storage.get_tracked_discussions(project_id)
    elif isinstance(raw_hits, list):
        hits = [h for h in raw_hits if isinstance(h, dict)]
    else:
        return JSONResponse({"error": "hits must be a list of objects"}, status_code=400)

    competitors = [c["name"] for c in await storage.list_competitors(project_id)]
    classifications = await classify_discussions_batch(
        hits,
        project["brand_name"],
        project["category"],
        competitors=competitors,
    )

    enriched_items: list[dict[str, Any]] = []
    for hit, cls_info in zip(hits, classifications):
        enriched = {
            **hit,
            "intent_label": cls_info["intent_label"],
            "sentiment": cls_info["sentiment"],
            "relevance_score": cls_info["relevance_score"],
            "intent_summary": cls_info["summary"],
        }
        if enriched.get("platform") and enriched.get("detail_id") and enriched.get("title") is not None:
            await storage.upsert_tracked_discussion(
                project_id,
                {
                    **enriched,
                    "url": str(enriched.get("url") or ""),
                    "title": str(enriched.get("title") or ""),
                },
            )
        enriched_items.append(enriched)

    spike = await detect_discussion_spike(project_id, enriched_items)
    return JSONResponse({
        "ok": True,
        "project_id": project_id,
        "classified_count": len(enriched_items),
        "items": enriched_items,
        "spike": spike,
    })


@router.get("/projects/{project_id}/alerts")
async def api_v1_alerts_list(project_id: int, request: Request):
    """List social alert rules and recent deliveries for a project."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    rules = [_mask_alert_rule(r) for r in await storage.list_alert_rules(project_id)]
    deliveries = await storage.list_alert_deliveries(project_id, limit=50)
    return JSONResponse({
        "project_id": project_id,
        "rules": rules,
        "deliveries": deliveries,
    })


@router.post("/projects/{project_id}/alerts")
async def api_v1_alerts_create(project_id: int, request: Request):
    """Create a social alert webhook rule after strict SSRF validation."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    name = str(body.get("name") or "").strip()
    if not name:
        return JSONResponse({"error": "name is required"}, status_code=400)

    webhook_url_raw = str(body.get("webhook_url") or "").strip()
    try:
        webhook_url = validate_external_https_url(webhook_url_raw)
    except ValueError as exc:
        return JSONResponse({"error": f"Invalid webhook_url: {exc}"}, status_code=400)

    channel_type = str(body.get("channel_type") or "webhook").strip().lower()
    if channel_type not in {"webhook", "slack", "discord"}:
        return JSONResponse({"error": "channel_type must be webhook, slack, or discord"}, status_code=400)

    raw_labels = body.get("labels", [])
    if not isinstance(raw_labels, list):
        return JSONResponse({"error": "labels must be a list of strings"}, status_code=400)

    try:
        min_relevance = max(0, min(int(body.get("min_relevance", 60)), 100))
        spike_multiplier = max(1.0, float(body.get("spike_multiplier", 2.0)))
    except (TypeError, ValueError):
        return JSONResponse({"error": "Invalid numeric threshold"}, status_code=400)

    rule = await storage.create_alert_rule(
        project_id,
        name=name,
        webhook_url=webhook_url,
        channel_type=channel_type,
        secret=str(body.get("secret") or ""),
        labels=[str(lbl) for lbl in raw_labels],
        min_relevance=min_relevance,
        spike_multiplier=spike_multiplier,
        enabled=bool(body.get("enabled", True)),
    )
    return JSONResponse(_mask_alert_rule(rule), status_code=201)


@router.delete("/projects/{project_id}/alerts/{rule_id}")
async def api_v1_alerts_delete(project_id: int, rule_id: int, request: Request):
    """Delete a project-scoped social alert rule."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    deleted = await storage.delete_alert_rule(project_id, rule_id)
    if not deleted:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"ok": True})


@router.post("/projects/{project_id}/brand-kit/calibrate")
async def api_v1_brand_kit_calibrate(project_id: int, request: Request):
    """Calibrate brand voice profile from sample X posts."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    raw_samples = body.get("sample_tweets")
    if not isinstance(raw_samples, list):
        return JSONResponse({"error": "sample_tweets must be a list of strings"}, status_code=400)
    samples = [str(item).strip() for item in raw_samples if str(item).strip()]
    if not samples:
        return JSONResponse({"error": "At least one non-empty sample tweet is required"}, status_code=400)

    notes = str(body.get("notes") or "").strip()
    kit = await calibrate_brand_voice(project_id, samples, notes=notes)
    return JSONResponse(kit)


@router.post("/tools/x-check")
async def api_v1_tools_x_check(request: Request):
    """Run deterministic X weighted-length, slop, bait, and thread checks."""
    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    raw_tweets = body.get("tweets")
    raw_text = body.get("text")
    hashtag_rule = str(body.get("hashtag_rule") or "0-1").strip() or "0-1"
    auto_fix = bool(body.get("auto_fix", False))
    try:
        limit = max(1, int(body.get("limit", x_checker.X_MAX_WEIGHT)))
    except (TypeError, ValueError):
        return JSONResponse({"error": "limit must be an integer"}, status_code=400)

    if isinstance(raw_tweets, list):
        tweets = [str(t) for t in raw_tweets]
        if not tweets:
            return JSONResponse({"error": "tweets list cannot be empty"}, status_code=400)
        fixed_tweets = [x_checker.auto_fix_mechanical(t) for t in tweets] if auto_fix else None
        target: str | list[str] = fixed_tweets if fixed_tweets is not None else tweets
        lint_res = x_checker.lint_x_draft(target, hashtag_rule=hashtag_rule, limit=limit)
        payload: dict[str, Any] = {**lint_res, "lint": lint_res}
        if fixed_tweets is not None:
            payload["fixed_tweets"] = fixed_tweets
        return JSONResponse(payload)

    if raw_text is None:
        return JSONResponse({"error": "text or tweets is required"}, status_code=400)

    text_str = str(raw_text)
    if not text_str.strip():
        return JSONResponse({"error": "text cannot be empty"}, status_code=400)

    fixed_text = x_checker.auto_fix_mechanical(text_str) if auto_fix else None
    target_text = fixed_text if fixed_text is not None else text_str
    lint_res = x_checker.lint_x_draft(target_text, hashtag_rule=hashtag_rule, limit=limit)
    payload = {**lint_res, "lint": lint_res}
    if fixed_text is not None:
        payload["fixed_text"] = fixed_text
    return JSONResponse(payload)


@router.get("/projects/{project_id}/x/calendar")
async def api_v1_x_calendar_list(
    project_id: int,
    request: Request,
    status: str | None = None,
    channel: str | None = None,
    limit: int = 100,
):
    """List scheduled X content calendar items for a project."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    items = await x_calendar.list_calendar_items(
        project_id,
        status=status,
        channel=channel,
        limit=max(1, min(int(limit), 200)),
    )
    return JSONResponse({
        "project_id": project_id,
        "count": len(items),
        "items": items,
    })


@router.post("/projects/{project_id}/x/calendar/generate")
async def api_v1_x_calendar_generate(project_id: int, request: Request):
    """Generate a 7-14 day X viral campaign and persist scheduled calendar items."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await _safe_json_body(request)
    except Exception:
        return JSONResponse({"error": "Invalid JSON body"}, status_code=400)

    topic = str(body.get("topic") or "").strip()
    try:
        horizon_days = max(1, min(int(body.get("horizon_days", 7)), 14))
    except (TypeError, ValueError):
        return JSONResponse({"error": "horizon_days must be an integer"}, status_code=400)

    audience_archetype = str(body.get("audience_archetype") or "founders").strip() or "founders"
    goal = str(body.get("goal") or "audience").strip() or "audience"

    result = await x_campaign_service.generate_x_viral_campaign(
        project_id,
        topic=topic,
        horizon_days=horizon_days,
        audience_archetype=audience_archetype,
        goal=goal,
    )
    return JSONResponse(result, status_code=201)


@router.post("/projects/{project_id}/x/calendar/{item_id}/queue")
async def api_v1_x_calendar_queue(project_id: int, item_id: int, request: Request):
    """Convert a project-scoped calendar item into a pending human approval."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        queued = await x_campaign_service.queue_calendar_item_to_approval(project_id, item_id)
    except ValueError as exc:
        return JSONResponse({"error": str(exc)}, status_code=400)

    if not queued:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"ok": True, **queued})


@router.get("/projects/{project_id}/performance/x-audit")
async def api_v1_performance_x_audit(project_id: int, request: Request):
    """Return X/Twitter performance audit ratios, rankings, and small-sample directives."""
    project = await _get_owned_project(project_id, request)
    if not project:
        return JSONResponse({"error": "Not found"}, status_code=404)

    audit = await performance_tracker.audit_x_performance(project_id)
    return JSONResponse(audit)
