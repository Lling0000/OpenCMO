"""Tests for Pillar 4 X Growth router, updated routers, SSRF & IDOR defenses."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

pytest.importorskip("fastapi")

from fastapi.testclient import TestClient

from opencmo import storage
from opencmo.tools.x_api_client import XCountBucket, XCountsResponse
from opencmo.web import chat_sessions, task_registry
from opencmo.web.app import app


@pytest.fixture
def client(tmp_path):
    db_path = tmp_path / "xgrowth_test.db"
    with patch.object(storage, "_DB_PATH", db_path):
        asyncio.run(chat_sessions.clear_all())
        task_registry.clear_all()
        with TestClient(app) as test_client:
            yield test_client


def _seed_project(brand: str = "XBrand", url: str = "https://xbrand.dev", category: str = "devtools") -> int:
    return asyncio.run(storage.ensure_project(brand, url, category))


def test_providers_status_masks_credentials(client, monkeypatch):
    monkeypatch.setenv("TWITTER_BEARER_TOKEN", "secret-bearer-token-value-12345")
    resp = client.get("/api/v1/providers/status")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["providers"]) == 16
    assert data["x_api"]["bearer_configured"] is True
    assert "secret-bearer-token-value-12345" not in json.dumps(data)


def test_trends_discover_and_x_volume(client, monkeypatch):
    pid = _seed_project()

    with patch(
        "opencmo.tools.trend_research._research_trend_impl",
        new_callable=AsyncMock,
        return_value="# Trend Research: XBrand\n**Total discussions found**: 4",
    ) as mock_trend:
        resp = client.post(
            f"/api/v1/projects/{pid}/trends/discover",
            json={"topic": "AI code review", "time_window_days": 14, "platforms": "reddit,twitter", "mode": "discovery"},
        )
    assert resp.status_code == 200
    assert resp.json()["ok"] is True
    assert "Trend Research: XBrand" in resp.json()["briefing"]
    mock_trend.assert_awaited_once()

    fake_counts = XCountsResponse(
        buckets=[XCountBucket(start="2026-04-01T00:00:00Z", end="2026-04-02T00:00:00Z", tweet_count=17)],
        total_tweet_count=17,
    )
    with patch("opencmo.tools.x_api_client.get_tweet_counts", new_callable=AsyncMock, return_value=fake_counts):
        vol_resp = client.get(f"/api/v1/projects/{pid}/x/volume?query=XBrand&granularity=day")
    assert vol_resp.status_code == 200
    assert vol_resp.json()["ok"] is True
    assert vol_resp.json()["total_tweet_count"] == 17
    assert len(vol_resp.json()["buckets"]) == 1

    bad_gran = client.get(f"/api/v1/projects/{pid}/x/volume?granularity=year")
    assert bad_gran.status_code == 400


def test_community_classify_leads_and_discussions_enrichment(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    pid = _seed_project("AcmeDev", "https://acmedev.io", "seo")

    classify_resp = client.post(
        f"/api/v1/projects/{pid}/community/classify",
        json={
            "hits": [
                {
                    "platform": "reddit",
                    "detail_id": "d_lead_1",
                    "title": "Looking for an alternative to AcmeDev for seo?",
                    "url": "https://reddit.com/r/saas/comments/d_lead_1",
                    "author": "buyer1",
                    "preview": "Any recommendations for seo automation?",
                },
                {
                    "platform": "hackernews",
                    "detail_id": "d_spam_1",
                    "title": "Claim free tokens airdrop 0x1234567890abcdef1234567890abcdef12345678",
                    "url": "https://news.ycombinator.com/item?id=99",
                    "author": "spammer",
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
    assert leads_data["leads"][0]["detail_id"] == "d_lead_1"

    # Also verify /community/discussions surfaces intent metadata
    asyncio.run(
        storage.save_community_scan(
            pid,
            1,
            json.dumps({
                "hits": [
                    {
                        "platform": "reddit",
                        "detail_id": "d_lead_1",
                        "title": "Looking for an alternative to AcmeDev for seo?",
                        "url": "https://reddit.com/r/saas/comments/d_lead_1",
                        "intent_type": "opportunity",
                        "source_kind": "post",
                    }
                ]
            }),
        )
    )
    disc_resp = client.get(f"/api/v1/projects/{pid}/community/discussions")
    assert disc_resp.status_code == 200
    disc_list = disc_resp.json()
    lead_item = next(item for item in disc_list if item["detail_id"] == "d_lead_1")
    assert lead_item["intent_label"] == "lead"
    assert lead_item["relevance_score"] >= 50
    assert "sentiment" in lead_item
    assert "is_breakout" in lead_item
    assert "intent_summary" in lead_item


def test_alerts_ssrf_validation_masking_and_cross_project_idor(client, monkeypatch):
    pid_a = _seed_project("ProjA", "https://proja.test")
    pid_b = _seed_project("ProjB", "https://projb.test")

    # Reject non-HTTPS / loopback / private SSRF URLs
    for bad_url in (
        "http://hooks.slack.com/services/123",
        "https://127.0.0.1/webhook",
        "https://localhost/webhook",
        "https://169.254.169.254/latest/meta-data",
    ):
        bad_resp = client.post(
            f"/api/v1/projects/{pid_a}/alerts",
            json={"name": "Bad", "webhook_url": bad_url},
        )
        assert bad_resp.status_code == 400, f"Expected 400 for {bad_url}"

    # Mock DNS validation for offline determinism on a valid public HTTPS URL
    monkeypatch.setattr(
        "opencmo.web.routers.x_growth.validate_external_https_url",
        lambda u: u.strip(),
    )
    create_resp = client.post(
        f"/api/v1/projects/{pid_a}/alerts",
        json={
            "name": "Lead Slack Hook",
            "channel_type": "slack",
            "webhook_url": "https://hooks.slack.com/services/T00/B00/XYZ",
            "secret": "super-secret-hmac",
            "labels": ["lead", "complaint"],
            "min_relevance": 70,
        },
    )
    assert create_resp.status_code == 201
    rule = create_resp.json()
    rule_id = rule["id"]
    assert "secret" not in rule
    assert rule["secret_configured"] is True

    list_resp = client.get(f"/api/v1/projects/{pid_a}/alerts")
    assert list_resp.status_code == 200
    assert len(list_resp.json()["rules"]) == 1
    assert "secret" not in list_resp.json()["rules"][0]

    # Cross-project IDOR: Project B MUST NOT delete Project A's alert rule
    idor_del = client.delete(f"/api/v1/projects/{pid_b}/alerts/{rule_id}")
    assert idor_del.status_code == 404

    # Project A still has its rule
    assert len(client.get(f"/api/v1/projects/{pid_a}/alerts").json()["rules"]) == 1

    # Project A can delete its own rule
    ok_del = client.delete(f"/api/v1/projects/{pid_a}/alerts/{rule_id}")
    assert ok_del.status_code == 200
    assert client.delete(f"/api/v1/projects/{pid_a}/alerts/{rule_id}").status_code == 404


def test_brand_kit_voice_profile_and_calibrate_and_chat_overlay(client, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    pid = _seed_project("VoiceApp", "https://voiceapp.dev")

    # Default GET exposes voice_profile
    default_kit = client.get(f"/api/v1/projects/{pid}/brand-kit").json()
    assert "voice_profile" in default_kit
    assert default_kit["voice_profile"]["hashtag_rule"] == "0-1"

    # Calibrate voice from sample tweets
    cal_resp = client.post(
        f"/api/v1/projects/{pid}/brand-kit/calibrate",
        json={
            "sample_tweets": [
                "we cut p99 latency by 42% in two days.\n\nno magic, just smaller payloads.",
                "shipped 3x faster indexing for local dev repos.",
            ],
            "notes": "founder lowercase cadence",
        },
    )
    assert cal_resp.status_code == 200
    cal_data = cal_resp.json()
    assert cal_data["voice_profile"]["calibrated_rules"]["em_dash_policy"] == "never"
    assert len(cal_data["voice_profile"]["sample_tweets"]) == 2

    # PUT brand-kit persists updated voice_profile
    put_resp = client.put(
        f"/api/v1/projects/{pid}/brand-kit",
        json={
            "tone_of_voice": "direct builder",
            "target_audience": "indie hackers",
            "core_values": "transparency",
            "forbidden_words": ["delve"],
            "best_examples": "shipped v2 today",
            "custom_instructions": "keep it concise",
            "voice_profile": {
                **cal_data["voice_profile"],
                "handle": "@voiceapp_dev",
            },
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["voice_profile"]["handle"] == "@voiceapp_dev"

    # Seed a twitter rejection so channel memory is non-empty for twitter only
    twitter_app = asyncio.run(
        storage.create_approval(
            pid,
            "twitter",
            "twitter_post",
            "Avoid vague hype",
            {"text": "Avoid vague hype"},
            {"text": "Avoid vague hype", "length": 15},
            title="Rejected X",
        )
    )
    asyncio.run(storage.update_approval_status(twitter_app["id"], "rejected", decision_note="Too generic"))

    # Verify chat passes brand_overlay + twitter channel memory for Twitter Expert,
    # and does NOT leak twitter channel memory into non-twitter agents.
    sess = client.post("/api/v1/chat/sessions", json={"project_id": pid}).json()

    class MockDelta:
        type = "response.output_text.delta"
        delta = "Draft"

    class MockRawEvent:
        type = "raw_response_event"
        data = MockDelta()

    def _run_chat_for_agent(agent_label: str) -> str:
        mock_result = MagicMock()
        mock_result.last_agent.name = agent_label
        mock_result.final_output = f"Draft output from {agent_label} that is long enough to review."
        mock_result.to_input_list.return_value = [
            {"role": "user", "content": "write copy"},
            {"role": "assistant", "content": mock_result.final_output},
        ]

        async def mock_stream():
            yield MockRawEvent()

        mock_result.stream_events = mock_stream
        with patch("agents.Runner.run_streamed", return_value=mock_result), \
             patch("opencmo.marketing_review.review_marketing_output_with_metadata", new_callable=AsyncMock) as mock_review:
            mock_review.return_value = {
                "final_output": mock_result.final_output,
                "review_applied": True,
                "profile": "timeline_native",
                "weak_points": [],
            }
            chat_resp = client.post(
                "/api/v1/chat",
                json={"session_id": sess["session_id"], "message": "write copy"},
            )
            assert chat_resp.status_code == 200
            return mock_review.await_args.kwargs["brand_overlay"]

    twitter_overlay = _run_chat_for_agent("Twitter Expert")
    assert "@voiceapp_dev" in twitter_overlay
    assert "Learned Channel Memory (twitter)" in twitter_overlay

    reddit_overlay = _run_chat_for_agent("Reddit Expert")
    assert "@voiceapp_dev" in reddit_overlay
    assert "Learned Channel Memory (twitter)" not in reddit_overlay

    cmo_overlay = _run_chat_for_agent("CMO Agent")
    assert "@voiceapp_dev" in cmo_overlay
    assert "Learned Channel Memory" not in cmo_overlay


def test_x_check_tool_and_calendar_generate_and_queue_idor(client):
    pid_a = _seed_project("CalA", "https://cala.dev")
    pid_b = _seed_project("CalB", "https://calb.dev")

    chk = client.post(
        "/api/v1/tools/x-check",
        json={"text": "Fast shipping — clean results", "auto_fix": True},
    )
    assert chk.status_code == 200
    chk_data = chk.json()
    assert chk_data["ok"] is True
    assert chk_data["fixed_text"] == "Fast shipping, clean results"

    gen = client.post(
        f"/api/v1/projects/{pid_a}/x/calendar/generate",
        json={"topic": "developer workflow", "horizon_days": 7},
    )
    assert gen.status_code == 201
    gen_data = gen.json()
    assert len(gen_data["items"]) >= 7

    # Verify >= 4h spacing between any two same-day X posts
    by_day: dict[str, list[datetime]] = {}
    for it in gen_data["items"]:
        dt = datetime.fromisoformat(it["scheduled_at"])
        by_day.setdefault(dt.date().isoformat(), []).append(dt)
    for times in by_day.values():
        times.sort()
        for a, b in zip(times, times[1:]):
            assert (b - a).total_seconds() >= 4 * 3600

    listed = client.get(f"/api/v1/projects/{pid_a}/x/calendar")
    assert listed.status_code == 200
    item_id = listed.json()["items"][0]["id"]

    # Cross-project IDOR: Project B cannot queue Project A's calendar item
    idor_queue = client.post(f"/api/v1/projects/{pid_b}/x/calendar/{item_id}/queue")
    assert idor_queue.status_code == 404

    # Project A queues its own calendar item into pending approval
    ok_queue = client.post(f"/api/v1/projects/{pid_a}/x/calendar/{item_id}/queue")
    assert ok_queue.status_code == 200
    qdata = ok_queue.json()
    assert qdata["ok"] is True
    assert qdata["item"]["status"] == "queued"
    assert qdata["approval"]["status"] == "pending"


def test_performance_summary_and_x_audit(client):
    pid = _seed_project("PerfApp", "https://perfapp.io")
    approval = asyncio.run(
        storage.create_approval(
            pid,
            "twitter",
            "twitter_post",
            "Shipped metrics",
            {"text": "Shipped metrics"},
            {"text": "Shipped metrics", "length": 15},
            title="X Post",
        )
    )
    asyncio.run(storage.update_approval_status(approval["id"], "approved", publish_result={"ok": True, "id": "111"}))
    from opencmo.tools.performance_tracker import update_post_metrics

    asyncio.run(
        update_post_metrics(
            approval["id"],
            {
                "like_count": 20,
                "reply_count": 5,
                "retweet_count": 4,
                "bookmark_count": 9,
                "quote_count": 3,
                "impression_count": 1000,
            },
        )
    )

    perf = client.get(f"/api/v1/projects/{pid}/performance")
    assert perf.status_code == 200
    pdata = perf.json()
    assert pdata["summary"]["total_likes"] == 20
    assert pdata["summary"]["total_bookmarks"] == 9
    assert pdata["summary"]["total_quotes"] == 3
    assert pdata["summary"]["total_impressions"] == 1000
    assert pdata["x_audit"]["total_posts"] == 1
    assert pdata["x_audit"]["sufficient_sample"] is False

    audit_resp = client.get(f"/api/v1/projects/{pid}/performance/x-audit")
    assert audit_resp.status_code == 200
    assert audit_resp.json()["totals"]["bookmarks"] == 9


def test_cross_account_ownership_returns_404(tmp_path, monkeypatch):
    monkeypatch.setenv("OPENCMO_REQUIRE_SESSION_AUTH", "1")
    monkeypatch.setenv("OPENCMO_COOKIE_SECRET", "test-secret-for-m4")
    db_path = tmp_path / "acct_test.db"
    with patch.object(storage, "_DB_PATH", db_path):
        asyncio.run(storage.ensure_db())
        with TestClient(app) as client:
            r_a = client.post(
                "/api/v1/auth/signup",
                json={"email": "alice@test.io", "password": "password123", "name": "Alice"},
            )
            assert r_a.status_code == 201
            acct_a = r_a.json()["account"]["id"]
            pid_a = asyncio.run(
                storage.ensure_project("AliceProj", "https://alice.test", "saas", account_id=acct_a)
            )

            # Log out Alice and sign up Bob in the same TestClient
            client.post("/api/v1/auth/logout")
            r_b = client.post(
                "/api/v1/auth/signup",
                json={"email": "bob@test.io", "password": "password123", "name": "Bob"},
            )
            assert r_b.status_code == 201

            # Bob cannot access Alice's project on any x_growth / updated endpoints
            assert client.post(f"/api/v1/projects/{pid_a}/trends/discover", json={"topic": "x"}).status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/x/volume").status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/community/leads").status_code == 404
            assert client.post(f"/api/v1/projects/{pid_a}/community/classify", json={}).status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/alerts").status_code == 404
            assert client.post(f"/api/v1/projects/{pid_a}/brand-kit/calibrate", json={"sample_tweets": ["hi"]}).status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/x/calendar").status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/performance/x-audit").status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/performance").status_code == 404
            assert client.get(f"/api/v1/projects/{pid_a}/brand-kit").status_code == 404
