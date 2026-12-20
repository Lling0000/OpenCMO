import { Link, useParams } from "react-router";
import { useProjectSummary } from "../hooks/useProject";
import { useSeoChart } from "../hooks/useSeoData";
import { ProjectSubpageSkeleton, ChartCardSkeleton } from "../components/common/Skeleton";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { EmptyState } from "../components/common/EmptyState";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { KpiCard } from "../components/common/KpiCard";
import { ChartCard } from "../components/common/ChartCard";
import { SeoPerformanceChart } from "../components/charts/SeoPerformanceChart";
import { CwvMiniChart } from "../components/charts/CwvMiniChart";
import { useI18n } from "../i18n";
import { ActionTip } from "../components/common/ActionTip";
import {
  ArrowRight,
  Bot,
  CheckCircle2,
  ExternalLink,
  FileCode2,
  Gauge,
  Info,
  MousePointerClick,
  Move,
  Search,
  ShieldAlert,
  ShieldCheck,
  Sparkles,
  Timer,
  Zap,
} from "lucide-react";

function getCwvStatus(value: number | null | undefined, good: number, poor: number): "good" | "warning" | "poor" {
  if (value == null) return "warning";
  return value <= good ? "good" : value <= poor ? "warning" : "poor";
}

function getDelta(arr: (number | null)[] | undefined): number | null {
  if (!arr || arr.length < 2) return null;
  const curr = arr[arr.length - 1];
  const prev = arr[arr.length - 2];
  if (curr == null || prev == null || prev === 0) return null;
  return ((curr - prev) / Math.abs(prev)) * 100;
}

function getOrigin(url: string): string | null {
  try {
    return new URL(url).origin;
  } catch {
    return null;
  }
}

export function SeoPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data: summary, isLoading: loadingSummary } = useProjectSummary(projectId);
  const { data: chart, isLoading: loadingChart } = useSeoChart(projectId);
  const { locale, t } = useI18n();
  const isZh = locale === "zh";

  if (loadingSummary) return <ProjectSubpageSkeleton />;
  if (!summary) return <ErrorAlert message={t("common.projectNotFound")} />;

  const perf = chart?.performance as (number | null)[] | undefined;
  const lcpMs = chart?.lcp as (number | null)[] | undefined;
  const cls = chart?.cls as (number | null)[] | undefined;
  const tbt = chart?.tbt as (number | null)[] | undefined;
  const inp = chart?.inp as (number | null)[] | undefined;
  const hsts = chart?.has_hsts as (boolean | null)[] | undefined;
  const sec = chart?.has_security_headers as (boolean | null)[] | undefined;
  const pagespeedAvail = chart?.pagespeed_available as (boolean | null)[] | undefined;

  // PageSpeed returns LCP in ms; UI thresholds (2.5s/4s) and labels expect seconds.
  const lcp = lcpMs?.map((v) => (v != null ? v / 1000 : null));

  const latestPerf = perf?.[perf.length - 1];
  const latestLcp = lcp?.[lcp.length - 1];
  const latestCls = cls?.[cls.length - 1];
  const latestTbt = tbt?.[tbt.length - 1];
  const latestInp = inp?.[inp.length - 1];
  const latestHsts = hsts?.[hsts.length - 1];
  const latestSec = sec?.[sec.length - 1];
  const latestPagespeed = pagespeedAvail?.[pagespeedAvail.length - 1];

  const origin = getOrigin(summary.project.url);

  const aiReadinessChecks = [
    {
      title: isZh ? "robots.txt AI 爬虫显式放行" : "Explicit AI Bot Allowlist in robots.txt",
      detail: isZh
        ? "允许 OAI-SearchBot、ChatGPT-User、PerplexityBot、ClaudeBot 与 Google-Extended，同时屏蔽后台路由。"
        : "Allow OAI-SearchBot, ChatGPT-User, PerplexityBot, ClaudeBot, and Google-Extended while blocking private routes.",
      tag: "Crawl",
      status: "check" as const,
      href: origin ? `${origin}/robots.txt` : undefined,
    },
    {
      title: isZh ? "llms.txt & llms-full.txt 机器摘要" : "llms.txt & llms-full.txt Machine Index",
      detail: isZh
        ? "提供纯 Markdown 产品定位、核心能力、定价与 FAQ，避免返回 HTML 软 404。"
        : "Expose clean Markdown product facts, capabilities, and Q&A without SPA HTML soft-404 fallbacks.",
      tag: "GEO",
      status: "check" as const,
      href: origin ? `${origin}/llms.txt` : undefined,
    },
    {
      title: isZh ? "Schema.org @graph 实体图谱" : "Schema.org @graph Entity Graph",
      detail: isZh
        ? "用 JSON-LD 联动 Organization、SoftwareApplication、WebSite 与 FAQPage，绑定 GitHub 与官网实体。"
        : "Link Organization, SoftwareApplication, WebSite, and FAQPage via JSON-LD with sameAs references.",
      tag: "Entity",
      status: "check" as const,
    },
    {
      title: isZh ? "SSR / 静态 HTML 首屏可读性" : "SSR / Raw HTML First-Paint Readability",
      detail: isZh
        ? "许多 AI 爬虫不执行复杂前端 JS；确保关键产品文案直接存在于原始 HTML 响应中。"
        : "Many AI fetchers skip heavy JS execution—keep core product copy readable in initial HTML.",
      tag: "Render",
      status: "check" as const,
    },
    {
      title: isZh ? "Canonical 与多语言 Hreflang" : "Canonical & Multilingual Hreflang",
      detail: isZh
        ? "中英文页面互指 hreflang 并声明唯一 canonical，避免重复收录拆分权重。"
        : "Cross-link localized versions with hreflang and clean canonical URLs to prevent authority split.",
      tag: "Index",
      status: "check" as const,
      href: origin ? `${origin}/sitemap.xml` : undefined,
    },
    {
      title: isZh ? "BLUF 结论前置 + 量化数据密度" : "BLUF Answer-First Structure & Data Density",
      detail: isZh
        ? "每个 H2 小节首段 40–60 字直给结论并附带具体数字与来源，提升大模型摘录率。"
        : "Open each H2 with a direct 40–60 word answer plus concrete statistics to boost AI citation odds.",
      tag: "Content",
      status: "check" as const,
    },
    {
      title: isZh ? "HSTS 传输安全基线" : "HTTPS & HSTS Transport Baseline",
      detail: isZh
        ? "强制 HTTPS 与 Strict-Transport-Security 响应头，提升搜索引擎与企业买家信任分。"
        : "Enforce HTTPS and Strict-Transport-Security headers for crawl trust and security posture.",
      tag: "Security",
      status: latestHsts === true ? ("pass" as const) : latestHsts === false ? ("warn" as const) : ("check" as const),
    },
    {
      title: isZh ? "安全响应头（X-Frame / CSP）" : "Security Headers (X-Frame / CSP)",
      detail: isZh
        ? "配置 X-Frame-Options 与 Content-Security-Policy，减少安全扣分与恶意嵌入风险。"
        : "Configure X-Frame-Options and Content-Security-Policy to strengthen technical site health.",
      tag: "Security",
      status: latestSec === true ? ("pass" as const) : latestSec === false ? ("warn" as const) : ("check" as const),
    },
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500 space-y-6">
      <div>
        <ProjectHeader project={summary.project} summary={summary} />
        <ProjectTabs projectId={projectId} />
      </div>

      {/* 1. Executive Dark Obsidian Technical SEO & AI Crawler Banner */}
      <section className="relative overflow-hidden rounded-3xl border border-slate-800 bg-[#07111c] p-6 text-white shadow-xl shadow-slate-950/15">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-0 bg-[radial-gradient(55%_80%_at_95%_0%,rgba(56,189,248,0.16),transparent_65%),radial-gradient(50%_70%_at_0%_100%,rgba(134,200,188,0.14),transparent_60%)]"
        />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.16em] text-sky-300">
              <Gauge size={13} />
              <span>{t("seo.commandEyebrow")}</span>
            </div>
            <h2 className="mt-3 font-display text-2xl font-semibold tracking-tight text-white sm:text-3xl">
              {latestPerf != null
                ? `${summary.project.brand_name} · SEO ${Math.round(latestPerf * 100)}%`
                : `${summary.project.brand_name} · ${t("seo.commandEyebrow")}`}
            </h2>
            <p className="mt-2 text-sm leading-6 text-white/70">{t("seo.commandSubtitle")}</p>
            <div className="mt-4 flex flex-wrap gap-2.5">
              <Link
                to={`/projects/${projectId}/geo`}
                className="inline-flex items-center gap-1.5 rounded-full bg-[#f7ecde] px-4 py-2 text-xs font-semibold text-[#081b2b] transition hover:bg-white sm:text-sm"
              >
                <Sparkles size={14} />
                {t("seo.jumpToGeo")}
                <ArrowRight size={14} />
              </Link>
              <Link
                to={`/projects/${projectId}/serp`}
                className="inline-flex items-center gap-1.5 rounded-full border border-white/15 bg-white/[0.06] px-4 py-2 text-xs font-semibold text-white/90 transition hover:bg-white/[0.12] sm:text-sm"
              >
                <Search size={14} />
                {t("seo.jumpToSerp")}
                <ArrowRight size={14} />
              </Link>
            </div>
          </div>

          {origin && (
            <div className="rounded-2xl border border-white/10 bg-white/[0.05] p-4 lg:w-[390px]">
              <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/55">
                {t("seo.quickInspectLabel")}
              </p>
              <div className="mt-3 grid grid-cols-2 gap-2">
                {["/robots.txt", "/llms.txt", "/llms-full.txt", "/sitemap.xml"].map((ep) => (
                  <a
                    key={ep}
                    href={`${origin}${ep}`}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center justify-between gap-1.5 whitespace-nowrap rounded-xl border border-white/12 bg-white/[0.06] px-2.5 py-2 font-mono text-[11px] text-white/85 transition hover:border-sky-300/60 hover:bg-white/[0.12] hover:text-white"
                  >
                    <span>{ep}</span>
                    <ExternalLink size={11} className="shrink-0 opacity-70" />
                  </a>
                ))}
              </div>
            </div>
          )}
        </div>
      </section>

      {/* 2. Core Web Vitals & Technical Telemetry */}
      {loadingChart ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
            {Array.from({ length: 4 }).map((_, i) => (
              <ChartCardSkeleton key={i} height={88} />
            ))}
          </div>
          <ChartCardSkeleton />
        </div>
      ) : !chart?.labels?.length ? (
        <EmptyState title={t("seo.noData")} description={t("seo.noDataDesc")} />
      ) : (
        <div className="space-y-6">
          {/* KPI Cards */}
          <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
            <KpiCard
              icon={Gauge}
              label={t("score.seoScore")}
              value={latestPerf != null ? `${Math.round(latestPerf * 100)}%` : null}
              delta={getDelta(perf)}
              status={latestPerf != null ? (latestPerf >= 0.9 ? "good" : latestPerf >= 0.5 ? "warning" : "poor") : undefined}
              accentBg="bg-sky-50"
              accentText="text-sky-600"
            />
            <KpiCard
              icon={Timer}
              label={t("seo.metric.lcp")}
              value={latestLcp != null ? `${latestLcp.toFixed(1)}s` : null}
              delta={getDelta(lcp)}
              status={getCwvStatus(latestLcp, 2.5, 4)}
              accentBg="bg-sky-50"
              accentText="text-sky-600"
            />
            <KpiCard
              icon={Move}
              label={t("seo.metric.cls")}
              value={latestCls != null ? latestCls.toFixed(3) : null}
              delta={getDelta(cls)}
              status={getCwvStatus(latestCls, 0.1, 0.25)}
              accentBg="bg-sky-50"
              accentText="text-sky-600"
            />
            <KpiCard
              icon={Zap}
              label={t("seo.metric.tbt")}
              value={latestTbt != null ? `${Math.round(latestTbt)}ms` : null}
              delta={getDelta(tbt)}
              status={getCwvStatus(latestTbt, 200, 600)}
              accentBg="bg-sky-50"
              accentText="text-sky-600"
            />
          </div>

          {/* INP + Security headers strip */}
          {(latestInp != null || latestHsts != null || latestSec != null) && (
            <div className="grid grid-cols-1 gap-3 md:grid-cols-3">
              {latestInp != null && (
                <KpiCard
                  icon={MousePointerClick}
                  label={t("seo.metric.inp") || "INP (CrUX field)"}
                  value={`${Math.round(latestInp)}ms`}
                  delta={getDelta(inp)}
                  status={getCwvStatus(latestInp, 200, 500)}
                  accentBg="bg-indigo-50"
                  accentText="text-indigo-600"
                />
              )}
              {latestHsts != null && (
                <KpiCard
                  icon={latestHsts ? ShieldCheck : ShieldAlert}
                  label={t("seo.metric.hsts") || "HSTS"}
                  value={latestHsts ? (t("common.present") || "Present") : (t("common.missing") || "Missing")}
                  status={latestHsts ? "good" : "warning"}
                  accentBg={latestHsts ? "bg-emerald-50" : "bg-amber-50"}
                  accentText={latestHsts ? "text-emerald-600" : "text-amber-600"}
                />
              )}
              {latestSec != null && (
                <KpiCard
                  icon={latestSec ? ShieldCheck : ShieldAlert}
                  label={t("seo.metric.securityHeaders") || "X-Frame / CSP"}
                  value={latestSec ? (t("common.present") || "Present") : (t("common.missing") || "Missing")}
                  status={latestSec ? "good" : "warning"}
                  accentBg={latestSec ? "bg-emerald-50" : "bg-amber-50"}
                  accentText={latestSec ? "text-emerald-600" : "text-amber-600"}
                />
              )}
            </div>
          )}

          {latestPagespeed === false && (
            <div className="flex items-center gap-2 rounded-xl bg-amber-50 px-3.5 py-2.5 text-sm text-amber-800">
              <Info className="h-4 w-4 shrink-0" />
              <span>
                {t("seo.pagespeedUnavailable") ||
                  "PageSpeed Insights data unavailable for this scan — performance metrics use neutral fallback values. Add PAGESPEED_API_KEY to get real Core Web Vitals."}
              </span>
            </div>
          )}

          {/* Performance Score Trend */}
          <ChartCard title={t("score.seoScore")} accentBorder="border-l-sky-500">
            <SeoPerformanceChart data={chart} />
          </ChartCard>

          {/* Core Web Vitals — individual mini charts */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <ChartCard title={t("seo.metric.lcpFull")} accentBorder="border-l-sky-400">
              <CwvMiniChart
                data={chart.labels.map((label, i) => ({ date: label, value: (lcp as (number | null)[])[i] ?? null }))}
                label={t("seo.metric.lcp")}
                color="#0ea5e9"
                thresholds={[2.5, 4]}
                unit="s"
              />
            </ChartCard>
            <ChartCard title={t("seo.metric.clsFull")} accentBorder="border-l-violet-400">
              <CwvMiniChart
                data={chart.labels.map((label, i) => ({ date: label, value: (cls as (number | null)[])[i] ?? null }))}
                label={t("seo.metric.cls")}
                color="#8b5cf6"
                thresholds={[0.1, 0.25]}
                unit=""
              />
            </ChartCard>
            <ChartCard title={t("seo.metric.tbtFull")} accentBorder="border-l-amber-400">
              <CwvMiniChart
                data={chart.labels.map((label, i) => ({ date: label, value: (tbt as (number | null)[])[i] ?? null }))}
                label={t("seo.metric.tbt")}
                color="#f59e0b"
                thresholds={[200, 600]}
                unit="ms"
              />
            </ChartCard>
          </div>

          {/* Action Tips */}
          {latestPerf != null && latestPerf >= 0.9 ? (
            <ActionTip title={t("actionTip.seoExcellent")} severity="success" />
          ) : latestPerf != null && latestPerf < 0.5 ? (
            <ActionTip title={t("actionTip.seoPoor")} severity="danger" />
          ) : latestPerf != null ? (
            <ActionTip title={t("actionTip.seoWarning")} severity="warning" />
          ) : null}
          {latestLcp != null && latestLcp > 4 ? (
            <ActionTip title={t("actionTip.lcpSlow")} severity="warning" />
          ) : null}
          {latestCls != null && latestCls > 0.25 ? (
            <ActionTip title={t("actionTip.clsHigh")} severity="warning" />
          ) : null}
        </div>
      )}

      {/* 3. 2026 AI Crawler & Technical GEO Readiness Matrix (Always accessible) */}
      <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-950">
              <Bot size={16} className="text-sky-600" />
              {t("seo.aiReadinessTitle")}
            </h3>
            <p className="mt-0.5 text-xs text-slate-500">{t("seo.aiReadinessSubtitle")}</p>
          </div>
          <span className="inline-flex w-fit items-center gap-1 rounded-full bg-sky-50 px-3 py-1 text-xs font-semibold text-sky-700">
            <FileCode2 size={13} />
            8-Point AI Crawl Audit
          </span>
        </div>

        <div className="mt-4 grid gap-3 md:grid-cols-2">
          {aiReadinessChecks.map((item) => (
            <div
              key={item.title}
              className="flex items-start justify-between gap-3 rounded-xl border border-slate-200/75 bg-slate-50/60 p-3.5"
            >
              <div className="flex items-start gap-2.5">
                {item.status === "pass" ? (
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" />
                ) : item.status === "warn" ? (
                  <ShieldAlert size={16} className="mt-0.5 shrink-0 text-amber-600" />
                ) : (
                  <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-sky-600" />
                )}
                <div>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <p className="text-xs font-semibold text-slate-900">{item.title}</p>
                    <span className="rounded-md bg-white px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-slate-500 ring-1 ring-slate-200">
                      {item.tag}
                    </span>
                  </div>
                  <p className="mt-1 text-xs leading-5 text-slate-500">{item.detail}</p>
                </div>
              </div>
              {item.href && (
                <a
                  href={item.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex shrink-0 items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-slate-700 transition hover:border-slate-900 hover:bg-slate-900 hover:text-white"
                >
                  {isZh ? "查看" : "Open"}
                  <ExternalLink size={11} />
                </a>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
