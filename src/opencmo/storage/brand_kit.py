"""Brand Kit storage — per-project brand guidelines, voice calibration, and channel memory."""

from __future__ import annotations

import json
import logging
import re

from opencmo.storage._db import get_db

logger = logging.getLogger(__name__)

_DEFAULT_VOICE_PROFILE: dict = {
    "handle": "",
    "timezone": "UTC",
    "positions": [],
    "proof_points": [],
    "sample_tweets": [],
    "hashtag_rule": "0-1",
    "watch_accounts": [],
    "avoid_formats": [],
    "calibrated_rules": {},
}


def _normalize_str_list(value: object) -> list[str]:
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str) and value.strip():
        return [line.strip() for line in value.splitlines() if line.strip()]
    return []


def _normalize_voice_profile(raw: object) -> dict:
    parsed: dict = {}
    if isinstance(raw, str):
        try:
            loaded = json.loads(raw or "{}")
            if isinstance(loaded, dict):
                parsed = loaded
        except (ValueError, TypeError):
            parsed = {}
    elif isinstance(raw, dict):
        parsed = raw

    profile = {
        "handle": str(parsed.get("handle") or "").strip(),
        "timezone": str(parsed.get("timezone") or "UTC").strip() or "UTC",
        "positions": _normalize_str_list(parsed.get("positions")),
        "proof_points": _normalize_str_list(parsed.get("proof_points")),
        "sample_tweets": _normalize_str_list(parsed.get("sample_tweets")),
        "hashtag_rule": str(parsed.get("hashtag_rule") or "0-1").strip() or "0-1",
        "watch_accounts": _normalize_str_list(parsed.get("watch_accounts")),
        "avoid_formats": _normalize_str_list(parsed.get("avoid_formats")),
        "calibrated_rules": parsed.get("calibrated_rules") if isinstance(parsed.get("calibrated_rules"), dict) else {},
    }
    return profile


async def get_brand_kit(project_id: int) -> dict | None:
    """Return brand kit for a project, or None if not set."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT project_id, tone_of_voice, target_audience, core_values,
                      forbidden_words, best_examples, custom_instructions,
                      voice_profile_json, updated_at
               FROM brand_kits WHERE project_id = ?""",
            (project_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return {
            "project_id": row[0],
            "tone_of_voice": row[1],
            "target_audience": row[2],
            "core_values": row[3],
            "forbidden_words": json.loads(row[4] or "[]"),
            "best_examples": row[5],
            "custom_instructions": row[6],
            "voice_profile": _normalize_voice_profile(row[7]),
            "updated_at": row[8],
        }
    finally:
        await db.close()


async def upsert_brand_kit(
    project_id: int,
    *,
    tone_of_voice: str = "",
    target_audience: str = "",
    core_values: str = "",
    forbidden_words: list[str] | None = None,
    best_examples: str = "",
    custom_instructions: str = "",
    voice_profile: dict | None = None,
) -> dict:
    """Create or update the brand kit for a project."""
    fw_json = json.dumps(forbidden_words or [], ensure_ascii=False)
    vp_json = (
        json.dumps(_normalize_voice_profile(voice_profile), ensure_ascii=False)
        if voice_profile is not None
        else None
    )
    db = await get_db()
    try:
        if vp_json is not None:
            await db.execute(
                """INSERT INTO brand_kits (
                       project_id, tone_of_voice, target_audience, core_values,
                       forbidden_words, best_examples, custom_instructions,
                       voice_profile_json, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, datetime('now'))
                   ON CONFLICT(project_id) DO UPDATE SET
                       tone_of_voice = excluded.tone_of_voice,
                       target_audience = excluded.target_audience,
                       core_values = excluded.core_values,
                       forbidden_words = excluded.forbidden_words,
                       best_examples = excluded.best_examples,
                       custom_instructions = excluded.custom_instructions,
                       voice_profile_json = excluded.voice_profile_json,
                       updated_at = datetime('now')
                """,
                (
                    project_id, tone_of_voice, target_audience, core_values,
                    fw_json, best_examples, custom_instructions, vp_json,
                ),
            )
        else:
            await db.execute(
                """INSERT INTO brand_kits (
                       project_id, tone_of_voice, target_audience, core_values,
                       forbidden_words, best_examples, custom_instructions,
                       voice_profile_json, updated_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, '{}', datetime('now'))
                   ON CONFLICT(project_id) DO UPDATE SET
                       tone_of_voice = excluded.tone_of_voice,
                       target_audience = excluded.target_audience,
                       core_values = excluded.core_values,
                       forbidden_words = excluded.forbidden_words,
                       best_examples = excluded.best_examples,
                       custom_instructions = excluded.custom_instructions,
                       updated_at = datetime('now')
                """,
                (
                    project_id, tone_of_voice, target_audience, core_values,
                    fw_json, best_examples, custom_instructions,
                ),
            )
        await db.commit()
    finally:
        await db.close()
    return await get_brand_kit(project_id)


def _heuristic_voice_calibration(sample_tweets: list[str], notes: str = "") -> dict:
    """Deterministic offline extraction of voice traits from sample posts."""
    non_empty = [s.strip() for s in sample_tweets if s.strip()]
    lowercase_starts = 0
    total_sentences = 0
    sentence_word_counts: list[int] = []
    hashtag_counts: list[int] = []
    emoji_count = 0
    multiline_count = 0
    proof_points: list[str] = []

    for tweet in non_empty:
        if "\n" in tweet:
            multiline_count += 1
        hashtags = re.findall(r"#\w+", tweet)
        hashtag_counts.append(len(hashtags))
        emoji_count += len(re.findall(r"[\U0001F300-\U0001FAFF]", tweet))
        for m in re.findall(r"(?:\b\d+(?:\.\d+)?[%xXkKmMbB+]*\b)", tweet):
            if m not in proof_points and len(proof_points) < 6:
                proof_points.append(m)
        sentences = [s.strip() for s in re.split(r"[.!?\n]+", tweet) if s.strip()]
        for sent in sentences:
            total_sentences += 1
            words = sent.split()
            sentence_word_counts.append(len(words))
            if sent[0].islower():
                lowercase_starts += 1

    avg_words = round(sum(sentence_word_counts) / max(1, len(sentence_word_counts)), 1)
    lowercase_ratio = lowercase_starts / max(1, total_sentences)
    casing = "lowercase_casual" if lowercase_ratio >= 0.5 else "sentence_case"
    line_style = "short_line_breaks" if multiline_count >= max(1, len(non_empty) // 2) else "tight_single_block"

    max_tags = max(hashtag_counts, default=0)
    if max_tags == 0:
        hashtag_rule = "0"
    elif max_tags <= 1:
        hashtag_rule = "0-1"
    else:
        hashtag_rule = f"0-{min(3, max_tags)}"

    emoji_budget = "none" if emoji_count == 0 else ("minimal" if emoji_count <= len(non_empty) else "moderate")

    tone_parts = []
    if avg_words <= 12:
        tone_parts.append("concise, punchy")
    else:
        tone_parts.append("direct, explanatory")
    tone_parts.append("lowercase casual" if casing == "lowercase_casual" else "sharp practitioner")
    if notes.strip():
        tone_parts.append(notes.strip()[:120])

    return {
        "tone_of_voice": ", ".join(tone_parts),
        "forbidden_words": ["game-changer", "revolutionary", "delve", "seamlessly", "unlock"],
        "positions": [],
        "proof_points": proof_points,
        "hashtag_rule": hashtag_rule,
        "avoid_formats": ["corporate announcement", "em-dash heavy prose"],
        "calibrated_rules": {
            "casing": casing,
            "avg_sentence_words": avg_words,
            "line_break_style": line_style,
            "emoji_budget": emoji_budget,
            "em_dash_policy": "never",
            "sample_count": len(non_empty),
        },
    }


async def calibrate_brand_voice(
    project_id: int,
    sample_tweets: list[str],
    notes: str = "",
) -> dict:
    """Calibrate project voice profile from sample posts using LLM + offline heuristic fallback."""
    from opencmo import llm

    samples = [str(s).strip() for s in (sample_tweets or []) if str(s).strip()]
    existing = await get_brand_kit(project_id)

    heuristic = _heuristic_voice_calibration(samples, notes=notes)
    extracted: dict = dict(heuristic)

    api_key = await llm.get_key_async("OPENAI_API_KEY")
    if api_key and samples:
        system = (
            "You are a voice-calibration analyst for X/Twitter founder accounts. "
            "Analyze the sample tweets and user notes and return ONLY valid JSON with keys: "
            '{"tone_of_voice": str, "forbidden_words": [str], "positions": [str], '
            '"proof_points": [str], "hashtag_rule": str, "avoid_formats": [str], '
            '"calibrated_rules": {"casing": str, "avg_sentence_words": number, '
            '"line_break_style": str, "emoji_budget": str, "em_dash_policy": "never", "hook_patterns": [str]}}'
        )
        user_msg = (
            "Sample tweets:\n" + "\n---\n".join(samples[:10])
            + (f"\n\nNotes:\n{notes.strip()}" if notes.strip() else "")
        )
        try:
            raw = await llm.chat_completion_messages(
                [{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
                temperature=0.2,
                timeout=45,
            )
            cleaned = raw.strip()
            if cleaned.startswith("```"):
                cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
            parsed = json.loads(cleaned)
            if isinstance(parsed, dict):
                extracted["tone_of_voice"] = str(parsed.get("tone_of_voice") or heuristic["tone_of_voice"])
                extracted["forbidden_words"] = _normalize_str_list(parsed.get("forbidden_words")) or heuristic["forbidden_words"]
                extracted["positions"] = _normalize_str_list(parsed.get("positions"))
                extracted["proof_points"] = _normalize_str_list(parsed.get("proof_points")) or heuristic["proof_points"]
                extracted["hashtag_rule"] = str(parsed.get("hashtag_rule") or heuristic["hashtag_rule"])
                extracted["avoid_formats"] = _normalize_str_list(parsed.get("avoid_formats")) or heuristic["avoid_formats"]
                if isinstance(parsed.get("calibrated_rules"), dict):
                    merged_rules = dict(heuristic["calibrated_rules"])
                    merged_rules.update(parsed["calibrated_rules"])
                    merged_rules["em_dash_policy"] = "never"
                    extracted["calibrated_rules"] = merged_rules
        except Exception:
            logger.debug("LLM voice calibration failed; using deterministic fallback", exc_info=True)

    prev_vp = _normalize_voice_profile(existing.get("voice_profile") if existing else {})
    merged_vp = {
        **prev_vp,
        "sample_tweets": samples or prev_vp["sample_tweets"],
        "positions": extracted["positions"] or prev_vp["positions"],
        "proof_points": extracted["proof_points"] or prev_vp["proof_points"],
        "hashtag_rule": extracted["hashtag_rule"] or prev_vp["hashtag_rule"],
        "avoid_formats": extracted["avoid_formats"] or prev_vp["avoid_formats"],
        "calibrated_rules": extracted["calibrated_rules"],
    }

    prev_forbidden = list(existing.get("forbidden_words", [])) if existing else []
    merged_forbidden = list(dict.fromkeys([*prev_forbidden, *extracted["forbidden_words"]]))

    best_examples = "\n".join(samples) if samples else (existing.get("best_examples", "") if existing else "")
    tone = extracted["tone_of_voice"] or (existing.get("tone_of_voice", "") if existing else "")
    custom_notes = (existing.get("custom_instructions", "") if existing else "")
    if notes.strip() and notes.strip() not in custom_notes:
        custom_notes = f"{custom_notes}\n{notes.strip()}".strip()

    return await upsert_brand_kit(
        project_id,
        tone_of_voice=tone,
        target_audience=existing.get("target_audience", "") if existing else "",
        core_values=existing.get("core_values", "") if existing else "",
        forbidden_words=merged_forbidden,
        best_examples=best_examples,
        custom_instructions=custom_notes,
        voice_profile=merged_vp,
    )


async def build_channel_memory_prompt(project_id: int, channel: str = "twitter") -> str:
    """Build a compact prompt block of top-performing approved posts and recent rejections."""
    db = await get_db()
    try:
        approved_cur = await db.execute(
            """SELECT content, post_metrics_json, decided_at
               FROM approvals
               WHERE project_id = ? AND channel = ? AND status = 'approved'
               ORDER BY decided_at DESC
               LIMIT 30""",
            (project_id, channel),
        )
        approved_rows = await approved_cur.fetchall()

        rejected_cur = await db.execute(
            """SELECT content, decision_note, decided_at
               FROM approvals
               WHERE project_id = ? AND channel = ? AND status = 'rejected'
               ORDER BY decided_at DESC, id DESC
               LIMIT 5""",
            (project_id, channel),
        )
        rejected_rows = await rejected_cur.fetchall()
    finally:
        await db.close()

    if not approved_rows and not rejected_rows:
        return ""

    scored_approved: list[tuple[int, str, dict]] = []
    for row in approved_rows:
        content = (row[0] or "").strip()
        if not content:
            continue
        try:
            metrics = json.loads(row[1] or "{}")
            if not isinstance(metrics, dict):
                metrics = {}
        except (ValueError, TypeError):
            metrics = {}
        engagement = (
            int(metrics.get("like_count", 0) or 0)
            + int(metrics.get("reply_count", 0) or 0) * 2
            + int(metrics.get("retweet_count", 0) or 0) * 2
            + int(metrics.get("quote_count", 0) or 0) * 2
            + int(metrics.get("bookmark_count", 0) or 0) * 2
            + int(metrics.get("score", 0) or 0)
        )
        scored_approved.append((engagement, content, metrics))

    scored_approved.sort(key=lambda item: item[0], reverse=True)
    top_approved = scored_approved[:5]

    parts = [f"## Learned Channel Memory ({channel})"]
    if top_approved:
        parts.append("### Top Approved Examples (Preserve What Works)")
        for _score, content, metrics in top_approved:
            snippet = content.replace("\n", " ")[:180]
            metric_bits = []
            for key, label in (
                ("like_count", "likes"),
                ("reply_count", "replies"),
                ("bookmark_count", "bookmarks"),
                ("quote_count", "quotes"),
                ("impression_count", "impressions"),
                ("score", "score"),
            ):
                if key in metrics:
                    metric_bits.append(f"{label}={metrics[key]}")
            prefix = f"[{', '.join(metric_bits)}] " if metric_bits else ""
            parts.append(f"- {prefix}{snippet}")

    if rejected_rows:
        parts.append("### Recent Rejections (Avoid Repeating)")
        for row in rejected_rows:
            snippet = (row[0] or "").strip().replace("\n", " ")[:160]
            note = (row[1] or "").strip() or "rejected without note"
            if snippet:
                parts.append(f"- {snippet} (Rejection note: {note})")

    return "\n".join(parts)


def _render_brand_overlay(kit: dict) -> str:
    """Render a structured brand overlay with bounded priority."""
    parts = [
        "## Brand Overlay",
        "- This overlay is lower priority than truth, evidence, and channel-native rules.",
        "- Preserve the brand where it does not conflict with those higher-priority rules.",
    ]
    if kit.get("tone_of_voice"):
        parts.append(f"- Tone: {kit['tone_of_voice']}")
    if kit.get("target_audience"):
        parts.append(f"- Audience: {kit['target_audience']}")
    if kit.get("core_values"):
        parts.append(f"- Core Values: {kit['core_values']}")
    if kit.get("forbidden_words"):
        words = ", ".join(kit["forbidden_words"])
        parts.append(f"- Forbidden: {words}")
    if kit.get("best_examples"):
        parts.append(f"- Best Examples:\n{kit['best_examples']}")
    if kit.get("custom_instructions"):
        parts.append(f"- Custom Notes: {kit['custom_instructions']}")

    vp = kit.get("voice_profile")
    if isinstance(vp, dict):
        if vp.get("handle"):
            parts.append(f"- X Handle: {vp['handle']}")
        if vp.get("hashtag_rule"):
            parts.append(f"- Hashtag Rule: {vp['hashtag_rule']}")
        if vp.get("positions"):
            parts.append(f"- Defensible Positions: {'; '.join(vp['positions'][:5])}")
        if vp.get("proof_points"):
            parts.append(f"- Verified Proof Points: {'; '.join(vp['proof_points'][:5])}")
        if vp.get("avoid_formats"):
            parts.append(f"- Avoid Formats: {', '.join(vp['avoid_formats'][:5])}")
        if vp.get("calibrated_rules"):
            parts.append(f"- Calibrated Style Rules: {json.dumps(vp['calibrated_rules'], ensure_ascii=False)}")

    return "\n".join(parts)


async def build_brand_kit_prompt(project_id: int) -> str:
    """Build a system prompt fragment from the brand kit. Returns empty string if no kit."""
    kit = await get_brand_kit(project_id)
    if not kit:
        return ""
    return _render_brand_overlay(kit)
