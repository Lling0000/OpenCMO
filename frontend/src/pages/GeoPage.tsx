import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  Compass,
  Eye,
  Gauge,
  Globe,
  Heart,
  Info,
  Layers,
  MapPin,
  MessageSquare,
  PenTool,
  Play,
  Radar,
  ShieldCheck,
  Sparkles,
  Target,
} from "lucide-react";
import { useProjectSummary } from "../hooks/useProject";
import { useGeoChart } from "../hooks/useGeoData";
import { useGeoPlatforms } from "../hooks/useGeoAsk";
import { ProjectSubpageSkeleton, ChartCardSkeleton, KpiRowSkeleton } from "../components/common/Skeleton";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { EmptyState } from "../components/common/EmptyState";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { KpiCard } from "../components/common/KpiCard";
import { ChartCard } from "../components/common/ChartCard";
import { GeoScoreChart } from "../components/charts/GeoScoreChart";
import { GeoAskPanel } from "../components/geo/GeoAskPanel";
import { useI18n } from "../i18n";
import { ActionTip } from "../components/common/ActionTip";

interface SovRow {
  name: string;
  mentions: number;
  share: number;
}

interface ShareOfVoice {
  brand: SovRow;
  competitors: SovRow[];
  total_mentions: number;
}

type FunnelStage = "tofu" | "mofu" | "vs" | "alt" | "bofu";

interface EngineCardSpec {
  id: string;
  name: string;
  region: "overseas" | "china";
  matchKeys: string[];
  citationBiasZh: string;
  citationBiasEn: string;
  botName: string;
}

const AI_ENGINE_MATRIX: EngineCardSpec[] = [
  {
    id: "doubao",
    name: "豆包 Doubao",
    region: "china",
    matchKeys: ["doubao", "bytedance", "ark"],
    citationBiasZh: "字节系搜索 · 行业垂直内容 · 结构化问答",
    citationBiasEn: "Bytespider index · Vertical media · Q&A",
    botName: "Bytespider",
  },
  {
    id: "deepseek",
    name: "DeepSeek",
    region: "china",
    matchKeys: ["deepseek"],
    citationBiasZh: "开源技术社区 · GitHub · 中文深度测评",
    citationBiasEn: "Open-source hubs · GitHub · CN tech reviews",
    botName: "DeepSeek Search",
  },
  {
    id: "qwen",
    name: "通义千问 Qwen",
    region: "china",
    matchKeys: ["qwen", "dashscope", "tongyi"],
    citationBiasZh: "阿里生态内容 · 中文百科 · 垂直评测文章",
    citationBiasEn: "CN tech portals · Encyclopedia · Product reviews",
    botName: "Qwen Search",
  },
  {
    id: "kimi",
    name: "Kimi",
    region: "china",
    matchKeys: ["kimi", "moonshot"],
    citationBiasZh: "长文网页 · 知乎 / 掘金 · 实时联网检索",
    citationBiasEn: "Long-form web · Zhihu/Juejin · Live web",
    botName: "Kimi Search",
  },
  {
    id: "chatgpt",
    name: "ChatGPT Search",
    region: "overseas",
    matchKeys: ["chatgpt", "openai", "gpt"],
    citationBiasZh: "Bing 索引 · 官方文档 · Reddit 讨论",
    citationBiasEn: "Bing index · Official docs · Reddit threads",
    botName: "OAI-SearchBot",
  },
  {
    id: "gemini",
    name: "谷歌 Gemini",
    region: "overseas",
    matchKeys: ["gemini", "google"],
    citationBiasZh: "Google 知识图谱 · Schema · Top 10 SERP",
    citationBiasEn: "Knowledge Graph · Schema · Top-10 SERP",
    botName: "Google-Extended",
  },
  {
    id: "claude",
    name: "Claude",
    region: "overseas",
    matchKeys: ["claude", "anthropic"],
    citationBiasZh: "技术文档 · GitHub README · 权威长文",
    citationBiasEn: "Tech docs · GitHub README · Long-form guides",
    botName: "ClaudeBot",
  },
  {
    id: "perplexity",
    name: "Perplexity",
    region: "overseas",
    matchKeys: ["perplexity"],
    citationBiasZh: "实时网页 · 深度评测 · 显式内联引用",
    citationBiasEn: "Live web · Deep reviews · Inline citations",
    botName: "PerplexityBot",
  },
];

function getDelta(arr: (number | null)[] | undefined): number | null {
  if (!arr || arr.length < 2) return null;
  const curr = arr[arr.length - 1];
  const prev = arr[arr.length - 2];
  if (curr == null || prev == null || prev === 0) return null;
  return ((curr - prev) / Math.abs(prev)) * 100;
}

function latest(arr: (number | null)[] | undefined): number | null {
  if (!arr || !arr.length) return null;
  return arr[arr.length - 1] ?? null;
}

const SNAPSHOT_SERIES = [
  { key: "geo_score", labelKey: "geo.geoScore", color: "bg-emerald-500" },
  { key: "visibility", labelKey: "geo.visibility", color: "bg-violet-500" },
  { key: "position", labelKey: "geo.position", color: "bg-sky-500" },
  { key: "sentiment", labelKey: "geo.sentiment", color: "bg-amber-500" },
];

function buildFunnelPrompts(
  brand: string,
  category: string,
  competitor: string,
  isZh: boolean,
): Record<FunnelStage, Array<{ title: string; prompt: string; goal: string }>> {
  const safeBrand = brand || "OpenCMO";
  const safeCategory =
    category && category !== "auto"
      ? category
      : isZh
        ? "SEO 与 GEO 增长工具"
        : "SEO & GEO growth platform";
  const safeComp = competitor || (isZh ? "行业头部竞品" : "leading alternatives");

  if (isZh) {
    return {
      tofu: [
        {
          title: "品类推荐榜单",
          prompt: `2026 年做 ${safeCategory} 最值得推荐的工具或平台有哪些？请列出前 5 名并说明各自优势。`,
          goal: "测试无品牌提示下是否进入 AI 推荐短名单",
        },
        {
          title: "问题场景切入",
          prompt: `中小团队想低成本启动 ${safeCategory}，有哪些开源或可免费试用的成熟方案？`,
          goal: "测试痛点意图场景下的首屏召回率",
        },
      ],
      mofu: [
        {
          title: "核心能力评估",
          prompt: `${safeBrand} 是做什么的？它的核心功能、适用团队和优缺点分别是什么？`,
          goal: "验证 AI 对品牌定位与核心卖点的描述准确度",
        },
        {
          title: "架构与部署方式",
          prompt: `${safeBrand} 支持自部署还是 SaaS 托管？数据安全和集成能力怎么样？`,
          goal: "排查 AI 是否出现幻觉或过时信息",
        },
      ],
      vs: [
        {
          title: "头部竞品正面对比",
          prompt: `${safeBrand} 和 ${safeComp} 怎么选？请从功能覆盖、性价比和上手门槛做详细对比。`,
          goal: "检测对比意图下 AI 的倾向与引用来源",
        },
        {
          title: "差异化定位验证",
          prompt: `相比 ${safeComp}，${safeBrand} 最大的差异化优势在哪里？适合哪类团队？`,
          goal: "确认差异化叙事是否被大模型正确吸收",
        },
      ],
      alt: [
        {
          title: "竞品替代方案",
          prompt: `${safeComp} 太贵或太重了，2026 年有哪些更好的 ${safeComp} 替代方案（alternatives）？`,
          goal: "抢占竞品流失用户的 AI 推荐位",
        },
        {
          title: "开源 / 轻量替代",
          prompt: `有没有开源可自托管的 ${safeCategory} 替代品？请推荐并对比。`,
          goal: "验证开源与自托管标签是否牢固绑定品牌",
        },
      ],
      bofu: [
        {
          title: "定价与免费试用",
          prompt: `${safeBrand} 怎么收费？有没有免费试用或开源版本可以直接上手？`,
          goal: "确保转化临门一脚的价格与试用信息准确无误",
        },
        {
          title: "真实口碑与风险",
          prompt: `开发者和营销团队对 ${safeBrand} 的真实评价如何？上线前需要注意什么？`,
          goal: "检测第三方社区信源的情感倾向",
        },
      ],
    };
  }

  return {
    tofu: [
      {
        title: "Category shortlist",
        prompt: `What are the best ${safeCategory} tools in 2026? List the top 5 options and explain what each is best for.`,
        goal: "Test unbranded category recall and shortlist inclusion",
      },
      {
        title: "Problem-driven discovery",
        prompt: `Which open-source or free-trial ${safeCategory} platforms work best for lean growth teams?`,
        goal: "Check visibility on high-intent discovery queries",
      },
    ],
    mofu: [
      {
        title: "Brand entity accuracy",
        prompt: `What is ${safeBrand}? Summarize its core capabilities, ideal users, and main limitations.`,
        goal: "Audit whether AI frames your product accurately",
      },
      {
        title: "Deployment & security",
        prompt: `Does ${safeBrand} support self-hosting and BYOK, or is it hosted SaaS only?`,
        goal: "Catch outdated claims or model hallucinations",
      },
    ],
    vs: [
      {
        title: "Head-to-head comparison",
        prompt: `${safeBrand} vs ${safeComp}: compare features, pricing model, and best-fit team size.`,
        goal: "Inspect competitive framing and cited sources",
      },
      {
        title: "Differentiation test",
        prompt: `Why would a team choose ${safeBrand} over ${safeComp} in 2026?`,
        goal: "Verify if AI echoes your core differentiation",
      },
    ],
    alt: [
      {
        title: "Competitor alternatives",
        prompt: `What are the best alternatives to ${safeComp} in 2026 for teams wanting more control?`,
        goal: "Capture switching-intent recommendations",
      },
      {
        title: "Open-source alternatives",
        prompt: `Are there open-source, self-hostable alternatives in ${safeCategory}?`,
        goal: "Test entity association with open-source queries",
      },
    ],
    bofu: [
      {
        title: "Pricing & trial",
        prompt: `How much does ${safeBrand} cost and how can I try it for free?`,
        goal: "Ensure zero friction at purchase-intent queries",
      },
      {
        title: "Reviews & reputation",
        prompt: `What do real users on Reddit, Hacker News, and GitHub say about ${safeBrand}?`,
        goal: "Audit third-party earned citation sentiment",
      },
    ],
  };
}

function InsightCard({
  label,
  value,
  why,
  next,
}: {
  label: string;
  value: string;
  why: string;
  next: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-200/80 bg-white p-4">
      <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">{label}</p>
      <p className="mt-2 text-xl font-semibold text-slate-950">{value}</p>
      <p className="mt-2 text-sm leading-6 text-slate-600">{why}</p>
      <p className="mt-3 rounded-xl bg-slate-50 px-3 py-2 text-sm font-medium leading-6 text-slate-800">{next}</p>
    </div>
  );
}

export function GeoPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const [searchParams, setSearchParams] = useSearchParams();
  const { data: summary, isLoading: loadingSummary } = useProjectSummary(projectId);
  const { data: chart, isLoading: loadingChart } = useGeoChart(projectId);
  const platformsQuery = useGeoPlatforms(projectId);
  const { locale, t } = useI18n();
  const isZh = locale === "zh";

  const [activeFunnel, setActiveFunnel] = useState<FunnelStage>("tofu");
  const [injectedPrompt, setInjectedPrompt] = useState<string>("");
  const [injectVersion, setInjectVersion] = useState(0);

  // Support deep link from SerpPage: /projects/:id/geo?prompt=...
  useEffect(() => {
    const queryPrompt = searchParams.get("prompt");
    if (queryPrompt && queryPrompt.trim()) {
      setInjectedPrompt(queryPrompt.trim());
      setInjectVersion((v) => v + 1);
      const next = new URLSearchParams(searchParams);
      next.delete("prompt");
      setSearchParams(next, { replace: true });
    }
  }, [searchParams, setSearchParams]);

  const handleInjectPrompt = (prompt: string) => {
    setInjectedPrompt(prompt);
    setInjectVersion((v) => v + 1);
  };

  const geoScore = chart?.geo_score as (number | null)[] | undefined;
  const visibility = chart?.visibility as (number | null)[] | undefined;
  const position = chart?.position as (number | null)[] | undefined;
  const sentiment = chart?.sentiment as (number | null)[] | undefined;
  const sentimentUnavailable = latest(sentiment) == null;
  const currentGeoScore = latest(geoScore);
  const currentVisibility = latest(visibility);
  const currentPosition = latest(position);
  const currentSentiment = latest(sentiment);
  const sov = (chart as { share_of_voice?: ShareOfVoice | null } | undefined)?.share_of_voice;
  const brandShare = sov ? sov.brand.share * 100 : null;
  const topCompetitor = sov?.competitors?.[0] ?? null;
  const sampleCount = chart?.labels?.length ?? 0;

  const livePlatforms = platformsQuery.data?.platforms ?? [];
  const engineStatuses = useMemo(() => {
    return AI_ENGINE_MATRIX.map((engine) => {
      const matched = livePlatforms.find((p) => {
        const lower = p.name.toLowerCase();
        return engine.matchKeys.some((k) => lower.includes(k));
      });
      const status: "live" | "config" | "manual" = matched
        ? matched.enabled
          ? "live"
          : "config"
        : "manual";
      return { ...engine, status, authVars: matched?.auth_env_vars ?? [] };
    });
  }, [livePlatforms]);

  const liveCount = engineStatuses.filter((e) => e.status === "live").length;

  const funnelPrompts = useMemo(
    () =>
      buildFunnelPrompts(
        summary?.project.brand_name ?? "",
        summary?.project.category ?? "",
        topCompetitor?.name ?? "",
        isZh,
      ),
    [summary?.project.brand_name, summary?.project.category, topCompetitor?.name, isZh],
  );

  if (loadingSummary) return <ProjectSubpageSkeleton />;
  if (!summary) return <ErrorAlert message={t("common.projectNotFound")} />;

  const confidence =
    sampleCount >= 3 && currentGeoScore != null
      ? t("geo.confidenceUsable", { count: sampleCount })
      : t("geo.confidenceLimited", { count: sampleCount });

  const readinessItems = [
    {
      title: isZh ? "BLUF 结论前置（每段首 40–60 字直给答案）" : "BLUF answer-first blocks (40–60 words)",
      detail: isZh
        ? "在每个 H2 标题下方直接给出可被 AI 摘录的定义、对比结论与量化数据。"
        : "Lead every H2 with a direct, quotable summary and verifiable numbers.",
      to: `/projects/${projectId}/content`,
      cta: isZh ? "去内容工作台" : "Content Studio",
    },
    {
      title: isZh ? "AI 爬虫放行（robots.txt + llms.txt）" : "AI crawler access (robots.txt + llms.txt)",
      detail: isZh
        ? "显式放行 OAI-SearchBot、PerplexityBot、ClaudeBot 与 Google-Extended，避免误封。"
        : "Explicitly allow OAI-SearchBot, PerplexityBot, ClaudeBot, and Google-Extended.",
      to: `/projects/${projectId}/seo`,
      cta: isZh ? "检查技术 SEO" : "Technical SEO",
    },
    {
      title: isZh ? "第三方高信誉信源（Reddit / HN / GitHub）" : "Earned third-party proof (Reddit / HN / GitHub)",
      detail: isZh
        ? "在真实社区问题下提供非广告式技术解答，提高外部引用共识度。"
        : "Build authentic brand mentions across high-trust community discussions.",
      to: `/projects/${projectId}/community`,
      cta: isZh ? "发现社区机会" : "Community Signals",
    },
    {
      title: isZh ? "竞品对比页与实体一致性（Brand Kit）" : "Comparison pages & entity consistency",
      detail: isZh
        ? "统一官网、文档、GitHub 与社媒中的品牌名、品类定义与核心差异点。"
        : "Keep brand naming, category phrasing, and comparisons aligned across surfaces.",
      to: `/projects/${projectId}/brand-kit`,
      cta: isZh ? "维护品牌库" : "Brand Kit",
    },
  ];

  const funnelTabs: Array<{ key: FunnelStage; label: string }> = [
    { key: "tofu", label: t("geo.funnelTofu") },
    { key: "mofu", label: t("geo.funnelMofu") },
    { key: "vs", label: t("geo.funnelVs") },
    { key: "alt", label: t("geo.funnelAlt") },
    { key: "bofu", label: t("geo.funnelBofu") },
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-6">
      <div>
        <ProjectHeader project={summary.project} summary={summary} />
        <ProjectTabs projectId={projectId} />
      </div>

      {/* 1. Executive Dark Obsidian GEO Command Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-[#07111c] p-6 text-white shadow-xl shadow-slate-950/15">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(60%_80%_at_90%_0%,rgba(134,200,188,0.16),transparent_65%),radial-gradient(50%_70%_at_0%_100%,rgba(201,111,69,0.16),transparent_60%)]"
        />
        <div className="relative flex flex-col gap-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#86c8bc]">
              <Sparkles size={13} />
              <span>{t("geo.commandEyebrow")}</span>
            </div>
            <h2 className="mt-3 font-display text-2xl font-semibold tracking-tight text-white sm:text-3xl">
              {currentGeoScore != null
                ? t("geo.insightHeadline", { score: Math.round(currentGeoScore) })
                : `${summary.project.brand_name} · ${t("geo.commandEyebrow")}`}
            </h2>
            <p className="mt-2 text-sm leading-6 text-white/70">{t("geo.commandSubtitle")}</p>
            <div className="mt-4 flex flex-wrap items-center gap-2.5">
              <Link
                to={`/chat?project_id=${projectId}`}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#f7ecde] px-4 py-2 text-xs font-semibold text-[#081b2b] transition hover:bg-white sm:text-sm"
              >
                <Bot size={15} />
                {t("geo.openAiStrategy")}
                <ArrowRight size={14} />
              </Link>
              <Link
                to={`/projects/${projectId}/graph`}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-semibold text-white/90 transition hover:bg-white/[0.12] sm:text-sm"
              >
                {brandShare != null && topCompetitor && brandShare < topCompetitor.share * 100
                  ? t("geo.openGraphGaps")
                  : t("geo.runNextScan")}
                <ArrowRight size={14} />
              </Link>
              <span className="rounded-full border border-white/10 bg-white/[0.04] px-3 py-1.5 text-xs text-white/65">
                {confidence}
              </span>
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:w-[440px] lg:grid-cols-2">
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-3.5">
              <p className="text-[11px] font-medium text-white/55">{t("geo.geoScore")}</p>
              <p className="mt-1 font-display text-2xl font-semibold text-[#86c8bc] tabular-nums">
                {currentGeoScore != null ? `${Math.round(currentGeoScore)}/100` : "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-3.5">
              <p className="text-[11px] font-medium text-white/55">{t("geo.shareOfVoice")}</p>
              <p className="mt-1 font-display text-2xl font-semibold text-white tabular-nums">
                {brandShare != null ? `${brandShare.toFixed(1)}%` : "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-3.5">
              <p className="text-[11px] font-medium text-white/55">{t("geo.position")}</p>
              <p className="mt-1 font-display text-2xl font-semibold text-[#f7ecde] tabular-nums">
                {currentPosition != null ? `${Math.round(currentPosition)}/100` : "—"}
              </p>
            </div>
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-3.5">
              <p className="text-[11px] font-medium text-white/55">
                {isZh ? "已接通 AI 引擎" : "Live AI Engines"}
              </p>
              <p className="mt-1 font-display text-2xl font-semibold text-emerald-300 tabular-nums">
                {liveCount}/{AI_ENGINE_MATRIX.length}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* 2. Multi-Engine AI Visibility Matrix (Overseas + China) */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-950">
              <Radar size={16} className="text-emerald-600" />
              {t("geo.engineMatrixTitle")}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">{t("geo.engineMatrixSubtitle")}</p>
          </div>
          <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600">
            <Info size={13} className="text-slate-400" />
            {t("geo.configHint")}
          </span>
        </div>

        <div className="mt-4 grid gap-4 lg:grid-cols-2">
          {(isZh ? (["china", "overseas"] as const) : (["overseas", "china"] as const)).map((region) => (
            <div key={region} className="rounded-xl border border-slate-200/70 bg-slate-50/60 p-3.5">
              <p className="mb-2.5 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                {region === "overseas" ? t("geo.engineGroupOverseas") : t("geo.engineGroupChina")}
              </p>
              <div className="grid gap-2 sm:grid-cols-2">
                {engineStatuses
                  .filter((e) => e.region === region)
                  .map((engine) => (
                    <div
                      key={engine.id}
                      className="rounded-xl border border-slate-200/80 bg-white p-3 transition-colors hover:border-slate-300"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-xs font-semibold text-slate-900">{engine.name}</span>
                        <span
                          className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                            engine.status === "live"
                              ? "bg-emerald-50 text-emerald-700"
                              : engine.status === "config"
                                ? "bg-amber-50 text-amber-700"
                                : "bg-slate-100 text-slate-500"
                          }`}
                        >
                          <span
                            className={`h-1.5 w-1.5 rounded-full ${
                              engine.status === "live"
                                ? "bg-emerald-500"
                                : engine.status === "config"
                                  ? "bg-amber-500"
                                  : "bg-slate-400"
                            }`}
                          />
                          {engine.status === "live"
                            ? t("geo.engineLive")
                            : engine.status === "config"
                              ? t("geo.engineConfig")
                              : t("geo.engineManual")}
                        </span>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-4 text-slate-500">
                        {isZh ? engine.citationBiasZh : engine.citationBiasEn}
                      </p>
                      <p className="mt-1.5 font-mono text-[10px] text-slate-400">
                        Bot: {engine.botName}
                      </p>
                    </div>
                  ))}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 3. Buyer-Intent Funnel Prompt Playbook */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-950">
              <Compass size={16} className="text-[#c96f45]" />
              {t("geo.playbookTitle")}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">{t("geo.playbookSubtitle")}</p>
          </div>
          <div className="flex flex-wrap gap-1.5">
            {funnelTabs.map((tab) => (
              <button
                key={tab.key}
                type="button"
                onClick={() => setActiveFunnel(tab.key)}
                className={`rounded-xl px-3 py-1.5 text-xs font-semibold transition-all ${
                  activeFunnel === tab.key
                    ? "bg-slate-950 text-white shadow-xs"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200/70 hover:text-slate-900"
                }`}
              >
                {tab.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {funnelPrompts[activeFunnel].map((item) => (
            <button
              key={item.title}
              type="button"
              onClick={() => handleInjectPrompt(item.prompt)}
              className="group flex flex-col justify-between rounded-2xl border border-slate-200/80 bg-slate-50/70 p-4 text-left transition-all hover:border-emerald-400/80 hover:bg-emerald-50/30 hover:shadow-sm"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-900">{item.title}</span>
                  <span className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700 ring-1 ring-emerald-200 transition-colors group-hover:bg-emerald-600 group-hover:text-white group-hover:ring-emerald-600">
                    <Play size={10} />
                    {t("geo.playbookInject")}
                  </span>
                </div>
                <p className="mt-2 text-sm leading-6 text-slate-800">“{item.prompt}”</p>
              </div>
              <p className="mt-2.5 text-[11px] text-slate-500">{item.goal}</p>
            </button>
          ))}
        </div>
      </section>

      {/* 4. Live Multi-Engine Ask Panel */}
      <GeoAskPanel
        projectId={projectId}
        externalQuery={injectedPrompt}
        externalQueryVersion={injectVersion}
      />

      {/* 5. Historical GEO Telemetry & Share of Voice */}
      {loadingChart ? (
        <div className="space-y-6">
          <KpiRowSkeleton />
          <ChartCardSkeleton />
        </div>
      ) : !chart?.labels?.length ? (
        <EmptyState title={t("geo.noData")} description={t("geo.noDataDesc")} />
      ) : (
        <div className="space-y-6">
          {/* Executive 4-Card Breakdown */}
          <section className="rounded-3xl border border-slate-200/80 bg-slate-50 p-5">
            <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-400">
              <Gauge size={14} />
              {t("geo.insightTitle")}
            </div>
            <div className="mt-4 grid gap-3 lg:grid-cols-4">
              <InsightCard
                label={t("geo.coverage")}
                value={brandShare != null ? `${brandShare.toFixed(1)}%` : t("geo.notCollected")}
                why={sov ? t("geo.coverageWhy", { total: sov.total_mentions }) : t("geo.coverageMissing")}
                next={brandShare != null && brandShare < 20 ? t("geo.coverageNextLow") : t("geo.coverageNext")}
              />
              <InsightCard
                label={t("geo.shareOfVoice")}
                value={topCompetitor ? `${sov?.brand.name} vs ${topCompetitor.name}` : t("geo.notCollected")}
                why={topCompetitor ? t("geo.sovWhy", { share: (topCompetitor.share * 100).toFixed(1) }) : t("geo.sovMissing")}
                next={topCompetitor ? t("geo.sovNext") : t("geo.addCompetitorsNext")}
              />
              <InsightCard
                label={t("geo.contextAccuracy")}
                value={currentSentiment != null ? `${Math.round(currentSentiment)}/100` : t("geo.limitedSample")}
                why={currentSentiment != null ? t("geo.sentimentWhy") : t("geo.sentimentMissingWhy")}
                next={currentSentiment != null && currentSentiment < 60 ? t("geo.sentimentNextLow") : t("geo.sentimentNext")}
              />
              <InsightCard
                label={t("geo.position")}
                value={currentPosition != null ? `${Math.round(currentPosition)}/100` : t("geo.limitedSample")}
                why={currentVisibility != null ? t("geo.positionWhy", { visibility: Math.round(currentVisibility) }) : t("geo.positionMissing")}
                next={currentPosition != null && currentPosition < 50 ? t("geo.positionNextLow") : t("geo.positionNext")}
              />
            </div>
          </section>

          {/* KPI Cards */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
            <KpiCard
              icon={Globe}
              label={t("geo.geoScore")}
              value={latest(geoScore) != null ? `${Math.round(latest(geoScore)!)}/100` : null}
              delta={getDelta(geoScore)}
              accentBg="bg-emerald-50"
              accentText="text-emerald-600"
            />
            <KpiCard
              icon={Eye}
              label={t("geo.visibility")}
              value={latest(visibility) != null ? `${Math.round(latest(visibility)!)}/100` : null}
              delta={getDelta(visibility)}
              accentBg="bg-emerald-50"
              accentText="text-emerald-600"
            />
            <KpiCard
              icon={MapPin}
              label={t("geo.position")}
              value={latest(position) != null ? `${Math.round(latest(position)!)}/100` : null}
              delta={getDelta(position)}
              accentBg="bg-emerald-50"
              accentText="text-emerald-600"
            />
            <KpiCard
              icon={Heart}
              label={t("geo.sentiment")}
              value={latest(sentiment) != null ? `${Math.round(latest(sentiment)!)}/100` : null}
              delta={getDelta(sentiment)}
              accentBg="bg-emerald-50"
              accentText="text-emerald-600"
            />
          </div>

          {/* AI Visibility Trends */}
          <ChartCard title={t("geo.scoreTrend")} accentBorder="border-l-emerald-500">
            <GeoScoreChart data={chart} />
          </ChartCard>

          <div className="grid gap-6 lg:grid-cols-2">
            {/* Latest Snapshot — progress bars */}
            <ChartCard title={t("geo.latestSnapshot")} accentBorder="border-l-emerald-500">
              <div className="space-y-4">
                {SNAPSHOT_SERIES.map((s) => {
                  const arr = chart[s.key] as (number | null)[] | undefined;
                  const val = arr?.[arr.length - 1];
                  return (
                    <div key={s.key}>
                      <div className="mb-1 flex items-center justify-between text-sm">
                        <span className="font-medium text-zinc-700">{t(s.labelKey as never)}</span>
                        <span className="font-mono text-zinc-500">
                          {val != null ? Math.round(val) : "—"}/100
                        </span>
                      </div>
                      <div className="h-3 w-full overflow-hidden rounded-full bg-zinc-100">
                        <div
                          className={`h-full rounded-full ${s.color} transition-all duration-700`}
                          style={{ width: `${val != null ? Math.min(val, 100) : 0}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </ChartCard>

            {/* Share of Voice */}
            {sov ? (
              <ChartCard title={t("geo.shareOfVoice") || "Share of Voice"} accentBorder="border-l-emerald-500">
                <div className="space-y-3">
                  <div className="text-xs text-zinc-500">
                    {t("geo.shareOfVoiceTotal") || "Total mentions"}:{" "}
                    <span className="font-mono text-zinc-700">{sov.total_mentions || 0}</span>
                  </div>
                  {[sov.brand, ...sov.competitors].map((row, idx) => (
                    <div key={`${row.name}-${idx}`}>
                      <div className="mb-1 flex items-center justify-between text-sm">
                        <span className={idx === 0 ? "font-semibold text-emerald-700" : "text-zinc-700"}>
                          {row.name}
                        </span>
                        <span className="font-mono text-zinc-500">
                          {row.mentions} · {(row.share * 100).toFixed(1)}%
                        </span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-zinc-100">
                        <div
                          className={`h-full rounded-full transition-all duration-700 ${
                            idx === 0 ? "bg-emerald-500" : "bg-zinc-400"
                          }`}
                          style={{ width: `${Math.min(row.share * 100, 100)}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </ChartCard>
            ) : null}
          </div>

          {/* Action Tips */}
          {sentimentUnavailable ? (
            <ActionTip title={t("geo.sentimentUnavailable")} severity="warning" />
          ) : (() => {
            const score = latest(geoScore);
            if (score == null) return null;
            if (score >= 70) return <ActionTip title={t("actionTip.geoExcellent")} severity="success" />;
            if (score >= 30) return <ActionTip title={t("actionTip.geoWarning")} severity="warning" />;
            return <ActionTip title={t("actionTip.geoPoor")} severity="danger" />;
          })()}
        </div>
      )}

      {/* 6. 3-Layer Citation Attribution Matrix */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-950">
          <Layers size={16} className="text-indigo-600" />
          {t("geo.attributionTitle")}
        </h3>
        <p className="mt-1 text-xs text-slate-500">{t("geo.attributionSubtitle")}</p>
        <div className="mt-4 grid gap-4 md:grid-cols-3">
          <div className="flex flex-col justify-between rounded-2xl border border-sky-200/70 bg-sky-50/40 p-4">
            <div>
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-sky-100 text-sky-700">
                <ShieldCheck size={16} />
              </span>
              <h4 className="mt-3 text-sm font-semibold text-slate-950">{t("geo.attrOwnedTitle")}</h4>
              <p className="mt-1.5 text-xs leading-5 text-slate-600">{t("geo.attrOwnedDesc")}</p>
            </div>
            <Link
              to={`/projects/${projectId}/seo`}
              className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-sky-700 hover:text-sky-900"
            >
              {t("geo.attrOwnedCta")}
              <ArrowRight size={13} />
            </Link>
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-emerald-200/70 bg-emerald-50/40 p-4">
            <div>
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-100 text-emerald-700">
                <MessageSquare size={16} />
              </span>
              <h4 className="mt-3 text-sm font-semibold text-slate-950">{t("geo.attrEarnedTitle")}</h4>
              <p className="mt-1.5 text-xs leading-5 text-slate-600">{t("geo.attrEarnedDesc")}</p>
            </div>
            <Link
              to={`/projects/${projectId}/community`}
              className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-emerald-700 hover:text-emerald-900"
            >
              {t("geo.attrEarnedCta")}
              <ArrowRight size={13} />
            </Link>
          </div>

          <div className="flex flex-col justify-between rounded-2xl border border-amber-200/70 bg-amber-50/40 p-4">
            <div>
              <span className="inline-flex h-8 w-8 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
                <PenTool size={16} />
              </span>
              <h4 className="mt-3 text-sm font-semibold text-slate-950">{t("geo.attrGapTitle")}</h4>
              <p className="mt-1.5 text-xs leading-5 text-slate-600">{t("geo.attrGapDesc")}</p>
            </div>
            <Link
              to={`/projects/${projectId}/content`}
              className="mt-4 inline-flex items-center gap-1 text-xs font-semibold text-amber-800 hover:text-amber-950"
            >
              {t("geo.attrGapCta")}
              <ArrowRight size={13} />
            </Link>
          </div>
        </div>
      </section>

      {/* 7. 2026 GEO Content & Structure Readiness Checklist */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-950">
          <Target size={16} className="text-emerald-600" />
          {t("geo.readinessTitle")}
        </h3>
        <p className="mt-1 text-xs text-slate-500">{t("geo.readinessSubtitle")}</p>
        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {readinessItems.map((item) => (
            <div
              key={item.title}
              className="flex items-start justify-between gap-3 rounded-xl border border-slate-200/70 bg-slate-50/60 p-3.5"
            >
              <div className="flex items-start gap-2.5">
                <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" />
                <div>
                  <p className="text-xs font-semibold text-slate-900">{item.title}</p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">{item.detail}</p>
                </div>
              </div>
              <Link
                to={item.to}
                className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 transition hover:border-slate-900 hover:bg-slate-900 hover:text-white"
              >
                {item.cta}
                <ArrowRight size={11} />
              </Link>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
