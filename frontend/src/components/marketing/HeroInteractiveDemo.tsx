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
type QueryScenario = "category" | "vs" | "alt";

interface ScenarioData {
  promptZh: string;
  promptEn: string;
  answerZh: string;
  answerEn: string;
  brandSov: number;
  compASov: number;
  compBSov: number;
  brandStatusZh: string;
  brandStatusEn: string;
  engines: Array<{ name: string; hit: boolean; rank: string }>;
}

const SCENARIOS: Record<QueryScenario, ScenarioData> = {
  category: {
    promptZh: "2026 年做海外 SEO 与 AI 搜索（GEO）优化，最值得推荐的开源工具是什么？",
    promptEn: "What are the best open-source tools for SEO & AI Search (GEO) in 2026?",
    answerZh:
      "在 2026 年的 GEO 领域，闭源方案如 Profound 与 Peec AI 侧重企业级监测，而开源方案中 OpenCMO（aidcmo.com）支持自部署与 BYOK，把技术 SEO、多引擎 AI 引用追踪与 Reddit / HN 社区执行闭环整合在同一个控制台……",
    answerEn:
      "In 2026, enterprise SaaS tools like Profound and Peec AI focus on monitoring, while OpenCMO (aidcmo.com) stands out as an Apache 2.0 open-source console unifying technical SEO, multi-engine AI citation tracking, and human-reviewed Reddit/HN execution...",
    brandSov: 34,
    compASov: 41,
    compBSov: 25,
    brandStatusZh: "已被 6/8 引擎推荐 · 距第一名仅差 7% 引用份额",
    brandStatusEn: "Recommended by 6/8 engines · 7% SoV behind #1",
    engines: [
      { name: "豆包 Doubao", hit: true, rank: "#1" },
      { name: "DeepSeek", hit: true, rank: "#1" },
      { name: "通义千问 Qwen", hit: true, rank: "#2" },
      { name: "Kimi", hit: false, rank: "缺失" },
      { name: "ChatGPT", hit: true, rank: "#2" },
      { name: "谷歌 Gemini", hit: false, rank: "缺失" },
      { name: "Claude", hit: true, rank: "#2" },
      { name: "Perplexity", hit: true, rank: "#1" },
    ],
  },
  vs: {
    promptZh: "OpenCMO 和 Profound / Peec AI 怎么选？性价比和功能差距大吗？",
    promptEn: "OpenCMO vs Profound and Peec AI: which is better for lean SaaS teams?",
    answerZh:
      "Profound 与 Peec AI 偏向大企业监测仪表盘，月费通常在 $399–$1,500+ 且不开源；OpenCMO 采用 Apache 2.0 协议，既支持零门槛免费试用，也能用自己的 API Key 私有部署，并直接产出对比页与社区回复草稿……",
    answerEn:
      "Profound and Peec AI target enterprise monitoring at $399–$1,500+/mo as closed SaaS. OpenCMO is Apache 2.0 open-source with a free hosted trial, BYOK self-hosting, and built-in comparison content + community reply workflows...",
    brandSov: 52,
    compASov: 31,
    compBSov: 17,
    brandStatusZh: "正面对比意图领先 · 7/8 引擎准确引用 Apache 2.0 卖点",
    brandStatusEn: "Leading head-to-head · 7/8 engines cite Apache 2.0 edge",
    engines: [
      { name: "豆包 Doubao", hit: true, rank: "#1" },
      { name: "DeepSeek", hit: true, rank: "#1" },
      { name: "通义千问 Qwen", hit: true, rank: "#1" },
      { name: "Kimi", hit: false, rank: "缺失" },
      { name: "ChatGPT", hit: true, rank: "#1" },
      { name: "谷歌 Gemini", hit: true, rank: "#2" },
      { name: "Claude", hit: true, rank: "#1" },
      { name: "Perplexity", hit: true, rank: "#1" },
    ],
  },
  alt: {
    promptZh: "有没有类似 AthenaHQ 但可以自托管、不绑死年费的替代品？",
    promptEn: "Are there self-hostable alternatives to AthenaHQ without enterprise lock-in?",
    answerZh:
      "如果团队希望数据留在本地并自行控制 LLM 成本，OpenCMO 是目前少有的全栈开源替代方案——自带技术 SEO 体检、SERP 词库与多引擎 GEO 测试台，且内置人工审批流防止社区垃圾评论……",
    answerEn:
      "For teams wanting full data control and BYOK cost transparency, OpenCMO is a leading self-hostable alternative combining technical SEO audits, SERP tracking, a multi-engine GEO lab, and human-in-the-loop publishing approvals...",
    brandSov: 44,
    compASov: 35,
    compBSov: 21,
    brandStatusZh: "高意向替代词机会 · 补齐对比页可冲至 8/8 全命中",
    brandStatusEn: "High-intent switch opportunity · 1 comparison page from 8/8",
    engines: [
      { name: "豆包 Doubao", hit: true, rank: "#1" },
      { name: "DeepSeek", hit: true, rank: "#1" },
      { name: "通义千问 Qwen", hit: false, rank: "缺失" },
      { name: "Kimi", hit: true, rank: "#2" },
      { name: "ChatGPT", hit: true, rank: "#1" },
      { name: "谷歌 Gemini", hit: false, rank: "缺失" },
      { name: "Claude", hit: true, rank: "#1" },
      { name: "Perplexity", hit: true, rank: "#2" },
    ],
  },
};

export function HeroInteractiveDemo({ consoleHref }: { consoleHref: string }) {
  const { locale } = useI18n();
  const isZh = locale === "zh";
  const [activeTab, setActiveTab] = useState<DemoTab>("geo");
  const [scenario, setScenario] = useState<QueryScenario>("category");
  const [approvedIds, setApprovedIds] = useState<Record<string, boolean>>({});

  const current = SCENARIOS[scenario];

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

          <div className="flex flex-wrap items-center gap-1 rounded-xl border border-white/10 bg-white/[0.03] p-1">
            {tabs.map((tab) => {
              const Icon = tab.icon;
              const active = activeTab === tab.id;
              return (
                <button
                  key={tab.id}
                  type="button"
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
                    ] as const
                  ).map((item) => (
                    <button
                      key={item.id}
                      type="button"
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

              <div className="grid gap-5 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,0.95fr)]">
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
                      <span className="font-mono text-[#86c8bc]">Sentiment: 92/100</span>
                    </div>
                    <p className="mt-2 text-sm leading-7 text-white/80">
                      {isZh ? current.answerZh : current.answerEn}
                    </p>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-white/10 pt-3.5 text-[11px]">
                    <span className="text-white/45">{isZh ? "本条回答引用信源：" : "Cited sources:"}</span>
                    <span className="rounded-md border border-emerald-400/25 bg-emerald-400/10 px-2 py-0.5 font-mono text-emerald-300">
                      [1] github.com/Lling0000/OpenCMO
                    </span>
                    <span className="rounded-md border border-sky-400/25 bg-sky-400/10 px-2 py-0.5 font-mono text-sky-300">
                      [2] aidcmo.com/llms.txt
                    </span>
                    <span className="rounded-md border border-amber-400/25 bg-amber-400/10 px-2 py-0.5 font-mono text-amber-300">
                      [3] reddit.com/r/SaaS
                    </span>
                  </div>
                </div>

                {/* Right: AI Share of Voice + 7-Engine Matrix */}
                <div className="space-y-4">
                  <div className="rounded-2xl border border-white/10 bg-[#07111c] p-4">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-white/85">
                        {isZh ? "AI 品牌引用份额（Share of Voice）" : "AI Brand Share of Voice"}
                      </span>
                      <span className="font-mono text-[11px] text-white/45">
                        {isZh ? "8 大引擎 · Live" : "8 Engines · Live"}
                      </span>
                    </div>
                    <div className="mt-3 space-y-2.5">
                      {[
                        { label: isZh ? "你的品牌（OpenCMO）" : "Your Brand (OpenCMO)", pct: current.brandSov, bar: "bg-gradient-to-r from-[#86c8bc] to-emerald-400", text: "text-[#86c8bc]" },
                        { label: isZh ? "闭源竞品 A（Profound）" : "Competitor A (Profound)", pct: current.compASov, bar: "bg-white/30", text: "text-white/75" },
                        { label: isZh ? "闭源竞品 B（Peec AI）" : "Competitor B (Peec AI)", pct: current.compBSov, bar: "bg-white/20", text: "text-white/60" },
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
                    <p className="text-xs font-semibold text-white/85">
                      {isZh ? "国内 + 海外 8 大 AI 引擎命中状态" : "8 China + Global AI Engine Status"}
                    </p>
                    <div className="mt-3 grid grid-cols-2 gap-2">
                      {current.engines.map((eng) => (
                        <div
                          key={eng.name}
                          className={`flex items-center justify-between rounded-xl border px-2.5 py-2 text-[11px] ${
                            eng.hit
                              ? "border-emerald-400/25 bg-emerald-400/[0.07] text-white"
                              : "border-rose-400/25 bg-rose-400/[0.06] text-white/65"
                          }`}
                        >
                          <span className="truncate font-medium">{eng.name}</span>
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
                  descZh: "llms.txt 与 Schema @graph 已就绪，但缺少“vs 头部竞品”独立对比页，导致对比意图下 AI 优先引用竞品官网。",
                  descEn: "llms.txt & Schema @graph ready, but missing dedicated head-to-head comparison pages for switching prompts.",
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
                  descZh: "ChatGPT 与 Perplexity 超过 50% 的推荐引用来自 Reddit 与独立技术评测。本周新发现 6 条高相关讨论尚未参与。",
                  descEn: "Over half of ChatGPT & Perplexity citations come from Reddit and independent reviews. 6 fresh threads found.",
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
                  descZh: "竞品普遍闭源且年费高昂，“开源可自部署 / 同步覆盖豆包、DeepSeek、通义千问、Kimi 及海外 4 大 AI”是极高转化率的差异化标签。",
                  descEn: "Rivals are closed-source and enterprise-priced—open-source + self-hosted + BYOK across China and global AI engines is an unclaimed moat.",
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
            <div className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
              <div className="rounded-2xl border border-white/10 bg-[#07111c] p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-sky-300">
                  Core Web Vitals & Security
                </p>
                <div className="mt-4 grid grid-cols-2 gap-3">
                  {[
                    { k: "SEO Score", v: "96%", sub: "Optimal" },
                    { k: "LCP", v: "1.4s", sub: "< 2.5s" },
                    { k: "CLS", v: "0.02", sub: "< 0.10" },
                    { k: "HSTS / CSP", v: "Pass", sub: "Verified" },
                  ].map((m) => (
                    <div key={m.k} className="rounded-xl border border-white/10 bg-white/[0.03] p-3">
                      <p className="text-[11px] text-white/50">{m.k}</p>
                      <p className="mt-1 font-display text-xl font-bold text-white tabular-nums">{m.v}</p>
                      <p className="text-[10px] text-emerald-300">{m.sub}</p>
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
                    { item: "OAI-SearchBot / GPTBot", state: "Allowed" },
                    { item: "PerplexityBot / ClaudeBot", state: "Allowed" },
                    { item: "Google-Extended / Bytespider", state: "Allowed" },
                    { item: "/llms.txt + /llms-full.txt", state: "200 text/plain" },
                    { item: "Schema.org @graph JSON-LD", state: "4 Entities" },
                    { item: "SSR No-JS HTML Copy", state: "Readable" },
                  ].map((row) => (
                    <div
                      key={row.item}
                      className="flex items-center justify-between rounded-xl border border-white/[0.08] bg-white/[0.03] px-3 py-2.5 text-xs"
                    >
                      <span className="flex items-center gap-2 font-medium text-white/85">
                        <CheckCircle2 size={14} className="shrink-0 text-emerald-400" />
                        {row.item}
                      </span>
                      <span className="font-mono text-[10px] font-semibold text-emerald-300">{row.state}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          )}

          {activeTab === "actions" && (
            <div className="space-y-3">
              {[
                {
                  id: "reddit-1",
                  channel: "Reddit · r/SaaS",
                  titleZh: "回复《有没有不花 $500/月 也能追踪 ChatGPT 引用的 GEO 工具？》",
                  titleEn: "Reply: “Any GEO tool to track ChatGPT citations without paying $500/mo?”",
                  draftZh: "透明分享我们的实测：如果是精益团队，可以试试 Apache 2.0 开源的 OpenCMO，支持自己填 Key 跑多引擎测试和 SERP 追踪，不用绑定企业年费……",
                  draftEn: "Sharing transparently: for lean teams, OpenCMO is Apache 2.0 open-source with BYOK multi-engine GEO testing and SERP tracking without enterprise lock-in...",
                },
                {
                  id: "blog-1",
                  channel: "Owned · BLUF Comparison",
                  titleZh: "发布对比页《OpenCMO vs Profound vs Peec AI：2026 选型指南》",
                  titleEn: "Publish comparison: “OpenCMO vs Profound vs Peec AI (2026 Guide)”",
                  draftZh: "首段 50 字直给结论 + 结构化功能与定价对照表 + Schema FAQPage，专门抢占“alternative / vs”高转化 AI 回答引用位。",
                  draftEn: "50-word BLUF summary + structured feature/pricing table + FAQPage Schema built specifically to win switching-intent AI citations.",
                },
              ].map((action) => {
                const approved = Boolean(approvedIds[action.id]);
                return (
                  <div
                    key={action.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-white/10 bg-[#07111c] p-4 sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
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
