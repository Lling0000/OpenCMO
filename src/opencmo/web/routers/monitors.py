"""Monitors API router."""

from __future__ import annotations

import ipaddress
import os
import re
from urllib.parse import urlparse, urlunparse

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from opencmo import storage
from opencmo.scheduler import is_valid_cron
from opencmo.tools.public_fetch import is_public_host
from opencmo.web.auth import get_request_account_id, get_request_user_id

router = APIRouter(prefix="/api/v1")

_DNS_LABEL_RE = re.compile(r"^[A-Za-z0-9-]+$")


def _normalize_locale(value: str | None) -> str:
    locale = (value or "en").strip().lower()
    if locale.startswith("zh"):
        return "zh"
    if locale.startswith("ja"):
        return "ja"
    if locale.startswith("ko"):
        return "ko"
    if locale.startswith("es"):
        return "es"
    return "en"


def _is_valid_hostname(hostname: str) -> bool:
    if not hostname.isascii() or "%" in hostname:
        return False
    if os.environ.get("OPENCMO_ALLOW_LOOPBACK_MONITORS") == "1":
        if hostname in {"localhost", "::1"}:
            return True
        try:
            if ipaddress.IPv4Address(hostname).is_loopback:
                return True
        except ValueError:
            pass
    if not is_public_host(hostname):
        return False
    if ":" in hostname:
        return True  # IPv6 was validated by is_public_host.
    if "." not in hostname:
        return False
    labels = hostname.split(".")
    return all(
        label
        and len(label) <= 63
        and _DNS_LABEL_RE.fullmatch(label)
        and not label.startswith("-")
        and not label.endswith("-")
        for label in labels
    )


def _normalize_monitor_url(raw_url: str) -> tuple[str, str]:
    if not isinstance(raw_url, str) or len(raw_url) > 8192:
        return "", "invalid_url"
    value = raw_url.strip()
    if not value:
        return "", "url_required"
    if not value.isprintable() or "\\" in value or any(char.isspace() for char in value):
        return "", "invalid_url"
    if "://" not in value:
        value = f"https://{value}"

    try:
        parsed = urlparse(value)
        scheme = parsed.scheme.lower()
        hostname = parsed.hostname or ""
        port = parsed.port
    except ValueError:
        return "", "invalid_url"
    if parsed.username is not None or parsed.netloc.endswith(":"):
        return "", "invalid_url"
    if port is not None and not 1 <= port <= 65535:
        return "", "invalid_url"
    if scheme not in {"http", "https"} or not hostname or not _is_valid_hostname(hostname.lower()):
        return "", "invalid_url"

    netloc = f"[{hostname}]" if ":" in hostname else hostname
    if port is not None:
        netloc += f":{port}"
    if netloc.lower() != parsed.netloc.lower():
        return "", "invalid_url"
    return urlunparse(parsed._replace(scheme=scheme, netloc=netloc)), ""


async def _enqueue_scan_task(
    *,
    monitor_id: int,
    project_id: int,
    job_type: str,
    job_id: int,
    analyze_url: str | None = None,
    locale: str = "en",
) -> dict:
    from opencmo.background import service as bg_service

    payload = {
        "monitor_id": monitor_id,
        "project_id": project_id,
        "job_type": job_type,
        "job_id": job_id,
        "locale": locale,
    }
    if analyze_url:
        payload["analyze_url"] = analyze_url

    return await bg_service.enqueue_task(
        kind="scan",
        project_id=project_id,
        payload=payload,
        dedupe_key=f"scan:monitor:{monitor_id}",
    )


def _pending_scan_response(task: dict) -> dict:
    payload = task["payload"]
    return {
        "task_id": task["task_id"],
        "monitor_id": payload["monitor_id"],
        "project_id": task["project_id"],
        "job_type": payload["job_type"],
        "status": "pending",
        "created_at": task["created_at"],
        "completed_at": task["completed_at"],
        "error": None,
        "progress": [],
        "run_id": None,
        "summary": "",
        "findings_count": 0,
        "recommendations_count": 0,
    }


@router.get("/monitors")
async def api_v1_monitors(request: Request):
    from opencmo import service
    account_id = await get_request_account_id(request)
    return JSONResponse(await service.list_monitors(account_id=account_id))


@router.post("/monitors")
async def api_v1_create_monitor(request: Request):
    from opencmo import service

    try:
        body = await request.json()
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict):
        return JSONResponse({"error": "Invalid monitor request"}, status_code=400)
    keywords = body.get("keywords")
    if (
        any(not isinstance(body.get(key, ""), str) for key in ("brand", "category", "locale", "job_type"))
        or ("cron_expr" in body and not is_valid_cron(body["cron_expr"]))
        or body.get("job_type", "full") not in ("full", "seo", "geo", "community", "github")
        or (keywords is not None and (
            not isinstance(keywords, list) or len(keywords) > 100
            or any(not isinstance(keyword, str) for keyword in keywords)
        ))
    ):
        return JSONResponse({"error": "Invalid monitor request"}, status_code=400)
    url, url_error = _normalize_monitor_url(body.get("url", ""))
    if url_error == "url_required":
        return JSONResponse({"error": "url is required", "error_code": "url_required"}, status_code=400)
    if url_error:
        return JSONResponse(
            {
                "error": "Enter a valid website URL, for example https://example.com.",
                "error_code": "invalid_url",
            },
            status_code=400,
        )
    # Auto-derive brand from URL domain if not provided
    brand = body.get("brand", "").strip()
    if not brand:
        domain = urlparse(url).hostname or ""
        brand = domain.removeprefix("www.").split(".")[0].capitalize() or domain
    category = body.get("category", "").strip() or "auto"
    job_type = body.get("job_type", "full")
    locale = _normalize_locale(body.get("locale", "en"))
    account_id = await get_request_account_id(request)
    existing = await storage.find_project_by_identity(brand, url, account_id=account_id)
    if existing is None:
        ok, usage = await storage.check_project_quota(account_id)
        if not ok:
            return JSONResponse({"error": "project_quota_exceeded", "usage": usage}, status_code=429)
    ok, usage = await storage.check_daily_scan_quota(account_id)
    if not ok:
        return JSONResponse({"error": "daily_scan_quota_exceeded", "usage": usage}, status_code=429)
    result = await service.create_monitor(
        brand, url, category,
        account_id=account_id,
        job_type=job_type,
        locale=locale,
        cron_expr=body.get("cron_expr", "0 9 * * *"),
        keywords=body.get("keywords"),
    )
    # Auto-trigger: AI analysis (extract brand/category/keywords) + first scan
    task = await _enqueue_scan_task(
        monitor_id=result["monitor_id"],
        project_id=result["project_id"],
        job_type=job_type,
        job_id=result["monitor_id"],
        analyze_url=url,
        locale=locale,
    )
    if task:
        result["task_id"] = task["task_id"]
        await storage.record_usage_event(
            account_id,
            "scan",
            user_id=get_request_user_id(request),
            project_id=result["project_id"],
            metadata={"source": "monitor_create", "task_id": task["task_id"]},
        )
    return JSONResponse(result, status_code=201)


@router.delete("/monitors/{monitor_id}")
async def api_v1_delete_monitor(monitor_id: int, request: Request):
    from opencmo import service
    account_id = await get_request_account_id(request)
    if not await storage.get_scheduled_job(monitor_id, account_id=account_id):
        return JSONResponse({"error": "Not found"}, status_code=404)
    ok = await service.remove_monitor(monitor_id)
    if not ok:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"ok": True})


@router.patch("/monitors/{monitor_id}")
async def api_v1_update_monitor(monitor_id: int, request: Request):
    from opencmo import service
    account_id = await get_request_account_id(request)
    job = await storage.get_scheduled_job(monitor_id, account_id=account_id)
    if not job:
        return JSONResponse({"error": "Not found"}, status_code=404)

    try:
        body = await request.json()
    except (ValueError, RecursionError):
        body = None
    if not isinstance(body, dict) or ("enabled" in body and not isinstance(body["enabled"], bool)):
        return JSONResponse({"error": "Invalid monitor request"}, status_code=400)
    cron_expr = body.get("cron_expr")
    enabled = body.get("enabled")
    if ("cron_expr" in body or enabled) and not is_valid_cron(body.get("cron_expr", job.get("cron_expr"))):
        return JSONResponse({"error": "Invalid monitor schedule"}, status_code=400)
    if cron_expr is None and enabled is None:
        return JSONResponse({"error": "Nothing to update"}, status_code=400)
    ok = await service.update_monitor(monitor_id, cron_expr=cron_expr, enabled=enabled)
    if not ok:
        return JSONResponse({"error": "Not found"}, status_code=404)
    return JSONResponse({"ok": True})


@router.post("/monitors/{monitor_id}/run")
async def api_v1_run_monitor(monitor_id: int, request: Request):
    from opencmo import service
    from opencmo.background import service as bg_service

    account_id = await get_request_account_id(request)
    job = await storage.get_scheduled_job(monitor_id, account_id=account_id)
    if not job:
        return JSONResponse({"error": "Monitor not found"}, status_code=404)

    # Support optional force parameter in request body
    force = False
    locale_override: str | None = None
    try:
        body = await request.json()
        force = bool(body.get("force", False))
        locale_override = _normalize_locale(body.get("locale")) if body.get("locale") else None
    except Exception:
        pass

    existing = await bg_service.find_active_task_by_dedupe_key(f"scan:monitor:{monitor_id}")
    if existing is not None:
        if not force:
            return JSONResponse(
                {"error": "Monitor is already running", "task_id": existing["task_id"]},
                status_code=409,
            )
        # Force: mark the existing task as failed, then enqueue a new one
        await bg_service.fail_task(
            existing["task_id"],
            error={"message": "Superseded by forced re-run"},
        )

    if locale_override and locale_override != job.get("locale", "en"):
        await service.update_monitor(monitor_id, locale=locale_override)
        job["locale"] = locale_override

    ok, usage = await storage.check_daily_scan_quota(account_id)
    if not ok:
        return JSONResponse({"error": "daily_scan_quota_exceeded", "usage": usage}, status_code=429)

    record = await _enqueue_scan_task(
        monitor_id=monitor_id,
        project_id=job["project_id"],
        job_type=job["job_type"],
        job_id=monitor_id,
        locale=locale_override or job.get("locale", "en"),
    )
    await storage.record_usage_event(
        account_id,
        "scan",
        user_id=get_request_user_id(request),
        project_id=job["project_id"],
        metadata={"source": "monitor_run", "task_id": record["task_id"]},
    )
    return JSONResponse(_pending_scan_response(record), status_code=202)
