"""Brand Kit API router."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from opencmo import storage
from opencmo.storage.brand_kit import _DEFAULT_VOICE_PROFILE, get_brand_kit, upsert_brand_kit
from opencmo.web.auth import get_request_account_id

router = APIRouter(prefix="/api/v1")


@router.get("/projects/{project_id}/brand-kit")
async def api_v1_brand_kit_get(project_id: int, request: Request):
    account_id = await get_request_account_id(request)
    project = await storage.get_project(project_id, account_id=account_id)
    if not project:
        return JSONResponse({"error": "Project not found"}, status_code=404)
    kit = await get_brand_kit(project_id)
    if not kit:
        return JSONResponse({
            "project_id": project_id,
            "tone_of_voice": "",
            "target_audience": "",
            "core_values": "",
            "forbidden_words": [],
            "best_examples": "",
            "custom_instructions": "",
            "voice_profile": dict(_DEFAULT_VOICE_PROFILE),
            "updated_at": None,
        })
    return JSONResponse(kit)


@router.put("/projects/{project_id}/brand-kit")
async def api_v1_brand_kit_save(project_id: int, request: Request):
    account_id = await get_request_account_id(request)
    project = await storage.get_project(project_id, account_id=account_id)
    if not project:
        return JSONResponse({"error": "Project not found"}, status_code=404)
    body = await request.json()
    voice_profile = body.get("voice_profile")
    if voice_profile is not None and not isinstance(voice_profile, dict):
        return JSONResponse({"error": "voice_profile must be an object"}, status_code=400)
    kit = await upsert_brand_kit(
        project_id,
        tone_of_voice=str(body.get("tone_of_voice", "")).strip(),
        target_audience=str(body.get("target_audience", "")).strip(),
        core_values=str(body.get("core_values", "")).strip(),
        forbidden_words=body.get("forbidden_words", []),
        best_examples=str(body.get("best_examples", "")).strip(),
        custom_instructions=str(body.get("custom_instructions", "")).strip(),
        voice_profile=voice_profile,
    )
    return JSONResponse(kit)
