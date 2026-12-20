"""YouTube zero-quota search & transcript highlight extraction via yt-dlp + SSRF-safe caption fetch."""

from __future__ import annotations

import asyncio
import html as html_mod
import ipaddress
import json
import logging
import re
import shutil
import socket
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import httpx

logger = logging.getLogger(__name__)

_VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{6,20}$")
_CAPTION_HOST_SUFFIXES = (".youtube.com", ".googlevideo.com")
_CAPTION_EXACT_HOSTS = frozenset({"youtube.com"})

_BOILERPLATE_PATTERNS = (
    "subscribe",
    "like and subscribe",
    "hit the bell",
    "notification bell",
    "welcome back",
    "thanks for watching",
    "thank you for watching",
    "leave a comment",
    "check out the link",
    "link in the description",
    "sponsor of today",
    "before we get started",
    "don't forget to",
    "smash that like",
    "see you in the next",
)


def _has_ytdlp() -> bool:
    """Return True if yt-dlp executable is installed on PATH."""
    return bool(shutil.which("yt-dlp"))


def _extract_video_id(video_id_or_url: str) -> str:
    val = (video_id_or_url or "").strip()
    if _VIDEO_ID_RE.match(val):
        return val
    if "watch?v=" in val:
        cand = val.split("watch?v=", 1)[1].split("&", 1)[0].strip()
        if _VIDEO_ID_RE.match(cand):
            return cand
    if "youtu.be/" in val:
        cand = val.split("youtu.be/", 1)[1].split("?", 1)[0].split("/", 1)[0].strip()
        if _VIDEO_ID_RE.match(cand):
            return cand
    return ""


def _is_disallowed_ip(ip_str: str) -> bool:
    ip = ipaddress.ip_address(ip_str)
    if ip.version == 6 and ip.ipv4_mapped is not None:
        ip = ip.ipv4_mapped
    return (
        not ip.is_global
        or ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    )


def validate_youtube_caption_url(url: str) -> str:
    """Validate that a YouTube caption URL is HTTPS, on an allowed domain, and resolves only to public IPs."""
    parsed = urlparse((url or "").strip())
    if parsed.scheme.lower() != "https":
        raise ValueError("caption_url_must_be_https")
    if parsed.username or parsed.password:
        raise ValueError("caption_url_credentials_disallowed")
    if parsed.port not in {None, 443}:
        raise ValueError("caption_url_port_not_allowed")

    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise ValueError("caption_url_missing_host")

    # Block literal private IPs directly
    try:
        ipaddress.ip_address(host)
        raise ValueError("caption_url_ip_literal_disallowed")
    except ValueError as exc:
        if str(exc) == "caption_url_ip_literal_disallowed":
            raise

    if host not in _CAPTION_EXACT_HOSTS and not any(host.endswith(suffix) for suffix in _CAPTION_HOST_SUFFIXES):
        raise ValueError(f"caption_url_disallowed_host:{host}")

    port = parsed.port or 443
    try:
        infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except OSError as exc:
        raise ValueError(f"caption_url_dns_failed:{exc}") from exc

    if not infos:
        raise ValueError("caption_url_dns_empty")

    for info in infos:
        sockaddr = info[4]
        ip_str = sockaddr[0].split("%", 1)[0]
        if _is_disallowed_ip(ip_str):
            raise ValueError(f"caption_url_private_ip:{ip_str}")

    return url


async def search_youtube_ytdlp(
    query: str,
    max_results: int = 10,
    timeout: float = 20.0,
) -> list[dict]:
    """Search YouTube via yt-dlp without requiring YOUTUBE_API_KEY."""
    if not _has_ytdlp():
        return []

    limit = max(1, min(int(max_results), 30))
    proc = await asyncio.create_subprocess_exec(
        "yt-dlp",
        f"ytsearch{limit}:{query}",
        "--dump-json",
        "--ignore-no-formats-error",
        "--match-filters",
        "ie_key!=?YoutubeTab",
        "--skip-download",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )

    try:
        stdout_bytes, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
            await proc.communicate()
        except Exception:
            pass
        return []

    results: list[dict] = []
    for raw_line in stdout_bytes.decode("utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            item = json.loads(line)
        except Exception:
            continue
        if not isinstance(item, dict):
            continue
        vid_id = str(item.get("id") or "")
        title = str(item.get("title") or "")
        if not vid_id or not title:
            continue
        results.append({
            "id": vid_id,
            "title": title,
            "url": str(item.get("webpage_url") or f"https://www.youtube.com/watch?v={vid_id}"),
            "channel": str(item.get("channel") or item.get("uploader") or ""),
            "channel_id": str(item.get("channel_id") or item.get("uploader_id") or ""),
            "view_count": int(item.get("view_count") or 0),
            "like_count": int(item.get("like_count") or 0),
            "comment_count": int(item.get("comment_count") or 0),
            "upload_date": str(item.get("upload_date") or ""),
            "duration": int(item.get("duration") or 0),
            "description": str(item.get("description") or ""),
        })
    return results


def _clean_vtt(vtt_text: str) -> list[str]:
    """Strip WebVTT timestamps, tags, metadata headers, and rolling duplicates."""
    lines: list[str] = []
    seen_recent: list[str] = []

    for raw in (vtt_text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        if line.startswith(("WEBVTT", "Kind:", "Language:", "NOTE", "STYLE", "REGION")):
            continue
        if "-->" in line:
            continue
        if line.isdigit():
            continue

        # Strip inline VTT tags (<c>, <00:00:01.000>, etc.) and decode HTML entities
        cleaned = re.sub(r"<[^>]+>", "", line)
        cleaned = html_mod.unescape(cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip()
        if not cleaned or len(cleaned) < 4:
            continue

        # Deduplicate exact or prefix-overlapping rolling captions
        if seen_recent and cleaned == seen_recent[-1]:
            continue
        if seen_recent and cleaned in seen_recent[-3:]:
            continue
        if seen_recent and seen_recent[-1].startswith(cleaned):
            continue
        if seen_recent and cleaned.startswith(seen_recent[-1]) and len(cleaned) > len(seen_recent[-1]):
            # Replace partial rolling line with completed line
            lines[-1] = cleaned
            seen_recent[-1] = cleaned
            continue

        lines.append(cleaned)
        seen_recent.append(cleaned)
        if len(seen_recent) > 10:
            seen_recent.pop(0)

    return lines


def _parse_caption_xml(xml_text: str) -> list[str]:
    """Parse YouTube timedtext XML transcript into cleaned lines."""
    lines: list[str] = []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return _clean_vtt(xml_text)

    for elem in root.iter():
        if elem.tag.endswith(("text", "p", "s")):
            text = "".join(elem.itertext())
            cleaned = html_mod.unescape(re.sub(r"\s+", " ", text)).strip()
            if cleaned and len(cleaned) >= 4:
                if not lines or lines[-1] != cleaned:
                    lines.append(cleaned)
    return lines


def _is_boilerplate(line: str) -> bool:
    low = line.lower()
    return any(pat in low for pat in _BOILERPLATE_PATTERNS)


def extract_transcript_highlights(
    lines: list[str] | str,
    query: str = "",
    max_highlights: int = 5,
) -> list[str]:
    """Score transcript lines and return top 3-5 quotable lines formatted as `said: "..."`."""
    if isinstance(lines, str):
        raw_lines = _clean_vtt(lines)
    else:
        raw_lines = [re.sub(r"\s+", " ", line).strip() for line in lines if line and line.strip()]

    if not raw_lines:
        return []

    # Merge short adjacent lines into sentence-like chunks (~40-220 chars)
    chunks: list[str] = []
    buf = ""
    for line in raw_lines:
        if _is_boilerplate(line):
            continue
        if not buf:
            buf = line
        elif len(buf) < 55 and not buf.endswith((".", "!", "?", "。", "！", "？")):
            buf = f"{buf} {line}"
        else:
            chunks.append(buf)
            buf = line
    if buf and not _is_boilerplate(buf):
        chunks.append(buf)

    q_tokens = {
        t.lower()
        for t in re.findall(r"[A-Za-z0-9_]+|[\u4e00-\u9fff]{2,}", query or "")
        if len(t) >= 2
    }

    scored: list[tuple[float, int, str]] = []
    for idx, chunk in enumerate(chunks):
        if len(chunk) < 20:
            continue
        score = 0.0
        # Numbers / benchmarks / pricing / metrics
        if re.search(r"\b\d+(?:\.\d+)?[%xXkKmMbB]?\b", chunk):
            score += 2.0
        # Proper nouns / product names (capitalized mid-sentence words)
        caps = re.findall(r"(?<!^)\b[A-Z][A-Za-z0-9_-]{2,}\b", chunk)
        score += min(2.5, len(caps) * 0.8)
        # Questions / strong claims
        if "?" in chunk or "？" in chunk:
            score += 1.2
        if any(kw in chunk.lower() for kw in ("actually", "because", "problem", "faster", "better", "worse", "instead", "switched", "pricing", "cost")):
            score += 1.0
        # Query overlap
        low = chunk.lower()
        overlap = sum(1 for qt in q_tokens if qt in low)
        score += overlap * 2.2
        # Substantive length sweet spot (45..220 chars)
        if 45 <= len(chunk) <= 220:
            score += 1.0

        scored.append((score, idx, chunk))

    if not scored:
        return []

    scored.sort(key=lambda item: (-item[0], item[1]))
    top = scored[:max(3, min(max_highlights, 5))]
    # Present in chronological order of appearance
    top.sort(key=lambda item: item[1])

    highlights: list[str] = []
    seen_text: set[str] = set()
    for _, _, chunk in top:
        trimmed = chunk[:220].rstrip()
        if len(chunk) > 220:
            trimmed += "..."
        key = trimmed.lower()
        if key in seen_text:
            continue
        seen_text.add(key)
        highlights.append(f'said: "{trimmed}"')
    return highlights[:max_highlights]


def _extract_player_response(watch_html: str) -> dict | None:
    """Extract ytInitialPlayerResponse JSON object from YouTube watch page HTML."""
    marker = "ytInitialPlayerResponse"
    idx = watch_html.find(marker)
    if idx < 0:
        return None
    brace_start = watch_html.find("{", idx)
    if brace_start < 0:
        return None

    depth = 0
    in_str = False
    escape = False
    for pos in range(brace_start, min(len(watch_html), brace_start + 500_000)):
        ch = watch_html[pos]
        if in_str:
            if escape:
                escape = False
            elif ch == "\\":
                escape = True
            elif ch == '"':
                in_str = False
        else:
            if ch == '"':
                in_str = True
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(watch_html[brace_start : pos + 1])
                    except Exception:
                        return None
    return None


async def _fetch_tier1_ytdlp_vtt(video_id: str, timeout: float = 20.0) -> str:
    if not _has_ytdlp():
        return ""
    with tempfile.TemporaryDirectory() as tmpdir:
        out_tpl = str(Path(tmpdir) / "%(id)s.%(ext)s")
        proc = await asyncio.create_subprocess_exec(
            "yt-dlp",
            "--write-subs",
            "--write-auto-subs",
            "--sub-format",
            "vtt",
            "--sub-langs",
            "en,en-US,zh-Hans,zh-Hant,zh",
            "--skip-download",
            "-o",
            out_tpl,
            f"https://www.youtube.com/watch?v={video_id}",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            await asyncio.wait_for(proc.communicate(), timeout=timeout)
        except asyncio.TimeoutError:
            try:
                proc.kill()
                await proc.communicate()
            except Exception:
                pass
            return ""

        # Read any .vtt produced even if yt-dlp returned non-zero for one language (e.g. partial 429)
        vtt_files = sorted(Path(tmpdir).glob("*.vtt"))
        for vtt_path in vtt_files:
            try:
                content = vtt_path.read_text(encoding="utf-8", errors="replace")
                if content.strip():
                    return content
            except Exception:
                continue
    return ""


async def _fetch_tier2_watch_captions(video_id: str, timeout: float = 12.0) -> list[str]:
    watch_url = f"https://www.youtube.com/watch?v={video_id}"
    headers = {"User-Agent": "Mozilla/5.0 (compatible; OpenCMO/0.1)"}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        resp = await client.get(watch_url, headers=headers)
        if resp.status_code != 200 or not resp.text:
            return []

        player = _extract_player_response(resp.text)
        if not player:
            return []

        tracks = (
            player.get("captions", {})
            .get("playerCaptionsTracklistRenderer", {})
            .get("captionTracks", [])
        )
        if not tracks or not isinstance(tracks, list):
            return []

        # Prefer English or Chinese caption track, else first available
        chosen = None
        for lang_prefix in ("en", "zh"):
            for tr in tracks:
                if str(tr.get("languageCode") or "").lower().startswith(lang_prefix):
                    chosen = tr
                    break
            if chosen:
                break
        if chosen is None:
            chosen = tracks[0]

        base_url = str(chosen.get("baseUrl") or "")
        if not base_url:
            return []

        safe_url = validate_youtube_caption_url(base_url)
        cap_resp = await client.get(safe_url, headers=headers)
        if cap_resp.status_code != 200 or not cap_resp.text:
            return []
        return _parse_caption_xml(cap_resp.text)


async def fetch_youtube_transcript_highlights(
    video_id: str,
    query: str = "",
    max_highlights: int = 5,
) -> list[str]:
    """Fetch transcript via yt-dlp VTT (Tier 1) or watch-page caption track (Tier 2) and extract highlights."""
    vid = _extract_video_id(video_id)
    if not vid:
        return []

    # Tier 1: yt-dlp VTT
    try:
        vtt_text = await _fetch_tier1_ytdlp_vtt(vid)
        if vtt_text:
            lines = _clean_vtt(vtt_text)
            highlights = extract_transcript_highlights(lines, query=query, max_highlights=max_highlights)
            if highlights:
                return highlights
    except Exception as exc:
        logger.debug("Tier 1 yt-dlp transcript failed for %s: %s", vid, exc)

    # Tier 2: Watch page ytInitialPlayerResponse + SSRF-checked caption URL
    try:
        lines = await _fetch_tier2_watch_captions(vid)
        if lines:
            return extract_transcript_highlights(lines, query=query, max_highlights=max_highlights)
    except Exception as exc:
        logger.debug("Tier 2 watch caption fetch failed for %s: %s", vid, exc)

    return []
