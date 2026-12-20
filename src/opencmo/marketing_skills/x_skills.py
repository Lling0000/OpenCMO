"""Dedicated X (Twitter) growth & drafting skills for OpenCMO.

Adapted from MIT-licensed x-skills and x-post-generator-skill patterns.
Kept separate from marketing_skills/registry.py to preserve the core v1 registry contract.
"""

from __future__ import annotations

from opencmo.marketing_skills.registry import MarketingSkill

DEFAULT_X_SKILL_ID = "x_viral_campaign"

_COMMON_RUBRIC_SUFFIX = (
    'Return ONLY a JSON object: {"score": <number>, "reasoning": "<brief explanation>"}'
)

_X_SKILLS: dict[str, MarketingSkill] = {
    "x_viral_campaign": MarketingSkill(
        id="x_viral_campaign",
        name="X Viral Campaign Planner",
        source_path="skills/x-viral-campaign",
        description="Turns product discovery briefs into 10-15 scored angles (Tier S/A/B) and a 7-14 day X calendar with >=4h author-diversity spacing.",
        prompt_overlay="""\
Start with a grounded Discovery Brief (headline claim, verified numbers, surprising technical choices, gaps, historical contrasts).
Mine 10-15 distinct angles and score each 1-10 on 7 algorithmic criteria:
1. Hook strength (first 7 words)
2. Specificity (numbers, concrete artifacts, trade-offs)
3. Reply provocation (genuine debate or practitioner question)
4. Cross-platform fit (HN / Reddit / Substack potential)
5. Visual potential (diagram, terminal snippet, before/after table)
6. Anti-bait resistance (zero cheap engagement bait)
7. Quotability (standalone insight worth bookmarking/quoting)
Tier into Tier S (>=8.0), Tier A (>=7.0), and Tier B.
Annotate every draft with [lever], [end], and [visual], enforce <=280 weighted chars, zero em dashes, and >=4h spacing between same-day X posts.
""",
        output_contract="""\
Produce a structured campaign pack: Discovery Brief, scored Angle Matrix (Tier S/A/B), channel-ready drafts (single, thread, quote), and a 7-14 day schedule enforcing >=4h spacing on X.
""",
        quality_rubrics={
            "algorithm_fit": f"""\
Score this X campaign plan's algorithmic distribution fit (0-100).

Criteria:
- Strong first-7-word hooks backed by concrete specifics
- Clear [lever], [end] CTA, and [visual] spec per post
- Zero AI-slop, zero engagement bait, zero em dashes
- Respects >=4h same-day spacing and self-reply link placement

{_COMMON_RUBRIC_SUFFIX}
""",
        },
    ),
    "x_daily_post": MarketingSkill(
        id="x_daily_post",
        name="X Daily Voice & Reactive Post",
        source_path="skills/x-daily-post",
        description="Writes founder-native daily X posts and 4-beat reactive takes using 18 hook formulas, weighted length guard, and skip-filter discipline.",
        prompt_overlay="""\
Write in the calibrated founder voice ("be the person, not the feed").
Select from concrete hook formulas (Hot Take, News+Take, Build Log, Bug Story, Command Drop, TIL, Before/After, Specific Question, Contrarian, Receipt) and tag each draft with Hook type.
When reacting to external news or posts, run the skip filter first (skip unverifiable claims, pure news recaps with no angle, or off-niche topics) and apply the 4-beat template:
1) Hook naming what happened
2) Insight layer the original missed
3) Practical translation for practitioners
4) Clear POV + 1 concrete action
Enforce <=280 weighted chars (URL=23, CJK/emoji=2, ASCII=1), 0-1 hashtags, zero em dashes, and zero AI-slop words.
""",
        output_contract="""\
Output labeled post variants with Hook type, concise line-broken copy (<=280 weighted chars), and optional self-reply link note.
""",
        quality_rubrics={
            "timeline_authenticity": f"""\
Score how native and human this X post feels on a founder timeline (0-100).

Criteria:
- Sounds like a real builder rather than a brand press release
- One dominant idea per post with concrete proof or observation
- Zero AI slop, engagement bait, or em-dash prose
- Weighted length leaves editing headroom under 280

{_COMMON_RUBRIC_SUFFIX}
""",
        },
    ),
    "x_thread_architect": MarketingSkill(
        id="x_thread_architect",
        name="X Thread Architect",
        source_path="skills/x-thread-architect",
        description="Structures 4-10 tweet threads where every post stands alone, uses sequential 1/N numbering, and restricts hashtags to Post 1.",
        prompt_overlay="""\
Design threads outline-first before expanding tweets. Keep threads between 4 and 10 posts (if <4, ship a single post; if >10, split).
Rules for every tweet:
- Sequential numbering (1/N, 2/N, ... or 1/, 2/, ...)
- Standalone-opener rule: every post must work independently if reposted; NEVER start a post with 'And ', 'Also ', or 'Next '
- Hashtags on Post 1 only (0 hashtags on posts 2..N)
- Outbound links go in the final post or a self-reply, never in Post 1
- Zero em dashes, <=280 weighted chars per tweet.
""",
        output_contract="""\
Output an outline summary followed by numbered standalone tweets (1/N .. N/N), each <=280 weighted chars, with optional self-reply link.
""",
        quality_rubrics={
            "thread_craft": f"""\
Score this X thread's structural craft and retention (0-100).

Criteria:
- Opener creates genuine tension or concrete curiosity
- Every post works standalone without 'And/Also/Next' crutches
- Sequential numbering is consistent and hashtags appear on Post 1 only
- Each tweet stays within 280 weighted chars

{_COMMON_RUBRIC_SUFFIX}
""",
        },
    ),
    "x_reply_triage": MarketingSkill(
        id="x_reply_triage",
        name="X Reply & Mention Triage",
        source_path="skills/x-reply-triage",
        description="Drafts high-signal <200-char outbound replies using 10 archetypes and triages inbound mentions into 6 actionable buckets.",
        prompt_overlay="""\
For outbound replies:
- Target 10x-100x peer/creator accounts early (<20 replies)
- Pick from the 10 reply archetypes: Add a datum, Missing case, Respectful disagree, The receipt, The command, Extend one line, Real question, Correction, Reframe, One-liner (<12 words)
- Strict <200 weighted chars, 0 hashtags, 0 emojis, zero unsolicited product pitches or 'Great post!' filler.

For inbound mention triage:
Classify each mention into QUESTION, LEAD (answer publicly + soft door, no calendar link), SUBSTANCE (longest thoughtful reply), PEER, SUPPORT (brief warm ack), or NOISE (ignore).
""",
        output_contract="""\
For outbound replies: return archetype label + reply text (<200 weighted chars, 0 hashtags). For inbound mentions: return bucketed priority queue with concise response drafts.
""",
        quality_rubrics={
            "reply_value": f"""\
Score how valuable and non-spammy this X reply or triage output is (0-100).

Criteria:
- Adds concrete insight, data, or a sharp question rather than generic praise
- Under 200 weighted chars with zero hashtags and zero hard-sell pitch
- Accurate triage prioritization for leads vs substance vs noise

{_COMMON_RUBRIC_SUFFIX}
""",
        },
    ),
}


def x_skill_ids() -> set[str]:
    """Return the set of available X skill IDs."""
    return set(_X_SKILLS)


def list_x_skills() -> list[MarketingSkill]:
    """Return all registered X skills."""
    return list(_X_SKILLS.values())


def get_x_skill(skill_id: str | None) -> MarketingSkill:
    """Look up an X skill by ID (defaults to x_viral_campaign when None/empty)."""
    normalized = (
        skill_id if isinstance(skill_id, str) else DEFAULT_X_SKILL_ID
    ).strip() or DEFAULT_X_SKILL_ID
    if normalized not in _X_SKILLS:
        valid = ", ".join(sorted(_X_SKILLS))
        raise ValueError(f"Invalid X skill '{normalized}'. Must be one of: {valid}")
    return _X_SKILLS[normalized]
