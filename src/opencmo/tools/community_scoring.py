"""Multi-signal scoring module for cross-platform comparable engagement scores.

Ported from last30days-skill & social-monitor concepts:
- Platform-aware engagement velocity & cohort baseline normalization (percentile + z-score + breakout)
- CJK-aware text normalization (jieba optional with bigram fallback) & low-signal generic cap
- Canonical URL normalization, story-key conflict guard, and 64-bit SimHash near-dedup
- Cross-platform convergence detection & composite scoring
"""

from __future__ import annotations

import hashlib
import math
import re
import string
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from opencmo.tools.community_providers import DiscussionHit

try:
    import jieba as _jieba  # type: ignore[import-not-found]
except ImportError:  # pragma: no cover - fallback tested directly
    _jieba = None

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

# Static per-platform authority weights (0-100).
# Reflects signal quality for marketing intelligence.
SOURCE_AUTHORITY: dict[str, int] = {
    "hackernews": 80,
    "youtube": 75,
    "producthunt": 70,
    "reddit": 60,
    "devto": 55,
    "bluesky": 45,
    "twitter": 50,
    # Chinese platforms
    "xueqiu": 70,
    "v2ex": 65,
    "bilibili": 60,
    "wechat": 60,
    "xiaohongshu": 55,
    "weibo": 50,
    "douyin": 50,
}

# Platform-aware log1p(engagement) reference ceilings (log scale)
_ENGAGEMENT_LOG_REFERENCE: dict[str, float] = {
    "reddit": 7.6,
    "hackernews": 6.2,
    "twitter": 9.2,
    "youtube": 11.5,
    "bilibili": 12.0,
    "devto": 5.5,
    "bluesky": 5.5,
    "producthunt": 6.5,
    "v2ex": 5.0,
    "weibo": 8.5,
    "xueqiu": 7.0,
    "xiaohongshu": 7.5,
    "wechat": 7.5,
    "douyin": 10.5,
}
_DEFAULT_ENGAGEMENT_LOG_REF = 7.0

# Composite score weights
W_VELOCITY = 0.35
W_TEXT_RELEVANCE = 0.25
W_RECENCY = 0.20
W_CONVERGENCE = 0.10
W_AUTHORITY = 0.10

# English stop words for text normalization
_STOP_WORDS = frozenset(
    "a an the is are was were be been being have has had do does did will "
    "would shall should may might can could and but or nor for yet so at by "
    "to from in on of it its i me my we our you your he his she her they "
    "their this that these those with as".split()
)

# Generic low-signal query tokens; matching ONLY these caps text_relevance
LOW_SIGNAL_QUERY_TOKENS = frozenset({
    "ai",
    "best",
    "tool",
    "tools",
    "review",
    "reviews",
    "app",
    "apps",
    "software",
    "platform",
    "platforms",
    "product",
    "products",
    "free",
    "top",
    "new",
})
GENERIC_ONLY_CAP = 0.09

# Synonym map for common marketing/tech terms
_SYNONYMS: dict[str, str] = {
    "seo": "search engine optimization",
    "search engine optimization": "seo",
    "ai": "artificial intelligence",
    "artificial intelligence": "ai",
    "ml": "machine learning",
    "machine learning": "ml",
    "llm": "large language model",
    "large language model": "llm",
    "saas": "software as a service",
    "api": "application programming interface",
    "ui": "user interface",
    "ux": "user experience",
    "devops": "development operations",
    "ci/cd": "continuous integration continuous deployment",
    "cms": "content management system",
    "crm": "customer relationship management",
}

_CJK_RUN_RE = re.compile(r"[\u4e00-\u9fff]+")
_LATIN_WORD_RE = re.compile(r"[a-z0-9]+")

_TRACKING_PARAMS = frozenset({
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
    "ref_src",
    "si",
    "source",
    "spm",
})

_PLATFORM_NATIVE_HOSTS = frozenset({
    "reddit.com",
    "news.ycombinator.com",
    "dev.to",
    "youtube.com",
    "youtu.be",
    "bsky.app",
    "x.com",
    "twitter.com",
    "producthunt.com",
    "v2ex.com",
    "weibo.com",
    "weibo.cn",
    "bilibili.com",
    "xueqiu.com",
    "xiaohongshu.com",
    "mp.weixin.qq.com",
    "douyin.com",
})


# ---------------------------------------------------------------------------
# Text normalization (CJK + Latin) and similarity
# ---------------------------------------------------------------------------


def _tokenize_cjk(run: str, *, use_jieba: bool = True) -> list[str]:
    """Tokenize a contiguous CJK run using jieba when available, else character bigrams."""
    if not run:
        return []
    if use_jieba and _jieba is not None:
        words = [w.strip() for w in _jieba.lcut(run, cut_all=False) if w.strip()]
        if words:
            return words
    if len(run) == 1:
        return [run]
    return [run[i : i + 2] for i in range(len(run) - 1)]


def _normalize_text(text: str, *, use_jieba: bool = True) -> list[str]:
    """Lowercase, tokenize Latin words & CJK runs, and strip stop words."""
    if not text:
        return []
    lowered = text.lower()
    tokens: list[str] = []

    # Extract CJK runs
    for match in _CJK_RUN_RE.finditer(lowered):
        tokens.extend(_tokenize_cjk(match.group(0), use_jieba=use_jieba))

    # Extract Latin/alphanumeric words outside CJK runs
    latin_only = _CJK_RUN_RE.sub(" ", lowered)
    latin_only = latin_only.translate(str.maketrans("", "", string.punctuation))
    for word in latin_only.split():
        if word not in _STOP_WORDS and len(word) > 1:
            tokens.append(word)

    return tokens


def _expand_with_synonyms(tokens: list[str]) -> set[str]:
    """Expand token set with known synonyms."""
    expanded = set(tokens)
    for token in tokens:
        syn = _SYNONYMS.get(token)
        if syn:
            expanded.update(syn.split())
    return expanded


def _trigrams(text: str) -> set[str]:
    """Generate character trigrams from text."""
    text = re.sub(r"\s+", " ", text.lower().strip())
    if len(text) < 3:
        return {text} if text else set()
    return {text[i : i + 3] for i in range(len(text) - 2)}


def text_relevance(query: str, title: str, preview: str = "") -> float:
    """Bidirectional token-overlap Jaccard between query and hit text.

    Caps score at GENERIC_ONLY_CAP (0.09) if all matched query tokens are
    low-signal generic words (e.g. 'ai', 'best', 'tool', 'review', 'app').
    Returns a score in [0.0, 1.0].
    """
    q_tokens = _normalize_text(query)
    t_tokens = _normalize_text(f"{title} {preview}")

    if not q_tokens or not t_tokens:
        return 0.0

    q_set = _expand_with_synonyms(q_tokens)
    t_set = _expand_with_synonyms(t_tokens)

    overlap = q_set & t_set
    if not overlap:
        return 0.0

    # Forward: how much of query appears in text
    forward = len(overlap) / len(q_set)
    # Reverse: how much of text is explained by query
    reverse = len(overlap) / len(t_set)
    score = 0.6 * forward + 0.4 * reverse

    # Low-signal generic-only match cap
    direct_overlap = set(q_tokens) & set(t_tokens)
    check_tokens = direct_overlap if direct_overlap else overlap
    if check_tokens and check_tokens.issubset(LOW_SIGNAL_QUERY_TOKENS):
        score = min(score, GENERIC_ONLY_CAP)

    return score


def trigram_jaccard(a: str, b: str) -> float:
    """Hybrid trigram-token Jaccard similarity between two strings.

    Returns a score in [0.0, 1.0].
    """
    tri_a = _trigrams(a)
    tri_b = _trigrams(b)
    if not tri_a or not tri_b:
        return 0.0
    intersection = len(tri_a & tri_b)
    union = len(tri_a | tri_b)
    return intersection / union if union else 0.0


# ---------------------------------------------------------------------------
# URL canonicalization, story keys, conflict guard & 64-bit SimHash
# ---------------------------------------------------------------------------


def canonicalize_url(url: str) -> str:
    """Normalize a URL for cross-platform dedup and story clustering."""
    raw = (url or "").strip()
    if not raw:
        return ""
    parsed = urlparse(raw)
    if not parsed.scheme or not parsed.netloc:
        return raw.lower().rstrip("/")

    host = (parsed.hostname or "").lower()
    for prefix in ("www.", "m.", "old."):
        if host.startswith(prefix):
            host = host[len(prefix):]
            break

    path = re.sub(r"/+", "/", parsed.path or "").rstrip("/") or ""
    query_pairs = parse_qsl(parsed.query, keep_blank_values=False)

    # Normalize YouTube video URLs
    if host == "youtu.be" and path:
        vid = path.lstrip("/").split("/", 1)[0]
        if vid:
            return f"https://youtube.com/watch?v={vid}"
    if host == "youtube.com":
        if path.startswith("/shorts/"):
            vid = path[len("/shorts/"):].split("/", 1)[0]
            if vid:
                return f"https://youtube.com/watch?v={vid}"
        for k, v in query_pairs:
            if k == "v" and v:
                return f"https://youtube.com/watch?v={v}"

    filtered_params = sorted(
        (k, v)
        for k, v in query_pairs
        if not k.lower().startswith("utm_") and k.lower() not in _TRACKING_PARAMS
    )
    query_str = urlencode(filtered_params)
    return urlunparse(("https", host, path, "", query_str, ""))


def canonical_story_key(hit: DiscussionHit) -> str:
    """Derive a canonical story key for dedup and cross-platform clustering."""
    canon = canonicalize_url(hit.url)
    if canon:
        parsed = urlparse(canon)
        host = (parsed.hostname or "").lower()
        path = parsed.path or ""

        if host == "github.com":
            parts = [p for p in path.split("/") if p]
            if len(parts) >= 2:
                return f"github:{parts[0].lower()}/{parts[1].lower()}"

        if host == "youtube.com" and "v=" in parsed.query:
            for k, v in parse_qsl(parsed.query):
                if k == "v" and v:
                    return f"youtube:{v}"

        if host and host not in _PLATFORM_NATIVE_HOSTS:
            suffix = f"{path}?{parsed.query}" if parsed.query else path
            return f"url:{host}{suffix}"

    return f"{hit.platform}:{hit.detail_id}"


def stories_conflict(a: DiscussionHit, b: DiscussionHit) -> bool:
    """Return True if two hits clearly refer to distinct entities/articles and must NOT merge."""
    key_a = canonical_story_key(a)
    key_b = canonical_story_key(b)

    if key_a.startswith("github:") and key_b.startswith("github:") and key_a != key_b:
        return True
    if key_a.startswith("youtube:") and key_b.startswith("youtube:") and key_a != key_b:
        return True
    if key_a.startswith("url:") and key_b.startswith("url:") and key_a != key_b:
        return True
    return False


def simhash64(text: str) -> int:
    """Compute a deterministic 64-bit SimHash over normalized tokens & character shingles."""
    tokens = _normalize_text(text)
    if not tokens:
        return 0
    features: list[str] = list(tokens)
    compact = " ".join(tokens)
    if len(compact) >= 4:
        features.extend(compact[i : i + 4] for i in range(len(compact) - 3))
    weights = [0] * 64
    for feat in features:
        digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
        val = int.from_bytes(digest, "big")
        for bit in range(64):
            if (val >> bit) & 1:
                weights[bit] += 1
            else:
                weights[bit] -= 1
    out = 0
    for bit, w in enumerate(weights):
        if w > 0:
            out |= 1 << bit
    return out


def hamming_distance(a: int, b: int) -> int:
    """Return bit-level Hamming distance between two 64-bit SimHashes."""
    return (a ^ b).bit_count()


# ---------------------------------------------------------------------------
# Scoring components & Cohort normalization
# ---------------------------------------------------------------------------


def platform_engagement_score(hit: DiscussionHit) -> float:
    """Platform-aware log engagement score in [0, 100]."""
    raw = max(0, hit.raw_score or 0)
    comments = max(0, hit.comments_count or 0)
    metrics = hit.metrics if isinstance(getattr(hit, "metrics", None), dict) else {}
    views = int(metrics.get("view_count") or metrics.get("impression_count") or 0)

    signal = raw + comments * 2 + (views * 0.05 if views > 0 else 0.0)
    ref = _ENGAGEMENT_LOG_REFERENCE.get(hit.platform, _DEFAULT_ENGAGEMENT_LOG_REF)
    if signal <= 0:
        return 0.0
    return min(100.0, max(0.0, (math.log1p(signal) / ref) * 100.0))


def _sigmoid(x: float) -> float:
    clamped = max(-10.0, min(10.0, x))
    return 1.0 / (1.0 + math.exp(-clamped))


def compute_cohort_signals(hits: list[DiscussionHit]) -> list[dict]:
    """Compute within-platform percentile, z-score, cohort_score [0..100], and breakout flag.

    Stores ``breakout`` (bool) and ``cohort_score`` in ``hit.metrics``.
    """
    if not hits:
        return []

    by_platform: dict[str, list[tuple[int, float]]] = {}
    raw_signals: list[float] = []
    for idx, hit in enumerate(hits):
        sig = math.log1p(max(0, (hit.raw_score or 0) + (hit.comments_count or 0) * 2))
        raw_signals.append(sig)
        by_platform.setdefault(hit.platform, []).append((idx, sig))

    results: list[dict] = [{} for _ in hits]
    for platform, entries in by_platform.items():
        n = len(entries)
        vals = [s for _, s in entries]
        sorted_vals = sorted(vals)
        median = sorted_vals[n // 2] if n % 2 == 1 else (sorted_vals[n // 2 - 1] + sorted_vals[n // 2]) / 2.0
        mean = sum(vals) / n
        variance = sum((v - mean) ** 2 for v in vals) / n if n > 0 else 0.0
        std = math.sqrt(variance)

        for idx, sig in entries:
            if n == 1:
                percentile = 0.5
                z = 0.0
            else:
                count_less = sum(1 for v in vals if v < sig)
                percentile = count_less / n
                z = (sig - mean) / std if std > 1e-9 else 0.0

            cohort_score = max(0.0, min(100.0, percentile * 75.0 + _sigmoid(z) * 25.0))
            has_signal = sig > 0.0
            breakout = bool(
                has_signal
                and (
                    cohort_score >= 85.0
                    or (n >= 3 and (z >= 2.0 or (z >= 1.65 and (sig - median) >= 2.0)))
                )
            )

            hit = hits[idx]
            if not isinstance(getattr(hit, "metrics", None), dict):
                hit.metrics = {}
            hit.metrics["breakout"] = breakout
            hit.metrics["cohort_score"] = round(cohort_score, 2)
            hit.metrics["cohort_z"] = round(z, 3)

            results[idx] = {
                "platform": platform,
                "cohort_size": n,
                "percentile": round(percentile, 4),
                "z_score": round(z, 4),
                "cohort_score": round(cohort_score, 2),
                "breakout": breakout,
            }

    return results


def velocity_score(raw_score: int | None, comments_count: int | None, age_days: int | None) -> float:
    """Engagement velocity: raw engagement per day, normalized to ~[0, 100].

    Uses a log-based normalization since raw velocities can vary enormously.
    """
    age_hours = max(1, (age_days or 0) * 24)
    raw_engagement = (raw_score or 0) + (comments_count or 0) * 2
    velocity = raw_engagement / age_hours
    # Log normalization: most velocities are < 1.0 per hour,
    # but viral posts can be 10+/hr. Map via log to ~0-100.
    return min(100.0, max(0.0, (math.log1p(velocity * 100) / math.log1p(100)) * 100))


def recency_score(age_days: int | None, halflife_days: float = 23.0) -> float:
    """Exponential temporal recency decay.

    Returns a score in [0, 100]. Posts from today ≈ 100, 23-day-old posts ≈ 50.
    """
    if age_days is None:
        return 50.0
    decay_rate = math.log(2) / halflife_days
    return min(100.0, math.exp(-decay_rate * age_days) * 100.0)


# ---------------------------------------------------------------------------
# Convergence detection
# ---------------------------------------------------------------------------


def detect_convergence_clusters(
    hits: list[DiscussionHit],
    threshold: float = 0.5,
) -> dict[int, int]:
    """Detect cross-platform duplicate stories via URL key, SimHash, and trigram Jaccard.

    Returns a dict mapping hit index -> cluster_id.
    Hits within the same platform are not clustered together, and conflicting
    story keys (e.g. distinct GitHub repos or distinct external URLs) are kept separate.
    """
    n = len(hits)
    clusters: dict[int, int] = {}
    next_cluster = 0

    titles = [h.title.lower().strip() for h in hits]
    story_keys = [canonical_story_key(h) for h in hits]
    token_counts = [len(_normalize_text(f"{h.title} {h.preview}")) for h in hits]
    hashes = [simhash64(f"{h.title} {h.preview}") for h in hits]

    for i in range(n):
        if i in clusters:
            continue
        cluster_id = next_cluster
        next_cluster += 1
        clusters[i] = cluster_id
        cluster_platforms = {hits[i].platform}

        for j in range(i + 1, n):
            if j in clusters:
                continue
            # Only cluster across different platforms
            if hits[j].platform in cluster_platforms:
                continue
            # Never merge conflicting GitHub repos / external articles
            if stories_conflict(hits[i], hits[j]):
                continue

            same_strong_key = (
                story_keys[i] == story_keys[j]
                and story_keys[i].startswith(("github:", "youtube:", "url:"))
            )
            sim = trigram_jaccard(titles[i], titles[j])
            simhash_match = (
                token_counts[i] >= 4
                and token_counts[j] >= 4
                and hashes[i] != 0
                and hashes[j] != 0
                and hamming_distance(hashes[i], hashes[j]) <= 3
            )

            if same_strong_key or sim >= threshold or simhash_match:
                clusters[j] = cluster_id
                cluster_platforms.add(hits[j].platform)

    return clusters


def convergence_boost(clusters: dict[int, int], hit_index: int) -> float:
    """Score boost for hits that appear across multiple platforms.

    Returns 0 for single-hit clusters, 10 * (cluster_size - 1) otherwise, capped at 30.
    """
    if hit_index not in clusters:
        return 0.0
    cluster_id = clusters[hit_index]
    cluster_size = sum(1 for cid in clusters.values() if cid == cluster_id)
    if cluster_size <= 1:
        return 0.0
    return min(30.0, 10.0 * (cluster_size - 1))


# ---------------------------------------------------------------------------
# Composite scoring
# ---------------------------------------------------------------------------


def compute_composite_score(
    hit: DiscussionHit,
    query: str,
    cluster_boost: float = 0.0,
    halflife_days: float = 23.0,
) -> int:
    """Compute a cross-platform comparable engagement score in [0, 100].

    Combines: velocity & platform engagement (35%), text relevance (25%),
    recency (20%), convergence (10%), source authority (10%).
    """
    v = velocity_score(hit.raw_score, hit.comments_count, hit.age_days)
    p_eng = platform_engagement_score(hit)
    eng_signal = 0.7 * v + 0.3 * p_eng
    tr = text_relevance(query, hit.title, hit.preview) * 100.0
    rc = recency_score(hit.age_days, halflife_days)
    authority = SOURCE_AUTHORITY.get(hit.platform, 50)

    composite = (
        W_VELOCITY * eng_signal
        + W_TEXT_RELEVANCE * tr
        + W_RECENCY * rc
        + W_CONVERGENCE * cluster_boost
        + W_AUTHORITY * authority
    )
    return min(100, max(0, int(composite)))


# ---------------------------------------------------------------------------
# Public API: rescore all hits
# ---------------------------------------------------------------------------


def rescore_hits(
    hits: list[DiscussionHit],
    query: str,
    halflife_days: float = 23.0,
    convergence_threshold: float = 0.5,
) -> list[DiscussionHit]:
    """Rescore all hits with the multi-signal composite scoring system.

    Mutates each hit's engagement_score and metrics["breakout"] in place and returns the list.
    The original raw_score remains unchanged for reference.
    """
    if not hits:
        return hits

    # Compute within-platform cohort signals & breakout flags
    compute_cohort_signals(hits)

    # Detect cross-platform convergence clusters
    clusters = detect_convergence_clusters(hits, threshold=convergence_threshold)

    # Rescore each hit
    for i, hit in enumerate(hits):
        boost = convergence_boost(clusters, i)
        hit.engagement_score = compute_composite_score(
            hit, query, cluster_boost=boost, halflife_days=halflife_days,
        )

    return hits
