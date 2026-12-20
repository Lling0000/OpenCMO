"""Deterministic X (Twitter) character weighting, mechanical cleanup, and draft linting."""

from __future__ import annotations

import re
import unicodedata
from typing import Iterable

X_MAX_WEIGHT = 280
X_HEADROOM_WARN = 270
X_URL_WEIGHT = 23

_URL_RE = re.compile(r"https?://\S+")
_HASHTAG_RE = re.compile(r"(?:^|\s)(#[A-Za-z0-9_\u4e00-\u9fff]+)")

# Emoji grapheme cluster regex:
# - Regional indicator pairs (flags)
# - Keycap sequences
# - Base emoji + optional variation selector + optional skin-tone modifier + optional ZWJ chains
_EMOJI_BASE = (
    r"[\U0001F300-\U0001FAFF"
    r"\u2600-\u27BF"
    r"\u2300-\u23FF"
    r"\u2B50\u2B55\u203C\u2049\u2139"
    r"\u2194-\u2199\u21A9-\u21AA"
    r"\u231A-\u231B\u2328\u23CF\u23E9-\u23F3\u23F8-\u23FA"
    r"\u24C2\u25AA-\u25AB\u25B6\u25C0\u25FB-\u25FE"
    r"\u2934-\u2935\u3030\u303D\u3297\u3299]"
)
_EMOJI_ATOM = rf"{_EMOJI_BASE}[\ufe0e\ufe0f]?[\U0001F3FB-\U0001F3FF]?"
_EMOJI_CLUSTER_RE = re.compile(
    rf"(?:[\U0001F1E6-\U0001F1FF]{{2}}"
    rf"|[0-9#*]\ufe0f?\u20e3"
    rf"|{_EMOJI_ATOM}(?:\u200d{_EMOJI_ATOM})*)"
)

_SLOP_WORDS = (
    "delve",
    "tapestry",
    "game-changer",
    "gamechanger",
    "revolutionary",
    "seamlessly",
    "seamless",
    "unlock",
    "unleash",
    "elevate",
    "synergy",
    "paradigm",
    "disruptive",
    "cutting-edge",
    "next-gen",
    "supercharge",
    "turbocharge",
    "skyrocket",
    "testament",
    "landscape",
    "beacon",
    "holistic",
    "embark",
    "spearhead",
    "pivotal",
    "paramount",
    "meticulous",
    "intricate",
)

_SLOP_PHRASES = (
    "excited to announce",
    "thrilled to share",
    "delighted to announce",
    "proud to announce",
    "in today's fast-paced world",
    "in today's digital age",
    "at the end of the day",
    "it's worth noting",
    "it is important to note",
    "without further ado",
    "buckle up",
    "here's the kicker",
    "let's dive in",
    "dive deep into",
    "a testament to",
    "pave the way",
    "double-edged sword",
    "ever-evolving landscape",
    "needless to say",
)

_ENGAGEMENT_BAIT_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("Thoughts?", re.compile(r"\b(?:what are your )?thoughts\?", re.IGNORECASE)),
    ("Agree?", re.compile(r"\b(?:do you )?agree\?", re.IGNORECASE)),
    ("RT if", re.compile(r"\b(?:rt|retweet)\s+if\b", re.IGNORECASE)),
    ("follow for more", re.compile(r"\bfollow\s+(?:me\s+)?for\s+more\b", re.IGNORECASE)),
    ("comment below", re.compile(r"\b(?:comment\s+below|drop\s+a\s+comment)\b", re.IGNORECASE)),
]

_THREAD_NUMBER_RE = re.compile(r"^\s*(\d+)(?:/(\d+)|([.)]))\s*")
_NON_STANDALONE_OPENER_RE = re.compile(r"^(?:and|also|next)\b(?:[\s,:;-]|$)", re.IGNORECASE)


def _is_cjk_or_fullwidth(ch: str) -> bool:
    code = ord(ch)
    return (
        0x4E00 <= code <= 0x9FFF
        or 0x3400 <= code <= 0x4DBF
        or 0x3040 <= code <= 0x30FF
        or 0xAC00 <= code <= 0xD7AF
        or 0xFF00 <= code <= 0xFFEF
        or 0x3000 <= code <= 0x303F
        or 0x2E80 <= code <= 0x2EFF
        or 0x31C0 <= code <= 0x31EF
        or 0x3200 <= code <= 0x32FF
        or 0xF900 <= code <= 0xFAFF
        or 0x20000 <= code <= 0x2A6DF
    )


def _char_weight(ch: str) -> int:
    code = ord(ch)
    if _is_cjk_or_fullwidth(ch):
        return 2
    if (
        0x0000 <= code <= 0x10FF
        or 0x2000 <= code <= 0x200D
        or 0x2010 <= code <= 0x201F
        or 0x2032 <= code <= 0x2037
    ):
        return 1
    return 2


def weigh_x_text(text: str) -> int:
    """Compute X weighted character length using twitter-text v3 rules.

    - URLs (https?://\\S+) count as 23
    - Emoji grapheme clusters (incl. ZWJ, variation selectors, skin-tone, flags) count as 2
    - CJK / fullwidth / non-Latin symbols count as 2
    - ASCII / Latin characters count as 1
    """
    if not text:
        return 0

    total = 0

    # Replace URLs with a sentinel after adding 23 each
    def _count_url(_match: re.Match[str]) -> str:
        nonlocal total
        total += X_URL_WEIGHT
        return ""

    stripped = _URL_RE.sub(_count_url, text)

    # Replace emoji grapheme clusters after adding 2 each
    def _count_emoji(_match: re.Match[str]) -> str:
        nonlocal total
        total += 2
        return ""

    stripped = _EMOJI_CLUSTER_RE.sub(_count_emoji, stripped)

    for ch in stripped:
        if ch in ("\u200d", "\ufe0f", "\ufe0e"):
            continue
        total += _char_weight(ch)
    return total


def auto_fix_mechanical(text: str) -> str:
    """Clean mechanical AI-fingerprint typography and invisible format chars.

    - Strips invisible Unicode `Cf` format chars EXCEPT emoji ZWJ (\\u200d)
    - Preserves variation selector (\\ufe0f)
    - Converts em-dash (—) -> ', ', en-dash (–) -> '-', curly quotes -> straight,
      ellipsis (…) -> '...', NBSP (\\u00a0) -> ' '
    """
    if not text:
        return ""

    cleaned_chars: list[str] = []
    for ch in text:
        if ch in ("\u200d", "\ufe0f"):
            cleaned_chars.append(ch)
            continue
        if unicodedata.category(ch) == "Cf":
            continue
        cleaned_chars.append(ch)
    out = "".join(cleaned_chars)

    out = re.sub(r"[ \t]*\u2014[ \t]*", ", ", out)
    out = out.replace("\u2013", "-")
    out = out.replace("\u201c", '"').replace("\u201d", '"')
    out = out.replace("\u2018", "'").replace("\u2019", "'")
    out = out.replace("\u2026", "...")
    out = out.replace("\u00a0", " ")
    return out


def _parse_hashtag_rule(rule: str) -> tuple[int, int]:
    raw = (rule or "0-1").strip()
    if "-" in raw:
        parts = raw.split("-", 1)
        try:
            lo = max(0, int(parts[0]))
            hi = max(lo, int(parts[1]))
            return lo, hi
        except ValueError:
            return 0, 1
    try:
        val = max(0, int(raw))
        return val, val
    except ValueError:
        return 0, 1


def _split_input_posts(text_or_thread: str | Iterable[str]) -> tuple[list[str], bool]:
    if isinstance(text_or_thread, str):
        raw = text_or_thread.strip()
        blocks = [b.strip() for b in re.split(r"\n\s*\n+", raw) if b.strip()]
        if len(blocks) >= 2 and sum(1 for b in blocks if _THREAD_NUMBER_RE.match(b)) >= 2:
            return blocks, True
        lines = [ln.strip() for ln in raw.splitlines() if ln.strip()]
        if len(lines) >= 2 and all(_THREAD_NUMBER_RE.match(ln) for ln in lines):
            return lines, True
        return [text_or_thread], False
    posts = [str(p) for p in text_or_thread]
    return posts, True


def _extract_hashtags(text: str) -> list[str]:
    return [m.group(1) for m in _HASHTAG_RE.finditer(text or "")]


def lint_x_draft(
    text_or_thread: str | list[str] | tuple[str, ...],
    *,
    hashtag_rule: str = "0-1",
    limit: int = X_MAX_WEIGHT,
    allow_words: Iterable[str] | None = None,
) -> dict:
    """Lint a single X post or multi-post thread for length, slop, bait, and thread rules."""
    posts, is_thread = _split_input_posts(text_or_thread)
    allowed = {w.strip().lower() for w in (allow_words or ()) if isinstance(w, str) and w.strip()}
    min_tags, max_tags = _parse_hashtag_rule(hashtag_rule)

    flags: list[dict] = []
    errors: list[str] = []
    warnings: list[str] = []
    weights: list[int] = []
    slop_hits: list[str] = []
    bait_hits: list[str] = []
    all_hashtags: list[str] = []

    def _add_flag(code: str, message: str, severity: str, post_index: int) -> None:
        flags.append({
            "code": code,
            "message": message,
            "severity": severity,
            "post_index": post_index,
        })
        if severity == "error":
            errors.append(message)
        else:
            warnings.append(message)

    if not posts:
        _add_flag("empty_draft", "Draft is empty.", "error", 0)

    seen_totals: set[int] = set()
    parsed_numbers: list[tuple[int, int | None]] = []

    for idx, post in enumerate(posts):
        weight = weigh_x_text(post)
        weights.append(weight)

        if not post.strip():
            _add_flag("empty_post", f"Post {idx + 1} is empty.", "error", idx)
            continue

        if weight > limit:
            _add_flag(
                "over_limit",
                f"Post {idx + 1} exceeds X weight limit ({weight}/{limit}).",
                "error",
                idx,
            )
        elif limit >= X_MAX_WEIGHT and weight > X_HEADROOM_WARN:
            _add_flag(
                "low_headroom",
                f"Post {idx + 1} has less than 10 weighted chars headroom ({weight}/{limit}).",
                "warning",
                idx,
            )

        if auto_fix_mechanical(post) != post:
            _add_flag(
                "mechanical_chars",
                f"Post {idx + 1} contains mechanical typography or invisible format characters (em-dash/curly quotes/Cf).",
                "warning",
                idx,
            )

        # AI-slop lexicon
        lower = post.lower()
        for word in _SLOP_WORDS:
            if word in allowed:
                continue
            if re.search(rf"\b{re.escape(word)}\b", lower):
                if word not in slop_hits:
                    slop_hits.append(word)
                _add_flag("ai_slop", f"Post {idx + 1} uses AI-slop word '{word}'.", "error", idx)

        for phrase in _SLOP_PHRASES:
            if phrase in allowed:
                continue
            if phrase in lower:
                if phrase not in slop_hits:
                    slop_hits.append(phrase)
                _add_flag("ai_slop", f"Post {idx + 1} uses AI-slop phrase '{phrase}'.", "error", idx)

        # Engagement bait
        for label, pat in _ENGAGEMENT_BAIT_PATTERNS:
            if pat.search(post):
                if label not in bait_hits:
                    bait_hits.append(label)
                _add_flag(
                    "engagement_bait",
                    f"Post {idx + 1} contains engagement bait ('{label}').",
                    "error",
                    idx,
                )

        # Link in opener warning
        if idx == 0 and _URL_RE.search(post):
            _add_flag(
                "link_in_opener",
                "Opener contains an external link; move links to a self-reply to protect reach.",
                "warning",
                idx,
            )

        # Hashtag checks
        tags = _extract_hashtags(post)
        all_hashtags.extend(tags)
        if is_thread:
            if idx == 0:
                if len(tags) > max_tags:
                    _add_flag(
                        "hashtag_budget",
                        f"Post 1 has {len(tags)} hashtags (budget: {min_tags}-{max_tags}).",
                        "error",
                        idx,
                    )
                elif len(tags) < min_tags:
                    _add_flag(
                        "hashtag_budget",
                        f"Post 1 has {len(tags)} hashtags (minimum: {min_tags}).",
                        "warning",
                        idx,
                    )
            elif tags:
                _add_flag(
                    "thread_non_opener_hashtags",
                    f"Post {idx + 1} contains hashtags ({', '.join(tags)}); hashtags are allowed on Post 1 only.",
                    "error",
                    idx,
                )
        else:
            if len(tags) > max_tags:
                _add_flag(
                    "hashtag_budget",
                    f"Post has {len(tags)} hashtags (budget: {min_tags}-{max_tags}).",
                    "error",
                    idx,
                )
            elif len(tags) < min_tags:
                _add_flag(
                    "hashtag_budget",
                    f"Post has {len(tags)} hashtags (minimum: {min_tags}).",
                    "warning",
                    idx,
                )

        # Thread-specific checks
        if is_thread:
            num_match = _THREAD_NUMBER_RE.match(post)
            if not num_match:
                _add_flag(
                    "thread_numbering",
                    f"Thread post {idx + 1} is missing sequential '1/' or '1/N' numbering.",
                    "error",
                    idx,
                )
            else:
                num = int(num_match.group(1))
                total = int(num_match.group(2)) if num_match.group(2) else None
                parsed_numbers.append((num, total))
                if num != idx + 1:
                    _add_flag(
                        "thread_numbering",
                        f"Thread post {idx + 1} is numbered '{num}' instead of '{idx + 1}'.",
                        "error",
                        idx,
                    )
                if total is not None:
                    seen_totals.add(total)
                    if total != len(posts):
                        _add_flag(
                            "thread_numbering",
                            f"Thread post {idx + 1} declares '/{total}' but thread has {len(posts)} posts.",
                            "error",
                            idx,
                        )

            body_without_num = _THREAD_NUMBER_RE.sub("", post).strip()
            if _NON_STANDALONE_OPENER_RE.match(body_without_num):
                _add_flag(
                    "thread_non_standalone_opener",
                    f"Thread post {idx + 1} starts with a dependent opener ('And/Also/Next'); every tweet must stand alone.",
                    "error",
                    idx,
                )

    if is_thread and len(seen_totals) > 1:
        _add_flag(
            "thread_numbering",
            "Thread posts declare inconsistent '/N' totals.",
            "error",
            0,
        )

    max_weight = max(weights, default=0)
    return {
        "ok": len(errors) == 0,
        "ready": len(errors) == 0,
        "is_thread": is_thread,
        "post_count": len(posts),
        "limit": limit,
        "weighted_len": weights[0] if len(weights) == 1 else max_weight,
        "weighted_length": weights[0] if len(weights) == 1 else max_weight,
        "weighted_lengths": weights,
        "errors": errors,
        "warnings": warnings,
        "flags": flags,
        "slop_hits": slop_hits,
        "bait_hits": bait_hits,
        "hashtags": all_hashtags,
    }
