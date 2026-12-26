"""Bounded public-web requests for agent tools (no optional RAG dependencies)."""
from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
import time
import zlib
from contextlib import AsyncExitStack, nullcontext
from io import BytesIO
from urllib.parse import urljoin

import httpx

FETCH_TIMEOUT = 15.0
MAX_RESPONSE_BYTES = 1024 * 1024
MAX_REDIRECTS = 5
_GZIP_ENCODINGS = {"gzip", "x-gzip"}
_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")


def _public_address(addr: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    if (not addr.is_global or addr.is_private or addr.is_loopback or addr.is_link_local
            or addr.is_multicast or addr.is_reserved or addr.is_unspecified):
        return False
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.scope_id or addr.is_site_local or addr in _NAT64:
            return False
        # Special-use classifications for transition prefixes vary between Python versions.
        embedded = addr.ipv4_mapped or addr.sixtofour
        if embedded is not None:
            return _public_address(embedded)
        if addr.teredo:
            return all(_public_address(ip) for ip in addr.teredo)
    return True


def is_public_host(host: str) -> bool:
    """Check a canonical ASCII host before resolution. DNS answers need separate checks."""
    host = host.lower().rstrip(".")
    if not host or host == "localhost" or host.endswith((".local", ".localhost")):
        return False
    try:
        return _public_address(ipaddress.ip_address(host))
    except ValueError:
        # Reject noncanonical numeric addresses interpreted as IPv4 by browsers/resolvers.
        return bool(re.fullmatch(r"[a-z0-9.-]+", host)) and not re.fullmatch(
            r"(?:[0-9]+|0x[0-9a-f]*)", host.rsplit(".", 1)[-1],
        )


async def public_target(url: str) -> tuple[httpx.URL, str]:
    if (not isinstance(url, str) or not url.isprintable() or "\\" in url or any(c.isspace() for c in url)
            or re.match(r"^https?://@", url, re.I)):
        raise ValueError("invalid_public_url")
    try:
        logical = httpx.URL(url)
    except (httpx.InvalidURL, ValueError) as exc:
        raise ValueError("invalid_public_url") from exc
    host = logical.raw_host.decode("ascii").rstrip(".")
    if logical.scheme not in {"http", "https"} or not host or logical.userinfo:
        raise ValueError("invalid_public_url")
    if logical.port not in {None, 80, 443}:
        raise ValueError("public_url_port_not_allowed")
    if not is_public_host(host):
        raise ValueError("private_url_not_allowed")
    rows = await asyncio.get_running_loop().getaddrinfo(
        host, logical.port or (443 if logical.scheme == "https" else 80), type=socket.SOCK_STREAM,
    )
    addresses = list(dict.fromkeys(row[4][0] for row in rows))
    if not addresses or not all(_public_address(ipaddress.ip_address(ip)) for ip in addresses):
        raise ValueError("private_url_not_allowed")
    return logical.copy_with(host=addresses[0]), host


class PublicFetchPool(AsyncExitStack):
    """Reuse connections during one audit, isolating different TLS names even on a shared IP."""

    def __init__(self):
        super().__init__()
        self._clients: dict[str, httpx.AsyncClient] = {}

    def client(self, host: str, timeout: float) -> httpx.AsyncClient:
        if host not in self._clients:
            client = httpx.AsyncClient(timeout=timeout, follow_redirects=False, trust_env=False)
            self.push_async_callback(client.aclose)
            self._clients[host] = client
        return self._clients[host]


async def fetch_public_text(
    url: str, *, deadline: float | None = None, max_bytes: int = MAX_RESPONSE_BYTES,
    allowed_content_types: frozenset[str] | None = None, pool: PublicFetchPool | None = None,
) -> httpx.Response:
    """Fetch under a whole-operation deadline; return only a bounded, buffered body.

    DNS is checked on every hop. The connection uses the validated IP, while
    Host and TLS SNI keep the original hostname. For typed imports, require
    success and an allowed MIME type before buffering or decompressing data.
    """
    if deadline is None:
        deadline = time.monotonic() + FETCH_TIMEOUT
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("public_fetch_deadline_exceeded")
    try:
        async with PublicFetchPool() if pool is None else nullcontext(pool) as clients:
            return await asyncio.wait_for(
                _fetch(url, max_bytes, allowed_content_types, clients, deadline), timeout=remaining,
            )
    except asyncio.TimeoutError as exc:
        raise TimeoutError("public_fetch_deadline_exceeded") from exc


async def _read_body(response: httpx.Response, max_bytes: int, allowed_content_types: frozenset[str] | None) -> bytes:
    encoding = response.headers.get("content-encoding", "").strip().lower()
    if allowed_content_types is not None:
        response.raise_for_status()
        mime = response.headers.get("content-type", "").partition(";")[0].strip().lower()
        if mime not in allowed_content_types:
            if not mime and encoding not in {"", "identity"}:
                raise ValueError("unsupported_content_encoding")
            raise ValueError("unsupported_web_content_type")
    decoder = None
    if encoding in _GZIP_ENCODINGS:
        decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
    elif encoding not in {"", "identity"}:
        raise ValueError("unsupported_content_encoding")
    length = response.headers.get("content-length")
    if length is not None and (not length.isascii() or not length.isdigit() or len(length) > 19):
        raise ValueError("invalid_content_length")
    if length is not None and int(length) > max_bytes:
        raise ValueError("response_too_large")

    data = BytesIO()
    received = 0
    async for part in response.aiter_raw(chunk_size=65536):
        received += len(part)
        if received > max_bytes:
            raise ValueError("response_too_large")
        if decoder is None:
            data.write(part)
            continue
        # A member can end either within a chunk or exactly at its boundary.
        # Keep one output budget across members, probing one byte past the limit.
        while part:
            if decoder.eof:
                decoder = zlib.decompressobj(16 + zlib.MAX_WBITS)
            remaining = max_bytes - data.tell()
            try:
                decoded = decoder.decompress(part, remaining + 1)
            except zlib.error as exc:
                raise ValueError("unsupported_content_encoding") from exc
            if len(decoded) > remaining:
                raise ValueError("response_too_large")
            data.write(decoded)
            part = decoder.unused_data
    if decoder is not None and not decoder.eof:
        raise ValueError("unsupported_content_encoding")
    return data.getvalue()


async def _fetch(
    url: str, max_bytes: int, allowed_content_types: frozenset[str] | None, pool: PublicFetchPool, deadline: float,
) -> httpx.Response:
    for hop in range(MAX_REDIRECTS + 1):
        pinned, host = await public_target(url)
        authority = f"[{host}]" if ":" in host else host
        if pinned.port is not None:
            authority += f":{pinned.port}"
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("public_fetch_deadline_exceeded")
        client = pool.client(host, remaining)
        async with client.stream(
            "GET", pinned, headers={"Host": authority, "User-Agent": "OpenCMO-Tools/1.0", "Accept-Encoding": "identity"},
            extensions={"sni_hostname": host}, timeout=remaining,
        ) as response:
            if response.status_code in {301, 302, 303, 307, 308}:
                location = response.headers.get("location")
                if not location:
                    raise ValueError("invalid_redirect")
                if hop == MAX_REDIRECTS:
                    raise ValueError("too_many_redirects")
                url = urljoin(url, location)
                continue
            data = await _read_body(response, max_bytes, allowed_content_types)
            headers = response.headers.copy()
            # Buffered bytes are already decoded. Don't let HTTPX decompress them again.
            if headers.pop("content-encoding", "").strip().lower() in _GZIP_ENCODINGS:
                headers["content-length"] = str(len(data))
            return httpx.Response(
                response.status_code, headers=headers, content=data, request=httpx.Request("GET", url),
            )
    raise ValueError("too_many_redirects")
