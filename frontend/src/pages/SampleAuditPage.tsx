import { ArrowRight, Bot, CheckCircle2, GitBranch, Globe, MessageSquareText, Search } from "lucide-react";
import { Link } from "react-router";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SiteFooter } from "../components/layout/SiteFooter";
import { ProjectCommandCenter } from "../components/project/ProjectCommandCenter";
import { ScorePanel } from "../components/project/ScorePanel";
import { useI18n } from "../i18n";
import type { TranslationKey } from "../i18n";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import type { LatestReports, LatestScans, MonitoringSummary, Project, ReportRecord } from "../types";
import type { NextAction } from "../api/projects";
import { PUBLIC_HOME_NAV, getSampleAuditPath } from "../content/marketing";

const SAMPLE_PROJECT: Project = {
  id: 9001,
  brand_name: "FluxKV",
  url: "https://fluxkv.dev",
  category: "Open-source feature flagging for developers",
};

const SAMPLE_NOW_MS = Date.now();
const sampleIsoAgo = (minutesAgo: number) =>
  new Date(SAMPLE_NOW_MS - minutesAgo * 60 * 1000).toISOString();

const SAMPLE_LATEST: LatestScans = {
  seo: { scanned_at: sampleIsoAgo(22), score: 0.58 },
  geo: { scanned_at: sampleIsoAgo(18), score: 42 },
  community: { scanned_at: sampleIsoAgo(15), total_hits: 18 },
  serp: [
    { keyword: "open-source feature flags", position: 11, checked_at: sampleIsoAgo(20) },
    { keyword: "self-hosted feature flags", position: 14, checked_at: sampleIsoAgo(20) },
    { keyword: "flagsmith alternative", position: 9, checked_at: sampleIsoAgo(20) },
    { keyword: "feature flags for Kubernetes", position: 17, checked_at: sampleIsoAgo(20) },
  ],
};

const SAMPLE_MONITORING: MonitoringSummary = {
  run_id: 118,
  status: "completed",
  summary: "Sample audit generated from a seeded full-monitoring run.",
  created_at: sampleIsoAgo(24),
  completed_at: sampleIsoAgo(12),
  findings_count: 7,
  recommendations_count: 5,
};

const SAMPLE_REPORT_HUMAN: ReportRecord = {
  id: 901,
  project_id: 9001,
  kind: "strategic",
  audience: "human",
  locale: "en",
  version: 3,
  is_latest: true,
  source_run_id: 118,
  window_start: "2026-04-06T00:00:00Z",
  window_end: "2026-04-13T00:00:00Z",
  generation_status: "completed",
  status: "completed",
  content: "Sample strategic report content.",
  content_html: "<p>Sample strategic report content.</p>",
  meta: { window_days: 7, sample_count: 18 },
  created_at: "2026-04-13T09:42:00Z",
};

const SAMPLE_REPORTS: LatestReports = {
  strategic: {
    human: SAMPLE_REPORT_HUMAN,
    agent: { ...SAMPLE_REPORT_HUMAN, id: 902, audience: "agent" },
  },
  periodic: {
    human: null,
    agent: null,
  },
};

type SampleActionTemplate = Omit<NextAction, "title" | "description"> & {
  titleKey: TranslationKey;
  descriptionKey: TranslationKey;
};

const SAMPLE_ACTIONS: SampleActionTemplate[] = [
  {
    domain: "seo",
    priority: "high",
    icon: "search",
    titleKey: "sampleAudit.actionSeoTitle",
    descriptionKey: "sampleAudit.actionSeoDesc",
  },
  {
    domain: "geo",
    priority: "high",
    icon: "globe",
    titleKey: "sampleAudit.actionGeoTitle",
    descriptionKey: "sampleAudit.actionGeoDesc",
  },
  {
    domain: "community",
    priority: "medium",
    icon: "users",
    titleKey: "sampleAudit.actionCommunityTitle",
    descriptionKey: "sampleAudit.actionCommunityDesc",
  },
  {
    domain: "graph",
    priority: "medium",
    icon: "git-branch",
    titleKey: "sampleAudit.actionGraphTitle",
    descriptionKey: "sampleAudit.actionGraphDesc",
  },
];

const SECTION_JUMPS: Array<{ href: string; label: TranslationKey }> = [
  { href: "#overview", label: "sampleAudit.navOverview" },
  { href: "#seo", label: "sampleAudit.navSeo" },
  { href: "#ai-search", label: "sampleAudit.navAiSearch" },
  { href: "#competitors", label: "sampleAudit.navCompetitors" },
  { href: "#opportunities", label: "sampleAudit.navOpportunities" },
  { href: "#next-actions", label: "sampleAudit.navActions" },
];

type SampleCardItem = {
  titleKey: string;
  bodyKey: string;
  whyKey: string;
  actionKey: string;
};

const SEO_ITEMS: SampleCardItem[] = [
  {
    titleKey: "sampleAudit.seo1Title",
    bodyKey: "sampleAudit.seo1Body",
    whyKey: "sampleAudit.seo1Why",
    actionKey: "sampleAudit.seo1Action",
  },
  {
    titleKey: "sampleAudit.seo2Title",
    bodyKey: "sampleAudit.seo2Body",
    whyKey: "sampleAudit.seo2Why",
    actionKey: "sampleAudit.seo2Action",
  },
  {
    titleKey: "sampleAudit.seo3Title",
    bodyKey: "sampleAudit.seo3Body",
    whyKey: "sampleAudit.seo3Why",
    actionKey: "sampleAudit.seo3Action",
  },
];

const AI_SEARCH_ITEMS: SampleCardItem[] = [
  {
    titleKey: "sampleAudit.ai1Title",
    bodyKey: "sampleAudit.ai1Body",
    whyKey: "sampleAudit.ai1Why",
    actionKey: "sampleAudit.ai1Action",
  },
  {
    titleKey: "sampleAudit.ai2Title",
    bodyKey: "sampleAudit.ai2Body",
    whyKey: "sampleAudit.ai2Why",
    actionKey: "sampleAudit.ai2Action",
  },
  {
    titleKey: "sampleAudit.ai3Title",
    bodyKey: "sampleAudit.ai3Body",
    whyKey: "sampleAudit.ai3Why",
    actionKey: "sampleAudit.ai3Action",
  },
];

const COMMUNITY_ITEMS = [
  {
    channelKey: "sampleAudit.community1Channel",
    titleKey: "sampleAudit.community1Title",
    bodyKey: "sampleAudit.community1Body",
    actionKey: "sampleAudit.community1Action",
  },
  {
    channelKey: "sampleAudit.community2Channel",
    titleKey: "sampleAudit.community2Title",
    bodyKey: "sampleAudit.community2Body",
    actionKey: "sampleAudit.community2Action",
  },
  {
    channelKey: "sampleAudit.community3Channel",
    titleKey: "sampleAudit.community3Title",
    bodyKey: "sampleAudit.community3Body",
    actionKey: "sampleAudit.community3Action",
  },
];

const COMPETITOR_ITEMS = [
  {
    name: "Flagsmith",
    focusKey: "sampleAudit.competitor1Focus",
    riskKey: "sampleAudit.competitor1Risk",
    openingKey: "sampleAudit.competitor1Opening",
  },
  {
    name: "Unleash",
    focusKey: "sampleAudit.competitor2Focus",
    riskKey: "sampleAudit.competitor2Risk",
    openingKey: "sampleAudit.competitor2Opening",
  },
  {
    name: "GrowthBook",
    focusKey: "sampleAudit.competitor3Focus",
    riskKey: "sampleAudit.competitor3Risk",
    openingKey: "sampleAudit.competitor3Opening",
  },
];

const SHIP_ITEMS = [
  "sampleAudit.ship1",
  "sampleAudit.ship2",
  "sampleAudit.ship3",
  "sampleAudit.ship4",
] as const;

function SampleAuditCard({
  title,
  summary,
  why,
  action,
  whyLabel,
  actionLabel,
}: {
  title: string;
  summary: string;
  why: string;
  action: string;
  whyLabel: string;
  actionLabel: string;
}) {
  return (
    <article className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20">
      <div>
        <h3 className="font-display text-lg font-semibold tracking-tight text-white">{title}</h3>
        <p className="mt-3 text-sm leading-7 text-white/68">{summary}</p>
        <div className="mt-4 rounded-2xl border border-white/[0.07] bg-white/[0.03] px-4 py-3">
          <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/45">{whyLabel}</p>
          <p className="mt-1.5 text-sm leading-6 text-white/75">{why}</p>
        </div>
      </div>
      <div className="mt-4 rounded-2xl border border-emerald-400/25 bg-emerald-400/[0.07] px-4 py-3">
        <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#86c8bc]">{actionLabel}</p>
        <p className="mt-1.5 text-sm font-medium leading-6 text-emerald-100">{action}</p>
      </div>
    </article>
  );
}

export function SampleAuditPage() {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const labelColon = isZh ? "：" : ": ";
  const seoLocale = usePublicSeoLocale();
  const sampleAuditPath = getSampleAuditPath(seoLocale);
  const sampleActions: NextAction[] = SAMPLE_ACTIONS.map(({ titleKey, descriptionKey, ...action }) => ({
    ...action,
    title: t(titleKey),
    description: t(descriptionKey),
  }));

  usePublicPageMetadata({
    title: t("sampleAudit.metaTitle"),
    description: t("sampleAudit.metaDescription"),
    basePath: "/sample-audit",
  });

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main className="pb-16">
        {/* Hero */}
        <section className="relative border-b border-white/[0.08] bg-hero-spotlight">
          <div className="mx-auto max-w-7xl px-4 py-14 lg:px-8 lg:py-20">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="inline-flex items-center gap-2 rounded-full border border-[#86c8bc]/30 bg-[#86c8bc]/12 px-3.5 py-1.5 text-xs font-semibold uppercase tracking-[0.18em] text-[#86c8bc]">
                <Bot size={14} />
                {t("sampleAudit.badge")}
              </span>
              <span className="rounded-full border border-white/12 bg-white/[0.04] px-3.5 py-1.5 text-xs font-semibold tracking-wide text-white/70">
                {t("sampleAudit.demoLabel")} · fluxkv.dev
              </span>
            </div>

            <div className="mt-6 grid gap-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(320px,0.95fr)]">
              <div>
                <h1 className="font-display text-balance text-4xl font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl">
                  {t("sampleAudit.title")}
                </h1>
                <p className="mt-4 max-w-3xl text-base leading-8 text-white/70 sm:text-lg">
                  {t("sampleAudit.subtitle")}
                </p>
                <p className="mt-3 max-w-3xl text-sm leading-7 text-white/50">
                  {t("sampleAudit.note")}
                </p>

                <div className="mt-7 flex flex-wrap gap-3">
                  <Link
                    to="/signup"
                    className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-colors hover:bg-white"
                  >
                    {t("sampleAudit.runCta")}
                    <ArrowRight size={15} />
                  </Link>
                  <a
                    href="#next-actions"
                    className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-3 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {t("sampleAudit.jumpCta")}
                  </a>
                </div>
              </div>

              <div className="grid gap-3 sm:grid-cols-2">
                {[
                  { icon: Search, title: "sampleAudit.metric1Title", body: "sampleAudit.metric1Body", accent: "bg-sky-400/15 text-sky-300" },
                  { icon: Globe, title: "sampleAudit.metric2Title", body: "sampleAudit.metric2Body", accent: "bg-[#86c8bc]/15 text-[#86c8bc]" },
                  { icon: GitBranch, title: "sampleAudit.metric3Title", body: "sampleAudit.metric3Body", accent: "bg-[#c96f45]/18 text-[#e49b76]" },
                  { icon: MessageSquareText, title: "sampleAudit.metric4Title", body: "sampleAudit.metric4Body", accent: "bg-indigo-400/15 text-indigo-300" },
                ].map((item) => {
                  const Icon = item.icon;
                  return (
                    <div
                      key={item.title}
                      className="rounded-2xl border border-white/10 bg-white/[0.04] p-5 backdrop-blur"
                    >
                      <div className={`flex h-9 w-9 items-center justify-center rounded-xl ${item.accent}`}>
                        <Icon size={17} />
                      </div>
                      <p className="mt-3.5 text-sm font-semibold text-white">{t(item.title as never)}</p>
                      <p className="mt-1.5 text-xs leading-6 text-white/64">{t(item.body as never)}</p>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* In-page section jump pills */}
            <div className="mt-10 flex flex-wrap items-center gap-2 border-t border-white/10 pt-6">
              {SECTION_JUMPS.map((jump) => (
                <a
                  key={jump.href}
                  href={jump.href}
                  className="rounded-full border border-white/12 bg-white/[0.04] px-3.5 py-1.5 text-xs font-semibold text-white/75 transition hover:border-[#86c8bc]/50 hover:bg-white/[0.08] hover:text-white"
                >
                  {t(jump.label)}
                </a>
              ))}
            </div>
          </div>
        </section>

        {/* Embedded Live Console Preview Frame */}
        <section id="overview" className="mx-auto max-w-7xl px-4 pt-14 lg:px-8">
          <div className="overflow-hidden rounded-[2rem] border border-white/15 bg-[#0b1624] shadow-[0_28px_90px_rgba(0,0,0,0.45)]">
            <div className="flex items-center justify-between border-b border-white/10 bg-[#08111c] px-5 py-3">
              <div className="flex items-center gap-3">
                <div className="flex items-center gap-1.5" aria-hidden="true">
                  <span className="h-2.5 w-2.5 rounded-full bg-rose-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-amber-400/80" />
                  <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/80" />
                </div>
                <span className="font-mono text-xs text-white/60">aidcmo.com/projects/fluxkv-sample</span>
              </div>
              <span className="rounded-full border border-emerald-400/25 bg-emerald-400/10 px-2.5 py-0.5 font-mono text-[11px] font-semibold text-emerald-300">
                {isZh ? "控制台示例快照" : "Sample Console Snapshot"}
              </span>
            </div>

            <div className="bg-slate-50 p-5 text-slate-950 sm:p-7">
              <ProjectCommandCenter
                projectId={SAMPLE_PROJECT.id}
                latest={SAMPLE_LATEST}
                latestMonitoring={SAMPLE_MONITORING}
                latestReports={SAMPLE_REPORTS}
                competitorCount={COMPETITOR_ITEMS.length}
                pendingApprovals={2}
                actionsOverride={sampleActions}
                routeOverrides={{
                  changedToday: `${sampleAuditPath}#seo`,
                  whatMattersNow: `${sampleAuditPath}#opportunities`,
                  readyToShip: `${sampleAuditPath}#next-actions`,
                  siteHealth: `${sampleAuditPath}#seo`,
                  aiSearch: `${sampleAuditPath}#ai-search`,
                  community: `${sampleAuditPath}#opportunities`,
                  competitor: `${sampleAuditPath}#competitors`,
                  report: `${sampleAuditPath}#next-actions`,
                }}
              />

              <div className="mt-6">
                <ScorePanel latest={SAMPLE_LATEST} latestMonitoring={SAMPLE_MONITORING} />
              </div>
            </div>
          </div>
        </section>

        {/* SEO Section */}
        <section id="seo" className="mx-auto max-w-7xl px-4 pt-16 lg:px-8">
          <div className="mb-6">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#e49b76]">{t("sampleAudit.navSeo")}</p>
            <h2 className="font-display mt-2.5 text-3xl font-semibold tracking-tight text-white">
              {t("sampleAudit.seoSectionTitle")}
            </h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-white/66">{t("sampleAudit.seoSectionSubtitle")}</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {SEO_ITEMS.map((item) => (
              <SampleAuditCard
                key={item.titleKey}
                title={t(item.titleKey as never)}
                summary={t(item.bodyKey as never)}
                why={t(item.whyKey as never)}
                action={t(item.actionKey as never)}
                whyLabel={t("sampleAudit.whyMatters")}
                actionLabel={t("sampleAudit.doNext")}
              />
            ))}
          </div>
        </section>

        {/* AI Search Section */}
        <section id="ai-search" className="mx-auto max-w-7xl px-4 pt-16 lg:px-8">
          <div className="mb-6">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#86c8bc]">{t("sampleAudit.navAiSearch")}</p>
            <h2 className="font-display mt-2.5 text-3xl font-semibold tracking-tight text-white">
              {t("sampleAudit.aiSectionTitle")}
            </h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-white/66">{t("sampleAudit.aiSectionSubtitle")}</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {AI_SEARCH_ITEMS.map((item) => (
              <SampleAuditCard
                key={item.titleKey}
                title={t(item.titleKey as never)}
                summary={t(item.bodyKey as never)}
                why={t(item.whyKey as never)}
                action={t(item.actionKey as never)}
                whyLabel={t("sampleAudit.whyMatters")}
                actionLabel={t("sampleAudit.doNext")}
              />
            ))}
          </div>
        </section>

        {/* Competitors Section */}
        <section id="competitors" className="mx-auto max-w-7xl px-4 pt-16 lg:px-8">
          <div className="mb-6">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#e49b76]">{t("sampleAudit.navCompetitors")}</p>
            <h2 className="font-display mt-2.5 text-3xl font-semibold tracking-tight text-white">
              {t("sampleAudit.competitorSectionTitle")}
            </h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-white/66">{t("sampleAudit.competitorSectionSubtitle")}</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {COMPETITOR_ITEMS.map((item) => (
              <article key={item.name} className="rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20">
                <div className="flex items-center justify-between gap-3">
                  <h3 className="font-display text-xl font-semibold tracking-tight text-white">{item.name}</h3>
                  <span className="rounded-full border border-white/12 bg-white/[0.05] px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-white/65">
                    {t("sampleAudit.competitorBadge")}
                  </span>
                </div>
                <div className="mt-4 space-y-3 text-sm leading-6 text-white/70">
                  <p><span className="font-semibold text-white">{t("sampleAudit.competitorFocusLabel")}{labelColon}</span>{t(item.focusKey as never)}</p>
                  <p><span className="font-semibold text-white">{t("sampleAudit.competitorRiskLabel")}{labelColon}</span>{t(item.riskKey as never)}</p>
                  <p className="rounded-xl border border-[#86c8bc]/20 bg-[#86c8bc]/[0.06] px-3.5 py-2.5 text-emerald-100">
                    <span className="font-semibold text-[#86c8bc]">{t("sampleAudit.competitorOpeningLabel")}{labelColon}</span>
                    {t(item.openingKey as never)}
                  </p>
                </div>
              </article>
            ))}
          </div>
        </section>

        {/* Opportunities Section */}
        <section id="opportunities" className="mx-auto max-w-7xl px-4 pt-16 lg:px-8">
          <div className="mb-6">
            <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#86c8bc]">{t("sampleAudit.navOpportunities")}</p>
            <h2 className="font-display mt-2.5 text-3xl font-semibold tracking-tight text-white">
              {t("sampleAudit.opportunitySectionTitle")}
            </h2>
            <p className="mt-3 max-w-3xl text-base leading-7 text-white/66">{t("sampleAudit.opportunitySectionSubtitle")}</p>
          </div>
          <div className="grid gap-4 lg:grid-cols-3">
            {COMMUNITY_ITEMS.map((item) => (
              <article key={item.titleKey} className="flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-white/[0.03] p-6 transition-colors hover:border-white/20">
                <div>
                  <span className="rounded-full border border-amber-400/25 bg-amber-400/10 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-amber-300">
                    {t(item.channelKey as never)}
                  </span>
                  <h3 className="mt-4 font-display text-lg font-semibold tracking-tight text-white">{t(item.titleKey as never)}</h3>
                  <p className="mt-3 text-sm leading-7 text-white/68">{t(item.bodyKey as never)}</p>
                </div>
                <div className="mt-5 rounded-2xl border border-[#c96f45]/30 bg-[#c96f45]/[0.09] px-4 py-3">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#e49b76]">{t("sampleAudit.doNext")}</p>
                  <p className="mt-1.5 text-sm font-medium leading-6 text-[#f7ecde]">{t(item.actionKey as never)}</p>
                </div>
              </article>
            ))}
          </div>
        </section>

        {/* Ship Actions CTA */}
        <section id="next-actions" className="mx-auto max-w-7xl px-4 pt-16 lg:px-8">
          <div className="overflow-hidden rounded-[2rem] border border-white/12 bg-gradient-to-br from-[#0e2033] via-[#0a1828] to-[#07111c] p-7 shadow-[0_24px_90px_rgba(0,0,0,0.42)] sm:p-10">
            <div className="grid gap-8 lg:grid-cols-[minmax(0,1.08fr)_minmax(320px,0.92fr)]">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#e49b76]">{t("sampleAudit.navActions")}</p>
                <h2 className="font-display mt-3 text-3xl font-semibold tracking-tight text-white">{t("sampleAudit.shipSectionTitle")}</h2>
                <p className="mt-4 max-w-3xl text-base leading-7 text-white/68">{t("sampleAudit.shipSectionSubtitle")}</p>
                <div className="mt-6 space-y-3">
                  {SHIP_ITEMS.map((key) => (
                    <div key={key} className="flex items-start gap-3 rounded-2xl border border-white/10 bg-white/[0.04] px-4 py-3 text-sm leading-6 text-white/85">
                      <CheckCircle2 size={16} className="mt-1 shrink-0 text-[#86c8bc]" />
                      <span>{t(key)}</span>
                    </div>
                  ))}
                </div>
              </div>

              <div className="flex flex-col justify-between rounded-3xl border border-white/12 bg-white/[0.04] p-6">
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#86c8bc]">{t("sampleAudit.reportLabel")}</p>
                  <h3 className="mt-3 font-display text-2xl font-semibold tracking-tight text-white">{t("sampleAudit.reportTitle")}</h3>
                  <p className="mt-3 text-sm leading-7 text-white/70">{t("sampleAudit.reportBody")}</p>
                </div>
                <div className="mt-6 grid gap-3 sm:grid-cols-2">
                  <Link
                    to="/signup"
                    className="inline-flex items-center justify-center gap-2 rounded-full bg-[#f7ecde] px-4 py-3 text-sm font-semibold text-[#081b2b] transition-colors hover:bg-white"
                  >
                    {t("sampleAudit.runCta")}
                    <ArrowRight size={15} />
                  </Link>
                  <a
                    href="#overview"
                    className="inline-flex items-center justify-center rounded-full border border-white/15 bg-white/[0.06] px-4 py-3 text-sm font-semibold text-white transition-colors hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {t("sampleAudit.backToOverview")}
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>

        <div className="mx-auto max-w-7xl px-4 pt-12 lg:px-8">
          <SiteFooter variant="public" />
        </div>
      </main>
    </div>
  );
}
