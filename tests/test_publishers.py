"""Tests for auto-publish tools — Reddit + Twitter with safety gates."""

from unittest.mock import MagicMock

import pytest

# ---------------------------------------------------------------------------
# Reddit
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_publish_reddit_dry_run():
    """Default (dry_run=True) returns preview, never posts — works without praw."""
    from opencmo.tools.publishers import publish_reddit_post_impl

    result = await publish_reddit_post_impl("SideProject", "Test Title", "Test body", dry_run=True)
    assert result["ok"]
    assert result["dry_run"]
    assert "preview" in result


@pytest.mark.asyncio
async def test_publish_reddit_no_consent():
    """publish_reddit_post_impl with dry_run always returns preview regardless of env."""
    from opencmo.tools.publishers import publish_reddit_post_impl

    result = await publish_reddit_post_impl("test", "title", "body", dry_run=True)
    assert result["ok"]
    assert result["dry_run"]
    assert result["preview"]["subreddit"] == "test"


@pytest.mark.asyncio
async def test_publish_reddit_success(monkeypatch):
    """Real publish with mocked praw."""
    from opencmo import llm

    token = llm.set_request_keys({
        "REDDIT_CLIENT_ID": "test_id",
        "REDDIT_CLIENT_SECRET": "test_secret",
        "REDDIT_USERNAME": "test_user",
        "REDDIT_PASSWORD": "test_pass",
    })
    try:
        import opencmo.tools.publishers as pub

        mock_submission = MagicMock()
        mock_submission.permalink = "/r/test/comments/abc123"
        mock_submission.id = "abc123"

        mock_sub = MagicMock()
        mock_sub.submit = MagicMock(return_value=mock_submission)

        mock_reddit = MagicMock()
        mock_reddit.subreddit = MagicMock(return_value=mock_sub)

        mock_praw = MagicMock()
        mock_praw.Reddit = MagicMock(return_value=mock_reddit)

        pub._HAS_PRAW = True
        monkeypatch.setattr(pub, "praw", mock_praw, raising=False)

        result = await pub.publish_reddit_post_impl("test", "Title", "Body", dry_run=False)

        assert result["ok"]
        assert not result["dry_run"]
        assert "reddit.com" in result["url"]
    finally:
        llm.reset_request_keys(token)


@pytest.mark.asyncio
async def test_publish_reddit_error(monkeypatch):
    """Reddit API error returns error dict, doesn't raise."""
    from opencmo import llm

    token = llm.set_request_keys({
        "REDDIT_CLIENT_ID": "id",
        "REDDIT_CLIENT_SECRET": "secret",
        "REDDIT_USERNAME": "user",
        "REDDIT_PASSWORD": "pass",
    })
    try:
        import opencmo.tools.publishers as pub

        mock_praw = MagicMock()
        mock_praw.Reddit = MagicMock(side_effect=Exception("Auth failed"))

        pub._HAS_PRAW = True
        monkeypatch.setattr(pub, "praw", mock_praw, raising=False)

        result = await pub.publish_reddit_post_impl("test", "T", "B", dry_run=False)

        assert not result["ok"]
        assert "Auth failed" in result["error"]
    finally:
        llm.reset_request_keys(token)


@pytest.mark.asyncio
async def test_praw_not_installed():
    """When praw is not installed, non-dry-run publish returns error."""
    import opencmo.tools.publishers as pub

    original = pub._HAS_PRAW
    pub._HAS_PRAW = False
    try:
        result = await pub.publish_reddit_post_impl("test", "T", "B", dry_run=False)
        assert not result["ok"]
        assert "praw" in result["error"]
    finally:
        pub._HAS_PRAW = original


# ---------------------------------------------------------------------------
# Twitter
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_publish_tweet_dry_run():
    """Default dry_run returns preview — works without tweepy."""
    from opencmo.tools.publishers import publish_tweet_impl

    result = await publish_tweet_impl("Hello world!", dry_run=True)
    assert result["ok"]
    assert result["dry_run"]
    assert result["preview"]["length"] == 12


@pytest.mark.asyncio
async def test_publish_tweet_too_long():
    """Tweet > 280 chars is rejected before any API call."""
    from opencmo.tools.publishers import publish_tweet_impl

    long_text = "x" * 281
    result = await publish_tweet_impl(long_text, dry_run=False)
    assert not result["ok"]
    assert "too long" in result["error"].lower()


@pytest.mark.asyncio
async def test_publish_tweet_success(monkeypatch):
    """Real publish with mocked tweepy."""
    from opencmo import llm

    token = llm.set_request_keys({
        "TWITTER_API_KEY": "key",
        "TWITTER_API_SECRET": "secret",
        "TWITTER_ACCESS_TOKEN": "token",
        "TWITTER_ACCESS_SECRET": "secret",
    })
    try:
        import opencmo.tools.publishers as pub

        mock_response = MagicMock()
        mock_response.data = {"id": "12345"}

        mock_client = MagicMock()
        mock_client.create_tweet = MagicMock(return_value=mock_response)

        mock_tweepy = MagicMock()
        mock_tweepy.Client = MagicMock(return_value=mock_client)

        pub._HAS_TWEEPY = True
        monkeypatch.setattr(pub, "tweepy", mock_tweepy, raising=False)

        result = await pub.publish_tweet_impl("Hello!", dry_run=False)

        assert result["ok"]
        assert result["tweet_id"] == "12345"
    finally:
        llm.reset_request_keys(token)


@pytest.mark.asyncio
async def test_tweepy_not_installed():
    """When tweepy is not installed, non-dry-run publish returns error."""
    import opencmo.tools.publishers as pub

    original = pub._HAS_TWEEPY
    pub._HAS_TWEEPY = False
    try:
        result = await pub.publish_tweet_impl("test", dry_run=False)
        assert not result["ok"]
        assert "tweepy" in result["error"]
    finally:
        pub._HAS_TWEEPY = original


@pytest.mark.asyncio
async def test_publish_tweet_uses_weighted_x_length():
    """URLs count as 23 and CJK chars count as 2 in publish_tweet_impl."""
    from opencmo.tools.publishers import publish_tweet_impl

    url = "https://example.com/" + ("a" * 280)
    res_url = await publish_tweet_impl(f"Check {url}", dry_run=True)
    assert res_url["ok"]
    assert res_url["preview"]["length"] == 6 + 23

    cjk_too_long = "你" * 141  # 282 weighted > 280
    res_cjk = await publish_tweet_impl(cjk_too_long, dry_run=True)
    assert not res_cjk["ok"]
    assert "too long" in res_cjk["error"].lower()


@pytest.mark.asyncio
async def test_publish_thread_dry_run_and_live_chain(monkeypatch):
    """Thread publishing previews cleanly and chains in_reply_to_tweet_id + self-reply."""
    from opencmo import llm
    from opencmo.tools import publishers as pub
    from opencmo.tools import x_api_client

    preview = await pub.publish_thread_impl(
        ["1/2 First post", "2/2 Second post"],
        reply_link="https://example.com/docs",
        dry_run=True,
    )
    assert preview["ok"]
    assert preview["dry_run"]
    assert preview["preview"]["tweet_count"] == 2
    assert preview["preview"]["reply_link"] == "https://example.com/docs"

    calls = []

    async def fake_post_tweet(text, *, in_reply_to_tweet_id=None, quote_tweet_id=None):
        calls.append({
            "text": text,
            "in_reply_to_tweet_id": in_reply_to_tweet_id,
            "quote_tweet_id": quote_tweet_id,
        })
        tid = str(100 + len(calls))
        return {"id": tid, "text": text, "url": f"https://x.com/i/status/{tid}"}

    token = llm.set_request_keys({
        "TWITTER_API_KEY": "k",
        "TWITTER_API_SECRET": "s",
        "TWITTER_ACCESS_TOKEN": "t",
        "TWITTER_ACCESS_SECRET": "ts",
    })
    monkeypatch.setattr(x_api_client, "post_tweet", fake_post_tweet)
    try:
        res = await pub.publish_thread_impl(
            ["1/2 First post", "2/2 Second post"],
            reply_link="https://example.com/docs",
            dry_run=False,
        )
    finally:
        llm.reset_request_keys(token)

    assert res["ok"]
    assert res["tweet_ids"] == ["101", "102"]
    assert res["reply_link_id"] == "103"
    assert calls[0]["in_reply_to_tweet_id"] is None
    assert calls[1]["in_reply_to_tweet_id"] == "101"
    assert calls[2]["in_reply_to_tweet_id"] == "102"
    assert all("@elliotarledge" not in c["text"] for c in calls)


@pytest.mark.asyncio
async def test_publish_quote_tweet_url_parsing_and_approval_gate(monkeypatch):
    """Quote tweet parses status URL, calls quote_tweet_id, and enforces approval gate."""
    from agents import RunContextWrapper

    from opencmo import llm
    from opencmo.tools import publishers as pub
    from opencmo.tools import x_api_client

    preview = await pub.publish_quote_tweet_impl(
        "https://x.com/founder/status/9876543210?s=20",
        "Sharp breakdown.",
        dry_run=True,
    )
    assert preview["ok"]
    assert preview["preview"]["quote_tweet_id"] == "9876543210"

    bad = await pub.publish_quote_tweet_impl("https://x.com/founder", "Hi", dry_run=True)
    assert not bad["ok"]

    called = {}

    async def fake_post_tweet(text, *, in_reply_to_tweet_id=None, quote_tweet_id=None):
        called["text"] = text
        called["quote_tweet_id"] = quote_tweet_id
        return {"id": "555", "text": text, "url": "https://x.com/i/status/555"}

    token = llm.set_request_keys({
        "TWITTER_API_KEY": "k",
        "TWITTER_API_SECRET": "s",
        "TWITTER_ACCESS_TOKEN": "t",
        "TWITTER_ACCESS_SECRET": "ts",
    })
    monkeypatch.setattr(x_api_client, "post_tweet", fake_post_tweet)
    try:
        res = await pub.publish_quote_tweet_impl("9876543210", "Sharp breakdown.", dry_run=False)
    finally:
        llm.reset_request_keys(token)

    assert res["ok"]
    assert called["quote_tweet_id"] == "9876543210"

    ctx = RunContextWrapper(context=None)
    for tool in (pub.publish_x_thread, pub.publish_quote_tweet):
        assert not await tool.needs_approval(ctx, {"confirm": False}, "preview")
        assert await tool.needs_approval(ctx, {"confirm": True}, "publish")
