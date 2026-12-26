"""AI crawler robots.txt detection and llms.txt check.

Inspired by geo-seo-claude (https://github.com/zubair-trabzada/geo-seo-claude).
Checks whether a site's robots.txt blocks 14 major AI crawlers and whether
an llms.txt file exists.
"""

from __future__ import annotations

import logging
import time
import urllib.robotparser
from urllib.parse import urlparse

from agents import function_tool

from opencmo.tools.public_fetch import FETCH_TIMEOUT, fetch_public_text
from opencmo.tools.site_audit import _origin

logger = logging.getLogger(__name__)

# 14 AI crawlers to check — ordered by importance
AI_CRAWLERS = (
    "GPTBot",
    "OAI-SearchBot",
    "ChatGPT-User",
    "ClaudeBot",
    "claudebot",
    "PerplexityBot",
    "Google-Extended",
    "Bytespider",
    "Amazonbot",
    "Applebot-Extended",
    "CCBot",
    "FacebookBot",
    "cohere-ai",
    "anthropic-ai",
)

# Human-readable labels
_CRAWLER_LABELS = {
    "GPTBot": "OpenAI GPTBot",
    "OAI-SearchBot": "OpenAI SearchBot",
    "ChatGPT-User": "ChatGPT User",
    "ClaudeBot": "Anthropic Claude",
    "claudebot": "Anthropic Claude (lowercase)",
    "PerplexityBot": "Perplexity AI",
    "Google-Extended": "Google Gemini",
    "Bytespider": "ByteDance",
    "Amazonbot": "Amazon",
    "Applebot-Extended": "Apple Intelligence",
    "CCBot": "Common Crawl",
    "FacebookBot": "Meta / Facebook",
    "cohere-ai": "Cohere AI",
    "anthropic-ai": "Anthropic AI",
}


def _split_robots_blocks(robots_text: str) -> dict[str, list[str]]:
    """Map lowercase user-agent → its directive lines for granular reporting."""
    blocks: dict[str, list[str]] = {}
    known_agents = {c.lower() for c in AI_CRAWLERS} | {"*"}
    agents: set[str] = set()
    has_rules = False
    for raw in robots_text.lstrip("\ufeff").splitlines():
        name, sep, value = raw.split("#", 1)[0].partition(":")
        name, value = name.lower().strip(), value.strip()
        if not sep:
            continue
        if name == "user-agent" and value:
            if has_rules:
                agents.clear()
                has_rules = False
            agent = value.lower()
            if agent in known_agents:
                agents.add(agent)
                blocks.setdefault(agent, [])
        elif name in {"allow", "disallow"}:
            has_rules = True
            for agent in agents:
                blocks[agent].append(f"{name.title()}: {value}")
    return blocks


def _build_robots_parser(robots_text: str) -> urllib.robotparser.RobotFileParser:
    rp = urllib.robotparser.RobotFileParser()
    rp.parse(robots_text.splitlines())
    return rp


def _parse_robots_for_crawlers(robots_text: str) -> dict[str, dict]:
    """Per-crawler status using stdlib RobotFileParser.can_fetch.

    Status semantics:
      ALLOWED            — explicit per-crawler block exists; root is fetchable
      PARTIALLY_BLOCKED  — explicit block; root fetchable but some Disallow path
      BLOCKED            — explicit block; root is not fetchable
      BLOCKED_BY_WILDCARD — no explicit block; wildcard '*' denies root
      NOT_MENTIONED      — no explicit block; root fetchable
    """
    blocks = _split_robots_blocks(robots_text)

    results: dict[str, dict] = {}
    parsers = {key: _build_robots_parser("\n".join(["User-agent: *", *rules])) for key, rules in blocks.items()}
    for crawler in AI_CRAWLERS:
        label = _CRAWLER_LABELS.get(crawler, crawler)
        block_lines = blocks.get(crawler.lower())
        has_block = block_lines is not None
        rp = parsers.get(crawler.lower(), parsers.get("*"))
        can_root = rp is None or rp.can_fetch(crawler, "/")

        partial_disallow = False
        if has_block:
            partial_disallow = any(
                d.lower().startswith("disallow:")
                and d.split(":", 1)[1].strip() not in ("", "/")
                for d in block_lines
            )

        if has_block:
            if not can_root:
                status = "BLOCKED"
                directive = "Disallow: /"
            elif partial_disallow:
                status = "PARTIALLY_BLOCKED"
                directive = "; ".join(block_lines[:3])
            else:
                status = "ALLOWED"
                directive = "; ".join(block_lines[:2]) if block_lines else "Allow: /"
        else:
            if not can_root:
                status = "BLOCKED_BY_WILDCARD"
                directive = "Blocked by User-agent: * Disallow: /"
            else:
                status = "NOT_MENTIONED"
                directive = "No specific rules"

        results[crawler] = {
            "label": label,
            "status": status,
            "directive": directive[:300],
        }
    return results


def _llms_status(status: int, text: str) -> bool | None:
    if status in {204, 404, 410}:
        return False
    if status != 200:
        return None
    return len(text.strip()) > 10 and not text.lstrip().startswith("<") and "\x00" not in text


async def _ai_crawler_impl(url: str) -> dict:
    """Core implementation — returns structured dict for storage and formatting."""
    url = url.strip()
    valid = _origin(url) is not None
    origin = f"{urlparse(url).scheme}://{urlparse(url).netloc}" if valid else ""
    robots_url = f"{origin}/robots.txt"
    llms_url = f"{origin}/llms.txt"

    crawler_results: dict = {}
    robots_found = False
    llms_found: bool | None = None
    llms_content = ""

    deadline = time.monotonic() + FETCH_TIMEOUT
    # Fetch robots.txt
    try:
        if not valid:
            raise ValueError("Invalid site URL")
        resp = await fetch_public_text(robots_url, deadline=deadline)
        text = resp.text.lstrip("\ufeff").strip()
        if resp.status_code == 200 and "\x00" in text:
            raise ValueError("Invalid robots.txt")
        directives = "\n".join(line.partition("#")[0] for line in text.splitlines()).strip()
        if resp.status_code == 200 and directives:
            if directives.startswith("<") or not any(
                line.partition(":")[0].strip().lower() in {"user-agent", "sitemap"} and line.partition(":")[2].strip()
                for line in directives.splitlines()
            ):
                raise ValueError("Invalid robots.txt")
            crawler_results = _parse_robots_for_crawlers(resp.text)
            robots_found = True
        elif resp.status_code in {200, 204, 404, 410}:
            robots_found = False
            # No robots.txt = all crawlers allowed by default
            for crawler in AI_CRAWLERS:
                crawler_results[crawler] = {
                    "label": _CRAWLER_LABELS.get(crawler, crawler),
                    "status": "ALLOWED_BY_DEFAULT",
                    "directive": "No robots.txt found",
                }
        else:
            raise ValueError("robots.txt unavailable")
    except Exception as exc:
        logger.warning("Failed to check robots.txt (%s)", type(exc).__name__)
        for crawler in AI_CRAWLERS:
            crawler_results[crawler] = {
                "label": _CRAWLER_LABELS.get(crawler, crawler),
                "status": "UNKNOWN",
                "directive": "Could not check robots.txt",
            }

    # Fetch llms.txt
    try:
        if valid:
            resp = await fetch_public_text(llms_url, deadline=deadline)
            llms_found = _llms_status(resp.status_code, resp.text)
            if llms_found:
                llms_content = resp.text[:2000]
    except Exception:
        llms_found = None

    blocked = sum(1 for v in crawler_results.values() if v["status"] in ("BLOCKED", "BLOCKED_BY_WILDCARD"))
    partial = sum(1 for v in crawler_results.values() if v["status"] == "PARTIALLY_BLOCKED")

    return {
        **({} if valid else {"error": "Invalid site URL"}),
        "url": url if valid else "",
        "robots_found": robots_found,
        "crawler_results": crawler_results,
        "blocked_count": blocked,
        "partial_count": partial,
        "total_crawlers": len(AI_CRAWLERS),
        "has_llms_txt": llms_found,
        "llms_content": llms_content,
    }


def _format_report(data: dict) -> str:
    """Format the crawler check result as markdown."""
    if data.get("error"):
        return f"AI crawler check failed: {data['error']}"
    lines = [f"## AI Crawler Access Report — {data['url']}\n"]

    blocked = data["blocked_count"]
    partial = data["partial_count"]
    total = data["total_crawlers"]
    allowed = total - blocked - partial

    unknown = any(r["status"] == "UNKNOWN" for r in data["crawler_results"].values())
    if unknown:
        lines.append("**Could not determine AI crawler access.**\n")
    elif blocked == partial == 0:
        lines.append(f"**All {total} AI crawlers can access this site.** Great for AI visibility.\n")
    elif blocked >= total * 0.5:
        lines.append(f"**WARNING: {blocked}/{total} AI crawlers are BLOCKED.** This severely limits AI search visibility.\n")
    else:
        lines.append(f"**{blocked}/{total} blocked, {partial} partially blocked, {allowed} allowed.**\n")

    # Table
    lines.append("| Crawler | Status | Details |")
    lines.append("|---------|--------|---------|")
    status_icons = {
        "ALLOWED": "✅ Allowed",
        "ALLOWED_BY_DEFAULT": "✅ Allowed (no robots.txt)",
        "BLOCKED": "🚫 Blocked",
        "BLOCKED_BY_WILDCARD": "⚠️ Blocked (wildcard)",
        "PARTIALLY_BLOCKED": "⚠️ Partial",
        "NOT_MENTIONED": "✅ Allowed (not mentioned)",
        "UNKNOWN": "❓ Unknown",
    }
    for crawler, info in data["crawler_results"].items():
        icon = status_icons.get(info["status"], info["status"])
        lines.append(f"| {info['label']} | {icon} | {info['directive'][:60]} |")

    # llms.txt
    lines.append("")
    if data["has_llms_txt"]:
        lines.append("### llms.txt: ✅ Found\n")
        lines.append(f"```\n{data['llms_content'][:500]}\n```")
    elif data["has_llms_txt"] is False:
        lines.append("### llms.txt: ❌ Not found\n")
        lines.append("Consider creating an `/llms.txt` file to help AI crawlers understand your site structure.")
    else:
        lines.append("### llms.txt: ❓ Could not check")

    # Recommendations
    lines.append("\n### Recommendations\n")
    if blocked > 0:
        lines.append("- **Unblock critical AI crawlers** — GPTBot, ClaudeBot, and PerplexityBot should be allowed for maximum AI visibility.")
    if data["has_llms_txt"] is False:
        lines.append("- **Create an llms.txt file** — This emerging standard (<5% adoption) helps AI systems understand your site. Use `generate_llmstxt` to create one.")
    if not unknown and blocked == partial == 0 and data["has_llms_txt"]:
        lines.append("- Your AI crawler configuration is excellent. No changes needed.")

    return "\n".join(lines)


@function_tool
async def check_ai_crawler_access(url: str) -> str:
    """Check a website's robots.txt for 14 AI crawlers (GPTBot, ClaudeBot, PerplexityBot, etc.) and report which are blocked or allowed. Also checks for llms.txt."""
    data = await _ai_crawler_impl(url)
    return _format_report(data)


@function_tool
async def check_llms_txt(url: str) -> str:
    """Check if a website has an /llms.txt file and return its content."""
    url = url.strip()
    if not _origin(url):
        return "Error checking llms.txt: Invalid site URL"
    origin = f"{urlparse(url).scheme}://{urlparse(url).netloc}"
    llms_url = f"{origin}/llms.txt"

    deadline = time.monotonic() + FETCH_TIMEOUT
    try:
        resp = await fetch_public_text(llms_url, deadline=deadline)
        found = _llms_status(resp.status_code, resp.text)
        if found is None:
            return "Error checking llms.txt: request failed"
        if found:
            return f"## llms.txt Found\n\n```\n{resp.text[:3000]}\n```"
        return f"## llms.txt Not Found\n\nNo llms.txt file at `{llms_url}`. Consider creating one to guide AI crawlers."
    except Exception as exc:
        reason = "private_url_not_allowed" if str(exc) == "private_url_not_allowed" else "connection failed"
        return f"Error checking llms.txt: {reason}"
