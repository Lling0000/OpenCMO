"""Tests for Pillar 3: X skills, brand voice calibration, channel memory, performance audit, and X campaign calendar."""

import json
from datetime import datetime
from unittest.mock import AsyncMock, patch

import pytest
import pytest_asyncio

from opencmo import storage


@pytest_asyncio.fixture
async def temp_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_x_pillar3.db"
    monkeypatch.setattr(storage, "_DB_PATH", db_path)
    monkeypatch.setattr(storage, "_SCHEMA_READY_FOR", None)
    await storage.ensure_db()
    return db_path


def test_x_skills_module_exposes_four_skills():
    from opencmo.marketing_skills.x_skills import get_x_skill, list_x_skills, x_skill_ids

    ids = x_skill_ids()
    assert ids == {
        "x_viral_campaign",
        "x_daily_post",
        "x_thread_architect",
        "x_reply_triage",
    }
    skills = list_x_skills()
    assert len(skills) == 4
    skill = get_x_skill("x_thread_architect")
    assert "Marketing Skill Framework: X Thread Architect" in skill.as_prompt_block()

    with pytest.raises(ValueError, match="Invalid X skill"):
        get_x_skill("nonexistent")


@pytest.mark.asyncio
async def test_brand_voice_calibration_and_channel_memory(temp_db, monkeypatch):
    from opencmo.storage.brand_kit import (
        build_channel_memory_prompt,
        calibrate_brand_voice,
        get_brand_kit,
        upsert_brand_kit,
    )

    pid = await storage.ensure_project("SignalForge", "https://signalforge.dev", "devtools")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with patch("opencmo.llm.get_key_async", AsyncMock(return_value=None)):
        kit = await calibrate_brand_voice(
            pid,
            [
                "shipped 3x faster local evals today.\n\nzero config changes.",
                "most agent benchmarks lie because prompts drift silently.",
                "cut CI wait from 14m to 90s for 12 engineers.",
            ],
            notes="Keep sentences short and concrete",
        )

    assert kit["voice_profile"]["calibrated_rules"]["em_dash_policy"] == "never"
    assert kit["voice_profile"]["calibrated_rules"]["casing"] == "lowercase_casual"
    assert "3x" in kit["voice_profile"]["proof_points"]

    # Calling upsert_brand_kit without voice_profile must preserve calibrated voice_profile_json
    updated = await upsert_brand_kit(pid, tone_of_voice="calm builder", target_audience="founders")
    assert updated["tone_of_voice"] == "calm builder"
    assert updated["voice_profile"]["calibrated_rules"]["em_dash_policy"] == "never"

    # Seed approved + rejected approvals and verify channel memory prompt
    app1 = await storage.create_approval(
        pid, "twitter", "twitter_post",
        "Cut CI wait from 14m to 90s.",
        {"text": "Cut CI wait from 14m to 90s."},
        {"text": "Cut CI wait from 14m to 90s.", "length": 28},
    )
    await storage.update_approval_status(
        app1["id"],
        "approved",
        publish_result={"tweet_id": "111"},
    )
    from opencmo.tools.performance_tracker import update_post_metrics
    await update_post_metrics(app1["id"], {
        "like_count": 40, "reply_count": 8, "bookmark_count": 15, "quote_count": 3, "impression_count": 2000,
    })

    app2 = await storage.create_approval(
        pid, "twitter", "twitter_post",
        "Excited to announce our revolutionary launch!",
        {"text": "Excited to announce our revolutionary launch!"},
        {"text": "Excited to announce our revolutionary launch!", "length": 45},
    )
    await storage.update_approval_status(app2["id"], "rejected", decision_note="Too hypey, sounds like a press release")

    memory = await build_channel_memory_prompt(pid, channel="twitter")
    assert "Learned Channel Memory (twitter)" in memory
    assert "bookmarks=15" in memory
    assert "Too hypey, sounds like a press release" in memory
    fetched = await get_brand_kit(pid)
    assert fetched is not None


@pytest.mark.asyncio
async def test_performance_tracker_v2_metrics_and_audit(temp_db, monkeypatch):
    from opencmo.tools import performance_tracker as pt
    from opencmo.tools import x_api_client
    from opencmo.tools.x_api_client import XTweet

    fake_tweet = XTweet(
        id="999",
        text="Test tweet",
        like_count=20,
        retweet_count=5,
        reply_count=6,
        quote_count=4,
        bookmark_count=10,
        impression_count=1000,
    )
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "bearer-test")
    monkeypatch.setattr(x_api_client, "get_tweet_detail", AsyncMock(return_value=fake_tweet))

    metrics = await pt.fetch_tweet_metrics("999")
    assert metrics == {
        "like_count": 20,
        "retweet_count": 5,
        "reply_count": 6,
        "quote_count": 4,
        "bookmark_count": 10,
        "impression_count": 1000,
    }

    pid = await storage.ensure_project("MetricApp", "https://metricapp.dev", "analytics")
    for idx in range(3):
        app = await storage.create_approval(
            pid,
            "twitter",
            "twitter_thread" if idx == 0 else "twitter_post",
            f"Post #{idx} https://metricapp.dev" if idx == 2 else f"Post #{idx} concrete workflow",
            {"text": f"Post #{idx}"},
            {"text": f"Post #{idx}", "length": 10},
        )
        await storage.update_approval_status(app["id"], "approved", publish_result={"tweet_id": str(100 + idx)})
        await pt.update_post_metrics(
            app["id"],
            {
                "like_count": 30 - idx * 10,
                "reply_count": 9 - idx * 3,
                "retweet_count": 5 - idx,
                "quote_count": 3 if idx == 0 else 0,
                "bookmark_count": 12 if idx == 0 else 1,
                "impression_count": 1000,
            },
        )

    audit = await pt.audit_x_performance(pid)
    assert audit["total_posts"] == 3
    assert audit["sufficient_sample"] is False
    assert "20" in audit["sample_warning"]
    assert audit["totals"]["bookmarks"] == 14
    assert audit["totals"]["quotes"] == 3
    assert audit["ratios"]["engagement_rate"] > 0
    assert audit["ratios"]["bookmark_ratio"] > 0
    assert audit["ratios"]["reply_ratio"] > 0
    assert audit["ratios"]["quote_rate"] > 0
    assert len(audit["top_posts"]) >= 1
    assert len(audit["bottom_posts"]) >= 1
    assert audit["directives"]["do_more"]


@pytest.mark.asyncio
async def test_marketing_review_brand_overlay_and_no_em_dash():
    from opencmo.marketing_review import review_marketing_output_with_metadata

    captured = {}

    async def fake_chat(system, user_prompt, **kwargs):
        captured["user_prompt"] = user_prompt
        return json.dumps({
            "revised_output": "1/2 Shipped a local check — zero cloud lag.\n\n2/2 Keeps founder cadence sharp.",
            "weak_points": ["clarity"],
        })

    with patch("opencmo.marketing_review.llm.get_key_async", AsyncMock(return_value="sk-test")), \
         patch("opencmo.marketing_review.llm.chat_completion", fake_chat):
        res = await review_marketing_output_with_metadata(
            agent_name="Twitter Expert",
            user_message="Write a short X thread",
            output_text="1/2 Shipped a local check with zero cloud lag.\n\n2/2 Keeps founder cadence sharp.",
            brand_overlay="## Brand Overlay\n- Tone: lowercase casual builder",
        )

    assert "lowercase casual builder" in captured["user_prompt"]
    assert "\u2014" not in res["final_output"]


@pytest.mark.asyncio
async def test_twitter_agent_builder_and_approval_service_thread_quote(temp_db, monkeypatch):
    from opencmo.agents.twitter import build_twitter_expert_for_project
    from opencmo.services import approval_service
    from opencmo.storage.brand_kit import upsert_brand_kit
    from opencmo.tools import x_api_client

    pid = await storage.ensure_project("BuilderKit", "https://builderkit.dev", "devtools")
    await upsert_brand_kit(pid, tone_of_voice="blunt technical founder")

    agent = await build_twitter_expert_for_project(pid)
    assert agent.name == "Twitter Expert"
    assert "blunt technical founder" in agent.instructions
    assert "Zero em dashes" in agent.instructions

    # Approval service supports twitter_thread & twitter_quote
    thread_app = await approval_service.create_approval(
        pid,
        "twitter_thread",
        {"tweets": ["1/2 First", "2/2 Second"], "reply_link": "https://builderkit.dev"},
    )
    assert thread_app["channel"] == "twitter"
    assert thread_app["preview"]["tweet_count"] == 2

    quote_app = await approval_service.create_approval(
        pid,
        "twitter_quote",
        {"quote_tweet_id": "https://x.com/user/status/424242", "text": "Solid benchmark."},
    )
    assert quote_app["channel"] == "twitter"
    assert quote_app["preview"]["quote_tweet_id"] == "424242"

    # Execute thread approval with OPENCMO_AUTO_PUBLISH=1 + mocked x_api_client
    monkeypatch.setenv("OPENCMO_AUTO_PUBLISH", "1")
    monkeypatch.setenv("TWITTER_API_KEY", "k")
    monkeypatch.setenv("TWITTER_API_SECRET", "s")
    monkeypatch.setenv("TWITTER_ACCESS_TOKEN", "t")
    monkeypatch.setenv("TWITTER_ACCESS_SECRET", "ts")
    from opencmo import llm
    token = llm.set_request_keys({
        "TWITTER_API_KEY": "k",
        "TWITTER_API_SECRET": "s",
        "TWITTER_ACCESS_TOKEN": "t",
        "TWITTER_ACCESS_SECRET": "ts",
    })
    monkeypatch.setattr(
        x_api_client,
        "post_tweet",
        AsyncMock(side_effect=[
            {"id": "t1", "text": "1/2 First", "url": "https://x.com/i/status/t1"},
            {"id": "t2", "text": "2/2 Second", "url": "https://x.com/i/status/t2"},
            {"id": "t3", "text": "https://builderkit.dev", "url": "https://x.com/i/status/t3"},
        ]),
    )
    try:
        approved = await approval_service.approve_approval(thread_app["id"])
    finally:
        llm.reset_request_keys(token)

    assert approved["ok"] is True
    assert approved["approval"]["status"] == "approved"
    assert approved["approval"]["publish_result"]["tweet_ids"] == ["t1", "t2"]


@pytest.mark.asyncio
async def test_x_viral_campaign_spacing_and_idor_safe_queue(temp_db):
    from opencmo.services.x_campaign_service import (
        generate_x_viral_campaign,
        queue_calendar_item_to_approval,
    )
    from opencmo.storage.x_calendar import list_calendar_items

    pid1 = await storage.ensure_project("ProjectOne", "https://one.dev", "devtools")
    pid2 = await storage.ensure_project("ProjectTwo", "https://two.dev", "devtools")

    with patch("opencmo.llm.get_key_async", AsyncMock(return_value=None)):
        campaign = await generate_x_viral_campaign(
            pid1,
            topic="local agent evals",
            horizon_days=7,
            audience_archetype="founders",
            goal="audience",
        )

    assert 10 <= len(campaign["angles"]) <= 15
    assert any(a["tier"] == "S" for a in campaign["angles"])
    assert len(campaign["items"]) >= 7

    # Verify >= 4 hour spacing on same-day X posts
    by_day: dict[str, list[datetime]] = {}
    for item in campaign["items"]:
        dt = datetime.fromisoformat(item["scheduled_at"])
        by_day.setdefault(dt.date().isoformat(), []).append(dt)
        assert item["xcheck"]["ready"] is True

    for day_dts in by_day.values():
        day_dts.sort()
        for a, b in zip(day_dts, day_dts[1:]):
            assert (b - a).total_seconds() >= 4 * 3600

    # List persisted items
    persisted = await list_calendar_items(pid1)
    assert len(persisted) == len(campaign["items"])

    # Cross-project IDOR check: queueing pid1's item under pid2 must return None
    first_item_id = persisted[0]["id"]
    assert await queue_calendar_item_to_approval(pid2, first_item_id) is None

    # Queue under owning project succeeds
    queued = await queue_calendar_item_to_approval(pid1, first_item_id)
    assert queued is not None
    assert queued["item"]["status"] == "queued"
    assert queued["item"]["approval_id"] == queued["approval"]["id"]
    assert queued["approval"]["status"] == "pending"
