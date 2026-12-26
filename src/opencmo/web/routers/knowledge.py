"""Knowledge library and retrieval APIs. Account ids always come from authentication."""
from __future__ import annotations

import asyncio
import json
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from pydantic import BaseModel, Field, ValidationError
from starlette.datastructures import UploadFile

from opencmo import storage
from opencmo.rag import ingestion, providers, store
from opencmo.rag.config import RagSettings, get_settings
from opencmo.rag.fetching import fetch_public_url
from opencmo.rag.parsing import MAX_BYTES
from opencmo.rag.retrieval import retrieve
from opencmo.rag.types import RetrievalRequest
from opencmo.web.auth import get_request_account_id, normalize_external_https_url

router = APIRouter(prefix="/api/v1")


class ImportDocument(BaseModel):
    project_id: int | None = Field(default=None, gt=0, lt=2**63, strict=True)
    document_id: str | None = Field(default=None, min_length=1, max_length=128)
    title: str = Field(min_length=1, max_length=300)
    text: str = ""
    url: str = Field(default="", max_length=8192)
    scope: str = "project"
    external_use: bool = Field(default=False, strict=True)
    tags: list[str] = Field(default_factory=list, max_length=30)


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=8000)
    purpose: str = "internal"
    source_types: list[str] = Field(default_factory=list, max_length=8)
    date_from: date | None = None
    date_to: date | None = None


async def _require_project(account: int, project_id: int):
    if not 0 < project_id < 2**63 or not await storage.get_project(project_id, account_id=account):
        raise HTTPException(404, "project_not_found")


async def require_doc(request: Request, document_id: str):
    account = await get_request_account_id(request)
    doc = await store.document(account, document_id)
    if not doc:
        raise HTTPException(404, "document_not_found")
    return account, doc


@router.get("/knowledge/documents")
async def documents(request: Request, project_id: int | None = None, offset: int = 0, limit: int = 50):
    account = await get_request_account_id(request)
    if not 0 <= offset < 2**63:
        raise HTTPException(400, "invalid_offset")
    if project_id is not None:
        await _require_project(account, project_id)
    return await store.rows("""SELECT d.*, (SELECT count(*) FROM rag_versions v WHERE v.document_id=d.id) version_count
        FROM rag_documents d WHERE account_id=? AND deleted=0 AND (scope='account' OR project_id=?)
        ORDER BY updated_at DESC,id LIMIT ? OFFSET ?""", (account, project_id, min(max(limit, 1), 100), offset))


_FILE_TYPES = {
    ".txt": ("text/plain",),
    ".md": ("text/markdown", "text/plain", "text/x-markdown"),
    ".markdown": ("text/markdown", "text/plain", "text/x-markdown"),
    ".html": ("text/html",),
    ".htm": ("text/html",),
    ".pdf": ("application/pdf",),
    ".docx": ("application/vnd.openxmlformats-officedocument.wordprocessingml.document",),
}


def _upload_type(filename: str, content_type: str) -> str:
    if (not filename or filename != filename.strip() or len(filename.encode()) > 255
            or not filename.isprintable() or any(c in filename for c in "/\\:")):
        raise ValueError("invalid_filename")
    allowed = _FILE_TYPES.get(Path(filename).suffix.lower())
    if not allowed:
        raise ValueError("unsupported_document_type")
    mime = content_type.partition(";")[0].strip().lower()
    if mime not in allowed and mime not in {"", "application/octet-stream"}:
        raise ValueError("invalid_content_type")
    return allowed[0]


async def _upload(request: Request) -> tuple[ImportDocument, bytes, str, str]:
    async with request.form(max_files=1, max_fields=12) as form:
        upload = form.get("file")
        if not isinstance(upload, UploadFile):
            raise ValueError("file_required")
        filename = upload.filename or ""
        mime = _upload_type(filename, upload.content_type or "")
        if upload.size is not None and upload.size > MAX_BYTES:
            raise ValueError("file_too_large")
        external = str(form.get("external_use", "false")).lower()
        if external not in {"true", "false"}:
            raise ValueError("invalid_document_metadata")
        body = ImportDocument.model_validate({
            "project_id": int(form["project_id"]) if form.get("project_id") else None,
            "title": form.get("title") or filename,
            "scope": form.get("scope", "project"),
            "external_use": external == "true",
            "document_id": form.get("document_id") or None,
        })
        return body, await upload.read(MAX_BYTES + 1), mime, filename


async def _validate_target(account: int, body: ImportDocument):
    if not body.title.strip():
        raise ValueError("invalid_document_metadata")
    if body.scope not in {"account", "project"} or (body.scope == "project" and body.project_id is None):
        raise ValueError("invalid_document_scope")
    if body.project_id is not None:
        await _require_project(account, body.project_id)
    if body.document_id:
        doc = await store.document(account, body.document_id)
        if not doc or (doc["scope"] == "project" and doc["project_id"] != body.project_id):
            raise ValueError("document_not_found")
        # Adding a version to a shared document preserves its source project.
        body.project_id, body.scope = doc["project_id"], doc["scope"]


def _import_error(exc: ValueError) -> JSONResponse:
    code = str(exc)
    if code in {"project_not_found", "document_not_found"}:
        status = 404
    elif code == "file_too_large":
        status = 413
    elif code == "document_quota_exceeded":
        status = 409
    else:
        status = 400
        if code not in {
            "invalid_filename", "invalid_content_type", "unsupported_document_type", "file_required",
            "invalid_document_scope", "invalid_document_metadata", "empty_document", "invalid_public_url",
            "private_url_not_allowed", "public_url_port_not_allowed", "invalid_redirect", "too_many_redirects",
            "unsupported_web_content_type", "unsupported_content_encoding",
        }:
            code = "invalid_document"
    return JSONResponse({"error": code}, status_code=status)


@router.post("/knowledge/documents")
async def import_document(request: Request):
    account = await get_request_account_id(request)
    content_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
    try:
        if content_type == "multipart/form-data":
            body, data, mime, filename = await _upload(request)
            kind = "file"
        elif content_type == "application/json":
            body = ImportDocument.model_validate(await _json_object(request))
            if body.url and body.text:
                raise ValueError("invalid_document")
            data, mime, filename = body.text.encode(), "text/plain", "document.txt"
            kind = "url" if body.url else "text"
        else:
            raise ValueError("invalid_content_type")
        await _validate_target(account, body)
        source_key, final_url = None, ""
        if body.url:
            parsed = urlsplit(body.url)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None
                    or not body.url.isprintable() or any(c.isspace() for c in body.url)):
                raise ValueError("invalid_public_url")
            try:
                data, mime, final_url = await asyncio.wait_for(fetch_public_url(body.url), 30)
            except (asyncio.TimeoutError, httpx.TimeoutException):
                return JSONResponse({"error": "import_timeout"}, status_code=400)
            except (OSError, httpx.HTTPError, httpx.InvalidURL):
                return JSONResponse({"error": "import_failed"}, status_code=400)
            filename = {
                "application/pdf": "page.pdf", "text/plain": "page.txt", "text/markdown": "page.md",
            }.get(mime, "page.html")
            source_key = f"url:{body.project_id}:{body.scope}:{body.url}"
        if len(data) > MAX_BYTES:
            raise ValueError("file_too_large")
        if not data.strip():
            raise ValueError("empty_document")
        result = await ingestion.create_document(
            account, project_id=body.project_id, title=body.title.strip(), data=data, mime=mime, filename=filename,
            kind=kind, scope=body.scope, external_use=body.external_use, tags=body.tags, source_key=source_key,
            source_url=final_url, document_id=body.document_id,
        )
    except ValidationError:
        return JSONResponse({"error": "invalid_document"}, status_code=400)
    except ValueError as exc:
        return _import_error(exc)
    return JSONResponse(result, status_code=202)


@router.get("/knowledge/documents/{document_id}")
async def document_detail(document_id: str, request: Request):
    account, doc = await require_doc(request, document_id)
    doc["versions"] = await store.rows("""SELECT id,number,mime,parser_version,created_at,length(text) text_length
                                        FROM rag_versions WHERE document_id=? ORDER BY number DESC""", (document_id,))
    doc["task"] = await store.one("""SELECT t.task_id,t.status FROM background_tasks t JOIN rag_task_owners o ON o.task_id=t.task_id
        WHERE o.account_id=? AND json_extract(t.payload_json,'$.document_id')=? ORDER BY t.id DESC LIMIT 1""", (account, document_id))
    return doc


@router.get("/knowledge/documents/{document_id}/versions/{version_id}")
async def version_detail(document_id: str, version_id: str, request: Request):
    await require_doc(request, document_id)
    version = await store.one("""SELECT id,number,mime,text,blocks_json,created_at FROM rag_versions
                                WHERE id=? AND document_id=?""", (version_id, document_id))
    if not version:
        raise HTTPException(404, "version_not_found")
    version["chunks"] = await store.rows("""SELECT c.id,c.level,c.parent_id,c.start_offset,c.end_offset,c.heading,c.page
        FROM rag_chunks c JOIN rag_generations g ON g.id=c.generation_id
        WHERE g.version_id=? ORDER BY c.start_offset,c.level""", (version_id,))
    return version


def _original_path(account: int, document_id: str, version: dict | None) -> Path:
    if not version:
        raise HTTPException(404, "version_not_found")
    try:
        relative = version["original_path"]
        path = ingestion.safe_file(relative)
        # Ingestion generates account/document/version.ext. Reject substituted paths and symlinks.
        expected = Path(str(account)) / document_id / f"{version['id']}{path.suffix}"
        if (path.suffix in _FILE_TYPES and relative == str(expected)
                and path == ingestion.file_root() / expected and path.is_file()):
            return path
    except (OSError, ValueError, TypeError, RuntimeError):
        pass
    raise HTTPException(404, "original_not_available")


@router.get("/knowledge/documents/{document_id}/versions/{version_id}/original")
async def download_original(document_id: str, version_id: str, request: Request):
    account, _ = await require_doc(request, document_id)
    version = await store.one("SELECT * FROM rag_versions WHERE id=? AND document_id=?", (version_id, document_id))
    path = _original_path(account, document_id, version)
    return FileResponse(path, filename=path.name, media_type="application/octet-stream")


async def _json_object(request: Request) -> dict:
    try:
        body = await request.json()
    except (ValueError, RecursionError):
        raise HTTPException(400, "invalid_json") from None
    if not isinstance(body, dict):
        raise HTTPException(400, "invalid_json")
    return body


@router.patch("/knowledge/documents/{document_id}")
async def update_document(document_id: str, request: Request):
    account, doc = await require_doc(request, document_id)
    body = await _json_object(request)
    scope = body.get("scope", doc["scope"])
    if not body or body.keys() - {"title", "tags", "external_use", "scope"}:
        raise HTTPException(400, "invalid_document_metadata")
    if 'external_use' in body and not isinstance(body['external_use'], bool):
        raise HTTPException(400, 'invalid_document_metadata')
    if scope not in ("project", "account") or (scope == "project" and doc["project_id"] is None):
        raise HTTPException(400, "invalid_document_scope")
    title = body.get("title", doc["title"])
    if not isinstance(title, str) or len(title) > 300:
        raise HTTPException(400, "invalid_document_metadata")
    title = title.strip()
    tags = body.get("tags", json.loads(doc["tags_json"]))
    if not title or not isinstance(tags, list) or len(tags) > 30 or not all(isinstance(t, str) for t in tags):
        raise HTTPException(400, "invalid_document_metadata")
    await store.execute("""UPDATE rag_documents SET title=?,scope=?,external_use=?,tags_json=?,updated_at=datetime('now')
        WHERE id=? AND account_id=?""", (title, scope, int(body.get("external_use", bool(doc["external_use"]))),
                                       json.dumps(tags, ensure_ascii=False), document_id, account))
    task = await ingestion.enqueue(account, "refresh", project_id=doc["project_id"], document_id=document_id)
    return {"ok": True, "task_id": task["task_id"]}


@router.delete("/knowledge/documents/{document_id}")
async def delete_document(document_id: str, request: Request):
    account, doc = await require_doc(request, document_id)
    await store.execute("UPDATE rag_documents SET deleted=1,status='deleted' WHERE id=? AND account_id=?", (document_id, account))
    task = await ingestion.enqueue(account, "cleanup", project_id=doc["project_id"], document_id=document_id)
    return {"ok": True, "task_id": task["task_id"]}


@router.post("/knowledge/documents/{document_id}/reindex")
async def reindex_document(document_id: str, request: Request):
    account, doc = await require_doc(request, document_id)
    version = await store.one('SELECT * FROM rag_versions WHERE document_id=? ORDER BY number DESC LIMIT 1', (document_id,))
    path = _original_path(account, document_id, version)
    try:
        with path.open("rb") as original:
            data = await asyncio.to_thread(original.read, MAX_BYTES + 1)
    except OSError:
        raise HTTPException(404, "original_not_available") from None
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "file_too_large")
    try:
        return await ingestion.create_document(
            account, project_id=doc["project_id"], document_id=document_id, title=doc["title"],
            data=data, mime=version["mime"], filename=path.name, scope=doc["scope"], kind=doc["kind"],
            external_use=bool(doc["external_use"]), generated=bool(doc["generated"]),
            force_version=True, created_at=version["created_at"],
        )
    except ValueError as exc:
        return _import_error(exc)


@router.post("/projects/{project_id}/knowledge/backfill-reports")
async def backfill_reports(project_id: int, request: Request):
    account = await get_request_account_id(request)
    await _require_project(account, project_id)
    task = await ingestion.enqueue(account, "backfill", project_id=project_id)
    return {"task_id": task["task_id"]}


@router.post("/projects/{project_id}/knowledge/search")
async def search(project_id: int, body: SearchRequest, request: Request):
    account = await get_request_account_id(request)
    await _require_project(account, project_id)
    if not body.query.strip() or (body.date_from and body.date_to and body.date_from > body.date_to):
        raise HTTPException(400, "invalid_search")
    try:
        result = await retrieve(RetrievalRequest(account, project_id, body.query, purpose=body.purpose,
            source_types=body.source_types, date_from=body.date_from.isoformat() if body.date_from else None,
            date_to=body.date_to.isoformat() if body.date_to else None))
    except ValueError as exc:
        if str(exc) == "project_not_found":
            raise HTTPException(404, "project_not_found") from None
        raise HTTPException(400, "invalid_search") from None
    return result.to_dict()


@router.get("/knowledge/citations/{citation_id}")
async def citation_detail(citation_id: str, request: Request):
    value = await store.citation(await get_request_account_id(request), citation_id)
    if not value:
        raise HTTPException(404, "source_no_longer_available")
    return value


@router.get("/knowledge/settings")
async def settings_get(request: Request):
    account = await get_request_account_id(request)
    value = (await get_settings(account)).public()
    value["index"] = await store.one("""SELECT active_profile_id,pending_profile_id FROM rag_account_state
                                      WHERE account_id=?""", (account,))
    value['rebuild'] = await store.one("""SELECT t.task_id,t.status,t.error_json FROM background_tasks t
        JOIN rag_task_owners o ON o.task_id=t.task_id WHERE o.account_id=? AND json_extract(t.payload_json,'$.operation')='rebuild'
        ORDER BY t.id DESC LIMIT 1""", (account,))
    return value


async def candidate_settings(account: int, body: dict) -> RagSettings:
    old = await get_settings(account)
    allowed = set(RagSettings.model_fields)
    values = old.model_dump()
    values.update({k: v for k, v in body.items() if k in allowed})
    settings = RagSettings.model_validate(values)
    for name in ("embedding_base_url", "rerank_base_url"):
        parsed = urlsplit(getattr(settings, name))
        if parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError('invalid_provider_base_url')
        setattr(settings, name, normalize_external_https_url(getattr(settings, name), field_name=name))
    return settings


@router.post("/knowledge/settings")
async def settings_save(request: Request):
    account = await get_request_account_id(request)
    body = await _json_object(request)
    try:
        old = await get_settings(account)
        settings = await candidate_settings(account, body)
    except ValueError:
        raise HTTPException(400, "invalid_rag_settings") from None
    await storage.set_account_setting(account, "RAG_CONFIG", settings.model_dump_json())
    if settings.enabled and not old.enabled:
        from datetime import datetime, timezone
        await storage.set_account_setting(account, 'RAG_ENABLED_AT', datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S'))
    reindex_keys = ("embedding_base_url", "embedding_model", "embedding_api_key", "parent_tokens", "child_tokens", "overlap_tokens")
    task = None
    if settings.enabled and settings.embedding_api_key and (not await store.active_profile(account) or
            any(getattr(old, k) != getattr(settings, k) for k in reindex_keys)):
        import hashlib
        revision = hashlib.sha256(settings.model_dump_json().encode()).hexdigest()[:24]
        task = await ingestion.enqueue(account, "rebuild", version_id=revision)
    return {**settings.public(), "task_id": task["task_id"] if task else None}


@router.post("/knowledge/settings/test")
async def settings_test(request: Request):
    account = await get_request_account_id(request)
    body = await _json_object(request)
    try:
        settings = await candidate_settings(account, body)
        vector = await providers.embed(["OpenCMO 测试 knowledge"], settings, account_id=account)
        ranks = await providers.rerank("营销案例", ["营销增长案例", "天气预报"], settings, account_id=account)
        return {"ok": True, "dimensions": len(vector[0]), "rerank_results": len(ranks)}
    except Exception:
        return JSONResponse({"ok": False, "error": "provider_test_failed"}, status_code=400)


@router.post('/knowledge/rebuild')
async def rebuild_library(request: Request):
    account = await get_request_account_id(request)
    settings = await get_settings(account)
    if not settings.enabled or not settings.embedding_api_key:
        raise HTTPException(400, 'rag_not_configured')
    task = await ingestion.enqueue(account, 'rebuild')
    return {'task_id': task['task_id']}
