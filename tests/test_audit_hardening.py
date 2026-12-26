"""Offline audit contracts. The underlying HTTP transport is covered in test_public_fetch."""

import asyncio
from types import SimpleNamespace
from unittest.mock import AsyncMock

import httpx
import pytest

from opencmo import storage
from opencmo.tools import ai_crawler_check as crawlers
from opencmo.tools import brand_presence as brand
from opencmo.tools import citability, geo, site_audit, tavily_helper, text_signals
from opencmo.tools.geo_providers import GeoAggregatedResult, GeoProviderResult

pytestmark = pytest.mark.asyncio
BASE = "https://example.org/"


@pytest.fixture
def fetch(monkeypatch):
    monkeypatch.setattr(tavily_helper, "tavily_available", lambda: False)
    mock = AsyncMock(side_effect=AssertionError("Unexpected request"))
    for module in (crawlers, brand, site_audit, citability):
        monkeypatch.setattr(module, "fetch_public_text", mock)
    return mock


def response(body, url=BASE):
    return httpx.Response(200, text=body, request=httpx.Request("GET", url))


def assert_shared_deadline(fetch):
    deadlines = {call.kwargs["deadline"] for call in fetch.await_args_list}
    assert len(deadlines) == 1 and None not in deadlines


@pytest.mark.parametrize("url", ["", " ", "https://[", "https://example.org:bad/", "ftp://example.org", "no scheme"])
async def test_invalid_urls_skip_requests(fetch, url):
    for run in (site_audit._site_audit_impl, crawlers._ai_crawler_impl, citability._citability_impl):
        assert (await run(url))["error"]
    fetch.assert_not_awaited()


async def test_site_audit_sitemap_scope_cap_and_partial_failure(fetch, monkeypatch):
    monkeypatch.setattr(site_audit, "_MAX_PAGES", 3)
    sitemap = '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">' + "".join(
        f"<url><loc>{url}</loc></url>" for url in [
            BASE, "https://example.org.other/path", "https://[", BASE + "a", BASE + "a#section", BASE + "b", BASE + "c",
        ]
    ) + "</urlset>"
    fetch.side_effect = [
        response('<title>Page</title><a href="/a">About</a>'),
        response(sitemap),
        response("<title>Page</title><script>hidden words</script><p>two words", BASE + "a"),
        TimeoutError("internal detail"),
    ]
    result = await site_audit._site_audit_impl(BASE)
    assert result["pages_crawled"] == 2
    assert result["meta_duplicates"]["duplicate_titles"]["Page"] == [BASE, BASE + "a"]
    assert result["content_depth"]["thin_pages"][1]["word_count"] == 2
    assert result["link_topology"]["orphan_pages"] == [BASE]
    assert [c.args[0] for c in fetch.await_args_list] == [BASE, BASE + "sitemap.xml", BASE + "a", BASE + "b"]
    assert_shared_deadline(fetch)


async def test_site_audit_uses_redirected_homepage_for_fallback(fetch):
    fetch.side_effect = [
        response('<a href="https://[">Bad</a><a href="//elsewhere.org">Away</a><a href="doc#fragment">Doc</a>', BASE + "en/"),
        response("<urlset>"),
        response("<p>Content", BASE + "en/doc"),
    ]
    result = await site_audit._site_audit_impl("http://example.org/")
    assert result["pages_crawled"] == 2
    assert fetch.await_args.args[0] == BASE + "en/doc"
    assert_shared_deadline(fetch)


@pytest.mark.parametrize("error", [TimeoutError(), ValueError("response_too_large"), ValueError("too_many_redirects")])
async def test_failed_requests_are_not_scored_as_success(fetch, error):
    fetch.side_effect = error
    assert (await site_audit._site_audit_impl(BASE))["error"]
    assert (await citability._citability_impl(BASE))["error"]
    data = await crawlers._ai_crawler_impl(BASE)
    assert data["has_llms_txt"] is None
    assert all(v["status"] == "UNKNOWN" for v in data["crawler_results"].values())
    assert "All 14" not in crawlers._format_report(data)


async def test_citability_preserves_heading_and_ignores_scripts(fetch):
    text = "Our research shows that the total number of customers increased by 20% in North America in 2024. "
    fetch.side_effect = [response(f"<style>hidden</style><h2>What changed?</h2><script>hidden</script><p>{text * 3}")]
    data = await citability._citability_impl(BASE)
    assert data["top_blocks"][0]["heading"] == "What changed?"
    assert data["top_blocks"][0]["word_count"] == len(text.split()) * 3


@pytest.mark.parametrize("resp", [
    response(""), response("<script>" + "word " * 400 + "</script>"),
    httpx.Response(404, text="word " * 100), httpx.Response(200, content=b"x " * 200, headers={"content-type": "image/png"}),
])
async def test_citability_rejects_unusable_content(fetch, resp):
    fetch.side_effect = [resp]
    assert (await citability._citability_impl(BASE))["error"]


async def test_grouped_rules_and_html_llms_fallback(fetch):
    robots = "\ufeffUser-Agent: GPTBot\n# grouped\nUser-Agent: CCBot\nDisallow : /docs\nUser-agent: *\nDisallow: /"
    fetch.side_effect = [response(robots), response("<html>Fallback SPA</html>")]
    data = await crawlers._ai_crawler_impl(BASE + "path")
    assert data["partial_count"] == 2
    assert data["blocked_count"] == len(crawlers.AI_CRAWLERS) - 2
    assert data["has_llms_txt"] is False
    assert_shared_deadline(fetch)


@pytest.mark.parametrize("resp", [response("malformed text"), response("<html>Fallback</html>"), httpx.Response(503), httpx.Response(429)])
async def test_unavailable_robots_does_not_claim_access(fetch, resp):
    fetch.side_effect = [resp, response("# Example site")]
    report = crawlers._format_report(await crawlers._ai_crawler_impl(BASE))
    assert "Could not determine" in report
    assert "excellent" not in report


async def test_wiki_partial_failure_and_url_encoding(fetch):
    fetch.side_effect = [response("not JSON"), httpx.Response(200, json={"search": [{"id": "Q42"}]})]
    result = await brand._check_wikipedia("A/B & Co")
    assert result["score"] == 40 and result["wikidata_id"] == "Q42"
    assert fetch.await_args_list[0].args[0].endswith("A%2FB%20%26%20Co")
    assert_shared_deadline(fetch)


async def test_tavily_dataclasses_and_full_domain(monkeypatch):
    search = AsyncMock(return_value=[
        tavily_helper.TavilyResult("Own", BASE, ""),
        {"url": "https://blog.example.org"},
        {"url": "https://["}, None, {"url": None},
        tavily_helper.TavilyResult("Other", "https://notexample.org/news", ""),
    ])
    monkeypatch.setattr(tavily_helper, "tavily_search", search)
    result = await brand._check_serp_diversity("Example", "https://www.example.org/path")
    assert result["total_results"] == 3 and result["third_party_count"] == 1
    assert result["third_party_sources"][0]["domain"] == "notexample.org"
    result = await brand._check_via_tavily("Example", "example.org", "Example")
    assert result["top_url"] == BASE


async def test_blank_brand_skips_providers(fetch, monkeypatch):
    search = AsyncMock()
    monkeypatch.setattr(tavily_helper, "tavily_search", search)
    assert (await brand._brand_presence_impl("  "))["error"]
    assert "required" in await geo._run_scan(" ", "category", [], [])
    search.assert_not_awaited()
    fetch.assert_not_awaited()


async def test_geo_skips_unusable_snippets_and_hides_errors(monkeypatch):
    save = AsyncMock()
    sentiment = AsyncMock()
    monkeypatch.setattr(storage, "save_geo_scan", save)
    monkeypatch.setattr(text_signals, "analyze_geo_sentiment", sentiment)
    query = GeoProviderResult("A", False, 0, None, "blocked text", None, source_status="blocked")
    result = GeoAggregatedResult("A", False, 0, None, [query], "private detail", "blocked")
    providers = [
        SimpleNamespace(name="A", check_visibility_multi=AsyncMock(return_value=result)),
        SimpleNamespace(name="Malformed", check_visibility_multi=AsyncMock(return_value={})),
        SimpleNamespace(name="B", check_visibility_multi=AsyncMock(side_effect=asyncio.TimeoutError("private detail"))),
    ]
    report = await geo._run_scan("Example", "Tools", providers, [])
    assert "N/A" in report and "timed out" in report
    assert "blocked text" not in report and "private detail" not in report
    assert "private detail" not in save.await_args.kwargs["platform_results_json"]
    sentiment.assert_not_awaited()


async def invoke(tool, **kwargs):
    import json

    from agents.tool_context import ToolContext

    args = json.dumps(kwargs)
    context = ToolContext(context=None, tool_name=tool.name, tool_call_id="test", tool_arguments=args)
    return await tool.on_invoke_tool(context, args)


async def test_geo_scoped_context_and_scoring(monkeypatch):
    from opencmo import llm
    from opencmo.tools.geo_providers import _current_aliases

    lookup = AsyncMock(return_value=[{"id": 5, "aliases": ["DemoAlias"]}])
    save = AsyncMock()
    monkeypatch.setattr(storage, "find_projects_by_brand", lookup)
    monkeypatch.setattr(storage, "list_competitors", AsyncMock(return_value=[{"name": "Other"}]))
    monkeypatch.setattr(storage, "save_geo_scan", save)
    monkeypatch.setattr(llm, "get_current_account_id", lambda: 15)
    query = GeoProviderResult("Good", True, 1, 20, "DemoAlias and Other", None, "question")

    async def check(*args):
        assert _current_aliases() == ["DemoAlias"]
        return GeoAggregatedResult("Good", True, 1, 20, [query], None)

    malformed = GeoAggregatedResult("Malformed", True, 1, float("nan"), [query], None)
    providers = [
        SimpleNamespace(name="Good", check_visibility_multi=check),
        SimpleNamespace(name="Malformed", check_visibility_multi=AsyncMock(return_value=malformed)),
    ]
    monkeypatch.setattr(geo, "get_enabled_providers", lambda: providers)
    monkeypatch.setattr(geo, "GEO_PROVIDER_REGISTRY", [])
    sentiment = AsyncMock(return_value=text_signals.SentimentSignal(23, "positive", "Useful"))
    monkeypatch.setattr(text_signals, "analyze_geo_sentiment", sentiment)
    report = await invoke(geo.scan_geo_visibility, brand_name="Demo", category="Tools")
    lookup.assert_awaited_once_with("Demo", account_id=15)
    assert "87/100" in report and "Share of Voice" in report and "Other" in report
    assert save.await_args.kwargs["crawl_success_rate"] == .5
    assert _current_aliases() == []
    sentiment.return_value = text_signals.SentimentSignal(None, "unavailable", "private detail")
    report = await invoke(geo.scan_geo_visibility, brand_name="Demo", category="Tools")
    assert "64/100" in report and "private detail" not in report
    assert "private detail" not in save.await_args.kwargs["platform_results_json"]


@pytest.mark.parametrize("present", [True, False])
async def test_brand_report_with_and_without_results(fetch, monkeypatch, present):
    wiki = {"content_urls": {"desktop": {"page": "https://en.wikipedia.org/wiki/Example"}}}
    fetch.side_effect = [httpx.Response(200, json=wiki), httpx.Response(200, json={"search": [{"id": "Q42"}]})]
    hits = [tavily_helper.TavilyResult("Title", f"https://site{i}.example", "") for i in range(5)]
    monkeypatch.setattr(tavily_helper, "tavily_search", AsyncMock(return_value=hits if present else []))
    report = await invoke(brand.scan_brand_presence, brand_name="Example", domain="example.org")
    assert ("100/100 (Strong)" if present else "14/100 (Weak)") in report
    assert "Q42" in report
    assert ("5/5" if present else "No third-party results") in report


async def test_static_reports_include_content_and_missing_links(fetch):
    text = "Our research shows that conversion increased by 30% in 2025 for New York customers. " * 60
    content = "".join(f"<h2>Question {i}?</h2><p>{text}</p>" for i in range(4))
    page = f"<title>Title</title><meta name='description' content='Description'>{content}"
    fetch.side_effect = [
        response(page), response(page), response("<urlset><url><loc>https://example.org/second</loc></url></urlset>"),
        response(page, BASE + "second"), httpx.Response(404), response("# Public resource"),
    ]
    report = await invoke(citability.score_page_citability, url=BASE)
    assert "Blocks analyzed: 4" in report and "Lowest-Scoring Blocks" in report
    report = await invoke(site_audit.audit_site_pages, url=BASE)
    assert "2/2" in report and "Duplicate Titles" in report and "Missing Cross-Links" in report
    report = await invoke(crawlers.check_ai_crawler_access, url=BASE)
    assert "Allowed (no robots.txt)" in report and "excellent" in report


async def test_visible_text_respects_inline_block_and_nested_hidden_tags(fetch):
    html = (
        "<h1>\n Hello <span>World</span>\n</h1>"
        "<template><template>inner</template>LEAKED<a href='/hidden'>hidden</a></template>"
        "<p>hel<b>lo</b> <span>wor</span><span>ld</span></p><div>next</div>"
    )
    fetch.side_effect = [response(html)]
    page = await site_audit._crawl_page(BASE)
    assert page["word_count"] == 5
    assert page["h1s"] == ["Hello World"]
    assert page["internal_links"] == []


async def test_citability_multiline_question_heading_and_nested_hidden_content(fetch):
    words = "Our research shows that the total number of customers increased by 20% in North America in 2024. "
    html = (
        "<h2>\n What <strong>has</strong><br>changed?\n</h2>"
        "<template><template>inner</template>LEAKED</template>"
        f"<p>{words * 3}</p>"
    )
    fetch.side_effect = [response(html)]
    best = (await citability._citability_impl(BASE))["top_blocks"][0]
    assert best["heading"] == "What has changed?"
    assert best["word_count"] == len(words.split()) * 3


@pytest.mark.parametrize("heading", ["<h1>What changed?</h2>", "<h1>What changed?", "<h2>What changed?"])
async def test_citability_recovers_paragraph_after_malformed_heading(fetch, heading):
    words = "Our research shows that sales increased by 20% in 2024. " * 5
    fetch.side_effect = [response(f"{heading}<p>{words}</p>")]
    best = (await citability._citability_impl(BASE))["top_blocks"][0]
    assert best["heading"] == "What changed?"
    assert best["word_count"] == len(words.split())


async def test_unclosed_headings_flush_on_next_heading_and_eof():
    parser = site_audit._PageMeta(BASE)
    parser.feed("<h2>First<h1>Last <em>heading</em>")
    parser.close()
    assert parser.h1s == ["Last heading"]
    assert [line for line in "".join(parser.markdown).splitlines() if line] == ["## First", "# Last heading"]


async def test_mismatched_hidden_tags_restore_visible_content(fetch):
    html = (
        "<template><noscript></style><a href='/hidden'>hidden</a></template>"
        "<p>Real page <a href='/visible'>content</a></p>"
    )
    fetch.side_effect = [response(html)]
    page = await site_audit._crawl_page(BASE)
    assert page["word_count"] == 3
    assert page["internal_links"] == [BASE + "visible"]


async def test_audits_accept_whitespace_before_content_type_parameters(fetch):
    words = "Our research shows that sales increased by 20% in 2024. " * 5
    resp = response(f"<h2>Results</h2><p>{words}</p>")
    resp.headers["content-type"] = "Text/HTML ; charset=utf-8"
    fetch.side_effect = [resp, resp]
    assert (await site_audit._crawl_page(BASE))["word_count"] == 1 + len(words.split())
    assert (await citability._citability_impl(BASE))["top_blocks"][0]["heading"] == "Results"


@pytest.fixture
def remote(fetch, monkeypatch):
    validate, extract = AsyncMock(), AsyncMock()
    monkeypatch.setattr(site_audit, "public_target", validate)
    monkeypatch.setattr(tavily_helper, "tavily_available", lambda: True)
    monkeypatch.setattr(tavily_helper, "tavily_extract", extract)
    return validate, extract


async def test_shell_uses_only_validated_final_url_and_discovers_links(fetch, remote):
    validate, extract = remote
    shell = response('<title>Page</title><div id="root"></div>', BASE + "app/")
    fetch.side_effect = [shell, shell, httpx.Response(404), response("<p>Content", BASE + "app/doc")]
    extract.return_value = "## What changed?\n" + "Our research shows that sales increased by 20% in 2024. " * 4 + "[Doc](doc)"
    result = await citability._citability_impl(BASE)
    assert result["top_blocks"][0]["heading"] == "What changed?"
    site = await site_audit._site_audit_impl(BASE)
    assert site["pages_crawled"] == 2
    assert site["link_topology"]["orphan_pages"] == [BASE + "app/"]
    assert site["content_depth"]["thin_pages"][1]["word_count"] == 43
    for mock in (validate, extract):
        assert [call.args[0] for call in mock.await_args_list] == [BASE + "app/"] * 2


async def test_no_extraction_on_failed_validation_or_usable_static_page(fetch, remote):
    validate, extract = remote
    validate.side_effect = ValueError("private_url_not_allowed")
    shell = response('<div id="root"></div>')
    fetch.side_effect = [shell, shell, response('<div id="root">' + "word " * 100 + "</div>"), TimeoutError()]
    assert (await citability._citability_impl(BASE))["error"]
    assert await site_audit._crawl_page(BASE) is None
    assert (await site_audit._crawl_page(BASE))["word_count"] == 100
    assert (await citability._citability_impl(BASE))["error"]
    assert validate.await_count == 2
    extract.assert_not_awaited()


async def test_shell_provider_failure_preserves_static_content(fetch, remote):
    _, extract = remote
    extract.side_effect = TimeoutError()
    fetch.side_effect = [response('<div id="app">Static content</div>')]
    assert (await site_audit._crawl_page(BASE))["word_count"] == 2
    extract.assert_awaited_once()


async def test_full_crawl_budget_pool_and_request_limits(fetch, monkeypatch):
    monkeypatch.setattr(site_audit, "time", SimpleNamespace(monotonic=lambda: 100))
    urls = [BASE + str(i) for i in range(29)]
    fetch.side_effect = [
        response("".join(f'<a href="{url}">Link</a>' for url in urls)),
        httpx.Response(404),
        *(response("<p>Content</p>", url) for url in urls),
    ]
    wait_for = AsyncMock(wraps=asyncio.wait_for)
    monkeypatch.setattr(site_audit.asyncio, "wait_for", wait_for)
    result = await site_audit._site_audit_impl(BASE)
    assert result["pages_crawled"] == 30
    assert {call.kwargs["deadline"] for call in fetch.await_args_list} == {190}
    assert len({id(call.kwargs["pool"]) for call in fetch.await_args_list}) == 1
    assert wait_for.await_count == 31
    assert all(call.args[1] == 15 for call in wait_for.await_args_list)


@pytest.mark.parametrize(("robots", "expected"), [
    ("\ufeff# comment\n # all welcome", "ALLOWED_BY_DEFAULT"),
    ("User-agent: # comment\nDisallow: /", "UNKNOWN"),
    ("Sitemap: # comment", "UNKNOWN"),
    ("# comment\x00", "UNKNOWN"),
    ("# comment\n<html>Fallback</html>", "UNKNOWN"),
    ("User-agent: * # comment\nDisallow: / # comment", "BLOCKED_BY_WILDCARD"),
])
async def test_robots_comment_validation(fetch, robots, expected):
    fetch.side_effect = [response(robots), httpx.Response(404)]
    data = await crawlers._ai_crawler_impl(BASE)
    assert {v["status"] for v in data["crawler_results"].values()} == {expected}
