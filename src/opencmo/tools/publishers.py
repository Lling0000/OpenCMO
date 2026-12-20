"""Auto-publish tools — Reddit + Twitter with approval-gated publishing."""

from __future__ import annotations

import asyncio
import logging
import re
from functools import partial

from agents import RunContextWrapper, function_tool

from opencmo.tools.x_checker import X_MAX_WEIGHT, weigh_x_text

logger = logging.getLogger(__name__)

try:
    import praw

    _HAS_PRAW = True
except ImportError:
    _HAS_PRAW = False

try:
    import tweepy

    _HAS_TWEEPY = True
except ImportError:
    _HAS_TWEEPY = False


async def save_blog_draft_impl(payload: dict) -> dict:
    """Save blog content as an internal draft (campaign artifact).

    This does NOT publish to any external platform — the content is stored
    in the database for the user to review, edit, and copy-paste to their
    blog, Dev.to, Medium, etc.
    """
    from opencmo import storage

    title = payload.get("title", "Untitled Draft")
    body = payload.get("body", "")
    project_id = payload.get("project_id")

    if not body.strip():
        return {"ok": False, "error": "Empty body — nothing to save."}

    # Create or reuse a campaign run for drafts
    if project_id:
        run_id = await storage.create_campaign_run(project_id, goal="Autopilot blog draft")
        await storage.add_campaign_artifact(
            run_id=run_id,
            artifact_type="blog_post",
            channel="blog",
            title=title,
            content=body,
        )
        return {
            "ok": True,
            "draft": True,
            "run_id": run_id,
            "message": f"Blog draft saved (campaign #{run_id}). Copy and publish to your preferred platform.",
        }

    # No project_id — just confirm the content was "accepted"
    return {
        "ok": True,
        "draft": True,
        "message": "Blog content approved as draft.",
    }



def _auto_publish_enabled() -> bool:
    from opencmo import llm
    return llm.get_key("OPENCMO_AUTO_PUBLISH", "0") == "1"


# ---------------------------------------------------------------------------
# Reddit
# ---------------------------------------------------------------------------


async def publish_reddit_post_impl(
    subreddit: str, title: str, body: str, *, dry_run: bool = True
) -> dict:
    """Publish (or preview) a Reddit post.

    Args:
        dry_run: If True, returns preview without posting.
    """
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "preview": {"subreddit": subreddit, "title": title, "body": body[:300] + "..."},
        }

    if not _HAS_PRAW:
        return {"ok": False, "error": "praw not installed. pip install praw"}

    from opencmo import llm
    client_id = llm.get_key("REDDIT_CLIENT_ID")
    client_secret = llm.get_key("REDDIT_CLIENT_SECRET")
    username = llm.get_key("REDDIT_USERNAME")
    password = llm.get_key("REDDIT_PASSWORD")

    if not all([client_id, client_secret, username, password]):
        return {"ok": False, "error": "Reddit credentials not configured (REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USERNAME, REDDIT_PASSWORD)"}

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            username=username,
            password=password,
            user_agent="OpenCMO/1.0",
        )
        # praw is synchronous, use executor
        loop = asyncio.get_event_loop()
        sub = await loop.run_in_executor(None, reddit.subreddit, subreddit)
        submission = await loop.run_in_executor(
            None, partial(sub.submit, title=title, selftext=body)
        )
        return {
            "ok": True,
            "dry_run": False,
            "url": f"https://reddit.com{submission.permalink}",
            "id": submission.id,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def publish_reddit_reply_impl(
    parent_id: str, body: str, *, dry_run: bool = True
) -> dict:
    """Publish (or preview) a reply to a Reddit post or comment.

    Args:
        parent_id: The fullname (e.g. t3_abc123 or t1_def456) or just the ID of the parent.
        body: Reply text.
        dry_run: If True, returns preview without posting.
    """
    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "preview": {"parent_id": parent_id, "body": body[:300] + "..."},
        }

    if not _HAS_PRAW:
        return {"ok": False, "error": "praw not installed. pip install praw"}

    from opencmo import llm
    client_id = llm.get_key("REDDIT_CLIENT_ID")
    client_secret = llm.get_key("REDDIT_CLIENT_SECRET")
    username = llm.get_key("REDDIT_USERNAME")
    password = llm.get_key("REDDIT_PASSWORD")

    if not all([client_id, client_secret, username, password]):
        return {"ok": False, "error": "Reddit credentials not configured (REDDIT_CLIENT_ID, REDDIT_CLIENT_SECRET, REDDIT_USERNAME, REDDIT_PASSWORD)"}

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            username=username,
            password=password,
            user_agent="OpenCMO/1.0",
        )
        loop = asyncio.get_event_loop()

        # Determine if parent is a submission (t3_) or comment (t1_) or just an ID
        # PRAW handles fullnames (e.g. t3_...) naturally in info()
        parent_item = None
        if parent_id.startswith("t1_"):
            parent_item = await loop.run_in_executor(None, reddit.comment, parent_id)
        elif parent_id.startswith("t3_"):
            parent_item = await loop.run_in_executor(None, reddit.submission, parent_id)
        else:
            # Attempt to fetch as submission first; if we need to be more robust,
            # we could try both, but typically scan_community returns submission IDs
            parent_item = await loop.run_in_executor(None, reddit.submission, parent_id)

        reply_obj = await loop.run_in_executor(
            None, partial(parent_item.reply, body=body)
        )
        return {
            "ok": True,
            "dry_run": False,
            "url": f"https://reddit.com{reply_obj.permalink}",
            "id": reply_obj.id,
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}



# ---------------------------------------------------------------------------
# Twitter
# ---------------------------------------------------------------------------


_STATUS_URL_RE = re.compile(r"/status/(\d+)")


def _extract_tweet_id(tweet_id_or_url: str) -> str:
    raw = (tweet_id_or_url or "").strip()
    if not raw:
        return ""
    if raw.isdigit():
        return raw
    match = _STATUS_URL_RE.search(raw)
    return match.group(1) if match else ""


async def publish_tweet_impl(text: str, *, dry_run: bool = True) -> dict:
    """Publish (or preview) a tweet.

    Args:
        dry_run: If True, returns preview without posting.
    """
    weight = weigh_x_text(text)
    if weight > X_MAX_WEIGHT:
        return {"ok": False, "error": f"Tweet too long: {weight} weighted chars (max {X_MAX_WEIGHT})"}

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "preview": {"text": text, "length": weight, "weighted_length": weight},
        }

    if not _HAS_TWEEPY:
        return {"ok": False, "error": "tweepy not installed. pip install tweepy"}

    from opencmo import llm
    api_key = llm.get_key("TWITTER_API_KEY")
    api_secret = llm.get_key("TWITTER_API_SECRET")
    access_token = llm.get_key("TWITTER_ACCESS_TOKEN")
    access_secret = llm.get_key("TWITTER_ACCESS_SECRET")

    if not all([api_key, api_secret, access_token, access_secret]):
        return {"ok": False, "error": "Twitter credentials not configured (TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET)"}

    try:
        client = tweepy.Client(
            consumer_key=api_key,
            consumer_secret=api_secret,
            access_token=access_token,
            access_token_secret=access_secret,
        )
        loop = asyncio.get_event_loop()
        response = await loop.run_in_executor(None, partial(client.create_tweet, text=text))
        tweet_id = response.data["id"]
        return {
            "ok": True,
            "dry_run": False,
            "tweet_id": tweet_id,
            "url": f"https://twitter.com/i/status/{tweet_id}",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


async def publish_thread_impl(
    tweets: list[str],
    reply_link: str = "",
    *,
    dry_run: bool = True,
) -> dict:
    """Publish (or preview) a multi-tweet thread with optional self-reply link."""
    cleaned_tweets = [str(t) for t in (tweets or []) if str(t).strip()]
    if not cleaned_tweets:
        return {"ok": False, "error": "Thread must contain at least one non-empty tweet."}

    preview_tweets: list[dict] = []
    for idx, tweet_text in enumerate(cleaned_tweets):
        weight = weigh_x_text(tweet_text)
        if weight > X_MAX_WEIGHT:
            return {
                "ok": False,
                "error": f"Tweet {idx + 1} too long: {weight} weighted chars (max {X_MAX_WEIGHT})",
            }
        preview_tweets.append({"index": idx + 1, "text": tweet_text, "length": weight})

    cleaned_reply = (reply_link or "").strip()
    if cleaned_reply:
        reply_weight = weigh_x_text(cleaned_reply)
        if reply_weight > X_MAX_WEIGHT:
            return {
                "ok": False,
                "error": f"Reply link text too long: {reply_weight} weighted chars (max {X_MAX_WEIGHT})",
            }

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "preview": {
                "tweets": preview_tweets,
                "tweet_count": len(preview_tweets),
                "reply_link": cleaned_reply,
                "total_length": sum(item["length"] for item in preview_tweets),
            },
        }

    from opencmo import llm
    from opencmo.tools import x_api_client

    api_key = llm.get_key("TWITTER_API_KEY")
    api_secret = llm.get_key("TWITTER_API_SECRET")
    access_token = llm.get_key("TWITTER_ACCESS_TOKEN")
    access_secret = llm.get_key("TWITTER_ACCESS_SECRET")

    if not all([api_key, api_secret, access_token, access_secret]):
        return {"ok": False, "error": "Twitter credentials not configured (TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET)"}

    posted_ids: list[str] = []
    prev_id: str | None = None
    try:
        for tweet_text in cleaned_tweets:
            res = await x_api_client.post_tweet(tweet_text, in_reply_to_tweet_id=prev_id)
            tid = str(res.get("id") or "")
            if not tid:
                return {"ok": False, "error": "X API did not return a tweet id.", "partial_tweet_ids": posted_ids}
            posted_ids.append(tid)
            prev_id = tid

        reply_link_id: str | None = None
        if cleaned_reply and prev_id:
            reply_res = await x_api_client.post_tweet(cleaned_reply, in_reply_to_tweet_id=prev_id)
            reply_link_id = str(reply_res.get("id") or "") or None

        return {
            "ok": True,
            "dry_run": False,
            "tweet_id": posted_ids[0],
            "tweet_ids": posted_ids,
            "reply_link_id": reply_link_id,
            "url": f"https://x.com/i/status/{posted_ids[0]}",
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc), "partial_tweet_ids": posted_ids}


async def publish_quote_tweet_impl(
    tweet_id_or_url: str,
    text: str,
    *,
    dry_run: bool = True,
) -> dict:
    """Publish (or preview) a quote tweet targeting an existing tweet ID or URL."""
    quote_id = _extract_tweet_id(tweet_id_or_url)
    if not quote_id:
        return {"ok": False, "error": "Invalid tweet ID or status URL."}

    if not (text or "").strip():
        return {"ok": False, "error": "Quote tweet text cannot be empty."}

    weight = weigh_x_text(text)
    if weight > X_MAX_WEIGHT:
        return {"ok": False, "error": f"Tweet too long: {weight} weighted chars (max {X_MAX_WEIGHT})"}

    if dry_run:
        return {
            "ok": True,
            "dry_run": True,
            "preview": {
                "quote_tweet_id": quote_id,
                "text": text,
                "length": weight,
                "weighted_length": weight,
            },
        }

    from opencmo import llm
    from opencmo.tools import x_api_client

    api_key = llm.get_key("TWITTER_API_KEY")
    api_secret = llm.get_key("TWITTER_API_SECRET")
    access_token = llm.get_key("TWITTER_ACCESS_TOKEN")
    access_secret = llm.get_key("TWITTER_ACCESS_SECRET")

    if not all([api_key, api_secret, access_token, access_secret]):
        return {"ok": False, "error": "Twitter credentials not configured (TWITTER_API_KEY, TWITTER_API_SECRET, TWITTER_ACCESS_TOKEN, TWITTER_ACCESS_SECRET)"}

    try:
        res = await x_api_client.post_tweet(text, quote_tweet_id=quote_id)
        tweet_id = str(res.get("id") or "")
        return {
            "ok": True,
            "dry_run": False,
            "tweet_id": tweet_id,
            "quote_tweet_id": quote_id,
            "url": res.get("url") or (f"https://x.com/i/status/{tweet_id}" if tweet_id else ""),
        }
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


# ---------------------------------------------------------------------------
# Agent-facing tools (approval-gated publishing)
# ---------------------------------------------------------------------------


async def _needs_publish_approval(_context: RunContextWrapper, params: dict, _call_id: str) -> bool:
    """Only previews can run without a separate human decision on the tool call."""
    # Check the raw arguments before the SDK can coerce e.g. "true" or 1 into True.
    return not isinstance(params, dict) or params.get("confirm", False) is not False


@function_tool(needs_approval=_needs_publish_approval)
async def publish_to_reddit(
    subreddit: str, title: str, body: str, confirm: bool = False
) -> str:
    """Publish a post to Reddit. Publishing requires confirm=True, human tool approval and OPENCMO_AUTO_PUBLISH=1.

    Args:
        subreddit: Target subreddit name (without r/).
        title: Post title.
        body: Post body (markdown).
        confirm: Set to True only after user explicitly confirms. Default False = preview only.
    """
    if not confirm or not _auto_publish_enabled():
        result = await publish_reddit_post_impl(subreddit, title, body, dry_run=True)
        if not result["ok"]:
            return f"Error: {result['error']}"
        preview = result["preview"]
        msg = (
            f"**Preview** (not published yet):\n\n"
            f"**r/{preview['subreddit']}**\n"
            f"**Title:** {preview['title']}\n"
            f"**Body:** {preview['body']}\n\n"
        )
        if not _auto_publish_enabled():
            msg += "Set OPENCMO_AUTO_PUBLISH=1 to enable real publishing.\n"
        msg += "Say 'confirm publish' to request approval for this post."
        return msg

    result = await publish_reddit_post_impl(subreddit, title, body, dry_run=False)
    if result["ok"]:
        return f"Published to r/{subreddit}: {result['url']}"
    else:
        return f"Failed to publish: {result['error']}"


@function_tool(needs_approval=_needs_publish_approval)
async def reply_to_reddit_comment(
    parent_id: str, body: str, confirm: bool = False
) -> str:
    """Reply to an existing Reddit post or comment. Publishing requires confirm=True, human tool approval and OPENCMO_AUTO_PUBLISH=1.

    Args:
        parent_id: The ID or fullname of the post or comment to reply to (e.g. from fetch_discussion_detail).
        body: Reply post body (markdown).
        confirm: Set to True only after user explicitly confirms. Default False = preview only.
    """
    if not confirm or not _auto_publish_enabled():
        result = await publish_reddit_reply_impl(parent_id, body, dry_run=True)
        if not result["ok"]:
            return f"Error: {result['error']}"
        preview = result["preview"]
        msg = (
            f"**Preview Reply** (not published yet):\n\n"
            f"**Replying to:** {preview['parent_id']}\n"
            f"**Body:** {preview['body']}\n\n"
        )
        if not _auto_publish_enabled():
            msg += "Set OPENCMO_AUTO_PUBLISH=1 to enable real publishing.\n"
        msg += "Say 'confirm publish' to request approval for this post."
        return msg

    result = await publish_reddit_reply_impl(parent_id, body, dry_run=False)
    if result["ok"]:
        return f"Reply published: {result['url']}"
    else:
        return f"Failed to publish reply: {result['error']}"


@function_tool(needs_approval=_needs_publish_approval)
async def publish_to_twitter(text: str, confirm: bool = False) -> str:
    """Publish a tweet. Publishing requires confirm=True, human tool approval and OPENCMO_AUTO_PUBLISH=1.

    Args:
        text: Tweet text (max 280 characters).
        confirm: Set to True only after user explicitly confirms. Default False = preview only.
    """
    if not confirm or not _auto_publish_enabled():
        result = await publish_tweet_impl(text, dry_run=True)
        if not result["ok"]:
            return f"Error: {result['error']}"
        preview = result["preview"]
        msg = (
            f"**Preview** (not published yet):\n\n"
            f"{preview['text']}\n"
            f"({preview['length']} chars)\n\n"
        )
        if not _auto_publish_enabled():
            msg += "Set OPENCMO_AUTO_PUBLISH=1 to enable real publishing.\n"
        msg += "Say 'confirm publish' to request approval for this post."
        return msg

    result = await publish_tweet_impl(text, dry_run=False)
    if result["ok"]:
        return f"Published tweet: {result['url']}"
    else:
        return f"Failed to publish: {result['error']}"


@function_tool(needs_approval=_needs_publish_approval)
async def publish_x_thread(
    tweets: list[str], reply_link: str = "", confirm: bool = False
) -> str:
    """Publish a multi-tweet thread on X. Publishing requires confirm=True, human tool approval and OPENCMO_AUTO_PUBLISH=1.

    Args:
        tweets: Ordered list of tweets in the thread (each <= 280 weighted chars).
        reply_link: Optional self-reply text/link posted after the final tweet.
        confirm: Set to True only after user explicitly confirms. Default False = preview only.
    """
    if not confirm or not _auto_publish_enabled():
        result = await publish_thread_impl(tweets, reply_link=reply_link, dry_run=True)
        if not result["ok"]:
            return f"Error: {result['error']}"
        preview = result["preview"]
        lines = [
            f"**Preview Thread** ({preview['tweet_count']} tweets, not published yet):",
            "",
        ]
        for item in preview["tweets"]:
            lines.append(f"{item['index']}. {item['text']} ({item['length']} chars)")
        if preview.get("reply_link"):
            lines.append(f"Self-reply: {preview['reply_link']}")
        lines.append("")
        if not _auto_publish_enabled():
            lines.append("Set OPENCMO_AUTO_PUBLISH=1 to enable real publishing.")
        lines.append("Say 'confirm publish' to request approval for this thread.")
        return "\n".join(lines)

    result = await publish_thread_impl(tweets, reply_link=reply_link, dry_run=False)
    if result["ok"]:
        return f"Published thread ({len(result.get('tweet_ids', []))} tweets): {result['url']}"
    return f"Failed to publish thread: {result['error']}"


@function_tool(needs_approval=_needs_publish_approval)
async def publish_quote_tweet(
    tweet_id_or_url: str, text: str, confirm: bool = False
) -> str:
    """Publish a quote tweet on X. Publishing requires confirm=True, human tool approval and OPENCMO_AUTO_PUBLISH=1.

    Args:
        tweet_id_or_url: Numeric tweet ID or status URL to quote.
        text: Commentary text (<= 280 weighted chars).
        confirm: Set to True only after user explicitly confirms. Default False = preview only.
    """
    if not confirm or not _auto_publish_enabled():
        result = await publish_quote_tweet_impl(tweet_id_or_url, text, dry_run=True)
        if not result["ok"]:
            return f"Error: {result['error']}"
        preview = result["preview"]
        msg = (
            f"**Preview Quote Tweet** (not published yet):\n\n"
            f"**Quoting:** {preview['quote_tweet_id']}\n"
            f"{preview['text']}\n"
            f"({preview['length']} chars)\n\n"
        )
        if not _auto_publish_enabled():
            msg += "Set OPENCMO_AUTO_PUBLISH=1 to enable real publishing.\n"
        msg += "Say 'confirm publish' to request approval for this quote tweet."
        return msg

    result = await publish_quote_tweet_impl(tweet_id_or_url, text, dry_run=False)
    if result["ok"]:
        return f"Published quote tweet: {result['url']}"
    return f"Failed to publish quote tweet: {result['error']}"
