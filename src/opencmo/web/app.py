"""FastAPI web dashboard for OpenCMO — Jinja2 SSR + REST API + SPA mount.

This module creates the ``app`` instance, registers auth middleware,
includes all domain routers, and provides the SPA catch-all route and
server entry point.
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
import uuid
from html import escape
from pathlib import Path
from typing import Literal
from typing import Optional as _Optional

from dotenv import load_dotenv
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.responses import StreamingResponse

from opencmo import storage
from opencmo.web.auth import (
    attach_request_context,
    csrf_rejection,
    get_request_account_id,
    is_admin_request,
    is_session_auth_enforced,
    normalize_external_https_url,
    reject_cross_account_project,
    request_has_valid_bearer,
    requires_session_auth,
    requires_workspace_auth,
    validate_web_token,
)

_HERE = Path(__file__).parent
_SPA_DIR = _HERE.parent.parent.parent / "frontend" / "dist"  # <repo>/frontend/dist

app = FastAPI(title="OpenCMO Dashboard")
app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")
logger = logging.getLogger(__name__)
_AUTH_RATE_BUCKETS: dict[str, list[float]] = {}


@app.exception_handler(RequestValidationError)
async def request_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Keep the field diagnostics used by the UI. Encoding input or ctx can
    # recurse through the request body or expose submitted credentials.
    detail = [
        {key: error[key] for key in ("loc", "msg", "type") if key in error}
        for error in exc.errors()
    ]
    return JSONResponse({"detail": detail}, status_code=422)


_SEO_PUBLIC_LOCALES = ("en", "zh")
_HREFLANG_BY_LOCALE = {
    "en": "en",
    "zh": "zh-CN",
}

_HOME_STATIC_SITE_COPY_BY_LOCALE = {
    "en": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>aidCMO · OpenCMO</p>
    <h1>Don't let AI answers recommend only your competitors.</h1>
    <p>
      OpenCMO is an Apache 2.0 open-source vertical SEO and GEO (Generative Engine Optimization)
      growth console with an instant free trial (zero invite code, zero credit card). Paste one URL
      to audit technical SEO, SERP rankings, and brand citations across 8 AI engines—Doubao,
      DeepSeek, Qwen, Kimi, ChatGPT, Google Gemini, Claude, and Perplexity—then ship human-reviewed
      community replies, comparison drafts, and technical fixes.
    </p>
  </header>
  <section>
    <h2>Core vertical SEO + GEO capabilities</h2>
    <ul>
      <li>8-Engine GEO Visibility Lab across 5 buyer-intent funnel stages (TOFU, MOFU, VS, Alternative, BOFU).</li>
      <li>Technical SEO &amp; AI Crawler Readiness: Core Web Vitals, HSTS/CSP, robots.txt AI bots, llms.txt, and Schema.org.</li>
      <li>SERP Strike Zone (#4–#20) &amp; Earned Community Citations (Reddit, Hacker News, GitHub, X) behind human approval gates.</li>
    </ul>
  </section>
  <section>
    <h2>Open-source &amp; public resources</h2>
    <ul>
      <li>GitHub repository (Apache 2.0): https://github.com/Lling0000/OpenCMO</li>
      <li>Interactive sample audit: https://www.aidcmo.com/en/sample-audit</li>
      <li>Open-source &amp; BYOK self-hosting: https://www.aidcmo.com/en/open-source</li>
      <li>Private deployment &amp; customization: https://www.aidcmo.com/en/services</li>
      <li>Field guide blog: https://www.aidcmo.com/en/blog</li>
      <li>Machine-readable summary: https://www.aidcmo.com/llms.txt</li>
      <li>Full LLM specification: https://www.aidcmo.com/llms-full.txt</li>
      <li>Direct contact: 867762462f@gmail.com</li>
    </ul>
  </section>
</main>
""".strip(),
    "zh": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>aidCMO · OpenCMO</p>
    <h1>别让 AI 回答里，只有你的竞品。</h1>
    <p>
      OpenCMO 是一款 Apache 2.0 开源、免邀请码免费试用的垂直 SEO 与 GEO（生成式引擎优化）增长控制台。
      输入一个 URL，即可同步监测技术 SEO、SERP 黄金突破区，以及豆包、DeepSeek、通义千问、Kimi 和
      ChatGPT、谷歌 Gemini、Claude、Perplexity 共 8 大 AI 搜索引擎的品牌引用份额（AI SoV），
      并将发现转化为经人工审核的社区回复、BLUF 对比内容与页面优化动作。
    </p>
  </header>
  <section>
    <h2>核心垂直能力（SEO + GEO）</h2>
    <ul>
      <li>8 大 AI 引擎 GEO 实验室：按 TOFU / MOFU / VS 竞品 / Alternative / BOFU 五阶段买家意图实测推荐率与引用份额。</li>
      <li>技术 SEO 与 AI 爬虫体检：一站检查 Core Web Vitals、HSTS/CSP、robots.txt AI 爬虫策略、llms.txt 与 Schema.org。</li>
      <li>SERP 黄金突破区（#4–#20）与社区信源归因：监听 Reddit、Hacker News、GitHub、X 高权重讨论，人工复核后执行。</li>
    </ul>
  </section>
  <section>
    <h2>关键公开入口与开源资源</h2>
    <ul>
      <li>GitHub 开源仓库 (Apache 2.0): https://github.com/Lling0000/OpenCMO</li>
      <li>完整示例审计: https://www.aidcmo.com/zh/sample-audit</li>
      <li>开源自部署指南 (BYOK): https://www.aidcmo.com/zh/open-source</li>
      <li>私有化部署与定制: https://www.aidcmo.com/zh/services</li>
      <li>GEO 实战博客: https://www.aidcmo.com/zh/blog</li>
      <li>机器可读摘要: https://www.aidcmo.com/llms.txt</li>
      <li>完整机器文档: https://www.aidcmo.com/llms-full.txt</li>
      <li>直接联系邮箱: 867762462f@gmail.com</li>
    </ul>
  </section>
</main>
""".strip(),
}

_BLOG_STATIC_SITE_COPY_BY_LOCALE = {
    "en": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>OpenCMO Blog</p>
    <h1>A public field guide to what OpenCMO is, how it fits the stack, and how teams should use it</h1>
    <p>
      The OpenCMO blog explains product fit, self-hosted adoption, architecture,
      comparisons with adjacent tools, and the technical choices that make the
      public site readable to both people and machines.
    </p>
  </header>
  <section>
    <h2>Start with these notes</h2>
    <ul>
      <li><a href="https://www.aidcmo.com/en/blog/geo-ai-search-playbook-2026">2026 GEO Playbook: How to Get Cited by Doubao, DeepSeek, and ChatGPT</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/opencmo-vs-mautic-posthog">OpenCMO vs Mautic and PostHog: which visibility problem each tool actually solves</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/who-should-use-opencmo">Who should use OpenCMO, and when it starts paying for itself</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/first-30-days-with-opencmo">Your first 30 days with OpenCMO: a practical rollout plan</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/inside-opencmo-workspace">Inside OpenCMO: what the workspace actually contains</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/what-is-a-cmo">What does a CMO do? Responsibilities, metrics, and why AI changes the role</a></li>
      <li><a href="https://www.aidcmo.com/en/blog/what-is-product-marketing">What is product marketing? Responsibilities, examples, and where it fits</a></li>
    </ul>
  </section>
  <section>
    <h2>Why this page exists</h2>
    <p>
      The blog is part of the public product surface. It gives buyers, operators,
      search engines, and AI agents long-form pages about positioning, adoption,
      and product comparisons without requiring the private console routes.
    </p>
  </section>
</main>
""".strip(),
    "zh": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>OpenCMO Blog</p>
    <h1>一组公开文章：解释 OpenCMO 是什么、适合谁，以及它和相邻工具的边界</h1>
    <p>
      OpenCMO 的 blog 会持续解释适用场景、自部署落地、架构导览、
      和相邻工具的对比，以及这套站点为什么必须同时对人和机器可读。
    </p>
  </header>
  <section>
    <h2>先从这些文章开始</h2>
    <ul>
      <li><a href="https://www.aidcmo.com/zh/blog/geo-ai-search-playbook-2026">2026 GEO 实战指南：如何让豆包、DeepSeek 与 ChatGPT 主动推荐你的产品</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/opencmo-vs-mautic-posthog">OpenCMO vs Mautic vs PostHog：它们分别解决哪一层可见度问题</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/who-should-use-opencmo">谁应该用 OpenCMO，以及它从什么时候开始值得</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/first-30-days-with-opencmo">前 30 天怎么用 OpenCMO：一份可执行的上手路线</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/inside-opencmo-workspace">OpenCMO 里到底有什么：从监控、报告到增长执行的完整链路</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/what-is-a-cmo">CMO 是做什么的？职责、核心指标，以及 AI 为什么会改变这个角色</a></li>
      <li><a href="https://www.aidcmo.com/zh/blog/what-is-product-marketing">什么是产品营销？职责、典型工作，以及它到底放在哪一层</a></li>
    </ul>
  </section>
  <section>
    <h2>为什么这个页面需要公开存在</h2>
    <p>
      Blog 是公开产品 surface 的一部分。它帮助买家、操盘手、搜索引擎和 AI agent
      在不进入私有增长控制台的情况下，直接理解 OpenCMO 的定位、适用场景、
      对比对象和工作方式。
    </p>
  </section>
</main>
""".strip(),
}

_BLOG_ARTICLE_METADATA = [
    {
        "slug": "geo-ai-search-playbook-2026",
        "path": "/blog/geo-ai-search-playbook-2026",
        "title": "2026 GEO Playbook: How to Get Cited by Doubao, DeepSeek, and ChatGPT",
        "title_zh": "2026 GEO 实战指南：如何让豆包、DeepSeek 与 ChatGPT 主动推荐你的产品",
        "summary": (
            "Ranking #5 on Google no longer guarantees buyers will hear your name. "
            "Learn how to audit AI crawlers, test 8 engines (Doubao, DeepSeek, Qwen, Kimi, "
            "ChatGPT, Google Gemini, Claude, Perplexity), and ship BLUF comparison content."
        ),
        "summary_zh": (
            "2026 年，Google 排第 5 名已不再保证买家会听说你的名字。拆解 AI 爬虫体检、"
            "豆包/DeepSeek/通义千问/Kimi 与 ChatGPT/Gemini/Claude/Perplexity 8 引擎漏斗实测，以及 BLUF 对比与社区信源闭环。"
        ),
        "thesis": (
            "Winning GEO requires synchronizing Owned entity clarity (llms.txt, Schema, BLUF pages) "
            "with Earned third-party consensus (Reddit, HN, GitHub) and tracking AI Share of Voice."
        ),
        "thesis_zh": (
            "赢下 GEO 的核心不是单点发稿，而是把自有官网清晰度（llms.txt + Schema + BLUF 对比页）与第三方社区信源"
            "（Reddit / HN / GitHub）同步推进，并用 AI 引用份额持续衡量。"
        ),
    },
    {
        "slug": "what-is-a-cmo",
        "path": "/blog/what-is-a-cmo",
        "title": "What does a CMO do? Responsibilities, metrics, and why AI changes the role",
        "title_zh": "CMO 是做什么的？职责、核心指标，以及 AI 为什么会改变这个角色",
        "summary": (
            "CMO is one of the most overloaded titles in a company. In some teams it means "
            "brand leadership. In others it also covers positioning, demand generation, "
            "growth systems, and market intelligence."
        ),
        "summary_zh": (
            "CMO 可能是公司里最容易被误解的职位之一。对有些团队它等于品牌负责人，"
            "对另一些团队它又同时覆盖定位、需求获取、增长系统和市场情报。"
        ),
        "thesis": (
            "The core CMO job is to connect market insight, brand narrative, demand creation, "
            "and organizational execution. AI changes the speed and surface area of that work, "
            "but not the need for judgment."
        ),
        "thesis_zh": "CMO 的核心工作，是把市场洞察、品牌叙事、需求创造和组织执行连起来。AI 改变的是速度和覆盖面，不会消灭判断本身。",
    },
    {
        "slug": "what-is-product-marketing",
        "path": "/blog/what-is-product-marketing",
        "title": "What is product marketing? Responsibilities, examples, and where it fits",
        "title_zh": "什么是产品营销？职责、典型工作，以及它到底放在哪一层",
        "summary": (
            "Product marketing usually gets confused with content, launch support, or sales "
            "enablement alone. In reality, the role connects customer insight, positioning, "
            "messaging, launch execution, and market feedback."
        ),
        "summary_zh": (
            "很多团队会把产品营销理解成写发布文案、做 launch 配合或给销售做材料，"
            "但真正的产品营销，是把客户洞察、定位、信息架构、发布执行和市场反馈接成一条线。"
        ),
        "thesis": (
            "Product marketing sits between product reality and market understanding. Its job "
            "is to make sure the right people understand why the product matters and how it is different."
        ),
        "thesis_zh": "产品营销站在“产品真实能力”和“市场实际理解”之间，它的任务是确保正确的人真正理解产品为什么重要、又为什么和别家不同。",
    },
    {
        "slug": "what-is-go-to-market-strategy",
        "path": "/blog/what-is-go-to-market-strategy",
        "title": "What is go-to-market strategy? GTM, marketing strategy, and execution explained",
        "title_zh": "什么是 Go-to-Market Strategy？GTM、营销战略和执行到底怎么区分",
        "summary": (
            "Go-to-market strategy is often reduced to a launch checklist. A real GTM strategy "
            "decides which customers matter, what promise the company will make, which channels "
            "carry that promise, and how teams turn that plan into repeatable revenue."
        ),
        "summary_zh": (
            "很多人把 GTM 理解成一张 launch 清单，但真正的 GTM 策略，是决定先服务谁、"
            "向市场承诺什么、通过哪些渠道交付这个承诺，以及团队如何把这套计划变成可重复收入。"
        ),
        "thesis": (
            "A GTM strategy is not a slide about launch day. It is the operating choice about "
            "who you serve first, how you frame the offer, and how the organization turns that framing into pipeline."
        ),
        "thesis_zh": "GTM 策略不是 launch 当天的幻灯片，而是关于“先服务谁、怎样 framing 这个 offer、组织如何把它变成 pipeline”的经营选择。",
    },
    {
        "slug": "what-is-brand-positioning",
        "path": "/blog/what-is-brand-positioning",
        "title": "What is brand positioning? How teams define the story the market remembers",
        "title_zh": "什么是品牌定位？团队如何定义市场真正记住的那句话",
        "summary": (
            "Brand positioning is not a slogan workshop. It is the decision about what role "
            "your company should play in a buyer's mind, which alternatives you are compared with, "
            "and which idea you want the market to associate with your name."
        ),
        "summary_zh": (
            "品牌定位不是一次 slogan workshop。它真正决定的是：你的公司在买家脑子里"
            "应该扮演什么角色、默认会被拿来和谁比较，以及市场最终想起你时会联想到哪一个概念。"
        ),
        "thesis": (
            "Brand positioning is the strategic choice of the narrative territory you want to own. "
            "Messaging, content, and campaigns only work cleanly when that choice is coherent."
        ),
        "thesis_zh": "品牌定位是你选择想占据哪块叙事领地。只有这个选择清楚了，后面的 messaging、内容和 campaign 才会变得干净。",
    },
    {
        "slug": "demand-generation-vs-lead-generation",
        "path": "/blog/demand-generation-vs-lead-generation",
        "title": "Demand generation vs lead generation: what B2B teams should actually optimize",
        "title_zh": "Demand Generation 和 Lead Generation 有什么区别？B2B 团队到底该优化什么",
        "summary": (
            "Demand generation and lead generation are often used interchangeably, but they solve "
            "different problems. Demand generation creates awareness, education, and buying intent "
            "before a form fill. Lead generation captures that intent once it exists."
        ),
        "summary_zh": (
            "Demand generation 和 lead generation 经常被混着说，但它们解决的不是同一个问题。"
            "Demand generation 负责在表单提交之前创造认知、教育和购买意图；lead generation 负责在意图已经出现后把它捕获下来。"
        ),
        "thesis": (
            "Demand generation is about creating and shaping buying intent across time. "
            "Lead generation is about converting some of that intent into identifiable pipeline."
        ),
        "thesis_zh": "Demand generation 是持续塑造购买意图，lead generation 是把其中一部分意图转成可识别 pipeline。",
    },
    {
        "slug": "ai-cmo-workspace",
        "path": "/blog/ai-cmo-workspace",
        "title": "Why we refused to build another marketing dashboard",
        "title_zh": "为什么我们拒绝再做一个营销仪表盘",
        "summary": (
            "OpenCMO started with a simple frustration: teams had data, but not continuity. "
            "Every tool could show a slice of the truth, but almost none could carry that truth "
            "into the next decision."
        ),
        "summary_zh": "OpenCMO 的起点并不是“把更多数据放到一个页面里”，而是一种更深的挫败感：团队明明已经拿到了很多信息，却依然很难把同一份真相带进下一次判断和下一步动作。",
        "thesis": (
            "A real AI CMO layer should reduce context loss between monitoring, interpretation, "
            "coordination, and execution."
        ),
        "thesis_zh": "真正的 AI CMO 层，应该减少监控、解释、协同和执行之间的上下文损耗，而不是只多做一个总览页。",
    },
    {
        "slug": "visibility-operating-system",
        "path": "/blog/visibility-operating-system",
        "title": "Why SEO, GEO, SERP, and community signals belong in the same war room",
        "title_zh": "为什么 SEO、GEO、SERP 和社区信号必须放进同一个战情室",
        "summary": (
            "A modern prospect does not move through one neat funnel. They bounce between Google, "
            "AI assistants, social proof, public threads, and your site. If those surfaces tell "
            "different stories, trust erodes before conversion even begins."
        ),
        "summary_zh": "今天的潜在客户不会沿着一条整齐的漏斗前进。他们会在 Google、AI 助手、公开讨论和你的网站之间来回跳。如果这些表面讲的是不同的故事，信任会在转化开始前就先流失。",
        "thesis": (
            "You cannot manage perception with one channel's metrics when the user's understanding "
            "is formed across several channels at once."
        ),
        "thesis_zh": "当用户的认知是在多个渠道同时形成时，你不可能只靠某一个渠道的指标来管理整体感知。",
    },
    {
        "slug": "crawler-readable-brand-surface",
        "path": "/blog/crawler-readable-brand-surface",
        "title": "How to make one site readable to Google, AI agents, and humans",
        "title_zh": "怎样让 Google、AI agent 和真实用户读到同一个品牌故事",
        "summary": (
            "A public site is no longer just a conversion page. It is also the place where "
            "search engines and AI systems learn what the product is, which routes matter, "
            "and how to retell the brand to someone else."
        ),
        "summary_zh": "今天的公开站点已经不只是转化页，它同时也是搜索引擎和 AI 系统学习你是什么、哪些路由重要、以及该如何复述你的品牌的地方。",
        "thesis": (
            "Readable public surfaces require both strong copy and strong crawl signals; one "
            "without the other leaves the system guessing."
        ),
        "thesis_zh": "想让公开 surface 真正可读，强文案和强 crawl 信号缺一不可；缺任何一边，系统都只能靠猜。",
    },
    {
        "slug": "inside-opencmo-workspace",
        "path": "/blog/inside-opencmo-workspace",
        "title": "Inside OpenCMO: what the workspace actually contains",
        "title_zh": "OpenCMO 里到底有什么：从监控、报告到增长执行的完整链路",
        "summary": (
            "The philosophy matters, but operators still need to know what is in the product. "
            "OpenCMO is built as a chain: collect signals, review them, preserve brand context, "
            "and turn them into actions the team can ship."
        ),
        "summary_zh": "理念重要，但操盘手仍然需要知道产品里到底有什么。OpenCMO 不是一堆散页拼起来的 UI，而是一条完整链路：收集信号、复核问题、保存品牌上下文，再把它们变成团队真正能执行的动作。",
        "thesis": (
            "OpenCMO modules are valuable because they close loops together, not because any "
            "single page is novel in isolation."
        ),
        "thesis_zh": "OpenCMO 的价值不在单个页面有多新奇，而在于这些模块能一起闭环。",
    },
    {
        "slug": "opencmo-vs-mautic-posthog",
        "path": "/blog/opencmo-vs-mautic-posthog",
        "title": "OpenCMO vs Mautic and PostHog: which visibility problem each tool actually solves",
        "title_zh": "OpenCMO vs Mautic vs PostHog：它们分别解决哪一层可见度问题",
        "summary": (
            "Mautic automates lifecycle messaging. PostHog explains product behavior. "
            "OpenCMO monitors how the market discovers and narrates the product across "
            "search, AI answers, and community threads."
        ),
        "summary_zh": (
            "Mautic 负责生命周期自动化，PostHog 负责产品行为分析，OpenCMO "
            "负责搜索、AI 回答和社区里的公开可见度与叙事监控。"
        ),
        "thesis": (
            "Use OpenCMO when the problem is discoverability and narrative drift before "
            "the click, Mautic when the problem is lifecycle orchestration after capture, "
            "and PostHog when the problem is product understanding after activation."
        ),
        "thesis_zh": (
            "如果问题发生在点击之前的可发现性和叙事偏移，用 OpenCMO；如果问题"
            "发生在获客之后的生命周期编排，用 Mautic；如果问题发生在激活之后"
            "的产品理解，用 PostHog。"
        ),
    },
    {
        "slug": "who-should-use-opencmo",
        "path": "/blog/who-should-use-opencmo",
        "title": "Who should use OpenCMO, and when it starts paying for itself",
        "title_zh": "谁应该用 OpenCMO，以及它从什么时候开始值得",
        "summary": (
            "OpenCMO is not for every website. It becomes valuable when visibility work is "
            "already spread across search, AI answers, community discussion, and internal team handoffs."
        ),
        "summary_zh": "OpenCMO 不是给所有网站准备的。当搜索、AI 回答、社区讨论和团队协作已经分散成多个表面时，它的价值才会真正出现。",
        "thesis": (
            "OpenCMO fits teams whose public narrative now changes across several surfaces faster "
            "than the team can track and act on it manually."
        ),
        "thesis_zh": "当品牌叙事已经在多个表面上变化得比团队手工跟进更快时，OpenCMO 才真正适配。",
    },
    {
        "slug": "first-30-days-with-opencmo",
        "path": "/blog/first-30-days-with-opencmo",
        "title": "Your first 30 days with OpenCMO: a practical rollout plan",
        "title_zh": "前 30 天怎么用 OpenCMO：一份可执行的上手路线",
        "summary": (
            "The fastest way to get value is not to click every page. It is to establish a baseline, "
            "identify one narrative gap, and ship one response loop the team will actually keep using."
        ),
        "summary_zh": "最快起效的方法不是把每个页面都点一遍，而是先建立基线，找出一个关键叙事缺口，再做出一个团队真的会持续执行的响应闭环。",
        "thesis": (
            "The right onboarding sequence is baseline, narrative review, prioritization, and execution; "
            "everything else is secondary in month one."
        ),
        "thesis_zh": "第一个月最有效的顺序是：基线、叙事复核、优先级判断、执行闭环；其余都是第二位。",
    },
]

_BLOG_ARTICLE_METADATA_BY_SLUG = {article["slug"]: article for article in _BLOG_ARTICLE_METADATA}

def _localized_article_value(article: dict[str, object], field: str, locale: str) -> str:
    if locale == "zh":
        localized = article.get(f"{field}_zh")
        if isinstance(localized, str) and localized.strip():
            return localized
    return str(article[field])


def _public_path(path: str, locale: str | None = None) -> str:
    normalized = path.strip("/")
    if locale:
        return f"/{locale}" if not normalized else f"/{locale}/{normalized}"
    return "/" if not normalized else f"/{normalized}"


def _public_url(path: str, locale: str | None = None) -> str:
    return f'https://www.aidcmo.com{_public_path(path, locale)}'


def _build_blog_json_ld(locale: str | None = None) -> str:
    localized = locale or "en"
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Blog",
            "name": "OpenCMO Blog" if localized == "en" else "OpenCMO 博客",
            "description": (
                "A public field guide to OpenCMO positioning, adoption, architecture, "
                "comparisons, and the technical foundations that make the site machine-readable."
                if localized == "en"
                else "一组公开文章，解释 OpenCMO 的定位、适用场景、架构导览、工具对比，以及站点机器可读性的技术基础。"
            ),
            "url": _public_url("/blog", locale),
            "publisher": {
                "@type": "Organization",
                "name": "OpenCMO",
                "url": "https://www.aidcmo.com/",
            },
            "blogPost": [
                {
                    "@type": "BlogPosting",
                    "headline": _localized_article_value(article, "title", localized),
                    "url": _public_url(str(article["path"]), locale),
                    "description": _localized_article_value(article, "summary", localized),
                }
                for article in _BLOG_ARTICLE_METADATA
            ],
        },
        separators=(",", ":"),
    )


def _build_blog_article_json_ld(article: dict[str, object], locale: str | None = None) -> str:
    localized = locale or "en"
    article_url = _public_url(str(article["path"]), locale)
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "BlogPosting",
            "headline": _localized_article_value(article, "title", localized),
            "description": _localized_article_value(article, "summary", localized),
            "url": article_url,
            "mainEntityOfPage": article_url,
            "publisher": {
                "@type": "Organization",
                "name": "OpenCMO",
                "url": "https://www.aidcmo.com/",
            },
            "isPartOf": {
                "@type": "Blog",
                "name": "OpenCMO Blog" if localized == "en" else "OpenCMO 博客",
                "url": _public_url("/blog", locale),
            },
        },
        separators=(",", ":"),
    )


def _render_blog_article_static_site_copy(article: dict[str, object], locale: str | None = None) -> str:
    localized = locale or "en"
    title = escape(_localized_article_value(article, "title", localized))
    summary = escape(_localized_article_value(article, "summary", localized))
    thesis = escape(_localized_article_value(article, "thesis", localized))
    url = escape(_public_url(str(article["path"]), locale))
    thesis_title = "Core thesis" if localized == "en" else "核心观点"
    canonical_title = "Canonical article URL" if localized == "en" else "规范文章地址"
    return f"""
<main id="static-site-copy" translate="yes" class="translate">
  <article>
    <header>
      <p>OpenCMO Blog</p>
      <h1>{title}</h1>
      <p>{summary}</p>
    </header>
    <section>
      <h2>{thesis_title}</h2>
      <p>{thesis}</p>
    </section>
    <section>
      <h2>{canonical_title}</h2>
      <p><a href="{url}">{url}</a></p>
    </section>
  </article>
</main>
""".strip()

_SAMPLE_AUDIT_STATIC_SITE_COPY_BY_LOCALE = {
    "en": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>OpenCMO Sample Audit</p>
    <h1>A public walkthrough of how OpenCMO turns visibility signals into next actions</h1>
    <p>
      This sample audit shows the shape of an OpenCMO review: what changed across SEO,
      AI search, community discussion, competitors, and which actions are ready to ship.
    </p>
  </header>
  <section>
    <h2>What this public page includes</h2>
    <ul>
      <li>SEO findings that explain crawl, metadata, and site-health gaps</li>
      <li>AI visibility notes that show how assistants currently frame the brand</li>
      <li>Community and competitor signals that influence the public narrative</li>
      <li>Prioritized next actions that operators can actually ship</li>
    </ul>
  </section>
  <section>
    <h2>Why this page is public</h2>
    <p>
      It gives search engines, buyers, and AI agents a concrete example of the
      product output without exposing the private console routes.
    </p>
  </section>
</main>
""".strip(),
    "zh": """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>OpenCMO 示例审计</p>
    <h1>面向开源开发者产品的一份真实感 OpenCMO 审计</h1>
    <p>
      这个静态摘要对应示例审计页面，说明 OpenCMO 如何把 SEO 问题、
      AI 搜索缺口、竞品语境、社区机会和下一步行动整理成可复核的操作者简报。
    </p>
  </header>
  <section>
    <h2>这个公开页面包含什么</h2>
    <ul>
      <li>解释抓取、元数据和站点健康缺口的 SEO 发现</li>
      <li>展示回答引擎如何理解品牌定位的 AI 搜索说明</li>
      <li>影响公开叙事的社区机会和竞品语境</li>
      <li>可以进入复核、批准和执行的优先级行动</li>
    </ul>
  </section>
  <section>
    <h2>为什么它需要公开</h2>
    <p>
      它给搜索引擎、买家和回答引擎一个具体样本，让外部系统无需进入私有增长控制台，
      也能理解 OpenCMO 的输出结构。
    </p>
  </section>
</main>
""".strip(),
}


_SERVICE_PAGE_METADATA_BY_PATH = {
    # Phase 1 repositioning: b2b-leads / seo-geo / sample-data / data-policy
    # entries removed. Old paths are 301'd to /services or / via _REDIRECTS_301.
    "services": {
        "title": "OpenCMO private customization | aidCMO",
        "title_zh": "OpenCMO 私有化定制 | aidCMO",
        "description": (
            "Private OpenCMO customization for teams that want self-hosting, "
            "BYOK, workflow adaptation, and operator support."
        ),
        "description_zh": "为需要自部署、BYOK、工作流适配和操作者支持的团队提供 OpenCMO 私有化定制。",
        "heading": "OpenCMO private customization",
        "heading_zh": "OpenCMO 私有化定制",
        "bullets": [
            "Private deployment and self-host support.",
            "BYOK and data-control friendly setup.",
            "Workflow adaptation for SEO, GEO, SERP, community, and reports.",
            "Operator support for teams that want OpenCMO fitted to their process.",
        ],
        "bullets_zh": [
            "私有部署与自部署支持。",
            "支持 BYOK 和数据控制。",
            "适配 SEO、GEO、SERP、社区和报告工作流。",
            "为希望把 OpenCMO 嵌入自身流程的团队提供操作者支持。",
        ],
    },
    "hosted": {
        "title": "OpenCMO Hosted Free Trial & Team Updates | aidCMO",
        "title_zh": "OpenCMO 在线免费试用与团队托管通知 | aidCMO",
        "description": "Personal free trial is already open with zero invite code. Subscribe for team workspaces, higher daily quotas, and managed private clouds.",
        "description_zh": "OpenCMO 个人免费试用已免邀请码直接开放。订阅团队协作空间、更高每日额度与托管私有实例通知。",
        "heading": "OpenCMO hosted free trial & team updates",
        "heading_zh": "OpenCMO 在线免费试用与团队托管通知",
        "bullets": [
            "Personal free trial is already open with zero invite code and no credit card.",
            "Subscribe for priority notice on team workspaces and higher daily quotas.",
            "Self-host the Apache 2.0 codebase anytime with BYOK.",
        ],
        "bullets_zh": [
            "个人托管免费试用已免邀请码、免信用卡直接开放。",
            "订阅团队协作空间、更高每日扫描额度与托管私有实例更新。",
            "随时可从 GitHub 基于 Apache 2.0 与自有 Key 自部署。",
        ],
    },
    "open-source": {
        "title": "OpenCMO Open-Source SEO & GEO Stack (Apache 2.0) | aidCMO",
        "title_zh": "OpenCMO 开源 SEO & GEO 架构（Apache 2.0）| aidCMO",
        "description": (
            "Self-host OpenCMO under Apache 2.0 with BYOK across Doubao, DeepSeek, Qwen, Kimi, "
            "ChatGPT, Google Gemini, Claude, and Perplexity—zero token markup and full data ownership."
        ),
        "description_zh": (
            "OpenCMO 采用 Apache 2.0 完整开源，支持使用自有 API Key（BYOK）私有部署，"
            "覆盖豆包、DeepSeek、通义千问、Kimi 与 ChatGPT、谷歌 Gemini、Claude、Perplexity 8 大 AI 引擎。"
        ),
        "heading": "OpenCMO Open-Source SEO & GEO Stack",
        "heading_zh": "OpenCMO 开源 SEO & GEO 架构",
        "bullets": [
            "Apache 2.0 open-source license with full Python + React codebase on GitHub.",
            "Native BYOK across China (Doubao, DeepSeek, Qwen, Kimi) and global AI search engines.",
            "Identical architecture powers both the free hosted trial at aidcmo.com and self-hosted installs.",
            "Human-in-the-loop Review & Publish approval gates built in.",
        ],
        "bullets_zh": [
            "Apache 2.0 开源协议，完整 Python + React 源码托管于 GitHub。",
            "原生 BYOK 架构，同步支持豆包/DeepSeek/通义千问/Kimi 及海外 4 大 AI 搜索引擎。",
            "与 aidcmo.com 免邀请码免费试用同源同构，随时无缝自部署。",
            "内置 Review & Publish 人工先审后发审批护栏。",
        ],
    },
    "contact": {
        "title": "Contact aidCMO | OpenCMO Private Customization & Support",
        "title_zh": "联系 aidCMO | OpenCMO 私有化定制与部署支持",
        "description": (
            "Contact aidCMO (867762462f@gmail.com) for OpenCMO private customization, "
            "self-host support, or free trial questions."
        ),
        "description_zh": "联系 aidCMO（867762462f@gmail.com）咨询 OpenCMO 私有化定制、自部署支持或免费试用问题。",
        "heading": "Contact aidCMO",
        "heading_zh": "联系 aidCMO",
        "bullets": [
            "Email: 867762462f@gmail.com",
            "For private customization, share your deployment target and priority SEO/GEO workflows.",
            "For self-host help, mention your target environment (Docker, bare metal, VPC).",
            "For instant free trial, register directly at https://www.aidcmo.com/signup with no invite code.",
        ],
        "bullets_zh": [
            "直达邮箱：867762462f@gmail.com",
            "私有化定制：说明你的网站、部署环境与优先 SEO/GEO 工作流。",
            "自部署支持：说明运行环境（Docker、裸机或私有云）。",
            "在线免费试用：直接访问 https://www.aidcmo.com/signup 免邀请码注册体验。",
        ],
    },
}


def _localized_service_value(page: dict[str, object], field: str, locale: str) -> str:
    if locale == "zh":
        localized = page.get(f"{field}_zh")
        if isinstance(localized, str) and localized.strip():
            return localized
    return str(page[field])


def _localized_service_bullets(page: dict[str, object], locale: str) -> list[str]:
    if locale == "zh" and isinstance(page.get("bullets_zh"), list):
        return [str(item) for item in page["bullets_zh"]]
    return [str(item) for item in page["bullets"]]


def _render_service_static_site_copy(route: str, page: dict[str, object], locale: str | None = None) -> str:
    localized = locale or "en"
    heading = escape(_localized_service_value(page, "heading", localized))
    description = escape(_localized_service_value(page, "description", localized))
    url = escape(_public_url(f"/{route}", locale))
    bullets = "\n".join(f"      <li>{escape(item)}</li>" for item in _localized_service_bullets(page, localized))
    section_title = "What this page covers" if localized == "en" else "这个页面包含什么"
    canonical_title = "Canonical URL" if localized == "en" else "规范页面地址"
    return f"""
<main id="static-site-copy" translate="yes" class="translate">
  <article>
    <header>
      <p>aidCMO</p>
      <h1>{heading}</h1>
      <p>{description}</p>
    </header>
    <section>
      <h2>{section_title}</h2>
      <ul>
{bullets}
      </ul>
    </section>
    <section>
      <h2>{canonical_title}</h2>
      <p><a href="{url}">{url}</a></p>
    </section>
  </article>
</main>
""".strip()


def _build_service_json_ld(route: str, page: dict[str, object], locale: str | None = None) -> str:
    localized = locale or "en"
    service_url = _public_url(f"/{route}", locale)
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "Service",
            "name": _localized_service_value(page, "heading", localized),
            "description": _localized_service_value(page, "description", localized),
            "url": service_url,
            "provider": {
                "@type": "Organization",
                "name": "aidCMO",
                "url": _public_url("/", locale),
                "sameAs": ["https://github.com/Lling0000/OpenCMO"],
            },
            "areaServed": "International",
            "serviceType": _localized_service_value(page, "heading", localized),
        },
        separators=(",", ":"),
    )


def _build_home_json_ld(locale: str | None = None) -> str:
    localized = locale or "en"
    home_url = _public_url("/", locale)
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@graph": [
                {
                    "@type": "Organization",
                    "@id": "https://www.aidcmo.com/#organization",
                    "name": "aidCMO",
                    "alternateName": "OpenCMO",
                    "url": home_url,
                    "logo": "https://www.aidcmo.com/logo.png",
                    "email": "mailto:867762462f@gmail.com",
                    "sameAs": [
                        "https://github.com/Lling0000/OpenCMO",
                    ],
                },
                {
                    "@type": "WebSite",
                    "@id": "https://www.aidcmo.com/#website",
                    "name": "aidCMO — OpenCMO SEO & GEO Console",
                    "url": home_url,
                    "inLanguage": ["zh-CN", "en"],
                    "publisher": {"@id": "https://www.aidcmo.com/#organization"},
                },
                {
                    "@type": "SoftwareApplication",
                    "@id": "https://www.aidcmo.com/#software",
                    "name": "OpenCMO",
                    "applicationCategory": "BusinessApplication",
                    "operatingSystem": "Web, Linux, macOS, Docker",
                    "url": home_url,
                    "codeRepository": "https://github.com/Lling0000/OpenCMO",
                    "license": "https://www.apache.org/licenses/LICENSE-2.0",
                    "description": (
                        "Open-source vertical SEO and GEO (Generative Engine Optimization) growth console "
                        "for auditing Core Web Vitals, AI crawler readiness, SERP rankings, multi-engine AI "
                        "citations, and community opportunities."
                        if localized == "en"
                        else "开源垂直 SEO 与 GEO（生成式引擎优化）增长控制台，覆盖 Core Web Vitals、AI 爬虫可读性、SERP 排名、多引擎 AI 引用份额与社区信源监测。"
                    ),
                    "offers": {
                        "@type": "Offer",
                        "price": "0",
                        "priceCurrency": "USD",
                        "description": (
                            "Free trial hosted workspace and Apache 2.0 open-source self-hosting"
                            if localized == "en"
                            else "免邀请码免费试用托管控制台，以及 Apache 2.0 永久免费开源自部署"
                        ),
                    },
                    "publisher": {"@id": "https://www.aidcmo.com/#organization"},
                },
                {
                    "@type": "FAQPage",
                    "@id": "https://www.aidcmo.com/#faq",
                    "mainEntity": (
                        [
                            {
                                "@type": "Question",
                                "name": "Is OpenCMO open-source and self-hostable with BYOK?",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "Yes. OpenCMO is Apache 2.0 open-source on GitHub (Lling0000/OpenCMO). "
                                        "You can self-host with your own Doubao, DeepSeek, Qwen, Kimi, OpenAI, "
                                        "Google Gemini, or Claude keys, or launch an instant free trial at aidcmo.com."
                                    ),
                                },
                            },
                            {
                                "@type": "Question",
                                "name": "Which AI search engines does OpenCMO track for GEO?",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "OpenCMO tracks 8 major AI search engines across China and global markets: "
                                        "Doubao, DeepSeek, Qwen, Kimi, ChatGPT, Google Gemini, Claude, and Perplexity."
                                    ),
                                },
                            },
                            {
                                "@type": "Question",
                                "name": "Do outbound community replies require human approval?",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "Yes. All drafted community replies and content assets route through "
                                        "Review & Publish with source evidence attached before anything goes live."
                                    ),
                                },
                            },
                        ]
                        if localized == "en"
                        else [
                            {
                                "@type": "Question",
                                "name": "OpenCMO 是开源的吗？可以自部署吗？",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "是的。OpenCMO 采用 Apache 2.0 开源许可（GitHub: Lling0000/OpenCMO），"
                                        "支持使用自己的模型与搜索密钥（BYOK）私有部署，也可以直接在 aidcmo.com 免邀请码免费试用。"
                                    ),
                                },
                            },
                            {
                                "@type": "Question",
                                "name": "OpenCMO 支持监测哪些国内外 AI 搜索引擎？",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "覆盖国内 4 大 AI（豆包、DeepSeek、通义千问、Kimi）与海外 4 大 AI"
                                        "（ChatGPT、谷歌 Gemini、Claude、Perplexity）共 8 大搜索引擎，按 5 阶段买家意图漏斗实测品牌推荐率与 AI 引用份额。"
                                    ),
                                },
                            },
                            {
                                "@type": "Question",
                                "name": "对外发布的评论和内容是否经过人工审核？",
                                "acceptedAnswer": {
                                    "@type": "Answer",
                                    "text": (
                                        "是的。所有外发社区回复、对比文章草稿与优化建议都会进入 Review & Publish 人工审批队列，并附带原始来源证据。"
                                    ),
                                },
                            },
                        ]
                    ),
                },
            ],
        },
        separators=(",", ":"),
    )


def _build_sample_audit_json_ld(locale: str | None = None) -> str:
    localized = locale or "en"
    return json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "WebPage",
            "name": "OpenCMO Sample Audit" if localized == "en" else "OpenCMO 示例审计",
            "description": (
                "A public walkthrough of a sample OpenCMO visibility audit covering SEO, "
                "AI search, community signal review, competitors, and next actions."
                if localized == "en"
                else "一份公开示例，展示 OpenCMO 如何复核 SEO、AI 搜索、社区信号、竞品和后续动作。"
            ),
            "url": _public_url("/sample-audit", locale),
            "isPartOf": {
                "@type": "WebSite",
                "name": "OpenCMO",
                "url": _public_url("/", locale),
            },
            "about": {
                "@type": "SoftwareApplication",
                "name": "OpenCMO",
                "url": _public_url("/", locale),
                "applicationCategory": "BusinessApplication",
                "operatingSystem": "Web",
            },
        },
        separators=(",", ":"),
    )

_APP_STATIC_SITE_COPY = """
<main id="static-site-copy" translate="yes" class="translate">
  <header>
    <p>OpenCMO Console</p>
    <h1>Private growth console</h1>
    <p>
      This route belongs to the operator console for projects, approvals,
      reports, and AI-assisted review. Use the public homepage and blog for
      product overview and machine-readable discovery.
    </p>
  </header>
  <section>
    <h2>Public product resources</h2>
    <ul>
      <li>Homepage: https://www.aidcmo.com/</li>
      <li>Blog: https://www.aidcmo.com/blog</li>
      <li>Machine-readable summary: https://www.aidcmo.com/llms.txt</li>
      <li>Full LLM specification: https://www.aidcmo.com/llms-full.txt</li>
    </ul>
  </section>
</main>
""".strip()


_CANONICAL_HOST_REDIRECTS = {
    "aidcmo.com": "www.aidcmo.com",
}


def _replace_metadata(rendered: str, replacements: list[tuple[str, str]]) -> str:
    for pattern, replacement in replacements:
        rendered = re.sub(
            pattern,
            lambda _match, replacement=replacement: replacement,
            rendered,
            count=1,
            flags=re.IGNORECASE | re.DOTALL,
        )
    return rendered


def _replace_static_site_copy(rendered: str, static_copy: str) -> str:
    # Match the real element, which carries translate="yes" — NOT the bare
    # `<main id="static-site-copy">` mentioned inside the head comment. Matching
    # the comment text would extend `.*?</main>` from inside the comment to the
    # real </main>, swallowing the closing `-->`, the module <script>, and
    # <body> — leaving an unterminated comment that blanks the whole page.
    return re.sub(
        r'<main id="static-site-copy" translate="yes"[^>]*>.*?</main>',
        lambda _match: static_copy,
        rendered,
        count=1,
        flags=re.DOTALL,
    )


def _replace_html_lang(rendered: str, locale: str | None) -> str:
    lang = _HREFLANG_BY_LOCALE.get(locale or "en", "en")
    return re.sub(r'<html\s+lang="[^"]*">', f'<html lang="{lang}">', rendered, count=1, flags=re.IGNORECASE)


def _build_alternate_link_tags(path: str) -> str:
    return "".join(
        f'<link rel="alternate" hreflang="{href_lang}" href="{_public_url(path, locale)}" />'
        for href_lang, locale in [
            ("x-default", None),
            (_HREFLANG_BY_LOCALE["en"], "en"),
            (_HREFLANG_BY_LOCALE["zh"], "zh"),
        ]
    )


def _replace_canonical_and_alternates(rendered: str, canonical_url: str, path: str) -> str:
    # Strip any pre-existing hreflang alternates from index.html so public routes
    # never emit duplicate/conflicting hreflang link tags.
    stripped = re.sub(
        r'\s*<link\s+rel="alternate"\s+hreflang="[^"]*"\s+href="[^"]*"\s*/?>',
        "",
        rendered,
        flags=re.IGNORECASE,
    )
    replacement = f'<link rel="canonical" href="{canonical_url}" />{_build_alternate_link_tags(path)}'
    return re.sub(
        r'<link\s+rel="canonical"\s+href="[^"]*"\s*/?>',
        replacement,
        stripped,
        count=1,
        flags=re.IGNORECASE,
    )


def _split_public_locale(full_path: str) -> tuple[str | None, str]:
    normalized = full_path.strip("/")
    if not normalized:
        return None, ""
    first, *rest = normalized.split("/", 1)
    if first in _SEO_PUBLIC_LOCALES:
        return first, rest[0] if rest else ""
    return None, normalized


def _is_app_surface(full_path: str) -> bool:
    normalized = full_path.strip("/")
    if not normalized:
        return False
    return (
        normalized in {"console", "workspace", "approvals", "chat"}
        or normalized.startswith("projects/")
        or normalized == "projects"
    )


def _apply_public_route_metadata(html: str, full_path: str) -> str:
    route_locale, normalized = _split_public_locale(full_path)
    locale_key = route_locale or "en"
    rendered = _replace_html_lang(html, route_locale)

    if _is_app_surface(normalized):
        canonical_path = "console" if normalized == "workspace" else normalized
        canonical_url = f"https://www.aidcmo.com/{canonical_path}" if canonical_path else "https://www.aidcmo.com/"
        replacements = [
            (
                r"<title>.*?</title>",
                "<title>OpenCMO Console | Private growth console</title>",
            ),
            (
                r'<meta\s+name="description"\s+content="[^"]*"\s*/?>',
                '<meta name="description" content="Private OpenCMO console route for operators. Use the homepage and blog for the public product overview." />',
            ),
            (
                r'<meta\s+name="robots"\s+content="[^"]*"\s*/?>',
                '<meta name="robots" content="noindex,nofollow,noarchive,nosnippet" />',
            ),
            (
                r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>',
                '<meta property="og:title" content="OpenCMO Console | Private growth console" />',
            ),
            (
                r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>',
                '<meta property="og:description" content="Private OpenCMO console route for projects, approvals, reports, and operator workflows." />',
            ),
            (
                r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>',
                f'<meta property="og:url" content="{canonical_url}" />',
            ),
            (
                r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>',
                '<meta name="twitter:title" content="OpenCMO Console | Private growth console" />',
            ),
            (
                r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>',
                '<meta name="twitter:description" content="Private OpenCMO console route for projects, approvals, reports, and operator workflows." />',
            ),
        ]

        rendered = _replace_metadata(rendered, replacements)
        rendered = re.sub(
            r'<link\s+rel="canonical"\s+href="[^"]*"\s*/?>',
            f'<link rel="canonical" href="{canonical_url}" />',
            rendered,
            count=1,
            flags=re.IGNORECASE,
        )
        return _replace_static_site_copy(rendered, _APP_STATIC_SITE_COPY)

    service_page = _SERVICE_PAGE_METADATA_BY_PATH.get(normalized)
    if service_page:
        title = _localized_service_value(service_page, "title", locale_key)
        description = _localized_service_value(service_page, "description", locale_key)
        canonical_url = _public_url(f"/{normalized}", route_locale)
        replacements = [
            (r"<title>.*?</title>", f"<title>{title}</title>"),
            (r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{description}" />'),
            (r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>', f'<meta property="og:title" content="{title}" />'),
            (r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>', f'<meta property="og:description" content="{description}" />'),
            (r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>', f'<meta property="og:url" content="{canonical_url}" />'),
            (r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:title" content="{title}" />'),
            (r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:description" content="{description}" />'),
            (
                r'<script\s+type="application/ld\+json">.*?</script>',
                f'<script type="application/ld+json">{_build_service_json_ld(normalized, service_page, route_locale)}</script>',
            ),
        ]
        rendered = _replace_metadata(rendered, replacements)
        rendered = _replace_canonical_and_alternates(rendered, canonical_url, f"/{normalized}")
        return _replace_static_site_copy(rendered, _render_service_static_site_copy(normalized, service_page, route_locale))

    if normalized.startswith("blog/"):
        slug = normalized.split("/", 1)[1]
        article = _BLOG_ARTICLE_METADATA_BY_SLUG.get(slug)
        if not article:
            return rendered

        article_title = _localized_article_value(article, "title", locale_key)
        article_summary = _localized_article_value(article, "summary", locale_key)
        article_url = _public_url(str(article["path"]), route_locale)
        article_json_ld = _build_blog_article_json_ld(article, route_locale)
        replacements = [
            (
                r"<title>.*?</title>",
                f"<title>{article_title} | OpenCMO Blog</title>",
            ),
            (
                r'<meta\s+name="description"\s+content="[^"]*"\s*/?>',
                f'<meta name="description" content="{article_summary}" />',
            ),
            (
                r'<meta\s+property="og:type"\s+content="[^"]*"\s*/?>',
                '<meta property="og:type" content="article" />',
            ),
            (
                r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>',
                f'<meta property="og:title" content="{article_title} | OpenCMO Blog" />',
            ),
            (
                r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>',
                f'<meta property="og:description" content="{article_summary}" />',
            ),
            (
                r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>',
                f'<meta property="og:url" content="{article_url}" />',
            ),
            (
                r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>',
                f'<meta name="twitter:title" content="{article_title} | OpenCMO Blog" />',
            ),
            (
                r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>',
                f'<meta name="twitter:description" content="{article_summary}" />',
            ),
            (
                r'<script\s+type="application/ld\+json">.*?</script>',
                f'<script type="application/ld+json">{article_json_ld}</script>',
            ),
        ]

        rendered = _replace_metadata(rendered, replacements)
        rendered = _replace_canonical_and_alternates(rendered, article_url, str(article["path"]))
        return _replace_static_site_copy(rendered, _render_blog_article_static_site_copy(article, route_locale))

    if normalized == "":
        title = (
            "aidCMO — OpenCMO Open-Source SEO & GEO Growth Console"
            if locale_key == "en"
            else "aidCMO — OpenCMO 开源 SEO 与 GEO AI 搜索增长控制台"
        )
        description = (
            "OpenCMO is an Apache 2.0 open-source vertical SEO + GEO growth console with instant free trial: "
            "audit technical SEO, SERP rankings, and brand citations across Doubao, DeepSeek, Qwen, Kimi, "
            "ChatGPT, Google Gemini, Claude, and Perplexity."
            if locale_key == "en"
            else "OpenCMO 是免邀请码免费试用且 Apache 2.0 开源的垂直 SEO + GEO 增长控制台：输入一个 URL，同步诊断技术 SEO、SERP 排名，以及豆包、DeepSeek、通义千问、Kimi 和 ChatGPT、谷歌 Gemini、Claude、Perplexity 8 大 AI 引擎的品牌引用份额。"
        )
        canonical_url = _public_url("/", route_locale)
        replacements = [
            (r"<title>.*?</title>", f"<title>{title}</title>"),
            (r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{description}" />'),
            (r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>', f'<meta property="og:title" content="{title}" />'),
            (r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>', f'<meta property="og:description" content="{description}" />'),
            (r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>', f'<meta property="og:url" content="{canonical_url}" />'),
            (r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:title" content="{title}" />'),
            (r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:description" content="{description}" />'),
            (r'<script\s+type="application/ld\+json">.*?</script>', f'<script type="application/ld+json">{_build_home_json_ld(route_locale)}</script>'),
        ]
        rendered = _replace_metadata(rendered, replacements)
        rendered = _replace_canonical_and_alternates(rendered, canonical_url, "/")
        return _replace_static_site_copy(rendered, _HOME_STATIC_SITE_COPY_BY_LOCALE[locale_key])

    if normalized == "blog":
        title = (
            "OpenCMO Blog | CMO, Product Marketing, GTM, and AI CMO Field Guide"
            if locale_key == "en"
            else "OpenCMO Blog | CMO、产品营销、GTM 与 AI CMO 公开说明"
        )
        description = (
            "Read the public OpenCMO field guide on CMO work, product marketing, GTM strategy, brand positioning, demand generation, AI CMO workflows, and crawler-readable public surfaces."
            if locale_key == "en"
            else "阅读 OpenCMO 的公开文章，了解 CMO、产品营销、GTM、品牌定位、需求生成、AI CMO 工作方式，以及站点机器可读性。"
        )
        canonical_url = _public_url("/blog", route_locale)
        replacements = [
            (r"<title>.*?</title>", f"<title>{title}</title>"),
            (r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{description}" />'),
            (r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>', f'<meta property="og:title" content="{title}" />'),
            (r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>', f'<meta property="og:description" content="{description}" />'),
            (r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>', f'<meta property="og:url" content="{canonical_url}" />'),
            (r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:title" content="{title}" />'),
            (r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:description" content="{description}" />'),
            (r'<script\s+type="application/ld\+json">.*?</script>', f'<script type="application/ld+json">{_build_blog_json_ld(route_locale)}</script>'),
        ]
        rendered = _replace_metadata(rendered, replacements)
        rendered = _replace_canonical_and_alternates(rendered, canonical_url, "/blog")
        return _replace_static_site_copy(rendered, _BLOG_STATIC_SITE_COPY_BY_LOCALE[locale_key])

    if normalized == "sample-audit":
        title = (
            "OpenCMO Sample Audit | Public walkthrough of a visibility operating report"
            if locale_key == "en"
            else "示例审计 | OpenCMO"
        )
        description = (
            "See a public OpenCMO sample audit covering SEO, AI visibility, community signals, competitors, and the next actions an operator would ship."
            if locale_key == "en"
            else "查看一份 OpenCMO 种子示例审计，包含 SEO 问题、AI 搜索缺口、竞品语境、社区机会和下一步行动。"
        )
        keywords = (
            "OpenCMO, sample audit, SEO audit, AI search visibility, community signals, open-source growth tools"
            if locale_key == "en"
            else "OpenCMO, 示例审计, SEO 问题, AI 搜索缺口, 竞品语境, 社区机会, 开源增长工具"
        )
        canonical_url = _public_url("/sample-audit", route_locale)
        replacements = [
            (r"<title>.*?</title>", f"<title>{title}</title>"),
            (r'<meta\s+name="description"\s+content="[^"]*"\s*/?>', f'<meta name="description" content="{description}" />'),
            (r'<meta\s+name="keywords"\s+content="[^"]*"\s*/?>', f'<meta name="keywords" content="{keywords}" />'),
            (r'<meta\s+property="og:title"\s+content="[^"]*"\s*/?>', f'<meta property="og:title" content="{title}" />'),
            (r'<meta\s+property="og:description"\s+content="[^"]*"\s*/?>', f'<meta property="og:description" content="{description}" />'),
            (r'<meta\s+property="og:url"\s+content="[^"]*"\s*/?>', f'<meta property="og:url" content="{canonical_url}" />'),
            (r'<meta\s+name="twitter:title"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:title" content="{title}" />'),
            (r'<meta\s+name="twitter:description"\s+content="[^"]*"\s*/?>', f'<meta name="twitter:description" content="{description}" />'),
            (r'<script\s+type="application/ld\+json">.*?</script>', f'<script type="application/ld+json">{_build_sample_audit_json_ld(route_locale)}</script>'),
        ]
        rendered = _replace_metadata(rendered, replacements)
        rendered = _replace_canonical_and_alternates(rendered, canonical_url, "/sample-audit")
        return _replace_static_site_copy(rendered, _SAMPLE_AUDIT_STATIC_SITE_COPY_BY_LOCALE[locale_key])

    return rendered


# ---------------------------------------------------------------------------
# Lifecycle hooks
# ---------------------------------------------------------------------------


@app.on_event("startup")
async def _startup_fix_stale_expansions():
    """Mark any stale 'running' expansions as interrupted (from previous process)."""
    await storage.ensure_db()
    try:
        fixed = await storage.fix_stale_expansions(timeout_seconds=60)
        if fixed:
            logger.info("Fixed %d stale expansion(s) on startup", fixed)
    except Exception:
        pass  # table may not exist yet on first run

    # Load DB-stored API settings into os.environ so background workers can read them.
    from opencmo.config import apply_runtime_settings, configure_agent_tracing
    await apply_runtime_settings()
    logger.info("Runtime settings loaded from DB into environment")
    tracing_disabled = configure_agent_tracing()
    logger.info("Agents tracing %s", "disabled for custom provider" if tracing_disabled else "enabled")


@app.on_event("startup")
async def _startup_runtime_services():
    """Start optional runtime services after DB bootstrap."""
    from opencmo import scheduler
    from opencmo.background.executors import (
        run_blog_generation_executor,
        run_github_enrich_executor,
        run_graph_expansion_executor,
        run_report_executor,
        run_scan_executor,
    )
    from opencmo.background.worker import get_background_worker

    worker = get_background_worker()
    worker.register_executor("scan", run_scan_executor)
    worker.register_executor("report", run_report_executor)
    worker.register_executor("graph_expansion", run_graph_expansion_executor)
    worker.register_executor("github_enrich", run_github_enrich_executor)
    worker.register_executor("blog_generation", run_blog_generation_executor)
    from opencmo.rag.ingestion import run_knowledge_executor
    worker.register_executor("knowledge", run_knowledge_executor)
    await worker.start()

    if not scheduler.is_scheduler_enabled():
        logger.info("Scheduler disabled by OPENCMO_ENABLE_SCHEDULER; timed monitors will remain inactive.")
        return

    if not scheduler.is_scheduler_available():
        logger.info("APScheduler not installed; scheduled monitors will remain inactive.")
        return

    loaded_jobs = await scheduler.load_jobs_from_db()
    scheduler.start_scheduler()
    logger.info("Scheduler started with %d enabled monitor job(s)", loaded_jobs)


@app.on_event("shutdown")
async def _shutdown_runtime_services():
    """Stop optional runtime services cleanly."""
    from opencmo import scheduler
    from opencmo.background.worker import get_background_worker

    await get_background_worker().stop()
    from opencmo.rag.providers import close_clients
    await close_clients()
    scheduler.stop_scheduler()
    logger.info("Scheduler stopped")


# ---------------------------------------------------------------------------
# BYOK middleware — per-user API key isolation
# ---------------------------------------------------------------------------

# Keys that can be injected from the X-User-Keys header
_INJECTABLE_KEYS = frozenset({
    "OPENAI_API_KEY", "OPENAI_BASE_URL", "OPENCMO_MODEL_DEFAULT",
    "TAVILY_API_KEY", "ANTHROPIC_API_KEY", "GOOGLE_AI_API_KEY",
    "PAGESPEED_API_KEY", "GOOGLE_GSC_CREDENTIALS", "GOOGLE_GSC_SITE_URL",
    "MOONSHOT_API_KEY", "DASHSCOPE_API_KEY", "DEEPSEEK_API_KEY",
    "ZHIPU_API_KEY", "DOUBAO_API_KEY", "CLORO_API_KEY", "GITHUB_TOKEN",
})


@app.middleware("http")
async def canonical_host_middleware(request: Request, call_next):
    """Redirect production traffic to the canonical public host."""
    host_header = request.headers.get("host", "")
    incoming_host = host_header.split(":", 1)[0].lower()
    redirect_host = _CANONICAL_HOST_REDIRECTS.get(incoming_host)
    if redirect_host:
        forwarded_proto = request.headers.get("x-forwarded-proto", "https")
        scheme = forwarded_proto.split(",", 1)[0].strip() or request.url.scheme
        target_url = request.url.replace(scheme=scheme, netloc=redirect_host)
        return RedirectResponse(str(target_url), status_code=308)
    return await call_next(request)


@app.middleware("http")
async def session_context_middleware(request: Request, call_next):
    """Attach cookie session context and enforce account ownership for project APIs."""
    await attach_request_context(request)

    csrf = csrf_rejection(request)
    if csrf is not None:
        return csrf

    path = request.url.path
    has_session = bool(getattr(request.state, "current_user", None))
    has_legacy_bearer = request_has_valid_bearer(request)

    if is_session_auth_enforced() and requires_session_auth(path) and not has_session and not has_legacy_bearer:
        return JSONResponse({"error": "Unauthorized", "error_code": "auth_required"}, status_code=401)

    project_rejection = await reject_cross_account_project(request)
    if project_rejection is not None:
        return project_rejection

    # Bind the active account to the LLM ContextVars so per-account settings
    # (Reddit/Twitter/SMTP credentials, etc.) flow through downstream tools.
    # When no session is attached (dev mode, bearer-only auth) we fall back to
    # the admin account so tools still see system credentials.
    from opencmo import llm, storage

    account = getattr(request.state, "current_account", None)
    account_id: int | None = None
    if account and account.get("id"):
        account_id = int(account["id"])
    else:
        try:
            account_id = await storage.get_admin_account_id()
        except Exception:
            account_id = None

    if account_id:
        try:
            settings_snapshot = await storage.list_account_settings(account_id)
        except Exception:
            settings_snapshot = {}
        acct_token = llm.set_current_account_id(account_id)
        snap_token = llm.set_current_account_settings(settings_snapshot)
        try:
            return await call_next(request)
        finally:
            llm.reset_current_account_settings(snap_token)
            llm.reset_current_account_id(acct_token)

    return await call_next(request)


@app.middleware("http")
async def workspace_auth_middleware(request: Request, call_next):
    """Protect workspace APIs when OPENCMO_WEB_TOKEN is configured."""
    if request.method == "OPTIONS" or not requires_workspace_auth(request.url.path, request.method):
        return await call_next(request)
    if request_has_valid_bearer(request):
        return await call_next(request)
    return JSONResponse(
        {"error": "Unauthorized", "error_code": "auth_required"},
        status_code=401,
        headers={"WWW-Authenticate": "Bearer"},
    )


@app.middleware("http")
async def byok_middleware(request: Request, call_next):
    """Read per-user API keys from X-User-Keys header and inject via ContextVar.

    Uses ContextVar instead of os.environ for per-request key isolation,
    preventing race conditions where concurrent requests could overwrite
    each other's API keys.
    """
    raw = request.headers.get("X-User-Keys")
    if not raw:
        return await call_next(request)

    import base64
    import json as _json

    try:
        decoded = base64.b64decode(raw).decode()
        user_keys: dict = _json.loads(decoded)
    except Exception:
        return await call_next(request)

    # Filter to allowed keys only
    filtered: dict[str, str] = {}
    for key, value in user_keys.items():
        if key not in _INJECTABLE_KEYS or not isinstance(value, str) or not value.strip():
            continue
        if key == "OPENAI_BASE_URL":
            try:
                filtered[key] = normalize_external_https_url(value, field_name=key)
            except ValueError:
                continue
        else:
            filtered[key] = value.strip()
    if not filtered:
        return await call_next(request)

    # Inject into ContextVar (Task-local, no race condition)
    from opencmo import llm
    token = llm.set_request_keys(filtered)
    try:
        response = await call_next(request)
    finally:
        llm.reset_request_keys(token)

    return response


@app.get("/api/v1/health")
async def api_v1_health():
    from opencmo import scheduler

    return JSONResponse({
        "ok": True,
        "scheduler": scheduler.scheduler_status(),
    })


class _AuthSignupRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=254)
    password: str = Field(..., min_length=8, max_length=4096)
    name: str = Field("", max_length=120)
    locale: str = Field("en", max_length=8)


class _AuthLoginRequest(BaseModel):
    email: str | None = Field(None, min_length=5, max_length=254)
    password: str | None = Field(None, min_length=1, max_length=4096)
    token: str | None = Field(None, min_length=1, max_length=4096)


class _AuthVerifyEmailRequest(BaseModel):
    user_id: int = Field(..., ge=1)
    code: str = Field(..., min_length=6, max_length=12)


class _AuthResendCodeRequest(BaseModel):
    user_id: int = Field(..., ge=1)
    locale: str = Field("en", max_length=8)


def _env_positive_int(name: str, default: int) -> int:
    try:
        return max(0, int(os.environ.get(name, str(default))))
    except ValueError:
        return default


def _email_verification_enabled() -> bool:
    return os.environ.get("OPENCMO_EMAIL_VERIFICATION_ENABLED", "").strip().lower() in {"1", "true", "yes", "on"}


def _request_ip(request: Request) -> str:
    forwarded_for = request.headers.get("x-forwarded-for", "")
    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()
    return request.client.host if request.client else "unknown"


def _auth_rate_limit_rejection(request: Request, scope: Literal["signup", "login"], identity: str = "") -> JSONResponse | None:
    window = _env_positive_int("OPENCMO_AUTH_RATE_WINDOW_SECONDS", 300)
    limit = _env_positive_int(
        "OPENCMO_SIGNUP_RATE_LIMIT" if scope == "signup" else "OPENCMO_LOGIN_RATE_LIMIT",
        5 if scope == "signup" else 10,
    )
    if window <= 0 or limit <= 0:
        return None

    now = time.monotonic()
    cutoff = now - window
    keys = [f"{scope}:ip:{_request_ip(request)}"]
    normalized_identity = identity.strip().lower()
    if normalized_identity:
        keys.append(f"{scope}:identity:{normalized_identity}")

    for key in keys:
        _AUTH_RATE_BUCKETS[key] = [ts for ts in _AUTH_RATE_BUCKETS.get(key, []) if ts >= cutoff]
        if len(_AUTH_RATE_BUCKETS[key]) >= limit:
            return JSONResponse(
                {"ok": False, "error": "rate_limited"},
                status_code=429,
                headers={"Retry-After": str(window)},
            )

    for key in keys:
        _AUTH_RATE_BUCKETS.setdefault(key, []).append(now)
    return None


def _cookie_secure(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "")
    scheme = forwarded_proto.split(",", 1)[0].strip() or request.url.scheme
    return scheme == "https"


def _auth_response_payload(user: dict, account: dict, usage: dict) -> dict:
    return {
        "ok": True,
        "authenticated": True,
        "user": user,
        "account": account,
        "is_admin": user.get("role") == "admin",
        "usage": usage,
    }


async def _json_with_session(request: Request, user: dict, account: dict, status_code: int = 200) -> JSONResponse:
    token, expires_at = await storage.create_session(user["id"])
    usage = await storage.get_usage_status(account["id"])
    response = JSONResponse(_auth_response_payload(user, account, usage), status_code=status_code)
    response.set_cookie(
        storage.SESSION_COOKIE_NAME,
        token,
        max_age=60 * 60 * 24 * 30,
        expires=expires_at,
        httponly=True,
        secure=_cookie_secure(request),
        samesite="lax",
    )
    return response


@app.post("/api/v1/auth/signup")
async def api_v1_auth_signup(payload: _AuthSignupRequest, request: Request):
    limited = _auth_rate_limit_rejection(request, "signup", payload.email)
    if limited is not None:
        return limited
    mode = storage.get_signup_mode()
    if mode == "closed":
        return JSONResponse({"ok": False, "error": "signup_closed"}, status_code=403)
    if mode == "invite":
        return JSONResponse({"ok": False, "error": "invite_required"}, status_code=403)
    try:
        user, account = await storage.create_user_with_account(payload.email, payload.password, payload.name)
    except ValueError as exc:
        status_code = 409 if str(exc) == "email_exists" else 400
        return JSONResponse({"ok": False, "error": str(exc)}, status_code=status_code)

    if not _email_verification_enabled():
        await storage.mark_user_verified(user["id"])
        refreshed = await storage.get_user_by_id(user["id"]) or user
        return await _json_with_session(request, refreshed, account, status_code=201)

    # Issue a verification code and email it. The session cookie is not set
    # until the user confirms the code via /api/v1/auth/verify-email.
    code = await storage.create_verification_code(user["id"], purpose="signup")
    send_result = await _send_verification_email(user["email"], code, payload.locale)
    return JSONResponse(
        {
            "ok": True,
            "needs_verification": True,
            "user_id": user["id"],
            "email": user["email"],
            "dev_mode": bool(send_result.get("dev_mode")),
        },
        status_code=201,
    )


@app.post("/api/v1/auth/login")
async def api_v1_auth_login(payload: _AuthLoginRequest, request: Request):
    if payload.token and not payload.email:
        if validate_web_token(payload.token):
            return JSONResponse({"ok": True})
        return JSONResponse({"ok": False, "error": "invalid_token"}, status_code=401)

    if not payload.email or not payload.password:
        return JSONResponse({"ok": False, "error": "email_password_required"}, status_code=400)
    limited = _auth_rate_limit_rejection(request, "login", payload.email)
    if limited is not None:
        return limited
    authenticated = await storage.authenticate_user(payload.email, payload.password)
    if authenticated is None:
        return JSONResponse({"ok": False, "error": "invalid_credentials"}, status_code=401)
    user, account = authenticated
    if not await storage.is_user_verified(user["id"]):
        if not _email_verification_enabled():
            await storage.mark_user_verified(user["id"])
            user = await storage.get_user_by_id(user["id"]) or user
            return await _json_with_session(request, user, account)
        return JSONResponse(
            {
                "ok": False,
                "error": "email_not_verified",
                "user_id": user["id"],
                "email": user["email"],
            },
            status_code=403,
        )
    return await _json_with_session(request, user, account)


async def _send_verification_email(email: str, code: str, locale: str) -> dict:
    """Wrapper that swallows errors so signup/resend can always respond fast."""
    from opencmo.tools.email_verification import send_verification_code

    try:
        return await send_verification_code(email, code, locale)
    except Exception as exc:  # pragma: no cover - defensive: SMTP libs throw
        logger.exception("verification email send failed for %s: %s", email, exc)
        return {"ok": False, "error": str(exc)}


@app.post("/api/v1/auth/verify-email")
async def api_v1_auth_verify_email(payload: _AuthVerifyEmailRequest, request: Request):
    user = await storage.get_user_by_id(payload.user_id)
    if user is None:
        return JSONResponse({"ok": False, "error": "user_not_found"}, status_code=404)

    if await storage.is_user_verified(payload.user_id):
        return JSONResponse({"ok": False, "error": "already_verified"}, status_code=400)

    result = await storage.consume_verification_code(payload.user_id, payload.code, purpose="signup")
    if not result.get("ok"):
        error = result.get("error", "code_invalid")
        status_code = 429 if error == "code_locked" else 400
        return JSONResponse(
            {
                "ok": False,
                "error": error,
                "remaining_attempts": int(result.get("remaining_attempts", 0)),
            },
            status_code=status_code,
        )

    await storage.mark_user_verified(payload.user_id)
    refreshed = await storage.get_user_by_id(payload.user_id)
    account = await storage.get_user_account(payload.user_id)
    if refreshed is None or account is None:
        return JSONResponse({"ok": False, "error": "account_unavailable"}, status_code=500)
    return await _json_with_session(request, refreshed, account)


@app.post("/api/v1/auth/resend-code")
async def api_v1_auth_resend_code(payload: _AuthResendCodeRequest, request: Request):
    user = await storage.get_user_by_id(payload.user_id)
    if user is None:
        return JSONResponse({"ok": False, "error": "user_not_found"}, status_code=404)
    if await storage.is_user_verified(payload.user_id):
        return JSONResponse({"ok": False, "error": "already_verified"}, status_code=400)

    # 60s cooldown between sends.
    last_sent = await storage.last_verification_send_at(payload.user_id, "signup")
    cooldown = storage.DEFAULT_RESEND_COOLDOWN_SECONDS
    if last_sent is not None:
        from datetime import datetime, timezone

        elapsed = (datetime.now(timezone.utc) - last_sent).total_seconds()
        if elapsed < cooldown:
            retry_after = max(1, int(cooldown - elapsed))
            return JSONResponse(
                {"ok": False, "error": "resend_cooldown", "retry_after_seconds": retry_after},
                status_code=429,
                headers={"Retry-After": str(retry_after)},
            )

    # Hourly send cap.
    recent = await storage.recent_verification_send_count(payload.user_id, "signup", within_seconds=3600)
    if recent >= storage.DEFAULT_HOURLY_SEND_LIMIT:
        return JSONResponse(
            {"ok": False, "error": "hourly_limit_reached", "retry_after_seconds": 3600},
            status_code=429,
            headers={"Retry-After": "3600"},
        )

    code = await storage.create_verification_code(payload.user_id, purpose="signup")
    send_result = await _send_verification_email(user["email"], code, payload.locale)
    return JSONResponse(
        {
            "ok": True,
            "dev_mode": bool(send_result.get("dev_mode")),
        }
    )


@app.post("/api/v1/auth/logout")
async def api_v1_auth_logout(request: Request):
    await storage.delete_session(request.cookies.get(storage.SESSION_COOKIE_NAME, ""))
    response = JSONResponse({"ok": True})
    response.delete_cookie(storage.SESSION_COOKIE_NAME)
    return response


@app.get("/api/v1/auth/me")
async def api_v1_auth_me(request: Request):
    user = getattr(request.state, "current_user", None)
    account = getattr(request.state, "current_account", None)
    if not user or not account:
        return JSONResponse({"authenticated": False}, status_code=200)
    usage = await storage.get_usage_status(account["id"])
    return JSONResponse(_auth_response_payload(user, account, usage))


@app.get("/api/v1/account/usage")
async def api_v1_account_usage(request: Request):
    account_id = await get_request_account_id(request)
    return JSONResponse(await storage.get_usage_status(account_id))


def _admin_allowed(request: Request) -> bool:
    return is_admin_request(request) or request_has_valid_bearer(request)


@app.get("/api/v1/admin/summary")
async def api_v1_admin_summary(request: Request):
    if not _admin_allowed(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    return JSONResponse(await storage.get_admin_summary())


@app.post("/api/v1/admin/accounts/{account_id}/disable")
async def api_v1_admin_disable_account(account_id: int, request: Request):
    if not _admin_allowed(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    ok = await storage.set_account_status(account_id, "disabled")
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


@app.post("/api/v1/admin/accounts/{account_id}/enable")
async def api_v1_admin_enable_account(account_id: int, request: Request):
    if not _admin_allowed(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    ok = await storage.set_account_status(account_id, "active")
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


class _ExtendTrialRequest(BaseModel):
    days: int = Field(..., ge=1, le=365)


@app.post("/api/v1/admin/accounts/{account_id}/extend-trial")
async def api_v1_admin_extend_trial(account_id: int, payload: _ExtendTrialRequest, request: Request):
    if not _admin_allowed(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    ok = await storage.extend_account_trial(account_id, payload.days)
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


class _QuotaRequest(BaseModel):
    max_projects: int | None = Field(None, ge=0)
    daily_scan_limit: int | None = Field(None, ge=0)
    monthly_report_limit: int | None = Field(None, ge=0)


@app.post("/api/v1/admin/accounts/{account_id}/quota")
async def api_v1_admin_update_quota(account_id: int, payload: _QuotaRequest, request: Request):
    if not _admin_allowed(request):
        return JSONResponse({"error": "Forbidden"}, status_code=403)
    ok = await storage.update_account_quota(
        account_id,
        max_projects=payload.max_projects,
        daily_scan_limit=payload.daily_scan_limit,
        monthly_report_limit=payload.monthly_report_limit,
    )
    return JSONResponse({"ok": ok}, status_code=200 if ok else 404)


@app.get("/api/v1/auth/legacy-token-check")
async def api_v1_auth_legacy_token_check(request: Request):
    if request_has_valid_bearer(request):
        return JSONResponse({"ok": True})
    return JSONResponse({"ok": False, "error": "invalid_token"}, status_code=401)


# ---------------------------------------------------------------------------
# Include domain routers
# ---------------------------------------------------------------------------

from opencmo.web.routers.ai_models import router as ai_models_router
from opencmo.web.routers.approvals import router as approvals_router
from opencmo.web.routers.blog_gen import router as blog_gen_router
from opencmo.web.routers.brand_kit import router as brand_kit_router
from opencmo.web.routers.campaigns import router as campaigns_router
from opencmo.web.routers.chat import router as chat_router
from opencmo.web.routers.events import router as events_router
from opencmo.web.routers.github import router as github_router
from opencmo.web.routers.graph import router as graph_router
from opencmo.web.routers.insights import router as insights_router
from opencmo.web.routers.keywords import router as keywords_router
from opencmo.web.routers.knowledge import router as knowledge_router
from opencmo.web.routers.legacy import router as legacy_router
from opencmo.web.routers.monitors import router as monitors_router
from opencmo.web.routers.performance import router as performance_router
from opencmo.web.routers.projects import router as projects_router
from opencmo.web.routers.quick_actions import router as quick_actions_router
from opencmo.web.routers.report import router as report_router
from opencmo.web.routers.settings import router as settings_router
from opencmo.web.routers.site import router as site_router
from opencmo.web.routers.tasks import router as tasks_router
from opencmo.web.routers.x_growth import router as x_growth_router

app.include_router(legacy_router, prefix="/legacy")
app.include_router(projects_router)
app.include_router(graph_router)
app.include_router(insights_router)
app.include_router(keywords_router)
app.include_router(monitors_router)
app.include_router(campaigns_router)
app.include_router(approvals_router)
app.include_router(tasks_router)
app.include_router(chat_router)
app.include_router(settings_router)
app.include_router(site_router)
app.include_router(report_router)
app.include_router(events_router)
app.include_router(brand_kit_router)
app.include_router(performance_router)
app.include_router(quick_actions_router)
app.include_router(github_router)
app.include_router(blog_gen_router)
app.include_router(ai_models_router)
app.include_router(knowledge_router)
app.include_router(x_growth_router)
from opencmo.rag.middleware import KnowledgeBodyLimitMiddleware

app.add_middleware(KnowledgeBodyLimitMiddleware)


# ---------------------------------------------------------------------------
# Public marketing endpoints — registered inline (no router) since they're
# small, public, and tightly coupled to the marketing site copy. Keep these
# BEFORE the SPA catch-all below or they'll be swallowed.
# ---------------------------------------------------------------------------


class _WaitlistSubmit(BaseModel):
    """Hosted-version waitlist signup payload."""
    email: str = Field(..., min_length=5, max_length=254)
    source: _Optional[Literal["home_inline", "hosted_page"]] = None


@app.post("/api/v1/waitlist")
async def api_v1_waitlist(payload: _WaitlistSubmit):
    if not storage.is_valid_email(payload.email):
        return JSONResponse({"ok": False, "error": "invalid_email"}, status_code=400)
    accepted = await storage.add_to_waitlist(payload.email, source=payload.source or "")
    if not accepted:
        return JSONResponse({"ok": False, "error": "rejected"}, status_code=400)
    return JSONResponse({"ok": True})


@app.get("/api/v1/github-stats")
async def api_v1_github_stats():
    from opencmo.web.github_stats import get_github_stats
    return JSONResponse(await get_github_stats())


# ---------------------------------------------------------------------------
# Legacy → new positioning 301 redirects (locale-preserving, GET + HEAD)
# Keep at least 6 months for inbound links from blogs/SERPs.
# ---------------------------------------------------------------------------

_REDIRECTS_301 = {
    "b2b-leads":   "/services",
    "sample-data": "/services",
    "data-policy": "/",
    "seo-geo":     "/services",
}


def _make_redirect(target: str):
    """Factory captures `target` in closure — no late-binding bug."""
    async def _redirect(request: Request) -> RedirectResponse:  # noqa: ARG001
        return RedirectResponse(url=target, status_code=301)
    return _redirect


def _build_redirect_target(prefix: str, new: str) -> str:
    """Preserve the locale prefix on redirect targets.

    Examples:
      ("",     "/services") -> "/services"
      ("en/",  "/services") -> "/en/services"
      ("zh/",  "/")          -> "/zh"
      ("",     "/")          -> "/"
    """
    locale = prefix.rstrip("/")  # "" | "en" | "zh"
    if new == "/":
        return f"/{locale}" if locale else "/"
    return f"/{locale}{new}" if locale else new


for _old, _new in _REDIRECTS_301.items():
    for _prefix in ("", "en/", "zh/"):
        _path = f"/{_prefix}{_old}"
        _target = _build_redirect_target(_prefix, _new)
        app.add_api_route(
            _path,
            _make_redirect(_target),
            methods=["GET", "HEAD"],
        )


async def _redirect_workspace_to_console(request: Request) -> RedirectResponse:
    query = f"?{request.url.query}" if request.url.query else ""
    return RedirectResponse(url=f"/console{query}", status_code=301)


app.add_api_route("/workspace", _redirect_workspace_to_console, methods=["GET", "HEAD"])


# ---------------------------------------------------------------------------
# SPA mount — /app/ serves React frontend
# ---------------------------------------------------------------------------


@app.get("/")
@app.head("/")
@app.get("/{full_path:path}")
@app.head("/{full_path:path}")
async def spa_catchall(request: Request, full_path: str = ""):
    spa_root = _SPA_DIR.resolve()
    index = spa_root / "index.html"
    if not index.exists():
        return HTMLResponse(
            "<h1>Frontend not built</h1><p>Run <code>cd frontend && npm run build</code> to build the SPA.</p>",
            status_code=404,
        )
    # Serve static assets from dist
    if full_path and not full_path.startswith("index.html"):
        asset = (spa_root / full_path).resolve()
        if spa_root in asset.parents and asset.exists() and asset.is_file():
            import mimetypes
            ct = mimetypes.guess_type(str(asset))[0] or "application/octet-stream"
            # Vite emits content-hashed files under assets/ — cache them
            # forever. Other files (logo, contact-qr, etc.) can be swapped in
            # place, so keep them revalidated.
            cache_control = (
                "public, max-age=31536000, immutable"
                if full_path.startswith("assets/")
                else "no-cache"
            )
            return StreamingResponse(
                open(asset, "rb"),
                media_type=ct,
                headers={"Cache-Control": cache_control},
            )

    new_visitor_id: str | None = None
    try:
        await storage.increment_site_counter("total_visits")
        if not request.cookies.get("opencmo_visitor_id"):
            new_visitor_id = uuid.uuid4().hex
            await storage.increment_site_counter("unique_visitors")
    except Exception:
        logger.exception("Failed to record site visit counters")

    rendered_html = _apply_public_route_metadata(index.read_text(encoding='utf-8'), full_path)

    # SPA fallback — always return index.html
    response = HTMLResponse(rendered_html)
    # The shell references content-hashed assets that change every build, so it
    # must be revalidated to avoid serving a stale shell (blank page) post-deploy.
    response.headers["Cache-Control"] = "no-cache"
    if _is_app_surface(full_path):
        response.headers["X-Robots-Tag"] = "noindex, nofollow, noarchive, nosnippet"
    if new_visitor_id:
        response.set_cookie(
            "opencmo_visitor_id",
            new_visitor_id,
            max_age=60 * 60 * 24 * 365,
            httponly=True,
            samesite="lax",
            secure=request.url.scheme == "https",
        )
    return response


# ---------------------------------------------------------------------------
# Server entry point
# ---------------------------------------------------------------------------


def run_server(port: int = 8080):
    import uvicorn

    load_dotenv()
    host = os.environ.get("OPENCMO_WEB_HOST", "127.0.0.1")
    uvicorn.run(app, host=host, port=port)
