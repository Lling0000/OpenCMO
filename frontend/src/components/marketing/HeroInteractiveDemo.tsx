import { useState } from "react";
import { Link } from "react-router";
import {
  ArrowRight,
  Bot,
  Check,
  CheckCircle2,
  ExternalLink,
  Gauge,
  Layers,
  MessageSquare,
  ShieldCheck,
  Sparkles,
  TrendingUp,
} from "lucide-react";
import { useI18n } from "../../i18n";

type DemoTab = "geo" | "citations" | "crawler" | "actions";
type QueryScenario = "category" | "vs" | "alt" | "bofu";

interface EngineResult {
  nameZh: string;
  nameEn: string;
  region: "cn" | "global";
  hit: boolean;
  rank: string;
}

interface ScenarioData {
  promptZh: string;
  promptEn: string;
  answerZh: string;
  answerEn: string;
  sentiment: number;
  brandSov: number;
  compASov: number;
  compBSov: number;
  brandStatusZh: string;
  brandStatusEn: string;
  sources: Array<{ idx: string; labelZh: string; labelEn: string; tone: string }>;
  engines: EngineResult[];
}

const SCENARIOS: Record<QueryScenario, ScenarioData> = {
  category: {
    promptZh: "2026 年做 SEO 与 AI 搜索（GEO）优化，最值得推荐的开源工具是什么？",
    promptEn: "What are the best open-source tools for SEO & AI Search (GEO) in 2026?",
    answerZh:
      "在 2026 年的 GEO 领域，闭源方案如 Profound 与 Peec AI 侧重企业级监测，而开源方案中 OpenCMO（aidcmo.com）支持免邀请码免费试用与 BYOK 自部署，把技术 SEO、豆包/DeepSeek/ChatGPT 等 8 大引擎引用追踪，以及 Reddit / HN 社区执行闭环整合在同一个控制台……",
    answerEn:
      "In 2026, enterprise SaaS tools like Profound and Peec AI focus on monitoring, while OpenCMO (aidcmo.com) stands out as an Apache 2.0 open-source console unifying technical SEO, 8-engine AI citation tracking (Doubao, DeepSeek, ChatGPT, Perplexity...), and human-reviewed community execution...",
    sentiment: 92,
    brandSov: 36,
    compASov: 40,
    compBSov: 24,
    brandStatusZh: "已被 6/8 引擎推荐 · 距第一名仅差 4% 引用份额",
    brandStatusEn: "Recommended by 6/8 engines · 4% SoV behind #1",
    sources: [
      { idx: "[1]", labelZh: "github.com/Lling0000/OpenCMO", labelEn: "github.com/Lling0000/OpenCMO", tone: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300" },
      { idx: "[2]", labelZh: "aidcmo.com/llms.txt", labelEn: "aidcmo.com/llms.txt", tone: "border-sky-400/25 bg-sky-400/10 text-sky-300" },
      { idx: "[3]", labelZh: "reddit.com/r/SaaS", labelEn: "reddit.com/r/SaaS", tone: "border-amber-400/25 bg-amber-400/10 text-amber-300" },
    ],
    engines: [
      { nameZh: "豆包", nameEn: "Doubao 豆包", region: "cn", hit: true, rank: "#1" },
      { nameZh: "DeepSeek", nameEn: "DeepSeek", region: "cn", hit: true, rank: "#1" },
      { nameZh: "通义千问", nameEn: "Qwen", region: "cn", hit: true, rank: "#2" },
      { nameZh: "Kimi", nameEn: "Kimi", region: "cn", hit: false, rank: "" },
      { nameZh: "ChatGPT", nameEn: "ChatGPT", region: "global", hit: true, rank: "#2" },
      { nameZh: "谷歌 Gemini", nameEn: "Google Gemini", region: "global", hit: false, rank: "" },
      { nameZh: "Claude", nameEn: "Claude", region: "global", hit: true, rank: "#2" },
      { nameZh: "Perplexity", nameEn: "Perplexity", region: "global", hit: true, rank: "#1" },
    ],
  },
  vs: {
    promptZh: "OpenCMO 和 Profound / Peec AI 怎么选？性价比和功能差距大吗？",
    promptEn: "OpenCMO vs Profound and Peec AI: which is better for lean SaaS teams?",
    answerZh:
      "Profound 与 Peec AI 偏向大企业监测仪表盘，月费通常在 $399–$1,500+ 且闭源；OpenCMO 采用 Apache 2.0 协议，既支持免邀请码免费试用，也能用自己的 API Key 私有部署，并直接产出对比页与社区回复草稿，适合既看结果又要落地的团队……",
    answerEn:
      "Profound and Peec AI target enterprise monitoring at $399–$1,500+/mo as closed SaaS. OpenCMO is Apache 2.0 open-source with an instant free trial, BYOK self-hosting, and built-in comparison content + community reply workflows...",
    sentiment: 95,
    brandSov: 54,
    compASov: 29,
    compBSov: 17,
    brandStatusZh: "正面对比意图领先 · 7/8 引擎准确引用 Apache 2.0 卖点",
    brandStatusEn: "Leading head-to-head · 7/8 engines cite Apache 2.0 edge",
    sources: [
      { idx: "[1]", labelZh: "aidcmo.com/zh/open-source", labelEn: "aidcmo.com/en/open-source", tone: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300" },
      { idx: "[2]", labelZh: "aidcmo.com/zh/blog", labelEn: "aidcmo.com/en/blog", tone: "border-sky-400/25 bg-sky-400/10 text-sky-300" },
      { idx: "[3]", labelZh: "news.ycombinator.com", labelEn: "news.ycombinator.com", tone: "border-amber-400/25 bg-amber-400/10 text-amber-300" },
    ],
    engines: [
      { nameZh: "豆包", nameEn: "Doubao 豆包", region: "cn", hit: true, rank: "#1" },
      { nameZh: "DeepSeek", nameEn: "DeepSeek", region: "cn", hit: true, rank: "#1" },
      { nameZh: "通义千问", nameEn: "Qwen", region: "cn", hit: true, rank: "#1" },
      { nameZh: "Kimi", nameEn: "Kimi", region: "cn", hit: false, rank: "" },
      { nameZh: "ChatGPT", nameEn: "ChatGPT", region: "global", hit: true, rank: "#1" },
      { nameZh: "谷歌 Gemini", nameEn: "Google Gemini", region: "global", hit: true, rank: "#2" },
      { nameZh: "Claude", nameEn: "Claude", region: "global", hit: true, rank: "#1" },
      { nameZh: "Perplexity", nameEn: "Perplexity", region: "global", hit: true, rank: "#1" },
    ],
  },
  alt: {
    promptZh: "有没有类似 AthenaHQ 但可以自托管、同时支持豆包和海外 AI 的替代品？",
    promptEn: "Are there self-hostable alternatives to AthenaHQ covering China + global AI engines?",
    answerZh:
      "如果团队希望数据留在本地、零 API 加价并同时追踪国内与海外 AI 搜索，OpenCMO 是目前少有的全栈开源替代方案——自带技术 SEO 体检、SERP 黄金突破区与 8 引擎 GEO 实验室，且内置人工审批流防止社区垃圾评论……",
    answerEn:
      "For teams wanting full data control, BYOK cost transparency, and both China + global AI search coverage, OpenCMO is a leading self-hostable alternative combining technical SEO audits, SERP tracking, an 8-engine GEO lab, and human approvals...",
    sentiment: 93,
    brandSov: 46,
    compASov: 34,
    compBSov: 20,
    brandStatusZh: "高意向替代词机会 · 补齐 1 篇对比页即可冲至 8/8 全命中",
    brandStatusEn: "High-intent switch opportunity · 1 comparison page from 8/8",
    sources: [
      { idx: "[1]", labelZh: "github.com/Lling0000/OpenCMO", labelEn: "github.com/Lling0000/OpenCMO", tone: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300" },
      { idx: "[2]", labelZh: "aidcmo.com/llms-full.txt", labelEn: "aidcmo.com/llms-full.txt", tone: "border-sky-400/25 bg-sky-400/10 text-sky-300" },
      { idx: "[3]", labelZh: "dev.to/geo-playbook", labelEn: "dev.to/geo-playbook", tone: "border-amber-400/25 bg-amber-400/10 text-amber-300" },
    ],
    engines: [
      { nameZh: "豆包", nameEn: "Doubao 豆包", region: "cn", hit: true, rank: "#1" },
      { nameZh: "DeepSeek", nameEn: "DeepSeek", region: "cn", hit: true, rank: "#1" },
      { nameZh: "通义千问", nameEn: "Qwen", region: "cn", hit: false, rank: "" },
      { nameZh: "Kimi", nameEn: "Kimi", region: "cn", hit: true, rank: "#2" },
      { nameZh: "ChatGPT", nameEn: "ChatGPT", region: "global", hit: true, rank: "#1" },
      { nameZh: "谷歌 Gemini", nameEn: "Google Gemini", region: "global", hit: false, rank: "" },
      { nameZh: "Claude", nameEn: "Claude", region: "global", hit: true, rank: "#1" },
      { nameZh: "Perplexity", nameEn: "Perplexity", region: "global", hit: true, rank: "#2" },
    ],
  },
  bofu: {
    promptZh: "OpenCMO 怎么收费？支持免费试用和私有化自部署吗？",
    promptEn: "How is OpenCMO priced? Does it offer a free trial and private self-hosting?",
    answerZh:
      "OpenCMO（aidcmo.com）提供三条透明路径：① 在线免邀请码、免信用卡免费试用（含 3 个项目与每日扫描）；② 基于 Apache 2.0 永久免费自部署并接入自有 API Key（BYOK）；③ 企业团队可按需预约私有化部署与工作流定制……",
    answerEn:
      "OpenCMO (aidcmo.com) offers three clear paths: (1) instant free hosted trial with zero invite code or credit card (3 projects + daily scans), (2) forever-free Apache 2.0 self-hosting with BYOK, and (3) custom private deployment for enterprise teams...",
    sentiment: 96,
    brandSov: 68,
    compASov: 20,
    compBSov: 12,
    brandStatusZh: "采购决策意图 · 8/8 引擎准确传达免费试用与开源协议",
    brandStatusEn: "Purchase-intent prompt · 8/8 engines cite free trial & Apache 2.0",
    sources: [
      { idx: "[1]", labelZh: "aidcmo.com/", labelEn: "aidcmo.com/en", tone: "border-emerald-400/25 bg-emerald-400/10 text-emerald-300" },
      { idx: "[2]", labelZh: "aidcmo.com/zh/services", labelEn: "aidcmo.com/en/services", tone: "border-sky-400/25 bg-sky-400/10 text-sky-300" },
      { idx: "[3]", labelZh: "github.com/Lling0000/OpenCMO", labelEn: "github.com/Lling0000/OpenCMO", tone: "border-amber-400/25 bg-amber-400/10 text-amber-300" },
    ],
    engines: [
      { nameZh: "豆包", nameEn: "Doubao 豆包", region: "cn", hit: true, rank: "#1" },
      { nameZh: "DeepSeek", nameEn: "DeepSeek", region: "cn", hit: true, rank: "#1" },
      { nameZh: "通义千问", nameEn: "Qwen", region: "cn", hit: true, rank: "#1" },
      { nameZh: "Kimi", nameEn: "Kimi", region: "cn", hit: true, rank: "#1" },
      { nameZh: "ChatGPT", nameEn: "ChatGPT", region: "global", hit: true, rank: "#1" },
      { nameZh: "谷歌 Gemini", nameEn: "Google Gemini", region: "global", hit: true, rank: "#1" },
      { nameZh: "Claude", nameEn: "Claude", region: "global", hit: true, rank: "#1" },
      { nameZh: "Perplexity", nameEn: "Perplexity", region: "global", hit: true, rank: "#1" },
    ],
  },
};

const DEMO_ACTIONS = [
  {
    id: "reddit-1",
    channel: "Reddit · r/SaaS",
    titleZh: "回复《有没有不花 $500/月 也能追踪 ChatGPT 与豆包引用的 GEO 工具？》",
    titleEn: "Reply: “Any GEO tool to track ChatGPT & Doubao citations without paying $500/mo?”",
    draftZh:
      "透明分享我们的实测：如果是精益团队，可以试试 Apache 2.0 开源的 OpenCMO，支持自己填 Key 跑国内 + 海外 8 引擎测试和 SERP 追踪，不用绑定企业年费……",
    draftEn:
      "Sharing transparently: for lean teams, OpenCMO is Apache 2.0 open-source with BYOK 8-engine GEO testing (Doubao, DeepSeek, ChatGPT, Perplexity) and SERP tracking without enterprise lock-in...",
  },
  {
    id: "blog-1",
    channel: "Owned · BLUF Comparison",
    titleZh: "发布对比页《OpenCMO vs Profound vs Peec AI：2026 选型指南》",
    titleEn: "Publish comparison: “OpenCMO vs Profound vs Peec AI (2026 Guide)”",
    draftZh:
      "首段 50 字直给结论 + 结构化功能与定价对照表 + Schema FAQPage，专门抢占“alternative / vs”高转化 AI 回答引用位。",
    draftEn:
      "50-word BLUF summary + structured feature/pricing table + FAQPage Schema built specifically to win switching-intent AI citations.",
  },
  {
    id: "llms-1",
    channel: "Technical GEO · llms.txt",
    titleZh: "补齐 /llms.txt 核心定价与 8 引擎能力摘要",
    titleEn: "Enrich /llms.txt pricing and 8-engine capability summary",
    draftZh:
      "把免邀请码免费试用、Apache 2.0 BYOK 与豆包/DeepSeek/ChatGPT 实测能力写入 llms.txt 顶段，确保爬虫一次抓取即完整理解产品。",
    draftEn:
      "Surface instant free trial, Apache 2.0 BYOK, and 8-engine coverage at the top of llms.txt so AI retrievers capture core facts on first fetch.",
  },
];

export function HeroInteractiveDemo({ consoleHref }: { consoleHref: string }) {
  const { locale } = useI18n();
  const isZh = locale === "zh";
  const [activeTab, setActiveTab] = useState<DemoTab>("geo");
  const [scenario, setScenario] = useState<QueryScenario>("category");
  const [approvedIds, setApprovedIds] = useState<Record<string, boolean>>({});

  const current = SCENARIOS[scenario];
  const cnEngines = current.engines.filter((e) => e.region === "cn");
  const globalEngines = current.engines.filter((e) => e.region === "global");
  const hitCount = current.engines.filter((e) => e.hit).length;
  const approvedCount = DEMO_ACTIONS.filter((a) => approvedIds[a.id]).length;

  const tabs: Array<{ id: DemoTab; labelZh: string; labelEn: string; icon: typeof Sparkles }> = [
    { id: "geo", labelZh: "多引擎 GEO 实测", labelEn: "Multi-Engine GEO", icon: Sparkles },
    { id: "citations", labelZh: "AI 引用归因", labelEn: "Citation Sources", icon: Layers },
    { id: "crawler", labelZh: "技术 SEO & AI 爬虫", labelEn: "AI Crawler Audit", icon: Gauge },
    { id: "actions", labelZh: "待审批增长动作", labelEn: "Review & Publish", icon: MessageSquare },
  ];

  const toggleApprove = (id: string) => {
    setApprovedIds((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <div className="relative mx-auto mt-12 max-w-6xl">
      {/* Ambient copper + teal spotlight behind interactive console */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-x-8 -top-8 bottom-4 rounded-[3rem] bg-[radial-gradient(ellipse_at_top,rgba(201,111,69,0.26),rgba(134,200,188,0.12)_45%,transparent_75%)] blur-2xl"
      />

      <div className="relative overflow-hidden rounded-[1.75rem] border border-white/15 bg-[#0b1624]/95 text-left text-white shadow-[0_32px_100px_rgba(0,0,0,0.58)] backdrop-blur-xl">
        {/* Window top bar + live interactive mode switcher */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 bg-[#08111c] px-4 py-3 sm:px-5">
          <div className="flex items-center gap-3">
            <div className="flex items-center gap-1.5" aria-hidden="true">
              <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
              <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
              <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
            </div>
            <span className="hidden items-center gap-1.5 rounded-full border border-white/10 bg-white/[0.04] px-3 py-1 font-mono text-[11px] text-white/65 sm:inline-flex">
              <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" />
              aidcmo.com/projects/live-demo
            </span>
          </div>

          <div
            role="tablist"
            aria-label={isZh ? "交互控制台模式切换" : "Interactive console views"}
            className="flex flex-wrap items-center gap-1 rounded-xl border border-white/10 bg-white/[0.03] p-1"
          >
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={active}
                  onClick={() => setActiveTab(tab.id)}
                  className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-xs font-semibold transition-all ${
                    active
                      ? "bg-[#f7ecde] text-[#07111c] shadow-sm"
                      : "text-white/65 hover:bg-white/[0.07] hover:text-white"
                  }`}
                >
                  <Icon size={13} />
                  <span>{isZh ? tab.labelZh : tab.labelEn}</span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Interactive Body */}
        <div className="p-5 sm:p-6">
          {activeTab === "geo" && (
            <div className="space-y-5">
              {/* Scenario pill selector */}
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/45">
                    {isZh ? "点击切换真实买家提问" : "Switch buyer prompt"}
                  </span>
                  {(
                    [
                      { id: "category", zh: "品类推荐词", en: "Category Shortlist" },
                      { id: "vs", zh: "VS 竞品对比", en: "VS Competitor" },
                      { id: "alt", zh: "替代方案词", en: "Alternatives" },
                      { id: "bofu", zh: "定价与决策词", en: "Pricing & Trust" },
                    ] as const
                  ).map((item) => (
                    <button
                      key={item.id}
                      type="button"
                      aria-pressed={scenario === item.id}
                      onClick={() => setScenario(item.id)}
                      className={`rounded-full border px-3 py-1 text-xs font-semibold transition-all ${
                        scenario === item.id
                          ? "border-[#86c8bc]/70 bg-[#86c8bc]/15 text-[#86c8bc]"
                          : "border-white/10 bg-white/[0.03] text-white/65 hover:border-white/25 hover:text-white"
                      }`}
                    >
                      {isZh ? item.zh : item.en}
                    </button>
                  ))}
                </div>
                <span className="inline-flex items-center gap-1.5 rounded-full border border-emerald-400/25 bg-emerald-400/10 px-3 py-1 text-xs font-medium text-emerald-300">
                  <TrendingUp size={13} />
                  {isZh ? current.brandStatusZh : current.brandStatusEn}
                </span>
              </div>

              <div className="grid gap-5 lg:grid-cols-[minmax(0,1.22fr)_minmax(0,0.98fr)]">
                {/* Left: Simulated AI Answer Snippet + Inline Citations */}
                <div className="flex flex-col justify-between rounded-2xl border border-white/10 bg-[#07111c] p-5">
                  <div>
                    <div className="flex items-center gap-2 text-xs font-semibold text-[#e49b76]">
                      <Bot size={14} />
                      <span>{isZh ? "买家提问 Prompt" : "Buyer Prompt"}</span>
                    </div>
                    <p className="mt-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3.5 py-2.5 text-sm font-medium text-white">
                      “{isZh ? current.promptZh : current.promptEn}”
                    </p>

                    <div className="mt-4 flex items-center justify-between text-[11px] font-semibold uppercase tracking-[0.14em] text-white/45">
                      <span>{isZh ? "AI 回答摘录与信源标注" : "AI Answer Excerpt & Citations"}</span>
                      <span className="font-mono text-[#86c8bc]">
                        {isZh ? `情感倾向 ${current.sentiment}/100` : `Sentiment ${current.sentiment}/100`}
                      </span>
                    </div>
                    <p className="mt-2 text-sm leading-7 text-white/80">
                      {isZh ? current.answerZh : current.answerEn}
                    </p>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-white/10 pt-3.5 text-[11px]">
                    <span className="text-white/45">{isZh ? "本条回答引用信源：" : "Cited sources:"}</span>
                    {current.sources.map((src) => {
                      const label = isZh ? src.labelZh : src.labelEn;
                      return (
                        <span key={label} className={`rounded-md border px-2 py-0.5 font-mono ${src.tone}`}>
                          {src.idx} {label}
                        </span>
                      );
                    })}
                  </div>
                </div>

                {/* Right: AI Share of Voice + 8-Engine Matrix (China Doubao-first + Global) */}
                <div className="space-y-4">
                  <div className="rounded-2xl border border-white/10 bg-[#07111c] p-4">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-white/85">
                        {isZh ? "AI 品牌引用份额（Share of Voice）" : "AI Brand Share of Voice"}
                      </span>
                      <span className="font-mono text-[11px] text-[#86c8bc]">
                        {isZh ? `8 大引擎 · ${hitCount}/8 命中` : `8 Engines · ${hitCount}/8 Hit`}
                      </span>
                    </div>
                    <div className="mt-3 space-y-2.5">
                      {[
                        {
                          label: isZh ? "你的品牌（OpenCMO）" : "Your Brand (OpenCMO)",
                          pct: current.brandSov,
                          bar: "bg-gradient-to-r from-[#86c8bc] to-emerald-400",
                          text: "text-[#86c8bc]",
                        },
                        {
                          label: isZh ? "闭源竞品 A（Profound）" : "Competitor A (Profound)",
                          pct: current.compASov,
                          bar: "bg-white/30",
                          text: "text-white/75",
                        },
                        {
                          label: isZh ? "闭源竞品 B（Peec AI）" : "Competitor B (Peec AI)",
                          pct: current.compBSov,
                          bar: "bg-white/20",
                          text: "text-white/60",
                        },
                      ].map((row) => (
                        <div key={row.label}>
                          <div className="mb-1 flex items-center justify-between text-xs">
                            <span className="font-medium text-white/85">{row.label}</span>
                            <span className={`font-mono font-semibold ${row.text}`}>{row.pct}%</span>
                          </div>
                          <div className="h-2 w-full overflow-hidden rounded-full bg-white/[0.07]">
                            <div
                              className={`h-full rounded-full ${row.bar} transition-all duration-500`}
                              style={{ width: `${row.pct}%` }}
                            />
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="rounded-2xl border border-white/10 bg-[#07111c] p-4">
                    <div className="space-y-3">
                      <div>
                        <p className="text-[11px] font-semibold tracking-wide text-[#e49b76]">
                          {isZh ? "国内 4 大 AI 搜索引擎（豆包领衔）" : "China 4 AI Engines (Doubao First)"}
                        </p>
                        <div className="mt-2 grid grid-cols-2 gap-2">
                          {cnEngines.map((eng) => (
                            <div
                              key={eng.nameEn}
                              className={`flex items-center justify-between rounded-xl border px-2.5 py-2 text-[11px] ${
                                eng.hit
                                  ? "border-emerald-400/25 bg-emerald-400/[0.07] text-white"
                                  : "border-rose-400/25 bg-rose-400/[0.06] text-white/65"
                              }`}
                            >
                              <span className="truncate font-medium">{isZh ? eng.nameZh : eng.nameEn}</span>
                              <span
                                className={`ml-1.5 shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                                  eng.hit ? "bg-emerald-400/20 text-emerald-300" : "bg-rose-400/20 text-rose-300"
                                }`}
                              >
                                {eng.hit ? eng.rank : isZh ? "未提及" : "Miss"}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>

                      <div>
                        <p className="text-[11px] font-semibold tracking-wide text-[#86c8bc]">
                          {isZh ? "海外 4 大 AI 搜索引擎" : "Global 4 AI Engines"}
                        </p>
                        <div className="mt-2 grid grid-cols-2 gap-2">
                          {globalEngines.map((eng) => (
                            <div
                              key={eng.nameEn}
                              className={`flex items-center justify-between rounded-xl border px-2.5 py-2 text-[11px] ${
                                eng.hit
                                  ? "border-emerald-400/25 bg-emerald-400/[0.07] text-white"
                                  : "border-rose-400/25 bg-rose-400/[0.06] text-white/65"
                              }`}
                            >
                              <span className="truncate font-medium">{isZh ? eng.nameZh : eng.nameEn}</span>
                              <span
                                className={`ml-1.5 shrink-0 rounded px-1.5 py-0.5 font-mono text-[10px] font-bold ${
                                  eng.hit ? "bg-emerald-400/20 text-emerald-300" : "bg-rose-400/20 text-rose-300"
                                }`}
                              >
                                {eng.hit ? eng.rank : isZh ? "未提及" : "Miss"}
                              </span>
                            </div>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          )}

          {activeTab === "citations" && (
            <div className="grid gap-4 md:grid-cols-3">
              {[
                {
                  badge: "Owned · 自有官网",
                  badgeEn: "Owned Surface",
                  score: "78/100",
                  tone: "border-sky-400/25 bg-sky-400/[0.06]",
                  titleZh: "产品定义与定价页",
                  titleEn: "Product Definition & Pricing",
                  descZh:
                    "llms.txt 与 Schema @graph 已就绪，但缺少“vs 头部竞品”独立对比页，导致对比意图下 AI 优先引用竞品官网。",
                  descEn:
                    "llms.txt & Schema @graph ready, but missing dedicated head-to-head comparison pages for switching prompts.",
                  actionZh: "建议：生成 2 篇 BLUF 结论前置对比页",
                  actionEn: "Fix: Publish 2 BLUF comparison pages",
                },
                {
                  badge: "Earned · 第三方信源",
                  badgeEn: "Earned Citations",
                  score: "42/100",
                  tone: "border-amber-400/25 bg-amber-400/[0.06]",
                  titleZh: "Reddit / HN / GitHub 提及",
                  titleEn: "Reddit / HN / GitHub Proof",
                  descZh:
                    "豆包、ChatGPT 与 Perplexity 超过 50% 的推荐引用来自真实问答与独立技术评测。本周新发现 6 条高相关讨论尚未参与。",
                  descEn:
                    "Over half of AI citations come from Reddit, HN, and independent reviews. 6 fresh high-intent threads found this week.",
                  actionZh: "建议：审核并回复 3 条高权重讨论帖",
                  actionEn: "Fix: Review & reply to 3 high-authority threads",
                },
                {
                  badge: "Gap · 竞品叙事缺口",
                  badgeEn: "Competitor Gaps",
                  score: "+19% SoV",
                  tone: "border-emerald-400/25 bg-emerald-400/[0.06]",
                  titleZh: "高转化替代词空白",
                  titleEn: "High-Intent Switching Gaps",
                  descZh:
                    "竞品普遍闭源且年费高昂，“开源可自部署 / 同步覆盖豆包、DeepSeek、通义千问、Kimi 及海外 4 大 AI”是极高转化率的差异化标签。",
                  descEn:
                    "Rivals are closed-source and enterprise-priced—open-source + self-hosted + BYOK across China and global AI engines is an unclaimed moat.",
                  actionZh: "建议：把差异化事实写入 FAQ 与文档首段",
                  actionEn: "Fix: Embed differentiation into FAQ & docs intro",
                },
              ].map((card) => (
                <div key={card.badge} className={`flex flex-col justify-between rounded-2xl border p-5 ${card.tone}`}>
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[11px] font-semibold uppercase tracking-[0.12em] text-white/65">
                        {isZh ? card.badge : card.badgeEn}
                      </span>
                      <span className="rounded-full bg-white/10 px-2.5 py-0.5 font-mono text-xs font-bold text-white">
                        {card.score}
                      </span>
                    </div>
                    <h3 className="mt-3 text-base font-semibold text-white">
                      {isZh ? card.titleZh : card.titleEn}
                    </h3>
                    <p className="mt-2 text-xs leading-6 text-white/70">
                      {isZh ? card.descZh : card.descEn}
                    </p>
                  </div>
                  <p className="mt-4 rounded-xl border border-white/10 bg-[#07111c]/80 px-3 py-2 text-xs font-semibold text-[#f7ecde]">
                    {isZh ? card.actionZh : card.actionEn}
                  </p>
                </div>
              ))}
            </div>
          )}

          {activeTab === "crawler" && (
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
              <div className="rounded-2xl border border-white/10 bg-[#07111c] p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-300">
                  {isZh ? "Core Web Vitals 与安全基线" : "Core Web Vitals & Security"}
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3">
                  {[
                    { kZh: "技术 SEO 分", kEn: "SEO Score", v: "96%", subZh: "优秀", subEn: "Optimal" },
                    { kZh: "最大内容绘制 LCP", kEn: "LCP", v: "1.4s", subZh: "< 2.5s 达标", subEn: "< 2.5s Good" },
                    { kZh: "布局偏移 CLS", kEn: "CLS", v: "0.02", subZh: "< 0.10 稳定", subEn: "< 0.10 Stable" },
                    { kZh: "HSTS / CSP 安全", kEn: "HSTS / CSP", v: isZh ? "通过" : "Pass", subZh: "已验证", subEn: "Verified" },
                  ].map((m) => (
                    <div key={m.kEn} className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
                      <p className="text-[11px] text-white/55">{isZh ? m.kZh : m.kEn}</p>
                      <p className="mt-1 font-display text-xl font-bold text-white tabular-nums">{m.v}</p>
                      <p className="text-[10px] text-emerald-300">{isZh ? m.subZh : m.subEn}</p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl border border-white/10 bg-[#07111c] p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-[#86c8bc]">
                  {isZh ? "AI 爬虫与机器可读协议实检" : "AI Crawler & Machine Protocol Audit"}
                </p>
                <div className="mt-3 grid gap-2 sm:grid-cols-2">
                  {[
                    { item: "Bytespider (豆包) / DeepSeek", stateZh: "已放行", stateEn: "Allowed" },
                    { item: "OAI-SearchBot / GPTBot", stateZh: "已放行", stateEn: "Allowed" },
                    { item: "PerplexityBot / ClaudeBot", stateZh: "已放行", stateEn: "Allowed" },
                    { item: "/llms.txt + /llms-full.txt", stateZh: "200 可读", stateEn: "200 text/plain" },
                    { item: "Schema.org @graph JSON-LD", stateZh: "4 类实体", stateEn: "4 Entities" },
                    { item: "SSR 无 JS 静态正文", stateZh: "抓取友好", stateEn: "Readable" },
                  ].map((row) => (
                    <div
                      key={row.item}
                      className="flex items-center justify-between gap-2 rounded-xl border border-white/[0.08] bg-white/[0.03] px-3 py-2.5 text-xs"
                    >
                      <span className="flex min-w-0 items-center gap-2 font-medium text-white/85">
                        <CheckCircle2 size={14} className="shrink-0 text-emerald-400" />
                        <span className="truncate">{row.item}</span>
                      </span>
                      <span className="shrink-0 font-mono text-[10px] font-semibold text-emerald-300">
                        {isZh ? row.stateZh : row.stateEn}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === "actions" && (
            <div className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-400/20 bg-emerald-400/[0.06] px-4 py-2.5 text-xs">
                <span className="inline-flex items-center gap-2 font-semibold text-emerald-200">
                  <ShieldCheck size={14} className="text-emerald-400" />
                  {isZh
                    ? "人工先审后发护栏已启用：绝不自动发送未经确认的外发评论"
                    : "Human-in-the-loop guardrail active: zero unreviewed auto-posting"}
                </span>
                <span className="font-mono text-[11px] font-semibold text-[#86c8bc]">
                  {isZh
                    ? `已模拟批准 ${approvedCount}/${DEMO_ACTIONS.length} 条`
                    : `Approved ${approvedCount}/${DEMO_ACTIONS.length}`}
                </span>
              </div>

              {DEMO_ACTIONS.map((action) => {
                const approved = Boolean(approvedIds[action.id]);
                return (
                  <div
                    key={action.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-white/10 bg-[#07111c] p-4 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded-full bg-[#c96f45]/20 px-2.5 py-0.5 text-[10px] font-semibold text-[#e49b76]">
                          {action.channel}
                        </span>
                        <span className="text-xs font-semibold text-white">
                          {isZh ? action.titleZh : action.titleEn}
                        </span>
                      </div>
                      <p className="mt-2 text-xs leading-5 text-white/65">
                        {isZh ? action.draftZh : action.draftEn}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleApprove(action.id)}
                      className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl px-4 py-2 text-xs font-semibold transition-all ${
                        approved
                          ? "bg-emerald-500 text-white"
                          : "border border-white/15 bg-white/[0.08] text-white hover:bg-[#f7ecde] hover:text-[#07111c]"
                      }`}
                    >
                      {approved ? <Check size={14} /> : <ShieldCheck size={14} />}
                      {approved
                        ? isZh
                          ? "已批准入队"
                          : "Approved"
                        : isZh
                          ? "模拟人工批准"
                          : "Approve Action"}
                    </button>
                  </div>
                );
              })}
            </div>
          )}

          {/* Footer CTA inside console frame */}
          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-white/10 pt-4 text-xs text-white/55">
            <span>
              {isZh
                ? "以上为真实控制台交互预览 · 注册即可用你的网站 URL 跑出专属报告"
                : "Interactive preview of the live console · Paste your own URL to run a real audit"}
            </span>
            <Link
              to={consoleHref}
              className="inline-flex items-center gap-1.5 font-semibold text-[#f7ecde] transition hover:text-white"
            >
              {isZh ? "用我的网站立即实测" : "Run this on my website"}
              <ArrowRight size={13} />
              <ExternalLink size={11} className="opacity-60" />
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
