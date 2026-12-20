"""Performance Tracker — fetch post-publish metrics for approved content."""

from __future__ import annotations

import json
import logging

from opencmo import storage
from opencmo.storage._db import get_db

logger = logging.getLogger(__name__)


async def fetch_reddit_post_metrics(post_url: str) -> dict | None:
    """Fetch engagement metrics from a Reddit post URL using PRAW."""
    try:
        import os

        import praw

        reddit = praw.Reddit(
            client_id=os.environ.get("REDDIT_CLIENT_ID", ""),
            client_secret=os.environ.get("REDDIT_CLIENT_SECRET", ""),
            username=os.environ.get("REDDIT_USERNAME", ""),
            password=os.environ.get("REDDIT_PASSWORD", ""),
            user_agent="OpenCMO/1.0",
        )
        submission = reddit.submission(url=post_url)
        return {
            "score": submission.score,
            "upvote_ratio": submission.upvote_ratio,
            "num_comments": submission.num_comments,
            "created_utc": submission.created_utc,
        }
    except Exception:
        logger.debug("Reddit metrics fetch failed for %s", post_url, exc_info=True)
        return None


async def fetch_tweet_metrics(tweet_id: str) -> dict | None:
    """Fetch engagement metrics from X/Twitter API v2."""
    try:
        import os

        from opencmo import llm
        from opencmo.tools import x_api_client

        bearer_token = (
            await llm.get_key_async("TWITTER_BEARER_TOKEN")
            or await llm.get_key_async("X_BEARER_TOKEN")
            or os.environ.get("TWITTER_BEARER_TOKEN", "")
            or os.environ.get("X_BEARER_TOKEN", "")
        ).strip()
        if not bearer_token:
            return None

        tweet = await x_api_client.get_tweet_detail(str(tweet_id).strip(), bearer_token=bearer_token)
        if not tweet:
            return None
        return {
            "like_count": tweet.like_count,
            "retweet_count": tweet.retweet_count,
            "reply_count": tweet.reply_count,
            "quote_count": tweet.quote_count,
            "bookmark_count": tweet.bookmark_count,
            "impression_count": tweet.impression_count,
        }
    except Exception:
        logger.debug("Twitter metrics fetch failed for %s", tweet_id, exc_info=True)
        return None


async def collect_approval_metrics(approval_id: int) -> dict | None:
    """Collect post-publish metrics for a single approved item."""
    approval = await storage.get_approval(approval_id)
    if not approval or approval["status"] != "approved":
        return None

    publish_result = approval.get("publish_result")
    if not publish_result:
        return None

    channel = approval["channel"]
    metrics = None

    if channel == "reddit":
        url = publish_result.get("url")
        if url:
            metrics = await fetch_reddit_post_metrics(url)
    elif channel == "twitter":
        tweet_id = publish_result.get("tweet_id") or publish_result.get("id")
        if tweet_id:
            metrics = await fetch_tweet_metrics(str(tweet_id))

    if metrics:
        await update_post_metrics(approval_id, metrics)

    return metrics


async def update_post_metrics(approval_id: int, metrics: dict) -> None:
    """Store post-publish metrics on an approval record."""
    db = await get_db()
    try:
        await db.execute(
            "UPDATE approvals SET post_metrics_json = ? WHERE id = ?",
            (json.dumps(metrics, ensure_ascii=False), approval_id),
        )
        await db.commit()
    finally:
        await db.close()


async def list_approved_for_tracking(days: int = 14) -> list[dict]:
    """List approved items within the last N days that can have metrics refreshed."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, project_id, channel, approval_type, title, content,
                      publish_result_json, pre_metrics_json, post_metrics_json,
                      decided_at
               FROM approvals
               WHERE status = 'approved'
                 AND decided_at >= datetime('now', ?)
               ORDER BY decided_at DESC""",
            (f"-{days} days",),
        )
        rows = await cursor.fetchall()
        results = []
        for r in rows:
            results.append({
                "id": r[0],
                "project_id": r[1],
                "channel": r[2],
                "approval_type": r[3],
                "title": r[4],
                "content": (r[5] or "")[:200],
                "publish_result": json.loads(r[6]) if r[6] else None,
                "pre_metrics": json.loads(r[7] or "{}"),
                "post_metrics": json.loads(r[8] or "{}"),
                "decided_at": r[9],
            })
        return results
    finally:
        await db.close()


async def get_project_performance(project_id: int) -> list[dict]:
    """Get all trackable approvals for a project with their metrics."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, channel, approval_type, title, content,
                      publish_result_json, pre_metrics_json, post_metrics_json,
                      created_at, decided_at
               FROM approvals
               WHERE project_id = ? AND status = 'approved'
               ORDER BY decided_at DESC
               LIMIT 50""",
            (project_id,),
        )
        rows = await cursor.fetchall()
        results = []
        for r in rows:
            results.append({
                "id": r[0],
                "channel": r[1],
                "approval_type": r[2],
                "title": r[3],
                "content_preview": (r[4] or "")[:200],
                "publish_result": json.loads(r[5]) if r[5] else None,
                "pre_metrics": json.loads(r[6] or "{}"),
                "post_metrics": json.loads(r[7] or "{}"),
                "created_at": r[8],
                "decided_at": r[9],
            })
        return results
    finally:
        await db.close()


# --- Manual tracking ---

async def add_manual_tracking(
    project_id: int,
    platform: str,
    url: str,
    title: str = "",
    notes: str = "",
) -> int:
    """Add a manually tracked external URL for performance monitoring."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """INSERT INTO manual_tracking (project_id, platform, url, title, notes)
               VALUES (?, ?, ?, ?, ?)""",
            (project_id, platform, url, title, notes),
        )
        await db.commit()
        return cursor.lastrowid
    finally:
        await db.close()


async def list_manual_tracking(project_id: int) -> list[dict]:
    """List manually tracked items for a project."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, platform, url, title, notes, metrics_json, created_at
               FROM manual_tracking
               WHERE project_id = ?
               ORDER BY created_at DESC""",
            (project_id,),
        )
        rows = await cursor.fetchall()
        return [
            {
                "id": r[0],
                "platform": r[1],
                "url": r[2],
                "title": r[3],
                "notes": r[4],
                "metrics": json.loads(r[5] or "{}"),
                "created_at": r[6],
            }
            for r in rows
        ]
    finally:
        await db.close()


async def get_manual_tracking(tracking_id: int) -> dict | None:
    """Return a manually tracked item by id."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, project_id, platform, url, title, notes, metrics_json, created_at
               FROM manual_tracking
               WHERE id = ?""",
            (tracking_id,),
        )
        row = await cursor.fetchone()
        if not row:
            return None
        return {
            "id": row[0],
            "project_id": row[1],
            "platform": row[2],
            "url": row[3],
            "title": row[4],
            "notes": row[5],
            "metrics": json.loads(row[6] or "{}"),
            "created_at": row[7],
        }
    finally:
        await db.close()


async def delete_manual_tracking(tracking_id: int) -> bool:
    """Delete a manually tracked item."""
    db = await get_db()
    try:
        cursor = await db.execute(
            "DELETE FROM manual_tracking WHERE id = ?",
            (tracking_id,),
        )
        await db.commit()
        return cursor.rowcount > 0
    finally:
        await db.close()


# --- X Performance Audit (v2) ---


def _compute_post_ratios(metrics: dict) -> dict:
    likes = int(metrics.get("like_count", 0) or 0)
    replies = int(metrics.get("reply_count", 0) or 0)
    retweets = int(metrics.get("retweet_count", 0) or 0)
    quotes = int(metrics.get("quote_count", 0) or 0)
    bookmarks = int(metrics.get("bookmark_count", 0) or 0)
    impressions = int(metrics.get("impression_count", 0) or 0)
    engagements = likes + replies + retweets + quotes + bookmarks
    return {
        "like_count": likes,
        "reply_count": replies,
        "retweet_count": retweets,
        "quote_count": quotes,
        "bookmark_count": bookmarks,
        "impression_count": impressions,
        "engagements": engagements,
        "engagement_rate": round(engagements / impressions, 4) if impressions > 0 else 0.0,
        "reply_ratio": round(replies / likes, 4) if likes > 0 else 0.0,
        "bookmark_ratio": round(bookmarks / likes, 4) if likes > 0 else 0.0,
        "quote_rate": round(quotes / impressions, 4) if impressions > 0 else 0.0,
    }


async def audit_x_performance(project_id: int) -> dict:
    """Audit X/Twitter post performance with derived ratios, ranking, and small-sample honesty."""
    db = await get_db()
    try:
        cursor = await db.execute(
            """SELECT id, approval_type, title, content, payload_json, post_metrics_json, decided_at
               FROM approvals
               WHERE project_id = ? AND channel = 'twitter' AND status = 'approved'
               ORDER BY decided_at DESC""",
            (project_id,),
        )
        rows = await cursor.fetchall()
    finally:
        await db.close()

    posts: list[dict] = []
    tot_likes = tot_replies = tot_retweets = tot_quotes = tot_bookmarks = tot_impressions = 0
    for row in rows:
        payload = json.loads(row[4] or "{}")
        raw_metrics = json.loads(row[5] or "{}")
        ratios = _compute_post_ratios(raw_metrics)
        tot_likes += ratios["like_count"]
        tot_replies += ratios["reply_count"]
        tot_retweets += ratios["retweet_count"]
        tot_quotes += ratios["quote_count"]
        tot_bookmarks += ratios["bookmark_count"]
        tot_impressions += ratios["impression_count"]

        content_text = row[3] or payload.get("text") or ""
        has_link = "http://" in content_text or "https://" in content_text
        posts.append({
            "approval_id": row[0],
            "approval_type": row[1],
            "title": row[2],
            "content_preview": content_text[:180],
            "has_link": has_link,
            "decided_at": row[6],
            **ratios,
        })

    total_posts = len(posts)
    tot_engagements = tot_likes + tot_replies + tot_retweets + tot_quotes + tot_bookmarks
    sufficient_sample = total_posts >= 20
    sample_warning = (
        ""
        if sufficient_sample
        else f"Small sample ({total_posts}/20 posts): treat pattern comparisons as directional hypotheses, not statistical proof."
    )

    ranked = sorted(
        posts,
        key=lambda p: (p["engagements"], p["engagement_rate"], p["impression_count"]),
        reverse=True,
    )
    if total_posts <= 1:
        top_posts = ranked
        bottom_posts = []
    else:
        top_n = min(5, max(1, total_posts // 2))
        top_posts = ranked[:top_n]
        bottom_posts = list(reversed(ranked[top_n:]))[:5]

    do_more: list[str] = []
    stop: list[str] = []
    if total_posts == 0:
        do_more.append("Publish and track at least 20 X posts before locking in format rules.")
        stop.append("Avoid changing voice or cadence based on zero performance data.")
    else:
        top_threads = sum(1 for p in top_posts if p["approval_type"] == "twitter_thread")
        if top_threads > 0:
            do_more.append("Keep shipping standalone multi-tweet threads on concrete technical workflows.")
        if tot_bookmarks > 0 and tot_likes > 0 and (tot_bookmarks / tot_likes) >= 0.2:
            do_more.append("Double down on save-worthy tactical breakdowns and checklists (high bookmark ratio).")
        elif total_posts >= 3:
            do_more.append("Test sharper concrete artifacts, code snippets, or numbered takeaways to raise bookmarks.")

        if tot_replies > 0 and tot_likes > 0 and (tot_replies / tot_likes) >= 0.25:
            do_more.append("Continue ending posts with focused practitioner questions (strong reply ratio).")

        link_in_bottom = sum(1 for p in bottom_posts if p["has_link"])
        if link_in_bottom > 0:
            stop.append("Stop putting outbound links in the main post body; move links to a self-reply.")
        if not sufficient_sample:
            do_more.append("Gather 20+ tracked posts across formats before pruning formats permanently.")

    return {
        "project_id": project_id,
        "total_posts": total_posts,
        "sufficient_sample": sufficient_sample,
        "sample_warning": sample_warning,
        "totals": {
            "likes": tot_likes,
            "replies": tot_replies,
            "retweets": tot_retweets,
            "quotes": tot_quotes,
            "bookmarks": tot_bookmarks,
            "impressions": tot_impressions,
            "engagements": tot_engagements,
        },
        "ratios": {
            "engagement_rate": round(tot_engagements / tot_impressions, 4) if tot_impressions > 0 else 0.0,
            "reply_ratio": round(tot_replies / tot_likes, 4) if tot_likes > 0 else 0.0,
            "bookmark_ratio": round(tot_bookmarks / tot_likes, 4) if tot_likes > 0 else 0.0,
            "quote_rate": round(tot_quotes / tot_impressions, 4) if tot_impressions > 0 else 0.0,
        },
        "top_posts": top_posts,
        "bottom_posts": bottom_posts,
        "directives": {
            "do_more": do_more,
            "stop": stop,
        },
    }
