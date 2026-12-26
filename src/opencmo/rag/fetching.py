"""Fetch knowledge sources with the same per-hop validation as audit tools."""
from __future__ import annotations

import time

from opencmo.rag.parsing import MAX_BYTES
from opencmo.tools.public_fetch import fetch_public_text
from opencmo.tools.public_fetch import public_target as public_target

_WEB_TYPES = frozenset({"text/html", "text/plain", "text/markdown", "application/pdf"})


async def fetch_public_url(url: str) -> tuple[bytes, str, str]:
    try:
        response = await fetch_public_text(
            url, deadline=time.monotonic() + 30, max_bytes=MAX_BYTES, allowed_content_types=_WEB_TYPES,
        )
    except ValueError as exc:
        if str(exc) == "response_too_large":
            raise ValueError("file_too_large") from None
        raise
    mime = response.headers.get("content-type", "").partition(";")[0].strip().lower()
    return response.content, mime, str(response.url)
