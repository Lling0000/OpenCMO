"""Independent black-box acceptance test suite for the 9-repo integration.

Covers all 4 Pillars end-to-end via FastAPI endpoints, MCP tools, and observable
domain contracts on temporary SQLite databases, plus R3 hard constraints.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from opencmo import mcp_server, storage
from opencmo.storage.brand_kit import build_channel_memory_prompt
from opencmo.tools import community_scoring, trend_research, x_checker, youtube_transcript
from opencmo.tools.community_providers import DiscussionHit, ProviderSearchResult
from opencmo.tools.performance_tracker import update_post_metrics
from opencmo.web import chat_sessions, task_registry
from opencmo.web.app import app

REPO_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture
def client(tmp_path):
    """Provide an isolated FastAPI TestClient backed by a temp SQLite DB."""
    db_path = tmp_path / "acceptance.db"
    with patch.object(storage, "_DB_PATH", db_path):
        asyncio.run(storage.ensure_db())
        asyncio.run(chat_sessions.clear_all())
        task_registry.clear_all()
        with TestClient(app) as test_client:
            yield test_client


def _seed_project(brand: str = "AcceptBrand", url: str = "https://accept.dev", category: str = "devtools") -> int:
    return asyncio.run(storage.ensure_project(brand, url, category))


# ---------------------------------------------------------------------------
# Pillar 1: Trend Discovery, Providers Status, CJK Scoring, YT & X Weights
# ---------------------------------------------------------------------------


def test_pillar1_providers_status_and_trend_discovery_e2e(client, monkeypatch):
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "top-secret-x-bearer-token-999")
    status_resp = client.get("/api/v1/providers/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert len(status_data["providers"]) == 16
    assert status_data["x_api"]["bearer_configured"] is True
    assert "top-secret-x-bearer-token-999" not in json.dumps(status_data)

    pid = _seed_project("GeoPulse", "https://geopulse.dev", "geo")

    reddit_hit = DiscussionHit(
        platform="reddit",
        title="AI search citation tracking workflow for GeoPulse teams",
        url="https://reddit.com/r/saas/comments/geo_1",
        engagement_score=0,
        raw_score=180,
        comments_count=45,
        age_days=2,
        author="growth_builder",
        detail_id="geo_1",
        extra_param_1="saas",
        extra_param_2="",
        preview="We switched to weekly GEO tracking and caught 3 competitor citation gaps.",
        source="reddit",
    )
    hn_hit = DiscussionHit(
        platform="hackernews",
        title="AI search citation tracking workflow for GeoPulse teams",
        url="https://news.ycombinator.com/item?id=88001",
        engagement_score=0,
        raw_score=160,
        comments_count=38,
        age_days=3,
        author="hn_founder",
        detail_id="88001",
        extra_param_1="",
        extra_param_2="",
        preview="Measuring citation share across engines beats guessing on keywords.",
        source="hackernews",
    )

    p_reddit = MagicMock()
    p_reddit.name = "reddit"
    p_reddit.is_enabled = True
    p_reddit.search = AsyncMock(return_value=ProviderSearchResult(hits=[reddit_hit]))

    p_hn = MagicMock()
    p_hn.name = "hackernews"
    p_hn.is_enabled = True
    p_hn.search = AsyncMock(return_value=ProviderSearchResult(hits=[hn_hit]))

    monkeypatch.setattr(trend_research, "PROVIDER_REGISTRY", [p_reddit, p_hn])

    disc_resp = client.post(
        f"/api/v1/projects/{pid}/trends/discover",
        json={
            "topic": "AI search citation tracking",
            "time_window_days": 30,
            "platforms": "reddit,hackernews",
            "mode": "discovery",
        },
    )
    assert disc_resp.status_code == 200
    body = disc_resp.json()
    assert body["ok"] is True
    briefing = body["briefing"]
    assert "# Trend Research: AI search citation tracking" in briefing
    assert "## Rising & Breakout Clusters" in briefing
    assert "## Hot Quotes (Pulled Quotes)" in briefing
    assert "## Pitch-vs-Pulse" in briefing
    assert "## Content Angles" in briefing
    assert "reddit" in briefing.lower() and "hackernews" in briefing.lower()


def test_pillar1_cjk_scoring_youtube_transcript_and_x_weighted_check():
    # CJK relevance scoring + generic-only cap
    cjk_match = community_scoring.text_relevance(
        "AI搜索引用监测",
        "AI搜索引用监测工具对比与实战",
        "覆盖豆包与DeepSeek的引用份额追踪",
    )
    cjk_unrelated = community_scoring.text_relevance(
        "AI搜索引用监测",
        "周末户外露营装备推荐清单",
        "帐篷睡袋评测",
    )
    assert cjk_match > 0.2
    assert cjk_unrelated == 0.0
    generic_only = community_scoring.text_relevance("best ai tool", "best ai tool guide")
    assert generic_only <= community_scoring.GENERIC_ONLY_CAP

    # YouTube transcript highlight extraction + SSRF protection
    vtt = "\n".join([
        "WEBVTT",
        "00:00:01.000 --> 00:00:04.000",
        "Welcome back and don't forget to hit the bell and subscribe!",
        "00:00:05.000 --> 00:00:09.000",
        "We tested GeoPulse on 120 queries and cut crawl waste by 42% in 14 days.",
        "00:00:10.000 --> 00:00:14.000",
        "Why did Perplexity and ChatGPT skip docs pages without clean llms.txt?",
        "00:00:15.000 --> 00:00:19.000",
        "Pricing dropped from $199 to $49 after moving to open-source diagnostics.",
    ])
    highlights = youtube_transcript.extract_transcript_highlights(vtt, query="GeoPulse llms.txt")
    assert len(highlights) >= 3
    assert all(h.startswith('said: "') for h in highlights)
    assert not any("subscribe" in h.lower() for h in highlights)

    for bad_caption_url in (
        "http://www.youtube.com/api/timedtext?v=abc",
        "https://127.0.0.1/api/timedtext",
        "https://evil.example.com/captions.vtt",
    ):
        with pytest.raises(ValueError):
            youtube_transcript.validate_youtube_caption_url(bad_caption_url)

    # X weighted character rules: ASCII=1, CJK=2, URL=23, Emoji cluster=2
    assert x_checker.weigh_x_text("abc") == 3
    assert x_checker.weigh_x_text("豆包搜索") == 8
    assert x_checker.weigh_x_text("https://www.aidcmo.com/very/long/path?foo=bar") == 23
    assert x_checker.weigh_x_text("👨‍👩‍👧‍👦") == 2
    assert x_checker.weigh_x_text("Hi 豆包 https://aidcmo.com 👨‍👩‍👧‍👦") == 3 + 4 + 1 + 23 + 1 + 2


# ---------------------------------------------------------------------------
# Pillar 2: Community Classification, Buying Leads & SSRF-Safe Alerts
# ---------------------------------------------------------------------------


def test_pillar2_classify_leads_and_ssrf_safe_alert_rules(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    pid = _seed_project("LeadScout", "https://leadscout.io", "seo")

    classify_resp = client.post(
        f"/api/v1/projects/{pid}/community/classify",
        json={
            "hits": [
                {
                    "platform": "reddit",
                    "detail_id": "lead_acc_1",
                    "title": "Looking for an alternative to LeadScout for seo?",
                    "url": "https://reddit.com/r/marketing/comments/lead_acc_1",
                    "author": "buyer_cn",
                    "preview": "Any recommendations for automated seo audits?",
                },
                {
                    "platform": "twitter",
                    "detail_id": "noise_acc_1",
                    "title": "Claim airdrop free tokens 0xabcdef1234567890abcdef1234567890abcdef12",
                    "url": "https://x.com/spam/status/1",
                    "author": "bot_1",
                    "preview": "connect wallet now",
                },
            ]
        },
    )
    assert classify_resp.status_code == 200
    cdata = classify_resp.json()
    assert cdata["ok"] is True
    assert cdata["classified_count"] == 2
    assert cdata["items"][0]["intent_label"] == "lead"
    assert cdata["items"][1]["intent_label"] == "noise"

    leads_resp = client.get(f"/api/v1/projects/{pid}/community/leads?min_relevance=50")
    assert leads_resp.status_code == 200
    leads_data = leads_resp.json()
    assert leads_data["count"] == 1
    assert leads_data["leads"][0]["detail_id"] == "lead_acc_1"

    # Reject non-HTTPS, loopback, private, and metadata URLs
    for unsafe_url in (
        "http://hooks.slack.com/services/T1/B1/X1",
        "https://127.0.0.1/hook",
        "https://10.0.0.8/hook",
        "https://169.254.169.254/latest/meta-data",
        "https://localhost/hook",
    ):
        bad = client.post(
            f"/api/v1/projects/{pid}/alerts",
            json={"name": "Unsafe", "webhook_url": unsafe_url},
        )
        assert bad.status_code == 400, f"Expected SSRF rejection for {unsafe_url}"

    monkeypatch.setattr("opencmo.web.routers.x_growth.validate_external_https_url", lambda u: u.strip())
    create_alert = client.post(
        f"/api/v1/projects/{pid}/alerts",
        json={
            "name": "High-Intent Leads",
            "channel_type": "slack",
            "webhook_url": "https://hooks.slack.com/services/T01/B02/SECRET",
            "secret": "webhook-hmac-secret",
            "labels": ["lead"],
            "min_relevance": 60,
        },
    )
    assert create_alert.status_code == 201
    created_rule = create_alert.json()
    rule_id = created_rule["id"]
    assert "secret" not in created_rule
    assert created_rule["secret_configured"] is True

    list_alerts = client.get(f"/api/v1/projects/{pid}/alerts")
    assert list_alerts.status_code == 200
    assert len(list_alerts.json()["rules"]) == 1

    del_alert = client.delete(f"/api/v1/projects/{pid}/alerts/{rule_id}")
    assert del_alert.status_code == 200
    assert del_alert.json()["ok"] is True
    assert client.get(f"/api/v1/projects/{pid}/alerts").json()["rules"] == []


# ---------------------------------------------------------------------------
# Pillar 3: Voice Calibration, X-Check, Calendar, Rejection Memory & X Audit
# ---------------------------------------------------------------------------


def test_pillar3_voice_xcheck_calendar_rejection_memory_and_audit(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    pid = _seed_project("VoiceCal", "https://voicecal.dev", "devtools")

    cal_resp = client.post(
        f"/api/v1/projects/{pid}/brand-kit/calibrate",
        json={
            "sample_tweets": [
                "we cut p95 query latency by 45% in one afternoon.\n\nno magic, just smaller payloads.",
                "shipped 3x faster indexing for local markdown repos.",
            ],
            "notes": "founder direct lowercase style",
        },
    )
    assert cal_resp.status_code == 200
    cal_data = cal_resp.json()
    assert cal_data["voice_profile"]["calibrated_rules"]["em_dash_policy"] == "never"
    assert len(cal_data["voice_profile"]["sample_tweets"]) == 2

    # X-check tool: auto-fix mechanical punctuation and flag AI-slop
    xcheck_clean = client.post(
        "/api/v1/tools/x-check",
        json={"text": "Fast diagnostics — zero bloat", "auto_fix": True},
    )
    assert xcheck_clean.status_code == 200
    assert xcheck_clean.json()["ok"] is True
    assert xcheck_clean.json()["fixed_text"] == "Fast diagnostics, zero bloat"

    xcheck_slop = client.post(
        "/api/v1/tools/x-check",
        json={"text": "Let's delve into this revolutionary game-changer. Thoughts?"},
    )
    assert xcheck_slop.status_code == 200
    assert xcheck_slop.json()["ok"] is False
    assert xcheck_slop.json()["slop_hits"]
    assert xcheck_slop.json()["bait_hits"]

    # 7-day calendar generation + spacing check + queue to pending approval
    gen_resp = client.post(
        f"/api/v1/projects/{pid}/x/calendar/generate",
        json={"topic": "GEO monitoring", "horizon_days": 7, "goal": "audience"},
    )
    assert gen_resp.status_code == 201
    gen_data = gen_resp.json()
    assert len(gen_data["items"]) >= 7

    by_day: dict[str, list[datetime]] = {}
    for item in gen_data["items"]:
        dt = datetime.fromisoformat(item["scheduled_at"])
        by_day.setdefault(dt.date().isoformat(), []).append(dt)
    for slots in by_day.values():
        slots.sort()
        for t1, t2 in zip(slots, slots[1:]):
            assert (t2 - t1).total_seconds() >= 4 * 3600

    first_item_id = gen_data["items"][0]["id"]
    queue_resp = client.post(f"/api/v1/projects/{pid}/x/calendar/{first_item_id}/queue")
    assert queue_resp.status_code == 200
    qdata = queue_resp.json()
    assert qdata["ok"] is True
    assert qdata["item"]["status"] == "queued"
    approval_id = qdata["approval"]["id"]
    assert qdata["approval"]["status"] == "pending"

    # Rejecting with decision_note feeds into build_channel_memory_prompt
    rejection_note = "Too generic; add concrete latency benchmark numbers."
    rej_resp = client.post(
        f"/api/v1/approvals/{approval_id}/reject",
        json={"decision_note": rejection_note},
    )
    assert rej_resp.status_code == 200
    assert rej_resp.json()["status"] == "rejected"
    assert rej_resp.json()["decision_note"] == rejection_note

    memory_prompt = asyncio.run(build_channel_memory_prompt(pid, channel="twitter"))
    assert "Recent Rejections (Avoid Repeating)" in memory_prompt
    assert rejection_note in memory_prompt

    # Performance X audit with approved post metrics (<20 posts -> sufficient_sample=False)
    approved_rec = asyncio.run(
        storage.create_approval(
            pid,
            "twitter",
            "twitter_post",
            "Cut p95 latency 45% in 48 hours.",
            {"text": "Cut p95 latency 45% in 48 hours."},
            {"text": "Cut p95 latency 45% in 48 hours.", "length": 34},
            title="Benchmark Post",
        )
    )
    asyncio.run(
        storage.update_approval_status(
            approved_rec["id"],
            "approved",
            publish_result={"ok": True, "id": "777001"},
        )
    )
    asyncio.run(
        update_post_metrics(
            approved_rec["id"],
            {
                "like_count": 30,
                "reply_count": 6,
                "retweet_count": 4,
                "bookmark_count": 12,
                "quote_count": 2,
                "impression_count": 1000,
            },
        )
    )

    audit_resp = client.get(f"/api/v1/projects/{pid}/performance/x-audit")
    assert audit_resp.status_code == 200
    audit = audit_resp.json()
    assert audit["project_id"] == pid
    assert audit["total_posts"] == 1
    assert audit["sufficient_sample"] is False
    assert audit["totals"]["bookmarks"] == 12
    assert audit["totals"]["quotes"] == 2
    assert audit["ratios"]["bookmark_ratio"] > 0


# ---------------------------------------------------------------------------
# Pillar 4: MCP 8 Tools & Approval-First Queuing (Zero @elliotarledge)
# ---------------------------------------------------------------------------


def test_pillar4_mcp_8_tools_and_queue_x_approval_no_auto_publish(tmp_path, monkeypatch):
    assert mcp_server.mcp is not None
    tools = asyncio.run(mcp_server.mcp.list_tools())
    tool_names = {t.name for t in tools}
    expected_tools = {
        "search_community_discussions",
        "research_viral_trends",
        "list_buying_leads",
        "check_x_post",
        "generate_x_post_with_voice",
        "queue_x_approval",
        "get_x_post_metrics",
        "get_x_mentions",
    }
    assert len(tool_names) >= 8
    assert expected_tools.issubset(tool_names)

    db_path = tmp_path / "mcp_accept.db"
    monkeypatch.setenv("OPENCMO_AUTO_PUBLISH", "1")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with patch.object(storage, "_DB_PATH", db_path):
        asyncio.run(storage.ensure_db())
        pid = asyncio.run(storage.ensure_project("McpBrand", "https://mcpbrand.dev", "devtools"))

        draft_raw = asyncio.run(mcp_server.generate_x_post_with_voice(pid, "AI search auditing", mode="standard"))
        assert "@elliotarledge" not in draft_raw

        with patch("opencmo.tools.publishers.publish_tweet_impl", new_callable=AsyncMock) as mock_pub:
            mock_pub.return_value = {"ok": True, "preview": {"text": "Ship clean X posts", "length": 18}}
            queued_raw = asyncio.run(
                mcp_server.queue_x_approval(
                    pid,
                    "Ship clean X posts — zero bloat",
                    approval_type="twitter_post",
                    title="MCP Acceptance Draft",
                )
            )

        assert "@elliotarledge" not in queued_raw
        queued = json.loads(queued_raw)
        assert queued["ok"] is True
        assert queued["approval"]["status"] == "pending"
        assert queued["approval"]["approval_type"] == "twitter_post"
        for call in mock_pub.await_args_list:
            assert call.kwargs.get("dry_run") is True


# ---------------------------------------------------------------------------
# R3 Hard Constraints: notranslate, Contact Email, 8 AI Engines & Open Signup
# ---------------------------------------------------------------------------


def test_r3_frontend_index_notranslate_email_and_8_ai_engines():
    html = (REPO_ROOT / "frontend" / "index.html").read_text(encoding="utf-8")
    stripped = re.sub(r"<!--.*?-->", "", html, flags=re.DOTALL)

    # 1. notranslate guardrails on meta, <body>, and #root
    assert re.search(r'<meta\s+name="google"\s+content="notranslate"\s*/?>', stripped)
    body_match = re.search(r"<body(\s[^>]*)?>", stripped)
    assert body_match and 'translate="no"' in (body_match.group(1) or "")
    assert "notranslate" in (body_match.group(1) or "")
    root_match = re.search(r'<div\s+id="root"(\s[^>]*)?>', stripped)
    assert root_match and 'translate="no"' in (root_match.group(1) or "")
    assert "notranslate" in (root_match.group(1) or "")

    # 2. Contact email unified to 867762462f@gmail.com
    assert "867762462f@gmail.com" in html

    # 3. 8 AI engines with 豆包 first (豆包、DeepSeek、通义千问、Kimi + ChatGPT、谷歌 Gemini、Claude、Perplexity)
    engines_zh = ["豆包", "DeepSeek", "通义千问", "Kimi", "ChatGPT", "谷歌 Gemini", "Claude", "Perplexity"]
    positions = [html.find(engine) for engine in engines_zh]
    assert all(pos >= 0 for pos in positions), f"Missing AI engine(s) in frontend/index.html: {positions}"
    assert positions == sorted(positions), f"Expected 豆包 first in ordered 8 AI engines, got positions={positions}"


def test_r3_open_signup_requires_no_invite_code(client, monkeypatch):
    monkeypatch.delenv("OPENCMO_SIGNUP_MODE", raising=False)
    monkeypatch.delenv("OPENCMO_EMAIL_VERIFICATION_ENABLED", raising=False)
    assert storage.get_signup_mode() == "open"

    signup_resp = client.post(
        "/api/v1/auth/signup",
        json={
            "email": "open-user@aidcmo.test",
            "password": "StrongPassword123!",
            "name": "Open User",
        },
    )
    assert signup_resp.status_code == 201
    data = signup_resp.json()
    assert data["ok"] is True
    assert data["authenticated"] is True
    assert data["user"]["email"] == "open-user@aidcmo.test"
