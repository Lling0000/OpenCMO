"""Trend research tool — open-ended topic exploration & viral discovery across community platforms."""

from __future__ import annotations

import asyncio
import json
import math
import re
from dataclasses import dataclass

from agents import function_tool

from opencmo.tools.community_providers import (
    PROVIDER_REGISTRY,
    DiscussionHit,
    ProviderError,
)
from opencmo.tools.community_scoring import (
    detect_convergence_clusters,
    rescore_hits,
    trigram_jaccard,
)

# ---------------------------------------------------------------------------
# Query cleaning, compound extraction & expansion
# ---------------------------------------------------------------------------

_QUESTION_PREFIX_RE = re.compile(
    r"^(?:what\s+(?:is|are)\s+(?:the\s+)?(?:best|top)?|"
    r"how\s+(?:do\s+i|to|can\s+i)|"
    r"why\s+(?:is|are|do)|"
    r"anyone\s+(?:using|tried|recommend)|"
    r"looking\s+for(?:\s+a|\s+an)?|"
    r"recommendations?\s+for)\s+",
    re.IGNORECASE,
)
_TRAILING_NOISE_RE = re.compile(
    r"\s+(?:in\s+20\d{2}|right\s+now|these\s+days|for\s+me)\s*[?!.]*$",
    re.IGNORECASE,
)
_COMPOUND_TERM_RE = re.compile(r"\b([A-Z][a-zA-Z0-9]+(?:\s+[A-Z][a-zA-Z0-9]+)+)\b")


def extract_core_subject(topic: str) -> str:
    """Strip conversational question prefixes and trailing filler to isolate searchable subject."""
    cleaned = (topic or "").strip().rstrip("?!.。？！")
    cleaned = _QUESTION_PREFIX_RE.sub("", cleaned).strip()
    cleaned = _TRAILING_NOISE_RE.sub("", cleaned).strip()
    cleaned = re.sub(
        r"^(?:the\s+)?(?:(?:best|top)\s+)?(?:tools?|apps?|software|platforms?|products?)\s+(?:for|to)\s+",
        "",
        cleaned,
        flags=re.IGNORECASE,
    ).strip()
    return cleaned or (topic or "").strip()


def extract_compound_terms(topic: str) -> list[str]:
    """Extract multi-word proper nouns / brand compounds suitable for quoted search."""
    terms: list[str] = []
    seen: set[str] = set()
    for match in _COMPOUND_TERM_RE.finditer(topic or ""):
        term = match.group(1).strip()
        key = term.lower()
        if term and key not in seen:
            seen.add(key)
            terms.append(term)
    return terms


def expand_queries(topic: str) -> list[str]:
    """Generate 2-4 search query variants from a topic without LLM calls."""
    topic = topic.strip()
    queries = [topic]

    # Comparative mode: "X vs Y" → search each independently
    vs_match = re.match(r"(.+?)\s+(?:vs\.?|versus|compared?\s+to)\s+(.+)", topic, re.IGNORECASE)
    if vs_match:
        queries.append(vs_match.group(1).strip())
        queries.append(vs_match.group(2).strip())
        return queries

    core = extract_core_subject(topic)
    if core and core.lower() != topic.lower():
        queries.append(core)

    compounds = extract_compound_terms(core)
    for comp in compounds[:1]:
        quoted = f'"{comp}"'
        if quoted not in queries:
            queries.append(quoted)

    words = core.split()
    if len(words) >= 2 and f"{core} review" not in queries:
        queries.append(f"{core} review")
    if len(words) <= 4:
        best_q = f"best {core} tools"
        if best_q not in queries:
            queries.append(best_q)

    return queries[:4]


def is_comparative(topic: str) -> bool:
    """Check if the topic is a comparative query."""
    return bool(re.search(r"\b(?:vs\.?|versus|compared?\s+to)\b", topic, re.IGNORECASE))


# ---------------------------------------------------------------------------
# Discovery velocity, floor gate & MMR diversity selection
# ---------------------------------------------------------------------------


def engagement_velocity_score(hit: DiscussionHit, source_count: int = 1) -> float:
    """Compute burst velocity: signal / sqrt(age_days + 1) with <7d 1.5x pulse & cross-source multiplier."""
    raw = max(0, hit.raw_score or 0)
    comments = max(0, hit.comments_count or 0)
    signal = max(1.0, float(raw + comments * 2))
    age = max(0, hit.age_days or 0)
    recency_boost = 1.5 if age < 7 else 1.0
    cross_boost = 1.0 + 0.15 * max(0, source_count - 1)
    return (signal / math.sqrt(age + 1.0)) * recency_boost * cross_boost


def passes_discovery_floor(cluster_hits: list[DiscussionHit]) -> bool:
    """Honest admission gate: total_engagement >= 25 AND (source_count >= 2 OR max_single_engagement >= 200)."""
    if not cluster_hits:
        return False
    engagements = [
        max(0, h.raw_score or 0) + max(0, h.comments_count or 0)
        for h in cluster_hits
    ]
    total_engagement = sum(engagements)
    source_count = len({h.platform for h in cluster_hits})
    max_single_engagement = max(engagements, default=0)
    return total_engagement >= 25 and (source_count >= 2 or max_single_engagement >= 200)


@dataclass
class _DiscoveryCluster:
    cluster_id: int
    representative: DiscussionHit
    hits: list[DiscussionHit]
    velocity: float
    total_engagement: int
    source_count: int
    uncertainty_tags: list[str]
    is_breakout: bool


def _build_discovery_clusters(
    hits: list[DiscussionHit],
    convergence_threshold: float = 0.5,
) -> list[_DiscoveryCluster]:
    if not hits:
        return []
    cluster_map = detect_convergence_clusters(hits, threshold=convergence_threshold)
    grouped: dict[int, list[DiscussionHit]] = {}
    for idx, cid in cluster_map.items():
        grouped.setdefault(cid, []).append(hits[idx])

    clusters: list[_DiscoveryCluster] = []
    for cid, c_hits in grouped.items():
        if not passes_discovery_floor(c_hits):
            continue
        source_count = len({h.platform for h in c_hits})
        total_engagement = sum(
            max(0, h.raw_score or 0) + max(0, h.comments_count or 0)
            for h in c_hits
        )
        rep = max(
            c_hits,
            key=lambda h: (
                engagement_velocity_score(h, source_count=source_count),
                h.engagement_score or 0,
            ),
        )
        vel = max(engagement_velocity_score(h, source_count=source_count) for h in c_hits)
        uncertainty: list[str] = []
        if source_count == 1:
            uncertainty.append("single-source")
        if len(c_hits) < 2 or total_engagement < 50:
            uncertainty.append("thin-evidence")
        is_breakout = any(
            bool((h.metrics or {}).get("breakout"))
            for h in c_hits
            if isinstance(getattr(h, "metrics", None), dict)
        )
        clusters.append(_DiscoveryCluster(
            cluster_id=cid,
            representative=rep,
            hits=c_hits,
            velocity=vel,
            total_engagement=total_engagement,
            source_count=source_count,
            uncertainty_tags=uncertainty,
            is_breakout=is_breakout,
        ))

    clusters.sort(key=lambda c: (-c.velocity, -c.total_engagement))
    return clusters


def _mmr_select_clusters(
    clusters: list[_DiscoveryCluster],
    k: int = 8,
    lam: float = 0.7,
) -> list[_DiscoveryCluster]:
    """Select diverse representative clusters using Maximal Marginal Relevance."""
    if len(clusters) <= k:
        return clusters

    max_vel = max((c.velocity for c in clusters), default=1.0) or 1.0
    selected: list[_DiscoveryCluster] = []
    remaining = list(clusters)

    while remaining and len(selected) < k:
        if not selected:
            best = remaining.pop(0)
            selected.append(best)
            continue

        best_idx = 0
        best_score = -1e9
        for idx, cand in enumerate(remaining):
            rel = cand.velocity / max_vel
            max_sim = max(
                trigram_jaccard(cand.representative.title, sel.representative.title)
                for sel in selected
            )
            mmr = lam * rel - (1.0 - lam) * max_sim
            if mmr > best_score:
                best_score = mmr
                best_idx = idx
        selected.append(remaining.pop(best_idx))

    return selected


# ---------------------------------------------------------------------------
# Core implementation
# ---------------------------------------------------------------------------


async def _research_trend_impl(
    topic: str,
    time_window_days: int = 30,
    platforms: str = "all",
    mode: str = "summary",
) -> str:
    """Core trend research logic with concurrent Semaphore(6) execution."""
    from opencmo.scrape_config import get_scrape_profile

    profile = get_scrape_profile()
    halflife = getattr(profile, "scoring_recency_halflife_days", 23.0)
    convergence_threshold = getattr(profile, "scoring_convergence_threshold", 0.5)

    # Determine which providers to use
    platform_set = None
    if platforms != "all":
        platform_set = {p.strip().lower() for p in platforms.split(",")}

    active_providers = [
        p for p in PROVIDER_REGISTRY
        if p.is_enabled and (platform_set is None or p.name in platform_set)
    ]

    if not active_providers:
        return json.dumps({
            "error": "No enabled providers match the requested platforms.",
            "available": [p.name for p in PROVIDER_REGISTRY if p.is_enabled],
        })

    # Expand queries and execute concurrently with Semaphore(6)
    queries = expand_queries(topic)
    sem = asyncio.Semaphore(6)

    async def _run_one(provider, query: str):
        async with sem:
            pr = await provider.search(query, topic)
            return provider.name, pr

    tasks = [_run_one(provider, query) for provider in active_providers for query in queries]
    outcomes = await asyncio.gather(*tasks, return_exceptions=True)

    all_hits: list[DiscussionHit] = []
    all_errors: list[ProviderError] = []
    task_providers = [provider.name for provider in active_providers for _ in queries]

    for idx, outcome in enumerate(outcomes):
        pname = task_providers[idx]
        if isinstance(outcome, BaseException):
            all_errors.append(ProviderError(provider=pname, errors=[str(outcome)]))
            continue
        _, pr = outcome
        all_hits.extend(pr.hits)
        if pr.errors:
            all_errors.append(ProviderError(provider=pname, errors=pr.errors))

    # Filter by time window
    if time_window_days > 0:
        all_hits = [
            h for h in all_hits
            if h.age_days is None or h.age_days <= time_window_days or h.age_days == 0
        ]

    # Deduplicate by (platform, detail_id)
    seen: dict[tuple[str, str], DiscussionHit] = {}
    for h in all_hits:
        key = (h.platform, h.detail_id)
        existing = seen.get(key)
        if existing is None or (h.raw_score or 0) > (existing.raw_score or 0):
            seen[key] = h
    deduped = list(seen.values())

    # Rescore with multi-signal scoring
    rescore_hits(deduped, topic, halflife_days=halflife, convergence_threshold=convergence_threshold)

    # Sort by engagement_score descending
    deduped.sort(key=lambda h: -(h.engagement_score or 0))

    # Build output based on mode
    if mode == "discovery":
        return _format_discovery(topic, deduped, all_errors, time_window_days, convergence_threshold)
    elif mode == "comparative" or is_comparative(topic):
        return _format_comparative(topic, deduped, all_errors)
    else:
        return _format_summary(topic, deduped, all_errors, time_window_days)


def _extract_pulled_quotes(hits: list[DiscussionHit], limit: int = 6) -> list[str]:
    """Extract up to `limit` high-signal verbatim quote lines from hits."""
    quotes: list[str] = []
    seen_snippets: set[str] = set()
    ordered = sorted(
        hits,
        key=lambda h: ((h.raw_score or 0) + (h.comments_count or 0), h.engagement_score or 0),
        reverse=True,
    )
    for h in ordered:
        snippet = (h.preview or h.title or "").strip().replace("\n", " ")
        snippet = re.sub(r"\s+", " ", snippet)
        if len(snippet) < 20:
            continue
        short = snippet[:200] + ("..." if len(snippet) > 200 else "")
        key = short[:60].lower()
        if key in seen_snippets:
            continue
        seen_snippets.add(key)
        author_label = f"@{h.author}" if h.author else h.platform
        quotes.append(f'- [{h.platform}] {author_label}: "{short}" ([source]({h.url}))')
        if len(quotes) >= limit:
            break
    return quotes


def _format_discovery(
    topic: str,
    hits: list[DiscussionHit],
    errors: list[ProviderError],
    time_window_days: int,
    convergence_threshold: float = 0.5,
) -> str:
    """Format viral discovery briefing with velocity, floor filtering, MMR clusters, quotes & angles."""
    platform_counts: dict[str, int] = {}
    for h in hits:
        platform_counts[h.platform] = platform_counts.get(h.platform, 0) + 1

    lines = [
        f"# Trend Research: {topic}",
        f"**Mode**: discovery · **Time window**: last {time_window_days} days",
        f"**Total discussions found**: {len(hits)}",
        f"**Platform distribution**: {', '.join(f'{k} ({v})' for k, v in sorted(platform_counts.items())) or 'none'}",
        "",
    ]
    if errors:
        error_platforms = sorted({e.provider for e in errors})
        lines.append(f"**Provider errors**: {', '.join(error_platforms)}\n")

    qualified = _build_discovery_clusters(hits, convergence_threshold=convergence_threshold)
    selected = _mmr_select_clusters(qualified, k=8)

    lines.append("## Rising & Breakout Clusters\n")
    if not selected:
        lines.append(
            "No topics met the honest discovery floor "
            "(requires total engagement >= 25 and either >= 2 platforms or >= 200 single-source engagement)."
        )
        lines.append("")
    else:
        for idx, cluster in enumerate(selected, 1):
            rep = cluster.representative
            platforms_str = ", ".join(sorted({h.platform for h in cluster.hits}))
            tags = list(cluster.uncertainty_tags)
            if cluster.is_breakout:
                tags.insert(0, "breakout")
            tag_str = f" · [{', '.join(tags)}]" if tags else ""
            lines.append(
                f"{idx}. **[{rep.title}]({rep.url})** "
                f"(velocity: {cluster.velocity:.1f}, engagement: {cluster.total_engagement}, "
                f"sources: {cluster.source_count} [{platforms_str}]{tag_str})"
            )
        lines.append("")

    # Pulled Quotes
    quotes = _extract_pulled_quotes(hits, limit=6)
    lines.append("## Hot Quotes (Pulled Quotes)\n")
    if quotes:
        lines.extend(quotes)
    else:
        lines.append("- No verbatim community quotes available in this window.")
    lines.append("")

    # Pitch-vs-Pulse
    positive_cues = ("love", "great", "fast", "switched", "best", "saved", "recommend")
    friction_cues = ("expensive", "broken", "slow", "issue", "bug", "hate", "alternative", "frustrated", "pricing")
    pos_count = sum(1 for h in hits if any(c in f"{h.title} {h.preview}".lower() for c in positive_cues))
    neg_count = sum(1 for h in hits if any(c in f"{h.title} {h.preview}".lower() for c in friction_cues))
    lines.extend([
        "## Pitch-vs-Pulse",
        f"- **Topic / Pitch focus**: `{topic}`",
        f"- **Community Pulse**: {pos_count} praise/adoption signals vs. {neg_count} friction/alternative-seeking signals across {len(platform_counts)} platforms.",
        "",
    ])

    # Content Angles
    lines.append("## Content Angles\n")
    if selected:
        for idx, cluster in enumerate(selected[:4], 1):
            rep = cluster.representative
            lines.append(
                f"{idx}. **Breakdown / Evidence Post**: \"{rep.title[:80]}\" — "
                f"anchor on {cluster.total_engagement} community interactions across {cluster.source_count} source(s)."
            )
    else:
        lines.append(f"1. **Exploratory Question Post**: Ask practitioners what workflow gaps remain around `{topic}`.")
    lines.append("")

    return "\n".join(lines)


def _format_summary(
    topic: str,
    hits: list[DiscussionHit],
    errors: list[ProviderError],
    time_window_days: int,
) -> str:
    """Format hits as a summary briefing."""
    platform_counts: dict[str, int] = {}
    for h in hits:
        platform_counts[h.platform] = platform_counts.get(h.platform, 0) + 1

    lines = [
        f"# Trend Research: {topic}",
        f"**Time window**: last {time_window_days} days",
        f"**Total discussions found**: {len(hits)}",
        f"**Platform distribution**: {', '.join(f'{k} ({v})' for k, v in sorted(platform_counts.items()))}",
        "",
    ]

    if errors:
        error_platforms = {e.provider for e in errors}
        lines.append(f"**Provider errors**: {', '.join(error_platforms)}\n")

    # Top discussions
    top = hits[:20]
    if top:
        lines.append("## Top Discussions\n")
        lines.append("| # | Platform | Title | Score | Comments | Age |")
        lines.append("|---|----------|-------|-------|----------|-----|")
        for i, h in enumerate(top, 1):
            title_short = h.title[:60] + ("..." if len(h.title) > 60 else "")
            age = f"{h.age_days}d" if (h.age_days is not None and h.age_days > 0) else "?"
            lines.append(
                f"| {i} | {h.platform} | [{title_short}]({h.url}) "
                f"| {h.engagement_score} | {h.comments_count} | {age} |"
            )

    # Pulled Quotes
    quotes = _extract_pulled_quotes(hits, limit=6)
    if quotes:
        lines.append("\n## Hot Quotes (Pulled Quotes)\n")
        lines.extend(quotes)

    # Platform breakdown
    lines.append("\n## By Platform\n")
    for platform in sorted(platform_counts.keys()):
        platform_hits = [h for h in hits if h.platform == platform][:5]
        lines.append(f"### {platform.title()} ({platform_counts[platform]} results)\n")
        for h in platform_hits:
            lines.append(f"- [{h.title[:80]}]({h.url}) — score {h.engagement_score}, {h.comments_count} comments")
        lines.append("")

    return "\n".join(lines)


def _format_comparative(
    topic: str,
    hits: list[DiscussionHit],
    errors: list[ProviderError],
) -> str:
    """Format comparative analysis for 'X vs Y' queries."""
    parts = re.split(r"\s+(?:vs\.?|versus|compared?\s+to)\s+", topic, flags=re.IGNORECASE)
    if len(parts) < 2:
        return _format_summary(topic, hits, errors, 30)

    side_a, side_b = parts[0].strip(), parts[1].strip()

    def classify(h: DiscussionHit) -> str:
        text = f"{h.title} {h.preview}".lower()
        has_a = side_a.lower() in text
        has_b = side_b.lower() in text
        if has_a and has_b:
            return "both"
        elif has_a:
            return "a"
        elif has_b:
            return "b"
        return "both"

    hits_a = [h for h in hits if classify(h) in ("a", "both")]
    hits_b = [h for h in hits if classify(h) in ("b", "both")]

    lines = [
        f"# Comparative Analysis: {side_a} vs {side_b}",
        f"**Total discussions**: {len(hits)}",
        "",
        f"## {side_a} ({len(hits_a)} mentions)\n",
    ]

    for h in hits_a[:10]:
        lines.append(f"- [{h.title[:80]}]({h.url}) ({h.platform}, score {h.engagement_score})")

    lines.append(f"\n## {side_b} ({len(hits_b)} mentions)\n")
    for h in hits_b[:10]:
        lines.append(f"- [{h.title[:80]}]({h.url}) ({h.platform}, score {h.engagement_score})")

    # Platform breakdown
    lines.append("\n## Platform Sentiment Signals\n")
    for platform in sorted({h.platform for h in hits}):
        p_hits = [h for h in hits if h.platform == platform]
        a_count = sum(1 for h in p_hits if classify(h) in ("a", "both"))
        b_count = sum(1 for h in p_hits if classify(h) in ("b", "both"))
        lines.append(f"- **{platform}**: {side_a} mentioned {a_count}x, {side_b} mentioned {b_count}x")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Function tool
# ---------------------------------------------------------------------------


@function_tool
async def research_trend(
    topic: str,
    time_window_days: int = 30,
    platforms: str = "all",
    mode: str = "summary",
) -> str:
    """Research a topic across community platforms and synthesize findings.

    Searches Reddit, Hacker News, Dev.to, YouTube, Bluesky, Twitter/X for
    recent discussions, ranks by multi-signal scoring (velocity, relevance,
    recency, cross-platform convergence), and produces a structured briefing.

    Args:
        topic: The topic to research (e.g. "AI code review tools", "Cursor vs Windsurf").
        time_window_days: Only include discussions from the last N days (default 30).
        platforms: Comma-separated platform names or "all" (e.g. "reddit,hackernews").
        mode: "summary" for ranked overview, "comparative" for "X vs Y" side-by-side analysis, "discovery" for viral topic discovery.
    """
    return await _research_trend_impl(topic, time_window_days, platforms, mode)
