"""Multi-page site audit — content depth, internal link topology, meta duplicates, CTA detection.

Crawls pages from sitemap.xml (or homepage links as fallback) and performs
cross-page analysis that single-page audits cannot do.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from html.parser import HTMLParser
from urllib.parse import urljoin, urlparse

from agents import function_tool

from opencmo.tools import tavily_helper
from opencmo.tools.public_fetch import FETCH_TIMEOUT, PublicFetchPool, fetch_public_text, public_target

logger = logging.getLogger(__name__)

_AUDIT_TIMEOUT = 90.0
_MAX_PAGES = 30  # cap to avoid excessive crawl time
_CONTENT_DEPTH_THRESHOLD = 800  # words — per the growth checklist standard


# ---------------------------------------------------------------------------
# Lightweight HTML parser for per-page signals
# ---------------------------------------------------------------------------

def _origin(url: str) -> tuple[str, str, int] | None:
    try:
        parsed = urlparse(url)
        if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username is not None:
            return None
        if parsed.port not in {None, 80, 443} or any(c.isspace() for c in parsed.netloc):
            return None
        return parsed.scheme, parsed.hostname, parsed.port or (443 if parsed.scheme == "https" else 80)
    except ValueError:
        return None


_HIDDEN_TAGS = {"script", "style", "template", "noscript"}
_BLOCK_TAGS = {
    "h1", "h2", "h3", "h4", "h5", "h6", "p", "div", "br", "li", "tr", "td", "th", "section", "article",
    "header", "footer", "nav", "aside", "main", "blockquote", "pre", "hr", "figure", "figcaption", "dt", "dd",
}


class _PageMeta(HTMLParser):
    """Extract meta title, description, H1, and internal links from HTML."""

    def __init__(self, base_url: str):
        super().__init__()
        self._base = base_url
        self._origin = _origin(base_url)
        self.title = ""
        self.meta_description = ""
        self.h1s: list[str] = []
        self.internal_links: list[str] = []
        self.external_links: list[str] = []
        self._capture_title = False
        self._heading: tuple[str, int] | None = None
        self._hidden: list[str] = []
        self._hidden_counts: Counter[str] = Counter()
        self.has_app_markup = False
        self.markdown: list[str] = []
        self.visible: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]):
        if tag in _HIDDEN_TAGS:
            if not self._hidden and tag == "script":
                self.has_app_markup = True
            self._hidden.append(tag)
            self._hidden_counts[tag] += 1
            return
        if self._hidden:
            return
        attr_dict = {k: (v or "") for k, v in attrs}
        if attr_dict.get("id", "").lower() in {"root", "app", "__next", "__nuxt"}:
            self.has_app_markup = True
        if tag in _BLOCK_TAGS:
            # A line break can be part of a multiline heading.
            if tag != "br":
                self._flush_heading()
            self.visible.append(" ")
        if tag in {"h1", "h2", "h3", "h4"}:
            self._heading = (tag, len(self.visible))
        elif not self._heading:
            if tag == "li":
                self.markdown.append("\n- ")
            elif tag in {"b", "strong", "i", "em"}:
                self.markdown.append("**")
            elif tag in _BLOCK_TAGS:
                self.markdown.append("\n")

        if tag == "title":
            self._capture_title = True
        if tag == "meta":
            name = attr_dict.get("name", "").lower()
            if name == "description":
                self.meta_description = attr_dict.get("content", "")
        if tag == "a":
            self.add_link(attr_dict.get("href", "").strip())

    def add_link(self, href: str):
        if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
            return
        try:
            resolved = urljoin(self._base, href).split("#")[0].split("?")[0]
        except ValueError:
            return
        origin = _origin(resolved)
        if origin is None:
            return
        if origin == self._origin:
            self.internal_links.append(resolved)
        else:
            self.external_links.append(resolved)

    def handle_data(self, data: str):
        if self._hidden:
            return
        if self._capture_title:
            self.title += data.strip()
            return
        if not self._heading:
            self.markdown.append(data)
        self.visible.append(data)

    def _flush_heading(self):
        if self._heading is None:
            return
        heading, start = self._heading
        self._heading = None
        text = " ".join("".join(self.visible[start:]).split())
        if heading == "h1":
            self.h1s.append(text)
        self.markdown.append("\n\n" + "#" * int(heading[1]) + " " + text + "\n\n")

    def close(self):
        super().close()
        self._flush_heading()

    def handle_endtag(self, tag: str):
        if self._hidden:
            # Ignore stray closers without repeatedly scanning a deep stack.
            # A matching ancestor also closes its unclosed children.
            if self._hidden_counts[tag]:
                while self._hidden:
                    closed = self._hidden.pop()
                    self._hidden_counts[closed] -= 1
                    if closed == tag:
                        break
            return
        if tag in _BLOCK_TAGS:
            self.visible.append(" ")
        if self._heading:
            if tag in _BLOCK_TAGS and tag != "br":
                self._flush_heading()
        elif tag in _BLOCK_TAGS:
            self.markdown.append("\n\n")
        elif tag in {"b", "strong", "i", "em"}:
            self.markdown.append("**")
        if tag == "title":
            self._capture_title = False


async def _extract_shell(parser: _PageMeta, *, deadline: float | None = None) -> str | None:
    """Use configured remote extraction only for a sparse, successfully fetched app shell."""
    if not parser.has_app_markup or len(" ".join("".join(parser.visible).split())) >= 100:
        return None

    async def extract():
        await public_target(parser._base)
        return await tavily_helper.tavily_extract(parser._base, extract_depth="advanced", format="markdown")

    try:
        remaining = FETCH_TIMEOUT if deadline is None else min(FETCH_TIMEOUT, deadline - time.monotonic())
        if remaining > 0 and tavily_helper.tavily_available():
            markdown = await asyncio.wait_for(extract(), remaining)
            if isinstance(markdown, str) and len(markdown[:50000].strip()) >= 100:
                return markdown[:50000]
    except Exception as exc:
        logger.debug("Remote extraction unavailable (%s)", type(exc).__name__)
    return None


async def _get_sitemap_urls(base_url: str, *, deadline: float | None = None, pool: PublicFetchPool | None = None) -> list[str]:
    """Read only the same-origin page entries in a public URL set."""
    try:
        resp = await asyncio.wait_for(
            fetch_public_text(urljoin(base_url, "/sitemap.xml"), deadline=deadline, pool=pool), FETCH_TIMEOUT,
        )
        if resp.status_code != 200 or "<!DOCTYPE" in resp.text:
            return []
        root = ET.fromstring(resp.text)
        if root.tag.split("}")[-1] != "urlset":
            return []
        origin = _origin(base_url)
        urls = {}
        for loc in root.iterfind("{*}url/{*}loc"):
            url = (loc.text or "").strip().split("#")[0]
            if origin and _origin(url) == origin:
                urls.setdefault(url.rstrip("/"), url)
                if len(urls) >= _MAX_PAGES:
                    break
        return list(urls.values())
    except Exception as exc:
        logger.debug("Sitemap unavailable (%s)", type(exc).__name__)
        return []


async def _crawl_page(url: str, *, deadline: float | None = None, pool: PublicFetchPool | None = None) -> dict | None:
    """Read static HTML and optionally supplement app shells with remote Markdown."""
    try:
        response = await asyncio.wait_for(fetch_public_text(url, deadline=deadline, pool=pool), FETCH_TIMEOUT)
        if response.status_code != 200 or not response.text.strip():
            return None
        content_type = response.headers.get("content-type", "").partition(";")[0].strip().lower()
        if content_type and content_type not in {"text/html", "application/xhtml+xml", "text/plain"}:
            return None
        final_url = str(response.url)
        parser = _PageMeta(final_url)
        parser.feed(response.text)
        parser.close()
        content = "".join(parser.visible)
        rendered = await _extract_shell(parser, deadline=deadline)
        if rendered:
            for href in re.findall(r"(?<!!)\[[^\[\]\n]*\]\(([^\s)]+)\)", rendered):
                parser.add_link(href)
            content = re.sub(r"\[([^\[\]\n]*)\]\([^\s)]+\)", r"\1", rendered)
            content = re.sub(r"^#{1,6}\s+", "", content, flags=re.MULTILINE)
        if not content.strip() and not parser.internal_links and not parser.title:
            return None
        return {
            "url": final_url,
            "title": parser.title,
            "meta_description": parser.meta_description,
            "h1s": parser.h1s,
            "word_count": len(content.split()),
            "internal_links": list(dict.fromkeys(parser.internal_links)),
            "external_links": list(dict.fromkeys(parser.external_links)),
        }
    except Exception as exc:
        logger.debug("Page unavailable (%s)", type(exc).__name__)
        return None


# ---------------------------------------------------------------------------
# Analysis functions
# ---------------------------------------------------------------------------

def _analyze_content_depth(pages: list[dict]) -> dict:
    """Check word counts against the 800-word threshold."""
    thin_pages = [p for p in pages if p["word_count"] < _CONTENT_DEPTH_THRESHOLD]
    adequate_pages = [p for p in pages if p["word_count"] >= _CONTENT_DEPTH_THRESHOLD]
    return {
        "total_pages": len(pages),
        "adequate_count": len(adequate_pages),
        "thin_count": len(thin_pages),
        "thin_pages": [
            {"url": p["url"], "title": p["title"], "word_count": p["word_count"]}
            for p in sorted(thin_pages, key=lambda x: x["word_count"])
        ],
        "avg_word_count": round(sum(p["word_count"] for p in pages) / len(pages)) if pages else 0,
    }


def _analyze_meta_duplicates(pages: list[dict]) -> dict:
    """Find duplicate meta titles and descriptions across pages."""
    title_map: dict[str, list[str]] = defaultdict(list)
    desc_map: dict[str, list[str]] = defaultdict(list)

    for p in pages:
        t = p["title"].strip()
        d = p["meta_description"].strip()
        if t:
            title_map[t].append(p["url"])
        if d:
            desc_map[d].append(p["url"])

    dup_titles = {k: v for k, v in title_map.items() if len(v) > 1}
    dup_descs = {k: v for k, v in desc_map.items() if len(v) > 1}
    missing_titles = [p["url"] for p in pages if not p["title"].strip()]
    missing_descs = [p["url"] for p in pages if not p["meta_description"].strip()]

    return {
        "duplicate_titles": dup_titles,
        "duplicate_descriptions": dup_descs,
        "missing_titles": missing_titles,
        "missing_descriptions": missing_descs,
    }


def _analyze_internal_links(pages: list[dict]) -> dict:
    """Build internal link graph and identify orphan / poorly-linked pages."""
    crawled_urls = sorted({p["url"] for p in pages})
    # Normalize trailing slashes for matching
    normalized = {u.rstrip("/"): u for u in crawled_urls}

    # Build adjacency: who links to whom
    inbound: dict[str, set[str]] = defaultdict(set)  # target -> set of sources
    outbound: dict[str, set[str]] = defaultdict(set)  # source -> set of targets

    for p in pages:
        src = p["url"]
        for link in p["internal_links"]:
            # Match against crawled pages
            target = normalized.get(link.rstrip("/"))
            if target and target != src:
                outbound[src].add(target)
                inbound[target].add(src)

    orphan_pages = [u for u in crawled_urls if len(inbound.get(u, set())) == 0]
    low_inbound = [
        {"url": u, "inbound_count": len(inbound.get(u, set()))}
        for u in crawled_urls
        if 0 < len(inbound.get(u, set())) <= 1
    ]

    # Find pairs of important pages that don't link to each other
    missing_cross_links = []
    important = [p for p in pages if p["word_count"] >= _CONTENT_DEPTH_THRESHOLD]
    for i, a in enumerate(important):
        for b in important[i + 1:]:
            a_to_b = b["url"] in outbound.get(a["url"], set())
            b_to_a = a["url"] in outbound.get(b["url"], set())
            if not a_to_b and not b_to_a:
                missing_cross_links.append((a["url"], b["url"]))

    return {
        "total_crawled": len(crawled_urls),
        "orphan_pages": orphan_pages,
        "low_inbound_pages": low_inbound,
        "missing_cross_links": missing_cross_links[:10],  # cap output
        "avg_inbound": round(sum(len(v) for v in inbound.values()) / len(crawled_urls), 1) if crawled_urls else 0,
        "avg_outbound": round(sum(len(v) for v in outbound.values()) / len(crawled_urls), 1) if crawled_urls else 0,
    }


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------

def _format_site_audit(
    content_depth: dict,
    meta_dups: dict,
    link_topology: dict,
) -> str:
    """Format multi-page audit results as markdown."""
    lines = ["# Multi-Page Site Audit\n"]

    # ── Content Depth ─────────────────────────────────────────────
    lines.append("## Content Depth Analysis\n")
    cd = content_depth
    lines.append(f"**{cd['adequate_count']}/{cd['total_pages']}** pages meet the {_CONTENT_DEPTH_THRESHOLD}-word depth threshold. "
                 f"Average word count: **{cd['avg_word_count']}** words.\n")

    if cd["thin_pages"]:
        lines.append("### Thin pages (< 800 words)\n")
        lines.append("| URL | Title | Words |")
        lines.append("|-----|-------|-------|")
        for p in cd["thin_pages"][:15]:
            title = p["title"][:50] or "(no title)"
            lines.append(f"| {p['url']} | {title} | {p['word_count']} |")
    else:
        lines.append("All crawled pages have adequate content depth.")

    # ── Meta Duplicates ───────────────────────────────────────────
    lines.append("\n## Meta Title & Description Audit\n")
    md = meta_dups
    if md["duplicate_titles"]:
        lines.append(f"### Duplicate Titles ({len(md['duplicate_titles'])} groups)\n")
        for title, urls in list(md["duplicate_titles"].items())[:5]:
            lines.append(f"**\"{title[:60]}\"** — used on {len(urls)} pages:")
            for u in urls[:3]:
                lines.append(f"  - {u}")
    else:
        lines.append("No duplicate titles found.")

    if md["duplicate_descriptions"]:
        lines.append(f"\n### Duplicate Descriptions ({len(md['duplicate_descriptions'])} groups)\n")
        for desc, urls in list(md["duplicate_descriptions"].items())[:5]:
            lines.append(f"**\"{desc[:60]}...\"** — used on {len(urls)} pages:")
            for u in urls[:3]:
                lines.append(f"  - {u}")

    if md["missing_titles"]:
        lines.append(f"\n**{len(md['missing_titles'])}** pages missing title tag:")
        for u in md["missing_titles"][:5]:
            lines.append(f"  - {u}")

    if md["missing_descriptions"]:
        lines.append(f"\n**{len(md['missing_descriptions'])}** pages missing meta description:")
        for u in md["missing_descriptions"][:5]:
            lines.append(f"  - {u}")

    # ── Internal Link Topology ────────────────────────────────────
    lines.append("\n## Internal Link Topology\n")
    lt = link_topology
    lines.append(f"Analyzed **{lt['total_crawled']}** pages. "
                 f"Avg inbound links: **{lt['avg_inbound']}**, avg outbound: **{lt['avg_outbound']}**.\n")

    if lt["orphan_pages"]:
        lines.append(f"### Orphan Pages ({len(lt['orphan_pages'])} — zero inbound links)\n")
        lines.append("These pages are not linked from any other page on the site:\n")
        for u in lt["orphan_pages"][:10]:
            lines.append(f"- {u}")
    else:
        lines.append("No orphan pages detected.")

    if lt["low_inbound_pages"]:
        lines.append("\n### Low-Authority Pages (only 1 inbound link)\n")
        for p in lt["low_inbound_pages"][:10]:
            lines.append(f"- {p['url']} ({p['inbound_count']} inbound)")

    if lt["missing_cross_links"]:
        lines.append("\n### Missing Cross-Links Between Core Pages\n")
        lines.append("These content-rich pages don't link to each other:\n")
        for a, b in lt["missing_cross_links"][:8]:
            lines.append(f"- {a} ↔ {b}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

async def _site_audit_impl(base_url: str) -> dict:
    """Run multi-page audit. Returns structured results."""
    base_url = base_url.strip()
    if not _origin(base_url):
        return {"error": "Invalid site URL"}
    deadline = time.monotonic() + _AUDIT_TIMEOUT
    async with PublicFetchPool() as pool:
        homepage = await _crawl_page(base_url, deadline=deadline, pool=pool)
        if homepage:
            base_url = homepage["url"]
        urls = await _get_sitemap_urls(base_url, deadline=deadline, pool=pool)
        if not urls and homepage:
            urls = homepage["internal_links"]
        urls = [u for u in urls if u.rstrip("/") != base_url.rstrip("/")][:_MAX_PAGES - 1]
        sem = asyncio.Semaphore(3)

        async def _limited_crawl(url: str):
            async with sem:
                return await _crawl_page(url, deadline=deadline, pool=pool)

        results = await asyncio.gather(*(_limited_crawl(u) for u in urls))
    pages_by_url = {}
    for page in [homepage, *results]:
        if page and _origin(page["url"]) == _origin(base_url):
            pages_by_url.setdefault(page["url"].rstrip("/"), page)
    pages = list(pages_by_url.values())

    if not pages:
        return {"error": "Could not crawl any pages"}

    content_depth = _analyze_content_depth(pages)
    meta_dups = _analyze_meta_duplicates(pages)
    link_topology = _analyze_internal_links(pages)

    return {
        "pages_crawled": len(pages),
        "content_depth": content_depth,
        "meta_duplicates": meta_dups,
        "link_topology": link_topology,
    }


@function_tool
async def audit_site_pages(url: str) -> str:
    """Multi-page site audit: read pages from sitemap.xml and analyze content depth (800-word threshold), meta title/description duplicates, and internal link topology (orphan pages, missing cross-links). Use this for a site-wide health check beyond single-page SEO.

    Args:
        url: The homepage or base URL of the site to audit.
    """
    data = await _site_audit_impl(url)
    if data.get("error"):
        return f"Site audit failed: {data['error']}"
    return _format_site_audit(
        data["content_depth"],
        data["meta_duplicates"],
        data["link_topology"],
    )
