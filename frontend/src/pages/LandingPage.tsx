import { useState, type FormEvent } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  Building2,
  Check,
  CheckCircle2,
  Code2,
  Copy,
  ExternalLink,
  FileSearch,
  Flame,
  Github,
  Globe2,
  Layers,
  Minus,
  Rocket,
  Search,
  ServerCog,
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
  BLOG_ARTICLES,
  PUBLIC_HOME_NAV,
  getBlogIndexPath,
  getContactPath,
  getLocalizedBlogArticlePath,
  getOpenSourcePath,
  getSampleAuditPath,
  getServicesPath,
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

const QUICK_SAMPLE_URLS = ["aidcmo.com", "linear.app", "supabase.com"] as const;

const HOME_FEATURED_SLUGS = [
  "geo-ai-search-playbook-2026",
  "opencmo-vs-mautic-posthog",
  "first-30-days-with-opencmo",
] as const;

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

  const buildConsoleHref = (rawUrl: string) => {
    const normalized = rawUrl.trim() ? normalizeWebsiteUrl(rawUrl.trim()) : "";
    const consoleTarget = normalized
      ? `/console?url=${encodeURIComponent(normalized)}`
      : "/console";
    if (auth.isAuthenticated) {
      return consoleTarget;
    }
    return normalized
      ? `/signup?url=${encodeURIComponent(normalized)}`
      : "/signup";
  };

  const consoleHref = buildConsoleHref(homepageUrl);
  const sampleAuditHref = getSampleAuditPath(seoLocale);
  const servicesHref = getServicesPath(seoLocale);
  const openSourceHref = getOpenSourcePath(seoLocale);
  const blogHref = getBlogIndexPath(seoLocale);
  const contactHref = getContactPath(seoLocale);

  const featuredGuides = HOME_FEATURED_SLUGS.map((slug) =>
    BLOG_ARTICLES.find((article) => article.slug === slug),
  ).filter((article): article is (typeof BLOG_ARTICLES)[number] => Boolean(article));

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

  const cnEngines = isZh
    ? [
        { name: "豆包", hot: true },
        { name: "DeepSeek", hot: true },
        { name: "通义千问", hot: true },
        { name: "Kimi", hot: false },
      ]
    : [
        { name: "Doubao 豆包", hot: true },
        { name: "DeepSeek", hot: true },
        { name: "Qwen", hot: true },
        { name: "Kimi", hot: false },
      ];

  const globalEngines = isZh
    ? [
        { name: "ChatGPT", hot: true },
        { name: "谷歌 Gemini", hot: true },
        { name: "Claude", hot: false },
        { name: "Perplexity", hot: false },
      ]
    : [
        { name: "ChatGPT", hot: true },
        { name: "Google Gemini", hot: true },
        { name: "Claude", hot: false },
        { name: "Perplexity", hot: false },
      ];

  const operatingSteps = isZh
    ? [
        {
          step: "01",
          eyebrow: "输入 1 个 URL",
          title: "60 秒建立站点与 AI 爬虫基线",
          desc: "自动抓取官网结构、Core Web Vitals、robots.txt AI 爬虫策略、llms.txt 与 Schema 实体定义，省去繁琐手工配置。",
          deliverable: "交付物：技术 SEO 评分 + 8 项 AI 爬虫就绪体检单",
        },
        {
          step: "02",
          eyebrow: "8 大引擎 + SERP 联动",
          title: "查清 AI 推荐谁、漏掉了哪些高意图词",
          desc: "按 5 阶段买家意图漏斗跨豆包、DeepSeek、通义千问、Kimi 与 ChatGPT、Gemini、Claude、Perplexity 实测，并锁定 #4–#20 SERP 黄金突破词。",
          deliverable: "交付物：AI 引用份额（SoV）对比 + 竞品叙事缺口清单",
        },
        {
          step: "03",
          eyebrow: "人工先审后发",
          title: "自动起草对比页与社区回复，确认即推进",
          desc: "把发现直接转成 BLUF 对比文章、Reddit / HN / X 非广告式回复草稿与页面修复任务，每条都附原始证据并经人工审批。",
          deliverable: "交付物：Review & Publish 待审批队列 + 定时复扫记忆",
        },
      ]
    : [
        {
          step: "01",
          eyebrow: "Paste 1 URL",
          title: "Build your technical SEO & AI crawler baseline in 60s",
          desc: "Audit Core Web Vitals, robots.txt AI crawler access, llms.txt, and Schema.org entities automatically with zero manual setup.",
          deliverable: "Output: Technical SEO score + 8-point AI crawler checklist",
        },
        {
          step: "02",
          eyebrow: "8 Engines × SERP",
          title: "See who AI recommends and where you lose pipeline",
          desc: "Test 5-stage buyer prompts across Doubao, DeepSeek, Qwen, Kimi, ChatGPT, Google Gemini, Claude, and Perplexity alongside #4–#20 SERP strike-zone terms.",
          deliverable: "Output: AI Share of Voice matrix + competitor narrative gaps",
        },
        {
          step: "03",
          eyebrow: "Human-in-the-Loop",
          title: "Ship BLUF comparisons & community replies safely",
          desc: "Turn findings into comparison drafts, helpful Reddit/HN/X replies, and technical fixes—every action routed through Review & Publish.",
          deliverable: "Output: Evidence-backed approval queue + scheduled tracking",
        },
      ];

  const personas = isZh
    ? [
        {
          icon: Globe2,
          tag: "出海 SaaS / AI 工具团队",
          title: "同时拿下国内与海外 AI 搜索短名单",
          pain: "痛点：海外要抢 ChatGPT / Perplexity 推荐，国内要抢豆包 / DeepSeek 提及，传统工具只覆盖一半且不会落地执行。",
          outcome: "结果：一套控制台同步监测 8 大引擎 + SERP 排名，直接生成双语 BLUF 对比页与高权重社区回复。",
          accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
        },
        {
          icon: Code2,
          tag: "独立开发者 / 开源项目作者",
          title: "零月费自部署，把好产品推到买家面前",
          pain: "痛点：闭源 GEO SaaS 动辄 $400+/月，写完代码没时间盯 Reddit、HN 和搜索排名变化。",
          outcome: "结果：Apache 2.0 免费自部署并接入自有 Key，每天自动巡检品牌提及与高意向帖子，人工确认即可参与讨论。",
          accent: "bg-[#c96f45]/18 text-[#e49b76]",
        },
        {
          icon: Building2,
          tag: "增长团队 / 品牌市场部",
          title: "把分散的监控报表收拢成可复核战情室",
          pain: "痛点：SEO、AI 搜索、竞品分析、内容草稿散落在 5 个工具里，上下文反复丢失且外发缺乏风控。",
          outcome: "结果：证据、策略报告与 Review & Publish 审批流统一沉淀在项目记忆中，支持私有云与内网定制交付。",
          accent: "bg-indigo-400/18 text-indigo-300",
        },
      ]
    : [
        {
          icon: Globe2,
          tag: "Global SaaS & AI Teams",
          title: "Win both China and global AI answer shortlists",
          pain: "Pain: You need Doubao/DeepSeek visibility in China and ChatGPT/Perplexity citations globally—legacy tools cover half and never ship fixes.",
          outcome: "Outcome: Monitor all 8 engines + SERP rankings in one console and ship bilingual BLUF comparisons plus earned community proof.",
          accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
        },
        {
          icon: Code2,
          tag: "Indie Builders & OSS Maintainers",
          title: "Self-host with BYOK and skip $400/mo SaaS fees",
          pain: "Pain: Closed GEO trackers lock features behind sales demos while you have no time to watch Reddit, HN, and rankings manually.",
          outcome: "Outcome: Run Apache 2.0 OpenCMO with your own keys, catch high-intent threads automatically, and approve replies in minutes.",
          accent: "bg-[#c96f45]/18 text-[#e49b76]",
        },
        {
          icon: Building2,
          tag: "Growth & Marketing Leaders",
          title: "Turn scattered reports into one governed war room",
          pain: "Pain: SEO audits, AI checks, competitor notes, and drafts live in five disconnected tabs with zero publishing guardrails.",
          outcome: "Outcome: Keep evidence, strategic reports, and human approvals tied to one persistent project memory—with private cloud support.",
          accent: "bg-indigo-400/18 text-indigo-300",
        },
      ];

  const faqs = isZh
    ? [
        {
          q: "GEO（生成式引擎优化）和传统 SEO 有什么区别？为什么需要同时做？",
          a: "传统 SEO 争取 Google/Bing/百度 链接点击；GEO 争取豆包、DeepSeek、通义千问、Kimi 以及海外的 ChatGPT、谷歌 Gemini、Claude、Perplexity 在直接回答买家问题时点名推荐并引用你的品牌。2026 年两者高度共生：AI 搜索仍依赖高质量技术 SEO 与权威索引，而决定推荐谁的关键是结构化实体定义、BLUF 对比内容和第三方社区共识。",
        },
        {
          q: "支持监测哪些国内与海外 AI 搜索引擎？",
          a: "国内 4 大 AI 搜索引擎（豆包、DeepSeek、通义千问、Kimi）与海外 4 大 AI 搜索引擎（ChatGPT、谷歌 Gemini、Claude、Perplexity）共 8 大引擎，按 TOFU / MOFU / VS 竞品 / Alternative / BOFU 5 阶段买家意图漏斗实测品牌推荐率与 AI 引用份额。",
        },
        {
          q: "注册需要邀请码或信用卡吗？免费试用包含哪些额度？",
          a: "不需要邀请码、无需绑卡，注册即拥有独立隔离的个人增长控制台。14 天免费试用包含最多 3 个产品项目与每日 3 次全渠道深度扫描，可直接体验 SEO 体检、GEO 实测、SERP 追踪与行动建议。",
        },
        {
          q: "OpenCMO 真的开源吗？能用自己的 API Key 私有部署吗？",
          a: "是的。OpenCMO 在 GitHub（Lling0000/OpenCMO）以 Apache 2.0 完整开源，支持使用自己的豆包 / DeepSeek / 通义千问 / Kimi / ChatGPT / 谷歌 Gemini / Claude 等 Key（BYOK）一键私有部署，零加价且数据 100% 留在你自己的服务器上。",
        },
        {
          q: "OpenCMO 会自动在 Reddit / X 发垃圾评论吗？",
          a: "绝不会。所有社区回复草稿、对比文章与外发动作默认进入 Review & Publish 人工审批队列，并附带原始帖子链接与语境，由你逐条确认后再执行。",
        },
        {
          q: "如果团队需要私有化部署、内网接入或定制工作流怎么联系？",
          a: "直接发邮件到 867762462f@gmail.com，说明你的网站、部署环境（云服务器/内网/托管私有）和优先工作流，我们会在 1 个工作日内回复可行方案。",
        },
      ]
    : [
        {
          q: "How is GEO different from traditional SEO, and why run both together?",
          a: "Traditional SEO wins blue-link clicks on Google and Bing; GEO wins direct brand recommendations and inline citations inside Doubao, DeepSeek, Qwen, Kimi, ChatGPT, Google Gemini, Claude, and Perplexity. In 2026 they compound each other: answer engines rely on crawlable technical SEO and Top-10 SERPs, plus structured entity clarity and trusted third-party community proof.",
        },
        {
          q: "Which China and global AI search engines does OpenCMO track?",
          a: "OpenCMO covers 8 major AI search engines—China's top 4 (Doubao, DeepSeek, Qwen, Kimi) and Global top 4 (ChatGPT, Google Gemini, Claude, Perplexity)—across 5 buyer-intent stages (TOFU, MOFU, VS Competitor, Alternative, BOFU).",
        },
        {
          q: "Do I need an invite code or credit card? What is included in the free trial?",
          a: "No invite code and no credit card required. Instant signup gives you an isolated personal console with a 14-day free trial, up to 3 projects, and 3 daily multi-channel visibility scans.",
        },
        {
          q: "Is OpenCMO genuinely open-source and self-hostable with BYOK?",
          a: "Yes. OpenCMO is Apache 2.0 licensed at github.com/Lling0000/OpenCMO. Bring your own Doubao, DeepSeek, Qwen, Kimi, OpenAI, Google Gemini, or Claude API keys and deploy on your own server with zero markup.",
        },
        {
          q: "Does OpenCMO auto-spam communities without human review?",
          a: "Never. Every drafted Reddit/HN/X reply and comparison article lands in Review & Publish with full source evidence attached so a human always approves before anything goes live.",
        },
        {
          q: "How can my team request private deployment or workflow customization?",
          a: "Email 867762462f@gmail.com with your website, target environment (cloud, VPC, or internal server), and priority workflows. We respond within one business day.",
        },
      ];

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" consoleHref={consoleHref} />

      <main className="overflow-hidden">
        {/* 1. HERO: Sharp Pain-Point Hook + Balanced 8-Engine Strip + URL Command Bar + Interactive 4-Tab Sandbox */}
        <section className="relative bg-hero-spotlight">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_78%_60%_at_50%_14%,#000_25%,transparent_86%)]"
          />

          <div className="relative mx-auto max-w-7xl px-4 pb-16 pt-12 text-center sm:pb-20 sm:pt-16 lg:px-8">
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

            {/* Symmetric 8-Engine Coverage Ribbon (Doubao-first, zero orphan wrap on desktop or mobile) */}
            <div className="mx-auto mt-6 flex max-w-5xl flex-wrap items-center justify-center gap-2.5">
              <div className="inline-flex flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-white/10 bg-white/[0.03] px-3 py-1.5 sm:rounded-full">
                <span className="px-1 text-[11px] font-semibold text-[#e49b76]">
                  {isZh ? "国内 4 大 AI" : "China 4"}
                </span>
                {cnEngines.map((eng) => (
                  <span
                    key={eng.name}
                    className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                      eng.hot
                        ? "border-[#86c8bc]/35 bg-[#86c8bc]/12 text-white"
                        : "border-white/12 bg-white/[0.04] text-white/75"
                    }`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${eng.hot ? "bg-[#86c8bc]" : "bg-white/40"}`} />
                    {eng.name}
                  </span>
                ))}
              </div>

              <div className="inline-flex flex-wrap items-center justify-center gap-1.5 rounded-2xl border border-white/10 bg-white/[0.03] px-3 py-1.5 sm:rounded-full">
                <span className="px-1 text-[11px] font-semibold text-[#86c8bc]">
                  {isZh ? "海外 4 大 AI" : "Global 4"}
                </span>
                {globalEngines.map((eng) => (
                  <span
                    key={eng.name}
                    className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                      eng.hot
                        ? "border-[#86c8bc]/35 bg-[#86c8bc]/12 text-white"
                        : "border-white/12 bg-white/[0.04] text-white/75"
                    }`}
                  >
                    <span className={`h-1.5 w-1.5 rounded-full ${eng.hot ? "bg-[#86c8bc]" : "bg-white/40"}`} />
                    {eng.name}
                  </span>
                ))}
              </div>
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

            {/* Quick-fill URL presets + trust strip */}
            <div className="mt-4 flex flex-wrap items-center justify-center gap-2 text-xs text-white/55">
              <span>{isZh ? "试试示例网址：" : "Quick try:"}</span>
              {QUICK_SAMPLE_URLS.map((domain) => (
                <button
                  key={domain}
                  type="button"
                  onClick={() => setHomepageUrl(domain)}
                  className="rounded-full border border-white/12 bg-white/[0.04] px-2.5 py-0.5 font-mono text-[11px] text-white/75 transition hover:border-[#86c8bc]/50 hover:bg-white/[0.08] hover:text-white"
                >
                  {domain}
                </button>
              ))}
            </div>

            <div className="mt-4 flex flex-wrap items-center justify-center gap-3 text-xs text-white/58">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 size={13} className="text-[#86c8bc]" />
                {isZh ? "免邀请码 · 无需信用卡 · 60 秒出首轮基线" : "No invite code · No credit card · 60s baseline"}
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

        {/* 3. 3-Step Operating Loop: From 1 URL to Shipped Growth */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div className="max-w-3xl">
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                    {isZh ? "3 步增长闭环" : "HOW IT WORKS IN 3 STEPS"}
                  </p>
                  <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                    {isZh
                      ? "1 个 URL，3 步跑通从 SEO + GEO 诊断到执行。"
                      : "One URL, three steps from SEO + GEO diagnosis to shipped execution."}
                  </h2>
                </div>
                <Link
                  to={sampleAuditHref}
                  className="inline-flex w-fit items-center gap-1.5 text-sm font-semibold text-[#86c8bc] transition hover:text-white"
                >
                  <FileSearch size={15} />
                  {isZh ? "查看 FluxKV 完整示例报告" : "Inspect full FluxKV sample audit"}
                  <ArrowUpRight size={14} />
                </Link>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {operatingSteps.map((item, index) => (
                <SectionReveal key={item.step} delay={index * 0.05}>
                  <article className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-b from-white/[0.05] to-white/[0.02] p-6 transition-colors hover:border-white/20">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-[#f7ecde]/12 font-display text-xs font-bold text-[#f7ecde] tabular-nums">
                          {item.step}
                        </span>
                        <span className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 text-[11px] font-semibold text-[#86c8bc]">
                          {item.eyebrow}
                        </span>
                      </div>
                      <h3 className="mt-5 font-display text-xl font-semibold leading-7 text-white">
                        {item.title}
                      </h3>
                      <p className="mt-3 text-sm leading-6 text-white/66">{item.desc}</p>
                    </div>
                    <p className="mt-6 rounded-xl border border-white/10 bg-[#050c15] px-3.5 py-2.5 text-xs font-medium text-[#f7ecde]">
                      {item.deliverable}
                    </p>
                  </article>
                </SectionReveal>
              ))}
            </div>
          </div>
        </section>

        {/* 4. Asymmetric 2026 Bento Grid: Concrete Capabilities */}
        <section className="border-t border-white/[0.07] bg-[#06101b]">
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
                        ? "OpenCMO 按 TOFU 品类认知、MOFU 功能评估、VS 竞品对比、Alternative 替代方案、BOFU 定价口碑自动生成测试库，一键跨豆包、DeepSeek、ChatGPT 等 8 大引擎实测。"
                        : "Auto-generate prompts across TOFU discovery, MOFU evaluation, VS competitor, Alternatives, and BOFU pricing—then test them across all 8 China and global answer engines in one click."}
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
                      { kw: "open source geo tool", pos: "#6" },
                      { kw: "ai search visibility audit", pos: "#9" },
                      { kw: "llms.txt generator", pos: "#3" },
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
                          ? "支持直接填入你自己的豆包 / DeepSeek / 通义千问 / Kimi / ChatGPT / 谷歌 Gemini / Claude Key，没有中间商加价，也不担心数据出境或厂商锁定。"
                          : "Plug in your own Doubao, DeepSeek, Qwen, Kimi, OpenAI, Google Gemini, or Claude API keys—zero token markup, full data ownership, Apache 2.0 freedom."}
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

        {/* 5. ICP Scenarios: Built For 3 High-Velocity Teams */}
        <section className="border-t border-white/[0.07] bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                  {isZh ? "适用团队与场景" : "BUILT FOR HIGH-VELOCITY TEAMS"}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh
                    ? "谁正在用 OpenCMO 抢占 AI 搜索红利？"
                    : "Who gets the fastest payoff from OpenCMO?"}
                </h2>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {personas.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <SectionReveal key={item.tag} delay={idx * 0.05}>
                    <article className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20 hover:bg-white/[0.05]">
                      <div>
                        <div className="flex items-center gap-3">
                          <span className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${item.accent}`}>
                            <Icon size={18} />
                          </span>
                          <span className="text-xs font-semibold tracking-wide text-white/75">{item.tag}</span>
                        </div>
                        <h3 className="mt-4 font-display text-xl font-semibold text-white">{item.title}</h3>
                        <p className="mt-3 text-sm leading-6 text-white/62">{item.pain}</p>
                      </div>
                      <p className="mt-5 rounded-2xl border border-emerald-400/20 bg-emerald-400/[0.06] px-4 py-3 text-xs leading-6 font-medium text-emerald-200">
                        {item.outcome}
                      </p>
                    </article>
                  </SectionReveal>
                );
              })}
            </div>
          </div>
        </section>

        {/* 6. Transparent Comparison Table: OpenCMO vs Closed GEO SaaS vs Legacy SEO */}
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

        {/* 7. 3 Clear Adoption Paths: Hosted Free Trial vs Apache 2.0 Self-Host vs Private Customization */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {isZh ? "透明起步路径" : "START AT YOUR OWN PACE"}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh
                    ? "免费在线体验、开源自部署，或团队私有化交付。"
                    : "Start with a free hosted trial, self-host under Apache 2.0, or deploy privately."}
                </h2>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {/* Tier 1: Free Hosted Trial */}
              <SectionReveal>
                <div className="flex h-full flex-col justify-between rounded-3xl border border-[#86c8bc]/40 bg-gradient-to-b from-[#86c8bc]/[0.1] to-white/[0.02] p-6 shadow-[0_20px_60px_rgba(0,0,0,0.28)]">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#86c8bc]/20 px-3 py-1 text-xs font-semibold text-[#86c8bc]">
                        <Rocket size={13} />
                        {isZh ? "最快上手" : "Fastest Start"}
                      </span>
                      <span className="font-display text-2xl font-bold text-white">$0</span>
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh ? "在线免费试用" : "Hosted Free Trial"}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-white/68">
                      {isZh
                        ? "无需服务器与配置，免邀请码、免信用卡，注册立即获得个人隔离控制台。"
                        : "Zero setup, no invite code, no credit card—launch your private console in seconds."}
                    </p>
                    <ul className="mt-5 space-y-2.5 text-xs text-white/80">
                      {(isZh
                        ? [
                            "14 天免费试用 · 支持最多 3 个项目",
                            "每日 3 次全渠道 SEO + 8 引擎 GEO 扫描",
                            "内置 AI CMO 对话、对比草稿与审批队列",
                          ]
                        : [
                            "14-day free trial · Up to 3 projects",
                            "3 daily multi-channel SEO + 8-engine GEO scans",
                            "Built-in AI CMO chat, comparison drafts & approvals",
                          ]
                      ).map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2">
                          <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-[#86c8bc]" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    to={consoleHref}
                    className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full bg-[#f7ecde] px-5 py-3 text-sm font-semibold text-[#081b2b] transition hover:bg-white"
                  >
                    {isZh ? "立即免费开启" : "Start free trial"}
                    <ArrowRight size={15} />
                  </Link>
                </div>
              </SectionReveal>

              {/* Tier 2: Apache 2.0 Self-Host */}
              <SectionReveal delay={0.05}>
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold text-white/85">
                        <Github size={13} />
                        Apache 2.0
                      </span>
                      <span className="font-display text-2xl font-bold text-white">
                        {isZh ? "永久免费" : "Free Forever"}
                      </span>
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh ? "开源自部署（BYOK）" : "Open-Source Self-Host"}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-white/66">
                      {isZh
                        ? "把完整源码部署到自己的服务器或本地电脑，接入自有 API Key，零加价。"
                        : "Deploy the full stack on your own server or laptop with your own API keys—zero markup."}
                    </p>
                    <ul className="mt-5 space-y-2.5 text-xs text-white/78">
                      {(isZh
                        ? [
                            "无项目数与扫描次数平台限制",
                            "支持豆包 / DeepSeek / 通义千问 / Kimi / OpenAI / Gemini Key",
                            "数据 100% 留存本地 SQLite，可自由二开",
                          ]
                        : [
                            "Unlimited projects and scans under your own keys",
                            "Native BYOK for Doubao, DeepSeek, Qwen, Kimi, OpenAI, Gemini",
                            "100% local data ownership with full Apache 2.0 freedom",
                          ]
                      ).map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2">
                          <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-[#e49b76]" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    to={openSourceHref}
                    className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-3 text-sm font-semibold text-white transition hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {isZh ? "查看开源部署指南" : "View self-host guide"}
                    <ArrowRight size={15} />
                  </Link>
                </div>
              </SectionReveal>

              {/* Tier 3: Private Customization */}
              <SectionReveal delay={0.1}>
                <div className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 rounded-full bg-[#c96f45]/20 px-3 py-1 text-xs font-semibold text-[#e49b76]">
                        <ServerCog size={13} />
                        {isZh ? "企业与增长团队" : "Teams & Enterprise"}
                      </span>
                      <span className="font-display text-lg font-semibold text-white/80">
                        {isZh ? "按需定制" : "Custom"}
                      </span>
                    </div>
                    <h3 className="mt-4 font-display text-2xl font-semibold text-white">
                      {isZh ? "私有化部署与工作流定制" : "Private Deploy & Custom Fit"}
                    </h3>
                    <p className="mt-2 text-sm leading-6 text-white/66">
                      {isZh
                        ? "把 OpenCMO 稳定交付到你的私有云或内网，按团队审批习惯与渠道需求深度定制。"
                        : "Deploy into your VPC or internal servers and tailor monitors, providers, and approval gates to your team."}
                    </p>
                    <ul className="mt-5 space-y-2.5 text-xs text-white/78">
                      {(isZh
                        ? [
                            "专属私有云 / 内网部署、域名与安全加固",
                            "定制品牌词库、专属 Agent 评分与报告模板",
                            "1 对 1 运维交接与持续技术支持",
                          ]
                        : [
                            "Dedicated VPC / on-prem setup with nginx & security hardening",
                            "Custom agent prompts, vertical rubrics & executive reports",
                            "Direct operator handoff and ongoing support",
                          ]
                      ).map((bullet) => (
                        <li key={bullet} className="flex items-start gap-2">
                          <CheckCircle2 size={14} className="mt-0.5 shrink-0 text-indigo-300" />
                          <span>{bullet}</span>
                        </li>
                      ))}
                    </ul>
                  </div>
                  <Link
                    to={servicesHref}
                    className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-3 text-sm font-semibold text-white transition hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {isZh ? "了解私有化交付" : "Explore private deploy"}
                    <ArrowRight size={15} />
                  </Link>
                </div>
              </SectionReveal>
            </div>
          </div>
        </section>

        {/* 8. Featured Field Guides & Sample Audit Bridge (Strong SEO/GEO internal linking) */}
        <section className="border-t border-white/[0.07] bg-[#06101b]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
                <div className="max-w-3xl">
                  <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                    {isZh ? "GEO 实战指南与选型参考" : "FIELD GUIDES & COMPARISONS"}
                  </p>
                  <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                    {isZh
                      ? "先读懂 2026 AI 搜索打法，再启动你的第一轮扫描。"
                      : "Read the 2026 GEO playbook before you run your first scan."}
                  </h2>
                </div>
                <Link
                  to={blogHref}
                  className="inline-flex w-fit items-center gap-1.5 text-sm font-semibold text-[#f7ecde] transition hover:text-white"
                >
                  <BookOpen size={15} />
                  {isZh ? `查看全部 ${BLOG_ARTICLES.length} 篇实战文章` : `Browse all ${BLOG_ARTICLES.length} field guides`}
                  <ArrowUpRight size={14} />
                </Link>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {featuredGuides.map((article, idx) => (
                <SectionReveal key={article.slug} delay={idx * 0.05}>
                  <Link
                    to={getLocalizedBlogArticlePath(article.slug, seoLocale)}
                    className="group flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-all hover:border-white/22 hover:bg-white/[0.05]"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="rounded-full border border-white/10 bg-white/[0.05] px-2.5 py-0.5 font-semibold text-[#86c8bc]">
                          {t(article.category)}
                        </span>
                        <span className="text-white/45">{t(article.readTime)}</span>
                      </div>
                      <h3 className="mt-4 font-display text-xl font-semibold leading-7 text-white group-hover:text-[#f7ecde]">
                        {t(article.title)}
                      </h3>
                      <p className="mt-3 line-clamp-3 text-sm leading-6 text-white/64">
                        {t(article.summary)}
                      </p>
                    </div>
                    <span className="mt-6 inline-flex items-center gap-1.5 text-xs font-semibold text-[#f7ecde]">
                      {t("blog.readArticleCta")}
                      <ArrowRight size={13} className="transition-transform group-hover:translate-x-0.5" />
                    </span>
                  </Link>
                </SectionReveal>
              ))}
            </div>
          </div>
        </section>

        {/* 9. BLUF FAQ Section (High-trust for buyers AND ideal answer blocks for AI crawlers) */}
        <section className="border-t border-white/[0.07] bg-[#07111c]">
          <div className="mx-auto max-w-6xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="text-center">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">FAQ</p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {isZh ? "开始扫描前，团队最关心的 6 个问题" : "6 questions teams ask before their first scan"}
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

        {/* 10. Final Conversion CTA */}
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
                  to={contactHref}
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
