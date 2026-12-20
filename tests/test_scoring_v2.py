"""Tests for community_scoring v2 — CJK, low-signal cap, cohort breakout, URL/SimHash/conflict guard."""

from __future__ import annotations

from opencmo.tools.community_providers import DiscussionHit
from opencmo.tools.community_scoring import (
    GENERIC_ONLY_CAP,
    LOW_SIGNAL_QUERY_TOKENS,
    _normalize_text,
    canonical_story_key,
    canonicalize_url,
    compute_cohort_signals,
    detect_convergence_clusters,
    hamming_distance,
    rescore_hits,
    simhash64,
    stories_conflict,
    text_relevance,
)


def _hit(
    *,
    platform: str = "reddit",
    title: str = "Title",
    url: str = "",
    raw_score: int = 10,
    comments_count: int = 2,
    age_days: int = 2,
    detail_id: str = "id1",
    preview: str = "",
) -> DiscussionHit:
    return DiscussionHit(
        platform=platform,
        title=title,
        url=url or f"https://{platform}.com/{detail_id}",
        engagement_score=0,
        raw_score=raw_score,
        comments_count=comments_count,
        age_days=age_days,
        author="user",
        detail_id=detail_id,
        extra_param_1="",
        extra_param_2="",
        preview=preview,
        source="test",
    )


def test_cjk_tokenization_and_relevance():
    tokens = _normalize_text("独立开发者 AI 营销监控工具评测", use_jieba=False)
    assert "独立" in tokens
    assert "开发" in tokens
    assert "营销" in tokens
    assert "ai" in tokens

    rel_match = text_relevance("营销监控工具", "独立开发者推荐使用的营销监控工具对比")
    rel_miss = text_relevance("营销监控工具", "今天晚上吃什么红烧肉菜谱")
    assert rel_match > 0.3
    assert rel_miss == 0.0


def test_generic_only_low_signal_cap():
    assert "ai" in LOW_SIGNAL_QUERY_TOKENS
    assert "best" in LOW_SIGNAL_QUERY_TOKENS
    assert "review" in LOW_SIGNAL_QUERY_TOKENS
    assert GENERIC_ONLY_CAP == 0.09

    # Only generic tokens match -> capped at 0.09
    generic_score = text_relevance("best ai tools", "best free ai tool review app")
    assert generic_score <= GENERIC_ONLY_CAP

    # Specific token matches -> NOT capped
    specific_score = text_relevance("best opencmo tools", "best opencmo workflow review")
    assert specific_score > GENERIC_ONLY_CAP


def test_cohort_signals_and_breakout_flag():
    hits = [
        _hit(platform="reddit", detail_id="r1", raw_score=10, comments_count=2),
        _hit(platform="reddit", detail_id="r2", raw_score=12, comments_count=3),
        _hit(platform="reddit", detail_id="r3", raw_score=14, comments_count=2),
        _hit(platform="reddit", detail_id="r4", raw_score=15, comments_count=3),
        _hit(platform="reddit", detail_id="r5", raw_score=16, comments_count=4),
        _hit(platform="reddit", detail_id="r_viral", raw_score=8000, comments_count=900),
    ]
    signals = compute_cohort_signals(hits)
    assert len(signals) == 6
    assert hits[-1].metrics["breakout"] is True
    assert hits[0].metrics["breakout"] is False
    assert hits[-1].metrics["cohort_score"] >= 85.0

    # Uniform small cohort should NOT trigger breakout
    uniform = [
        _hit(platform="hackernews", detail_id=f"h{i}", raw_score=10 + i, comments_count=2)
        for i in range(4)
    ]
    compute_cohort_signals(uniform)
    assert all(h.metrics["breakout"] is False for h in uniform)


def test_canonicalize_url_and_story_key():
    u1 = "https://www.example.com/blog/launch/?utm_source=x&b=2&a=1&fbclid=zzz#top"
    u2 = "https://m.example.com/blog/launch?a=1&b=2"
    assert canonicalize_url(u1) == canonicalize_url(u2) == "https://example.com/blog/launch?a=1&b=2"

    yt1 = "https://youtu.be/dQw4w9WgXcQ?si=12345"
    yt2 = "https://www.youtube.com/shorts/dQw4w9WgXcQ"
    yt3 = "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=30s"
    assert canonicalize_url(yt1) == canonicalize_url(yt2) == canonicalize_url(yt3)

    gh = _hit(platform="hackernews", url="https://github.com/Lling0000/OpenCMO", detail_id="h1")
    assert canonical_story_key(gh) == "github:lling0000/opencmo"


def test_stories_conflict_prevents_merging_distinct_github_repos():
    a = _hit(
        platform="reddit",
        title="Showoff: Open source AI marketing automation tool on GitHub",
        url="https://github.com/orgA/repo-one",
        detail_id="r1",
    )
    b = _hit(
        platform="hackernews",
        title="Show HN: Open source AI marketing automation tool on GitHub",
        url="https://github.com/orgB/repo-two",
        detail_id="h1",
    )
    assert stories_conflict(a, b) is True
    clusters = detect_convergence_clusters([a, b], threshold=0.5)
    assert clusters[0] != clusters[1]


def test_simhash_near_dedup_clusters_cross_platform():
    base = (
        "OpenCMO launches automated SEO and community intelligence monitoring for indie SaaS founders "
        "building developer tools and open source software products across Reddit Hacker News Bluesky "
        "YouTube and X with real time alerts and competitive intelligence"
    )
    t1 = f"{base} dashboards"
    t2 = f"{base} reports"
    h1 = simhash64(t1)
    h2 = simhash64(t2)
    assert hamming_distance(h1, h2) <= 3

    # Punctuation & stopword variations produce identical SimHash
    assert hamming_distance(
        simhash64("OpenCMO launches automated SEO & community monitoring!"),
        simhash64("OpenCMO launches automated SEO and the community monitoring"),
    ) == 0

    a = _hit(platform="reddit", title="OpenCMO launch", preview=t1, detail_id="r1")
    b = _hit(platform="bluesky", title="New launch thread", preview=t2, detail_id="b1")
    clusters = detect_convergence_clusters([a, b], threshold=0.8)
    assert clusters[0] == clusters[1]


def test_rescore_hits_attaches_breakout_and_preserves_order():
    hits = [
        _hit(platform="reddit", title="OpenCMO SEO agent", raw_score=5, comments_count=1, age_days=10, detail_id="r1"),
        _hit(platform="reddit", title="OpenCMO launch", raw_score=6, comments_count=1, age_days=9, detail_id="r2"),
        _hit(platform="reddit", title="OpenCMO update", raw_score=7, comments_count=1, age_days=8, detail_id="r3"),
        _hit(platform="reddit", title="OpenCMO breakout post", raw_score=3000, comments_count=400, age_days=1, detail_id="r4"),
    ]
    rescore_hits(hits, "OpenCMO SEO")
    assert hits[-1].metrics["breakout"] is True
    assert hits[-1].engagement_score > hits[0].engagement_score
