import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Copy,
  ExternalLink,
  FileSearch,
  Flame,
  Github,
  Layers,
  Minus,
  Search,
  ShieldCheck,
  Sparkles,
  Terminal,
  X,
} from "lucide-react";
import { Link, useNavigate } from "react-router";
import { SiteFooter } from "../components/layout/SiteFooter";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SectionReveal } from "../components/marketing/SectionReveal";
import { BuiltInOpen } from "../components/marketing/BuiltInOpen";
import { HeroInteractiveDemo } from "../components/marketing/HeroInteractiveDemo";
import { useAuth } from "../components/auth/useAuth";
import {
  PUBLIC_HOME_NAV,
  getContactPath,
  getSampleAuditPath,
} from "../content/marketing";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import { useI18n } from "../i18n";
import { normalizeWebsiteUrl } from "../utils/url";

const GITHUB_REPO_URL = "https://github.com/Lling0000/OpenCMO";
const CONTACT_EMAIL = "867762462f@gmail.com";

const QUICKSTART_CMD = `git clone https://github.com/Lling0000/OpenCMO.git
cd OpenCMO && pip install -e ".[all]"
opencmo-web  # 打开本地 SEO + GEO 增长控制台`;

const QUICKSTART_CMD_EN = `git clone https://github.com/Lling0000/OpenCMO.git
cd OpenCMO && pip install -e ".[all]"
opencmo-web  # Launch your local SEO + GEO console`;

interface CompareRow {
  labelZh: string;
  labelEn: string;
  opencmoZh: string;
  opencmoEn: string;
  geoSaasZh: string;
  geoSaasEn: string;
  geoSaasState: "yes" | "partial" | "no";
  seoToolsZh: string;
  seoToolsEn: string;
  seoToolsState: "yes" | "partial" | "no";
}

const COMPARE_ROWS: CompareRow[] = [
  {
    labelZh: "技术 SEO + SERP 排名追踪",
    labelEn: "Technical SEO & SERP Tracking",
    opencmoZh: "内置（CWV + #4–#20 突破区）",
    opencmoEn: "Built-in (CWV + Strike Zone)",
    geoSaasZh: "多数缺失或仅基础检查",
    geoSaasEn: "Limited or missing",
    geoSaasState: "partial",
    seoToolsZh: "强项",
    seoToolsEn: "Strong",
    seoToolsState: "yes",
  },
  {
    labelZh: "多引擎 GEO 可见度 & AI SoV",
    labelEn: "Multi-Engine GEO & AI SoV",
    opencmoZh: "国内 + 海外 8 大引擎（豆包/DeepSeek/千问/Kimi + ChatGPT/Gemini/Claude/Perplexity）",
    opencmoEn: "8 China + Global Engines (Doubao, DeepSeek, Qwen, Kimi, ChatGPT, Gemini, Claude, Perplexity)",
    geoSaasZh: "仅侧重海外英文引擎",
    geoSaasEn: "Mostly US/EN engines only",
    geoSaasState: "partial",
    seoToolsZh: "附加插件，颗粒度浅",
    seoToolsEn: "Add-on, shallow visibility",
    seoToolsState: "partial",
  },
  {
    labelZh: "从诊断到执行（草稿 + 社区回复 + 审批）",
    labelEn: "Action Loop (Drafts + Replies + Approvals)",
    opencmoZh: "完整闭环，人工先审后发",
    opencmoEn: "Full loop with human approvals",
    geoSaasZh: "大多停留在监测报表",
    geoSaasEn: "Mostly monitoring dashboards",
    geoSaasState: "partial",
    seoToolsZh: "仅提供数据，无执行流",
    seoToolsEn: "Data only, no execution",
    seoToolsState: "no",
  },
  {
    labelZh: "开源 & 私有化自部署（BYOK）",
    labelEn: "Open Source & Self-Hosting (BYOK)",
    opencmoZh: "Apache 2.0 完整开源，自有 Key 零加价",
    opencmoEn: "Apache 2.0 · Zero API markup",
    geoSaasZh: "闭源黑盒 SaaS",
    geoSaasEn: "Closed-source SaaS",
    geoSaasState: "no",
    seoToolsZh: "闭源 SaaS",
    seoToolsEn: "Closed SaaS",
    seoToolsState: "no",
  },
  {
    labelZh: "起步门槛与成本",
    labelEn: "Pricing & Onboarding",
    opencmoZh: "免邀请码免费试用 · 自部署永久免费",
    opencmoEn: "Instant free trial · Free self-host",
    geoSaasZh: "$399 – $1,500+ / 月（常需预约演示）",
    geoSaasEn: "$399–$1,500+/mo (sales-gated)",
    geoSaasState: "no",
    seoToolsZh: "$129 – $449 / 月",
    seoToolsEn: "$129–$449/mo",
    seoToolsState: "partial",
  },
];

function StatusIcon({ state }: { state: "yes" | "partial" | "no" }) {
  if (state === "yes") {
    return <CheckCircle2 size={15} className="shrink-0 text-emerald-400" />;
  }
  if (state === "partial") {
    return <Minus size={15} className="shrink-0 text-amber-400" />;
  }
  return <X size={15} className="shrink-0 text-rose-400" />;
}

export function LandingPage() {
  const { locale, t } = useI18n();
  const isZh = locale === "zh";
  const auth = useAuth();
  const seoLocale = usePublicSeoLocale();
  const navigate = useNavigate();
  const [homepageUrl, setHomepageUrl] = useState("");
  const [copiedCmd, setCopiedCmd] = useState(false);

  const normalizedHomepageUrl = homepageUrl.trim() ? normalizeWebsiteUrl(homepageUrl.trim()) : "";
  const consoleTarget = normalizedHomepageUrl
    ? `/console?url=${encodeURIComponent(normalizedHomepageUrl)}`
    : "/console";
  const consoleHref = auth.isAuthenticated
    ? consoleTarget
    : normalizedHomepageUrl
      ? `/signup?url=${encodeURIComponent(normalizedHomepageUrl)}`
      : "/signup";
  const sampleAuditHref = getSampleAuditPath(seoLocale);

  usePublicPageMetadata({
    title: t("landing.metaTitle"),
    description: t("landing.metaDescription"),
    basePath: "/",
  });

  const handleHeroUrlSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    navigate(consoleHref);
  };

  const handleCopyQuickstart = async () => {
    try {
      await navigator.clipboard.writeText(isZh ? QUICKSTART_CMD : QUICKSTART_CMD_EN);
      setCopiedCmd(true);
      setTimeout(() => setCopiedCmd(false), 2000);
    } catch {
      // Clipboard API may be unavailable in restricted contexts
    }
  };

  const faqs = isZh
    ? [
        {
          q: "GEO（生成式引擎优化）和传统 SEO 有什么区别？为什么需要同时做？",
          a: "传统 SEO 争取 Google/Bing/百度 链接点击；GEO 争取豆包、DeepSeek、通义千问、Kimi 以及海外的 ChatGPT、谷歌 Gemini、Claude、Perplexity 在直接回答买家问题时点名推荐并引用你的品牌。2026 年两者高度共生：AI 搜索仍依赖高质量技术 SEO 与权威索引，而决定推荐谁的关键是结构化实体定义、BLUF 对比内容和第三方社区共识。",
        },
        {
          q: "注册需要邀请码或信用卡吗？",
          a: "不需要。无需邀请码、无需绑卡，注册即拥有独立隔离的个人增长控制台，支持创建项目、运行全渠道 SEO/GEO 扫描并查看行动建议。",
        },
        {
          q: "OpenCMO 真的开源吗？能用自己的 API Key 私有部署吗？",
          a: "是的。OpenCMO 在 GitHub（Lling0000/OpenCMO）以 Apache 2.0 完整开源，支持使用自己的豆包 / DeepSeek / 通义千问 / Kimi / 谷歌 Gemini / OpenAI / Claude 等 Key（BYOK）一键私有部署，数据 100% 留在你自己的服务器上。",
        },
        {
          q: "OpenCMO 会自动在 Reddit / X 发垃圾评论吗？",
          a: "绝不会。所有社区回复草稿、对比博客与外发动作默认进入 Review & Publish 人工审批队列，并附带原始帖子链接与语境，由你逐条确认后再执行。",
        },
      ]
    : [
        {
          q: "How is GEO different from traditional SEO, and why run both together?",
          a: "Traditional SEO wins blue-link clicks on Google and Bing; GEO wins direct brand recommendations and inline citations inside Doubao, DeepSeek, Qwen, Kimi, ChatGPT, Google Gemini, Claude, and Perplexity. In 2026 they compound each other: answer engines rely on crawlable technical SEO and Top-10 SERPs, plus structured entity clarity and trusted third-party community proof.",
        },
        {
          q: "Do I need an invite code or credit card to try OpenCMO?",
          a: "No. Signup is open with zero invite code and no credit card required—you immediately get an isolated personal console to scan your site and run GEO tests.",
        },
        {
          q: "Is OpenCMO genuinely open-source and self-hostable with BYOK?",
          a: "Yes. OpenCMO is Apache 2.0 licensed at github.com/Lling0000/OpenCMO. Bring your own Doubao, DeepSeek, Qwen, Kimi, Google Gemini, OpenAI, or Claude API keys and deploy on your own server with zero markup.",
        },
        {
          q: "Does OpenCMO auto-spam communities without human review?",
          a: "Never. Every drafted Reddit/HN/X reply and comparison article lands in Review & Publish with full source evidence attached so a human always approves before anything goes live.",
        },
      ];

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" consoleHref={consoleHref} />

      <main className="overflow-hidden">
        {/* 1. HERO: Sharp Pain-Point Hook + URL Command Bar + Interactive 4-Tab GEO Sandbox */}
        <section className="relative bg-hero-spotlight">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_78%_60%_at_50%_14%,#000_25%,transparent_86%)]"
          />

          <div className="relative mx-auto max-w-7xl px-4 pb-16 pt-12 text-center sm:pb-20 sm:pt-18 lg:px-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.05] px-4 py-1.5 text-xs font-semibold tracking-wide text-[#f7ecde] backdrop-blur">
              <Sparkles size={13} className="text-[#e49b76]" />
              <span>
                {isZh
                  ? "开源垂直 SEO + GEO 增长系统 · Apache 2.0 · 免邀请码直接试用"
                  : "Open-Source Vertical SEO + GEO Console · Apache 2.0 · Instant Free Trial"}
              </span>
            </div>

            <h1 className="font-display text-balance whitespace-pre-line mx-auto mt-6 max-w-4xl text-4xl font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl lg:text-[3.9rem]">
              {isZh
                ? "别让 AI 回答里，\n只有你的竞品。"
                : "Don't let AI answers\nrecommend only your competitors."}
            </h1>

            <p className="text-balance mx-auto mt-5 max-w-2xl text-base leading-7 text-white/68 sm:text-lg sm:leading-8">
              {isZh
                ? "当用户在豆包、DeepSeek、通义千问、Kimi，或海外的 ChatGPT、谷歌 Gemini、Claude、Perplexity 里问“什么产品值得买”时，AI 正在推荐谁？输入一个 URL，立刻查清你的 SEO 体检、AI 引用份额与信源缺口，并自动起草可审核的增长动作。"
                : "When buyers ask Doubao, DeepSeek, Qwen, Kimi, or ChatGPT, Google Gemini, Claude, and Perplexity what to buy, who gets cited? Paste one URL to audit technical SEO, AI Share of Voice, and citation gaps—then ship human-reviewed fixes."}
            </p>

            {/* 8 Major AI Search Engines Coverage Strip (Doubao-first for instant clarity) */}
            <div className="mx-auto mt-5 flex max-w-3xl flex-wrap items-center justify-center gap-2 text-xs">
              <span className="font-semibold text-[#e49b76]">
                {isZh ? "支持监测 8 大 AI 搜索：" : "8 AI Engines Tracked:"}
              </span>
              {(isZh
                ? [
                    { name: "豆包", hot: true },
                    { name: "DeepSeek", hot: true },
                    { name: "通义千问", hot: true },
                    { name: "Kimi", hot: false },
                    { name: "ChatGPT", hot: true },
                    { name: "谷歌 Gemini", hot: true },
                    { name: "Claude", hot: false },
                    { name: "Perplexity", hot: false },
                  ]
                : [
                    { name: "Doubao 豆包", hot: true },
                    { name: "DeepSeek", hot: true },
                    { name: "Qwen 通义千问", hot: true },
                    { name: "Kimi", hot: false },
                    { name: "ChatGPT", hot: true },
                    { name: "Google Gemini", hot: true },
                    { name: "Claude", hot: false },
                    { name: "Perplexity", hot: false },
                  ]
              ).map((eng) => (
                <span
                  key={eng.name}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                    eng.hot
                      ? "border-[#86c8bc]/35 bg-[#86c8bc]/10 text-white"
                      : "border-white/12 bg-white/[0.04] text-white/75"
                  }`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${eng.hot ? "bg-[#86c8bc]" : "bg-white/40"}`} />
                  {eng.name}
                </span>
              ))}
            </div>

            {/* Primary URL Command Bar */}
            <form onSubmit={handleHeroUrlSubmit} className="mx-auto mt-8 max-w-2xl">
              <div className="flex flex-col gap-2.5 rounded-2xl border border-white/15 bg-white/[0.07] p-2 shadow-[0_20px_60px_rgba(0,0,0,0.36)] backdrop-blur-xl transition-all focus-within:border-[#c96f45]/75 focus-within:bg-white/[0.09] sm:flex-row sm:items-center sm:rounded-full">
                <div className="flex min-w-0 flex-1 items-center gap-3 rounded-xl bg-white px-4 py-3 text-left text-slate-950 sm:rounded-full">
                  <Search size={18} className="shrink-0 text-slate-400" />
                  <input
                    value={homepageUrl}
                    onChange={(event) => setHomepageUrl(event.target.value)}
                    type="text"
                    inputMode="url"
                    aria-label={t("landing.heroUrlPlaceholder")}
                    placeholder={t("landing.heroUrlPlaceholder")}
                    className="min-w-0 flex-1 bg-transparent text-sm font-medium text-slate-950 outline-none placeholder:text-slate-400 sm:text-base"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-gradient-to-r from-[#f7ecde] to-[#f1dec5] px-6 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.22)] transition-all hover:from-white hover:to-[#f7ecde] active:scale-[0.99] sm:rounded-full"
                >
                  {isZh ? "免费检测我的网站" : "Audit my website free"}
                  <ArrowRight size={15} />
                </button>
              </div>
            </form>

            {/* Quick secondary actions + trust strip */}
            <div className="mt-5 flex flex-wrap items-center justify-center gap-3 text-xs text-white/58">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={13} className="text-[#86c8bc]" />
                {isZh ? "免邀请码 · 无需信用卡" : "No invite code · No credit card"}
              </span>
              <span aria-hidden="true" className="text-white/20">·</span>
              <Link
                to={sampleAuditHref}
                className="inline-flex items-center gap-1.5 font-semibold text-white/80 underline-offset-4 transition hover:text-white hover:underline"
              >
                <FileSearch size={13} className="text-[#86c8bc]" />
                {t("landing.sampleCta")}
              </Link>
              <span aria-hidden="true" className="text-white/20">·</span>
              <a
                href={GITHUB_REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 font-semibold text-white/80 underline-offset-4 transition hover:text-white hover:underline"
              >
                <Github size={13} />
                {isZh ? "GitHub 源码（Apache 2.0）" : "GitHub Source (Apache 2.0)"}
                <ExternalLink size={11} className="opacity-65" />
              </a>
            </div>

            {/* Interactive 4-Tab Live Product Sandbox */}
            <HeroInteractiveDemo consoleHref={consoleHref} />
          </div>
        </section>

        {/* 2. Real Live GitHub Proof */}
        <BuiltInOpen />

        {/* 3. Asymmetric 2026 Bento Grid: Show Concrete Capabilities Instead of Fluff */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {isZh ? "为什么传统 SEO 工具在 2026 年不够用了" : "WHY LEGACY SEO TOOLS MISS HALF THE FUNNEL"}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh
                    ? "把「看见 AI 怎么说你」和「把优化真正落地」放进同一套系统。"
                    : "Unify AI visibility diagnostics and human-reviewed execution in one console."}
                </h2>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-12">
              {/* Bento 1 (7 cols): Funnel Prompt Lab */}
              <SectionReveal className="lg:col-span-7">
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-br from-white/[0.05] to-white/[0.02] p-6 transition-colors hover:border-white/20">
                  <div>
                    <div className="inline-flex items-center gap-2 rounded-full bg-emerald-400/15 px-3 py-1 text-xs font-semibold text-emerald-300">
                      <Sparkles size={13} />
                      {isZh ? "5 阶段买家意图漏斗" : "5-Stage Buyer-Intent Funnel"}
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh
                        ? "别只测品牌词——测试真正决定成交的 5 类 AI 问法"
                        : "Test the 5 buyer prompts that actually drive pipeline"}
                    </h3>
                    <p className="mt-2.5 text-sm leading-6 text-white/65">
                      {isZh
                        ? "OpenCMO 按 TOFU 品类认知、MOFU 功能评估、VS 竞品对比、Alternative 替代方案、BOFU 定价口碑自动生成测试库，一键跨海内外引擎实测。"
                        : "Auto-generate prompts across TOFU discovery, MOFU evaluation, VS competitor, Alternatives, and BOFU pricing—then test them across global and China answer engines in one click."}
                    </p>
                  </div>
                  <div className="mt-6 grid gap-2 sm:grid-cols-5">
                    {[
                      { k: "TOFU", vZh: "品类短名单", vEn: "Shortlist" },
                      { k: "MOFU", vZh: "能力准确度", vEn: "Accuracy" },
                      { k: "VS", vZh: "正面对比", vEn: "Head-to-Head" },
                      { k: "ALT", vZh: "竞品替代", vEn: "Switching" },
                      { k: "BOFU", vZh: "定价与口碑", vEn: "Purchase" },
                    ].map((stage, i) => (
                      <div
                        key={stage.k}
                        className="rounded-xl border border-white/10 bg-[#07111c]/80 px-3 py-2.5"
                      >
                        <p className="font-mono text-[10px] font-bold text-[#86c8bc]">
                          0{i + 1} · {stage.k}
                        </p>
                        <p className="mt-1 text-xs font-semibold text-white/90">
                          {isZh ? stage.vZh : stage.vEn}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </SectionReveal>

              {/* Bento 2 (5 cols): SERP Strike Zone -> GEO Handoff */}
              <SectionReveal delay={0.05} className="lg:col-span-5">
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-br from-amber-400/[0.07] to-white/[0.02] p-6 transition-colors hover:border-amber-300/30">
                  <div>
                    <div className="inline-flex items-center gap-2 rounded-full bg-amber-400/15 px-3 py-1 text-xs font-semibold text-amber-300">
                      <Flame size={13} />
                      {isZh ? "SERP × GEO 双联动" : "SERP × GEO Flywheel"}
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh ? "锁定 #4–#20 黄金突破区" : "Target #4–#20 Strike Zone keywords"}
                    </h3>
                    <p className="mt-2.5 text-sm leading-6 text-white/65">
                      {isZh
                        ? "把第 4–20 名的词推入前 3，既拿传统搜索流量，又大幅拉升 Google AI Overviews 与 Perplexity 引用率。每个词支持一键送入 GEO 实验室实测。"
                        : "Lifting #4–#20 rankings into the Top 3 compounds both organic clicks and Google AI Overviews citations. Send any tracked keyword straight into the GEO tester."}
                    </p>
                  </div>
                  <div className="mt-6 space-y-2 rounded-2xl border border-white/10 bg-[#07111c]/85 p-3.5 text-xs">
                    {[
                      { kw: "open source geo tool", pos: "#6", tag: "Strike Zone" },
                      { kw: "ai search visibility audit", pos: "#9", tag: "Strike Zone" },
                      { kw: "llms.txt generator", pos: "#3", tag: "Top 3 Moat" },
                    ].map((row) => (
                      <div key={row.kw} className="flex items-center justify-between gap-2 rounded-lg bg-white/[0.03] px-3 py-2">
                        <span className="truncate font-mono text-white/85">{row.kw}</span>
                        <div className="flex shrink-0 items-center gap-2">
                          <span className="rounded bg-amber-400/20 px-1.5 py-0.5 font-mono text-[10px] font-bold text-amber-300">
                            {row.pos}
                          </span>
                          <span className="text-[10px] font-semibold text-[#86c8bc]">→ GEO</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </SectionReveal>

              {/* Bento 3 (5 cols): Community Citations + Guardrails */}
              <SectionReveal delay={0.08} className="lg:col-span-5">
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-br from-indigo-400/[0.07] to-white/[0.02] p-6 transition-colors hover:border-indigo-300/30">
                  <div>
                    <div className="inline-flex items-center gap-2 rounded-full bg-indigo-400/15 px-3 py-1 text-xs font-semibold text-indigo-300">
                      <Layers size={13} />
                      {isZh ? "第三方信源 + 人工护栏" : "Earned Citations + Human Guardrails"}
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh ? "抢占 AI 最爱引用的真实社区讨论" : "Win the community threads LLMs actually cite"}
                    </h3>
                    <p className="mt-2.5 text-sm leading-6 text-white/65">
                      {isZh
                        ? "持续监听 Reddit、Hacker News、GitHub、Dev.to 与 X 的高相关问答，起草非广告式专业回复，全部经由人工审批后发布。"
                        : "Monitor Reddit, Hacker News, GitHub, Dev.to, and X for high-intent discussions—stage helpful, non-spammy replies behind a human approval queue."}
                    </p>
                  </div>
                  <div className="mt-6 flex flex-wrap gap-2">
                    {["Reddit", "Hacker News", "GitHub", "X / Twitter", "Dev.to", "YouTube"].map((src) => (
                      <span
                        key={src}
                        className="inline-flex items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-xs font-medium text-white/80"
                      >
                        <ShieldCheck size={12} className="text-indigo-300" />
                        {src}
                      </span>
                    ))}
                  </div>
                </div>
              </SectionReveal>

              {/* Bento 4 (7 cols): Self-host CLI + BYOK */}
              <SectionReveal delay={0.12} className="lg:col-span-7">
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-br from-[#c96f45]/[0.1] to-white/[0.02] p-6 transition-colors hover:border-[#e49b76]/35">
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div>
                      <div className="inline-flex items-center gap-2 rounded-full bg-[#c96f45]/20 px-3 py-1 text-xs font-semibold text-[#e49b76]">
                        <Terminal size={13} />
                        {isZh ? "开源可自部署 · BYOK 零加价" : "Self-Hostable · BYOK Ready"}
                      </div>
                      <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                        {isZh ? "在线即开即用，或 3 行命令跑在自己服务器" : "Use hosted free trial, or self-host in 3 commands"}
                      </h3>
                      <p className="mt-2 text-sm leading-6 text-white/65">
                        {isZh
                          ? "支持直接填入你自己的豆包 / DeepSeek / 通义千问 / 谷歌 Gemini / OpenAI / Claude Key，没有中间商加价，也不担心数据出境或厂商锁定。"
                          : "Plug in your own Doubao, DeepSeek, Qwen, Google Gemini, OpenAI, or Claude API keys—zero token markup, full data ownership, Apache 2.0 freedom."}
                      </p>
                    </div>
                  </div>

                  <div className="mt-5 overflow-hidden rounded-2xl border border-white/12 bg-[#050c15]">
                    <div className="flex items-center justify-between border-b border-white/10 px-4 py-2 text-[11px] text-white/45">
                      <span className="font-mono">zsh — Apache 2.0 Quickstart</span>
                      <button
                        type="button"
                        onClick={handleCopyQuickstart}
                        className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1 font-sans text-xs font-medium text-white/80 transition hover:bg-white/[0.12] hover:text-white"
                      >
                        {copiedCmd ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                        {copiedCmd ? (isZh ? "已复制" : "Copied") : isZh ? "复制命令" : "Copy"}
                      </button>
                    </div>
                    <pre className="overflow-x-auto p-4 font-mono text-xs leading-6 text-[#86c8bc]">
                      <code>{isZh ? QUICKSTART_CMD : QUICKSTART_CMD_EN}</code>
                    </pre>
                  </div>
                </div>
              </SectionReveal>
            </div>
          </div>
        </section>

        {/* 4. Transparent Comparison Table: OpenCMO vs Closed GEO SaaS vs Legacy SEO */}
        <section className="border-y border-white/[0.08] bg-[#06101b]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                  {isZh ? "硬核选型对比" : "HOW OPENCMO COMPARES"}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh
                    ? "不用每年花 $5,000+ 买一块只看不能改的 GEO 仪表盘。"
                    : "Stop paying $5,000+/yr for a closed monitoring dashboard that can't ship fixes."}
                </h2>
              </div>
            </SectionReveal>

            <div className="mt-10 overflow-x-auto rounded-3xl border border-white/10 bg-[#081523]">
              <table className="w-full min-w-[680px] border-collapse text-left text-sm">
                <thead>
                  <tr className="border-b border-white/10 text-xs uppercase tracking-[0.12em] text-white/50">
                    <th className="px-6 py-4 font-semibold">{isZh ? "核心维度" : "Capability"}</th>
                    <th className="bg-emerald-400/[0.07] px-6 py-4 font-bold text-[#86c8bc]">
                      OpenCMO (aidCMO)
                    </th>
                    <th className="px-6 py-4 font-semibold">
                      {isZh ? "闭源 GEO SaaS（Profound / Peec 等）" : "Closed GEO SaaS (Profound, Peec)"}
                    </th>
                    <th className="px-6 py-4 font-semibold">
                      {isZh ? "传统 SEO 工具（Ahrefs / Semrush）" : "Legacy SEO (Ahrefs, Semrush)"}
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.07]">
                  {COMPARE_ROWS.map((row) => (
                    <tr key={row.labelEn} className="transition-colors hover:bg-white/[0.02]">
                      <td className="px-6 py-4 font-semibold text-white">
                        {isZh ? row.labelZh : row.labelEn}
                      </td>
                      <td className="bg-emerald-400/[0.05] px-6 py-4 font-medium text-emerald-200">
                        <span className="inline-flex items-center gap-2">
                          <CheckCircle2 size={15} className="shrink-0 text-emerald-400" />
                          {isZh ? row.opencmoZh : row.opencmoEn}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-white/65">
                        <span className="inline-flex items-center gap-2">
                          <StatusIcon state={row.geoSaasState} />
                          {isZh ? row.geoSaasZh : row.geoSaasEn}
                        </span>
                      </td>
                      <td className="px-6 py-4 text-white/65">
                        <span className="inline-flex items-center gap-2">
                          <StatusIcon state={row.seoToolsState} />
                          {isZh ? row.seoToolsZh : row.seoToolsEn}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </section>

        {/* 5. BLUF FAQ Section (High-trust for buyers AND ideal answer blocks for AI crawlers) */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-5xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="text-center">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">FAQ</p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh ? "开始扫描前，你最关心的 4 个问题" : "4 questions teams ask before their first scan"}
                </h2>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 md:grid-cols-2">
              {faqs.map((item) => (
                <article
                  key={item.q}
                  className="rounded-2xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20"
                >
                  <h3 className="text-base font-semibold leading-6 text-white">{item.q}</h3>
                  <p className="mt-3 text-sm leading-6 text-white/66">{item.a}</p>
                </article>
              ))}
            </div>
          </div>
        </section>

        {/* 6. Final Conversion CTA */}
        <section className="relative border-t border-white/[0.08] bg-[#06101b]">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(50%_65%_at_50%_0%,rgba(201,111,69,0.16),transparent_75%)]"
          />
          <div className="relative mx-auto max-w-5xl px-4 py-20 text-center lg:px-8 lg:py-24">
            <SectionReveal>
              <h2 className="font-display text-balance whitespace-pre-line text-3xl font-semibold tracking-tight text-white sm:text-4xl lg:text-5xl">
                {t("landing.finalProductTitle")}
              </h2>
              <p className="text-balance mx-auto mt-5 max-w-2xl text-base leading-7 text-white/66">
                {t("landing.finalProductSubtitle")}
              </p>
              <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
                <Link
                  to={consoleHref}
                  className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-7 py-3.5 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.18)] transition-all hover:bg-white"
                >
                  {isZh ? "立即免费开启控制台" : "Launch free console"}
                  <ArrowRight size={16} />
                </Link>
                <Link
                  to={getContactPath(seoLocale)}
                  className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-7 py-3.5 text-sm font-semibold text-white/90 transition-all hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  {t("landing.contactCta")}
                </Link>
                <a
                  href={GITHUB_REPO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-semibold text-white/65 transition-colors hover:text-white"
                >
                  <Github size={15} />
                  {t("landing.heroSecondaryCta")}
                  <ExternalLink size={13} />
                </a>
              </div>
              <p className="mt-8 text-sm text-white/50">
                {t("landing.emailLabel")} ·{" "}
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="font-medium text-white/85 underline-offset-4 hover:text-white hover:underline"
                >
                  {CONTACT_EMAIL}
                </a>
              </p>
            </SectionReveal>
          </div>
        </section>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}
