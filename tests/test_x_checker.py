"""Tests for deterministic X weighted length, mechanical cleanup, and linting."""

from opencmo.tools.x_checker import (
    X_HEADROOM_WARN,
    X_MAX_WEIGHT,
    auto_fix_mechanical,
    lint_x_draft,
    weigh_x_text,
)


def test_weigh_x_text_rules():
    assert X_MAX_WEIGHT == 280
    assert X_HEADROOM_WARN == 270
    assert weigh_x_text("") == 0
    assert weigh_x_text("Hello world!") == 12
    # CJK = 2 per char
    assert weigh_x_text("你好世界") == 8
    assert weigh_x_text("こんにちは") == 10
    assert weigh_x_text("안녕") == 4
    # URLs always count as 23 regardless of length
    long_url = "https://example.com/very/long/path/with/many/query?params=1234567890"
    assert weigh_x_text(long_url) == 23
    assert weigh_x_text(f"Check {long_url}") == 6 + 23
    # Emoji grapheme clusters (single, ZWJ family, skin tone, flag, variation selector) = 2 each
    assert weigh_x_text("🚀") == 2
    assert weigh_x_text("👨‍👩‍👧‍👦") == 2
    assert weigh_x_text("👍🏽") == 2
    assert weigh_x_text("🇺🇸") == 2
    assert weigh_x_text("❤️") == 2
    assert weigh_x_text("Hi 🚀 你好") == 3 + 2 + 1 + 4  # "Hi " (3) + rocket (2) + " " (1) + "你好" (4)


def test_auto_fix_mechanical_preserves_emoji_zwj_and_cleans_ai_typography():
    raw = "A\u200bB\ufeffC — wait\u2013ok \u201chi\u201d \u2018yo\u2019\u2026\u00a0👨‍👩‍👧‍👦❤️"
    fixed = auto_fix_mechanical(raw)
    assert "\u200b" not in fixed
    assert "\ufeff" not in fixed
    assert "\u200d" in fixed
    assert "\ufe0f" in fixed
    assert "—" not in fixed
    assert "–" not in fixed
    assert fixed == 'ABC, wait-ok "hi" \'yo\'... 👨‍👩‍👧‍👦❤️'


def test_lint_x_draft_flags_slop_bait_links_and_hashtags():
    res = lint_x_draft(
        "Excited to announce we delve into a revolutionary game-changer at https://example.com #ai #growth Thoughts?",
        hashtag_rule="0-1",
    )
    assert not res["ok"]
    assert not res["ready"]
    codes = {f["code"] for f in res["flags"]}
    assert "ai_slop" in codes
    assert "engagement_bait" in codes
    assert "link_in_opener" in codes
    assert "hashtag_budget" in codes
    assert "delve" in res["slop_hits"]
    assert "Thoughts?" in res["bait_hits"]


def test_lint_x_draft_allow_words_and_headroom_warning():
    text = "a" * 275
    res = lint_x_draft(text)
    assert res["ok"]
    assert any(f["code"] == "low_headroom" for f in res["flags"])

    slop_allowed = lint_x_draft("We unlock faster deploys for small teams.", allow_words=["unlock"])
    assert slop_allowed["ok"]


def test_lint_x_draft_thread_rules_list_and_numbered_string():
    bad_thread = [
        "1/4 Why local evals matter for agent shipping #devtools",
        "2/4 And we also saw latency drop when moving checks offline #extra",
        "4/4 Next we benchmarked 20 runs before shipping.",
        "4/5 Final takeaway without extra hype.",
    ]
    res = lint_x_draft(bad_thread, hashtag_rule="0-1")
    assert not res["ok"]
    codes = {f["code"] for f in res["flags"]}
    assert "thread_non_standalone_opener" in codes
    assert "thread_non_opener_hashtags" in codes
    assert "thread_numbering" in codes

    good_thread_str = (
        "1/4 Why local evals matter for agent shipping #devtools\n\n"
        "2/4 Offline checks cut latency in half for small teams.\n\n"
        "3/4 Benchmark 20 runs before changing prompt templates.\n\n"
        "4/4 Share the failure mode you hit most often."
    )
    good = lint_x_draft(good_thread_str, hashtag_rule="0-1")
    assert good["ok"]
    assert good["is_thread"] is True
    assert good["post_count"] == 4
