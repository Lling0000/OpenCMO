"""X Viral Campaign & Content Calendar Service."""

from __future__ import annotations

import json
import logging
import re
from datetime import datetime, timedelta, timezone

from opencmo import llm, storage
from opencmo.marketing_skills.x_skills import get_x_skill
from opencmo.services import approval_service
from opencmo.storage import x_calendar
from opencmo.storage.brand_kit import build_channel_memory_prompt, get_brand_kit
from opencmo.tools.x_checker import (
    X_MAX_WEIGHT,
    auto_fix_mechanical,
    lint_x_draft,
    weigh_x_text,
)

logger = logging.getLogger(__name__)

_MIN_X_SPACING_SECONDS = 4 * 3600  # AuthorDiversityScorer >= 4h spacing guard

# Timing matrix: UTC peak hour slots by audience archetype
_AUDIENCE_TIMING_HOURS: dict[str, list[int]] = {
    "founders": [13, 18],       # 09:00 & 14:00 US East
    "developers": [14, 20],     # 10:00 & 16:00 US East
    "ml_researchers": [15, 21],
    "designers": [14, 19],
    "finance": [12, 17],
    "crypto": [14, 22],
    "hardware": [15, 20],
    "eu_us": [13, 17],
}

_CRITERIA_KEYS = (
    "hook_strength",
    "specificity",
    "reply_provocation",
    "cross_platform_fit",
    "visual_potential",
    "anti_bait_resistance",
    "quotability",
)


def _score_angle_criteria(scores: dict[str, float]) -> tuple[float, str]:
    vals = [float(scores.get(k, 7.0)) for k in _CRITERIA_KEYS]
    avg = round(sum(vals) / len(_CRITERIA_KEYS), 2)
    if avg >= 8.0:
        tier = "S"
    elif avg >= 7.0:
        tier = "A"
    else:
        tier = "B"
    return avg, tier


def _trim_to_x_limit(text: str, max_weight: int = 268) -> str:
    cleaned = auto_fix_mechanical(text).strip()
    if weigh_x_text(cleaned) <= max_weight:
        return cleaned
    words = cleaned.split()
    acc: list[str] = []
    for word in words:
        candidate = " ".join([*acc, word])
        if weigh_x_text(candidate + "...") <= max_weight:
            acc.append(word)
        else:
            break
    if acc:
        return " ".join(acc).rstrip(",;:") + "..."
    # Fallback char-by-char trim (e.g. CJK without spaces)
    out = ""
    for ch in cleaned:
        if weigh_x_text(out + ch) <= max_weight:
            out += ch
        else:
            break
    return out.strip()


def _sanitize_draft_posts(
    posts: list[str],
    *,
    post_format: str,
    hashtag_rule: str = "0-1",
) -> tuple[list[str], dict]:
    fixed: list[str] = []
    for idx, p in enumerate(posts):
        cleaned = _trim_to_x_limit(p)
        if post_format == "thread":
            # Ensure sequential 1/N numbering and standalone opener
            prefix = f"{idx + 1}/{len(posts)} "
            body = re.sub(r"^\s*\d+(?:/\d*)?\s*", "", cleaned).strip()
            body = re.sub(r"^(?:and|also|next)\b[\s,:;-]*", "", body, flags=re.IGNORECASE).strip()
            if body and body[0].islower() and not body.startswith("http"):
                body = body[0].upper() + body[1:]
            if idx > 0:
                # Strip hashtags from posts 2..N
                body = re.sub(r"(?:^|\s)#[A-Za-z0-9_\u4e00-\u9fff]+", "", body).strip()
            cleaned = _trim_to_x_limit(f"{prefix}{body}", max_weight=X_MAX_WEIGHT - 10)
        fixed.append(cleaned)

    target_for_lint: str | list[str] = fixed if (post_format == "thread" or len(fixed) > 1) else fixed[0]
    xcheck = lint_x_draft(target_for_lint, hashtag_rule=hashtag_rule)
    return fixed, xcheck


def _build_offline_brief_and_angles(
    *,
    brand: str,
    category: str,
    url: str,
    topic: str,
    audience_archetype: str,
    goal: str,
    brand_kit: dict | None,
    discussions: list[dict],
) -> tuple[dict, list[dict]]:
    vp = (brand_kit or {}).get("voice_profile") or {}
    proof_points = list(vp.get("proof_points") or [])
    positions = list(vp.get("positions") or [])
    tone = (brand_kit or {}).get("tone_of_voice") or "direct, concrete practitioner voice"

    if not proof_points:
        proof_points = [
            f"Built for {audience_archetype} solving {category} bottlenecks",
            f"{len(discussions)} tracked community discussions analyzed" if discussions else f"Zero-fluff workflow tested directly on {brand}",
            "Weighted 280-char X gate + >=4h diversity spacing enforced",
        ]

    subject = topic.strip() or f"{brand} for {category}"
    discovery_brief = {
        "headline_claim": f"{brand} turns {subject} from manual guesswork into a measurable workflow for {audience_archetype}.",
        "specific_numbers": proof_points[:5],
        "surprising_decisions": [
            f"Optimize for saves and practitioner replies instead of raw link clicks ({goal}).",
            "Enforce >=4h author spacing and self-reply links to protect timeline reach.",
        ],
        "gaps_and_concerns": [
            f"Generic {category} playbooks recycle vague slogans without real operational proof.",
            "Posting links inside openers suppresses distribution before in-network readers engage.",
        ],
        "historical_contrasts": [
            f"Old {category} playbook: spray announcements. New workflow: ship testable artifacts and proof.",
        ],
        "voice_tone": tone,
    }

    angle_templates = [
        ("contrarian_take", "HOT_TAKE", "single", "dwell -> reply", "Which step breaks first in your stack?", "Before/after workflow comparison card",
         {"hook_strength": 9, "specificity": 8, "reply_provocation": 9, "cross_platform_fit": 8, "visual_potential": 8, "anti_bait_resistance": 9, "quotability": 9},
         f"Most {category} advice fails {audience_archetype} because it starts with tactics instead of bottlenecks.\n\nWith {brand}, fixing the signal loop first changed output quality immediately."),
        ("build_log", "BUILD", "single", "bookmark -> profile_click", "What metric do you track before shipping?", "Terminal log screenshot",
         {"hook_strength": 8, "specificity": 9, "reply_provocation": 8, "cross_platform_fit": 8, "visual_potential": 9, "anti_bait_resistance": 9, "quotability": 8},
         f"Build note on {subject}: stripped out every generic step and kept only what moves conversion.\n\nFewer moving parts, cleaner feedback from real {audience_archetype}."),
        ("workflow_breakdown", "TIP", "thread", "bookmark -> repost -> follow", "Reply with the bottleneck you want automated next.", "4-step architecture diagram",
         {"hook_strength": 9, "specificity": 9, "reply_provocation": 8, "cross_platform_fit": 9, "visual_potential": 9, "anti_bait_resistance": 9, "quotability": 9},
         f"How we restructured {subject} in 4 concrete steps for {audience_archetype}:"),
        ("missing_piece", "NEWS_TAKE", "single", "reply -> quote", "Are you seeing the same pattern?", "Annotated thread excerpt",
         {"hook_strength": 8, "specificity": 8, "reply_provocation": 9, "cross_platform_fit": 8, "visual_potential": 7, "anti_bait_resistance": 9, "quotability": 8},
         f"Everyone talking about {subject} focuses on speed.\n\nThe real constraint for {audience_archetype} is verifying what actually worked after day 7."),
        ("hard_lesson", "TAKE", "single", "bookmark -> reply", "What rule did you delete this quarter?", "Red-box diff screenshot",
         {"hook_strength": 9, "specificity": 8, "reply_provocation": 8, "cross_platform_fit": 7, "visual_potential": 8, "anti_bait_resistance": 9, "quotability": 9},
         f"Hard lesson building {brand}: complexity hides weak positioning.\n\nOne sharp claim backed by one verifiable example beats five generic bullets."),
        ("quote_reframe", "NEWS_TAKE", "quote", "quote -> reply", "What would you cut from the checklist?", "Side-by-side quote highlight",
         {"hook_strength": 8, "specificity": 8, "reply_provocation": 8, "cross_platform_fit": 8, "visual_potential": 7, "anti_bait_resistance": 9, "quotability": 8},
         f"Good observation on {subject}, with one catch: {audience_archetype} rarely fail from lack of ideas, they fail from zero feedback loops."),
        ("artifact_drop", "BUILD", "single", "bookmark -> link_click", "Want the raw checklist template?", "Carbon.now config snippet",
         {"hook_strength": 8, "specificity": 9, "reply_provocation": 7, "cross_platform_fit": 9, "visual_potential": 9, "anti_bait_resistance": 9, "quotability": 8},
         f"The 3-line check we run before publishing anything for {brand}:\n1. One verifiable proof\n2. Zero filler transitions\n3. Link moved to self-reply."),
        ("then_vs_now", "TAKE", "single", "repost -> bookmark", "Which shift mattered most for your team?", "2-column then vs now table",
         {"hook_strength": 8, "specificity": 8, "reply_provocation": 8, "cross_platform_fit": 8, "visual_potential": 8, "anti_bait_resistance": 9, "quotability": 8},
         f"2024 {category} workflow: publish daily and hope.\n\n2026 {category} workflow: mine real buyer friction, ship concrete proof, audit bookmarks every 20 posts."),
        ("practitioner_question", "QUESTION", "single", "reply -> dwell", "Drop your honest setup below.", "Minimal question card",
         {"hook_strength": 7, "specificity": 8, "reply_provocation": 9, "cross_platform_fit": 7, "visual_potential": 6, "anti_bait_resistance": 9, "quotability": 7},
         f"For {audience_archetype} running {category} experiments right now: what is the one metric you trust most after week 1?"),
        ("teardown_thread", "BUILD", "thread", "bookmark -> follow", "Tell me which step you'd change.", "System flow diagram",
         {"hook_strength": 8, "specificity": 8, "reply_provocation": 8, "cross_platform_fit": 8, "visual_potential": 9, "anti_bait_resistance": 9, "quotability": 8},
         f"We audited how {brand} handles {subject} from signal capture to reply triage."),
        ("counterintuitive_rule", "TIP", "single", "bookmark -> quote", "Do you keep links in the opener or reply?", "Metric delta chart",
         {"hook_strength": 8, "specificity": 7, "reply_provocation": 8, "cross_platform_fit": 7, "visual_potential": 7, "anti_bait_resistance": 8, "quotability": 8},
         f"Small change with outsized payoff on X: keep your opener link-free and place {url or brand} in a clean self-reply."),
        ("small_sample_honesty", "FLEX", "single", "bookmark -> reply", "How many posts before you change strategy?", "Audit report snippet",
         {"hook_strength": 7, "specificity": 8, "reply_provocation": 7, "cross_platform_fit": 7, "visual_potential": 7, "anti_bait_resistance": 8, "quotability": 8},
         f"Under 20 posts, analytics are directional hypotheses, not gospel. Track bookmarks and replies before rewriting your voice on {brand}."),
    ]

    if positions:
        angle_templates[0] = (
            angle_templates[0][0],
            angle_templates[0][1],
            angle_templates[0][2],
            angle_templates[0][3],
            angle_templates[0][4],
            angle_templates[0][5],
            angle_templates[0][6],
            f"{positions[0]}\n\nThat is the core thesis behind how we use {brand} for {subject}.",
        )

    angles: list[dict] = []
    for idx, (hook_id, post_type, fmt, lever, end_cta, visual_spec, criteria, draft_text) in enumerate(angle_templates, start=1):
        avg_score, tier = _score_angle_criteria(criteria)
        if fmt == "thread":
            posts = [
                f"1/4 {draft_text}",
                f"2/4 Start from real {audience_archetype} friction, not guessed keywords. Capture the exact objection before drafting.",
                f"3/4 Keep each post focused on one claim backed by concrete numbers or observable behavior in {brand}.",
                f"4/4 Audit replies and bookmarks after 20 posts so weak angles get pruned fast. {end_cta}",
            ]
        else:
            posts = [draft_text]

        angles.append({
            "index": idx,
            "hook_id": hook_id,
            "post_type": post_type,
            "post_format": fmt,
            "criteria": criteria,
            "avg_score": avg_score,
            "tier": tier,
            "lever": lever,
            "end_cta": end_cta,
            "visual_spec": visual_spec,
            "posts": posts,
            "reply_link": url if (url and fmt in ("single", "thread")) else "",
        })

    angles.sort(key=lambda a: a["avg_score"], reverse=True)
    return discovery_brief, angles


async def _try_llm_campaign_generation(
    *,
    brand: str,
    category: str,
    url: str,
    topic: str,
    audience_archetype: str,
    goal: str,
    brand_kit: dict | None,
    channel_memory: str,
) -> tuple[dict, list[dict]] | None:
    api_key = await llm.get_key_async("OPENAI_API_KEY")
    if not api_key:
        return None

    skill = get_x_skill("x_viral_campaign")
    system = (
        f"{skill.as_prompt_block()}\n\n"
        "Return ONLY valid JSON with this exact schema:\n"
        '{"discovery_brief": {"headline_claim": str, "specific_numbers": [str], '
        '"surprising_decisions": [str], "gaps_and_concerns": [str], "historical_contrasts": [str]}, '
        '"angles": [{"hook_id": str, "post_type": "BUILD|NEWS_TAKE|TIP|QUESTION|TAKE|FLEX", '
        '"post_format": "single|thread|quote", "criteria": {"hook_strength": 1-10, "specificity": 1-10, '
        '"reply_provocation": 1-10, "cross_platform_fit": 1-10, "visual_potential": 1-10, '
        '"anti_bait_resistance": 1-10, "quotability": 1-10}, "lever": str, "end_cta": str, '
        '"visual_spec": str, "posts": [str], "reply_link": str}]}\n'
        "Generate 10-12 angles. Zero em dashes (—), zero AI slop words, zero engagement bait."
    )
    user_msg = (
        f"Brand: {brand}\nCategory: {category}\nURL: {url}\nTopic: {topic or brand}\n"
        f"Audience Archetype: {audience_archetype}\nGoal: {goal}\n"
        f"Brand Kit: {json.dumps(brand_kit or {}, ensure_ascii=False)}\n"
        f"{channel_memory}"
    )
    try:
        raw = await llm.chat_completion_messages(
            [{"role": "system", "content": system}, {"role": "user", "content": user_msg}],
            temperature=0.5,
            timeout=60,
        )
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*|\s*```$", "", cleaned, flags=re.DOTALL)
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict) or not isinstance(parsed.get("angles"), list):
            return None
        angles = []
        for idx, raw_angle in enumerate(parsed["angles"][:15], start=1):
            if not isinstance(raw_angle, dict):
                continue
            posts = [str(p).strip() for p in (raw_angle.get("posts") or []) if str(p).strip()]
            if not posts:
                continue
            criteria = raw_angle.get("criteria") if isinstance(raw_angle.get("criteria"), dict) else {}
            avg_score, tier = _score_angle_criteria(criteria)
            fmt = str(raw_angle.get("post_format") or ("thread" if len(posts) > 1 else "single"))
            if fmt not in ("single", "thread", "quote"):
                fmt = "thread" if len(posts) > 1 else "single"
            angles.append({
                "index": idx,
                "hook_id": str(raw_angle.get("hook_id") or f"angle_{idx}"),
                "post_type": str(raw_angle.get("post_type") or "TAKE"),
                "post_format": fmt,
                "criteria": criteria,
                "avg_score": avg_score,
                "tier": tier,
                "lever": str(raw_angle.get("lever") or "bookmark -> reply"),
                "end_cta": str(raw_angle.get("end_cta") or ""),
                "visual_spec": str(raw_angle.get("visual_spec") or ""),
                "posts": posts,
                "reply_link": str(raw_angle.get("reply_link") or ""),
            })
        if len(angles) < 10:
            return None
        angles.sort(key=lambda a: a["avg_score"], reverse=True)
        brief = parsed.get("discovery_brief") if isinstance(parsed.get("discovery_brief"), dict) else {}
        return brief, angles
    except Exception:
        logger.debug("LLM X campaign generation failed; using deterministic offline builder", exc_info=True)
        return None


def _schedule_angles_with_spacing(
    angles: list[dict],
    *,
    horizon_days: int,
    audience_archetype: str,
    hashtag_rule: str,
    quote_target_id: str = "",
) -> list[dict]:
    hours = _AUDIENCE_TIMING_HOURS.get(audience_archetype.lower(), [13, 18])
    base_day = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=1)

    # Determine target post count across horizon_days (1-2 posts/day)
    target_count = min(len(angles), max(horizon_days, min(len(angles), horizon_days * 2)))
    selected = angles[:target_count]

    scheduled_items: list[dict] = []
    same_day_times: dict[int, list[datetime]] = {}

    for idx, angle in enumerate(selected):
        day_offset = idx % horizon_days
        day_slots = same_day_times.setdefault(day_offset, [])
        slot_hour = hours[len(day_slots) % len(hours)]
        candidate_dt = base_day + timedelta(days=day_offset, hours=slot_hour)

        # Enforce >= 4h spacing between any two same-day X posts
        while any(abs((candidate_dt - existing).total_seconds()) < _MIN_X_SPACING_SECONDS for existing in day_slots):
            candidate_dt = candidate_dt + timedelta(hours=4)
            # If shifting crossed into next day, place on next day cleanly
            if candidate_dt.date() != (base_day + timedelta(days=day_offset)).date():
                day_offset += 1
                day_slots = same_day_times.setdefault(day_offset, [])
                candidate_dt = base_day + timedelta(days=day_offset, hours=hours[0])

        day_slots.append(candidate_dt)
        fmt = angle["post_format"]
        fixed_posts, xcheck = _sanitize_draft_posts(
            angle["posts"],
            post_format=fmt,
            hashtag_rule=hashtag_rule,
        )

        content_payload: dict | list[str]
        if fmt == "quote":
            content_payload = {
                "tweets": fixed_posts,
                "quote_tweet_id": quote_target_id,
            }
        else:
            content_payload = fixed_posts

        scheduled_items.append({
            "day_index": day_offset + 1,
            "scheduled_at": candidate_dt.isoformat(),
            "channel": "twitter",
            "post_format": fmt,
            "tier": angle["tier"],
            "hook_id": angle["hook_id"],
            "post_type": angle["post_type"],
            "content": content_payload,
            "reply_link": angle.get("reply_link", ""),
            "lever": angle["lever"],
            "end_cta": angle["end_cta"],
            "visual_spec": angle["visual_spec"],
            "xcheck": xcheck,
            "status": "draft",
        })

    scheduled_items.sort(key=lambda it: it["scheduled_at"])
    return scheduled_items


async def generate_x_viral_campaign(
    project_id: int,
    topic: str = "",
    horizon_days: int = 7,
    audience_archetype: str = "founders",
    goal: str = "audience",
) -> dict:
    """Generate a 7-14 day X viral campaign with scored angles and >=4h spaced schedule."""
    project = await storage.get_project(project_id)
    if not project:
        raise ValueError(f"Project {project_id} not found")

    days = max(1, min(int(horizon_days or 7), 14))
    brand = project["brand_name"]
    category = project["category"]
    url = project.get("url", "")

    brand_kit = await get_brand_kit(project_id)
    channel_memory = await build_channel_memory_prompt(project_id, channel="twitter")
    discussions = await storage.get_tracked_discussions(project_id)

    quote_target_id = ""
    for d in discussions:
        if d.get("platform") == "twitter" and str(d.get("detail_id", "")).isdigit():
            quote_target_id = str(d["detail_id"])
            break

    llm_result = await _try_llm_campaign_generation(
        brand=brand,
        category=category,
        url=url,
        topic=topic,
        audience_archetype=audience_archetype,
        goal=goal,
        brand_kit=brand_kit,
        channel_memory=channel_memory,
    )
    if llm_result is not None:
        discovery_brief, angles = llm_result
    else:
        discovery_brief, angles = _build_offline_brief_and_angles(
            brand=brand,
            category=category,
            url=url,
            topic=topic,
            audience_archetype=audience_archetype,
            goal=goal,
            brand_kit=brand_kit,
            discussions=discussions,
        )

    vp = (brand_kit or {}).get("voice_profile") or {}
    hashtag_rule = str(vp.get("hashtag_rule") or "0-1")

    scheduled_items = _schedule_angles_with_spacing(
        angles,
        horizon_days=days,
        audience_archetype=audience_archetype,
        hashtag_rule=hashtag_rule,
        quote_target_id=quote_target_id,
    )

    run = await storage.create_campaign_run(
        project_id,
        goal=f"X viral campaign: {topic.strip() or brand}",
        channels=["twitter"],
    )
    persisted_items = await x_calendar.create_calendar_items(
        project_id,
        scheduled_items,
        run_id=run["id"],
    )
    await storage.update_campaign_status(run["id"], "completed")

    return {
        "run_id": run["id"],
        "project_id": project_id,
        "topic": topic.strip() or brand,
        "horizon_days": days,
        "audience_archetype": audience_archetype,
        "goal": goal,
        "discovery_brief": discovery_brief,
        "angles": angles,
        "items": persisted_items,
    }


async def queue_calendar_item_to_approval(project_id: int, item_id: int) -> dict | None:
    """Convert a project-scoped calendar item into a pending approval record."""
    item = await x_calendar.get_calendar_item(project_id, item_id)
    if not item:
        return None

    if item.get("approval_id") and item.get("status") == "queued":
        existing_approval = await storage.get_approval(item["approval_id"])
        if existing_approval:
            return {"item": item, "approval": existing_approval}

    raw_content = item.get("content")
    quote_tweet_id = ""
    if isinstance(raw_content, dict):
        tweets = [str(t) for t in (raw_content.get("tweets") or []) if str(t).strip()]
        if not tweets and raw_content.get("text"):
            tweets = [str(raw_content["text"]).strip()]
        quote_tweet_id = str(raw_content.get("quote_tweet_id") or "").strip()
    elif isinstance(raw_content, list):
        tweets = [str(t) for t in raw_content if str(t).strip()]
    else:
        tweets = [str(raw_content).strip()] if str(raw_content or "").strip() else []

    if not tweets:
        raise ValueError("Calendar item has empty content.")

    fmt = (item.get("post_format") or "single").lower()
    if fmt in ("thread", "twitter_thread") and len(tweets) > 1:
        approval_type = "twitter_thread"
        payload = {
            "tweets": tweets,
            "reply_link": item.get("reply_link") or "",
            "project_id": project_id,
            "calendar_item_id": item_id,
        }
    elif fmt in ("quote", "quote_tweet", "twitter_quote") and quote_tweet_id:
        approval_type = "twitter_quote"
        payload = {
            "quote_tweet_id": quote_tweet_id,
            "text": tweets[0],
            "project_id": project_id,
            "calendar_item_id": item_id,
        }
    else:
        approval_type = "twitter_post"
        payload = {
            "text": tweets[0],
            "project_id": project_id,
            "calendar_item_id": item_id,
        }

    title = f"X Day {item.get('day_index', 1)} [{item.get('tier', 'B')}] {item.get('post_type') or fmt}".strip()
    approval = await approval_service.create_approval(
        project_id,
        approval_type,
        payload,
        title=title,
        target_label=str(item.get("hook_id") or ""),
        target_url=str(item.get("reply_link") or ""),
        agent_name="Twitter Expert",
    )
    updated_item = await x_calendar.mark_calendar_item_queued(
        project_id, item_id, approval["id"],
    )
    return {"item": updated_item, "approval": approval}
