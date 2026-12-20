import { useState } from "react";
import { useParams } from "react-router";
import {
  Bell,
  ExternalLink,
  Flame,
  Layers,
  Loader2,
  MessageCircle,
  Radio,
  Sparkles,
  Trash2,
  TrendingUp,
  Users,
  X,
  Zap,
} from "lucide-react";
import { useProjectSummary } from "../hooks/useProject";
import { useDiscussions, useCommunityChart } from "../hooks/useCommunityData";
import {
  useAlerts,
  useClassifyCommunity,
  useCommunityLeads,
  useCreateAlertRule,
  useDeleteAlertRule,
  useDiscoverTrends,
  useProvidersStatus,
  useXVolume,
} from "../hooks/useXGrowth";
import { ProjectSubpageSkeleton } from "../components/common/Skeleton";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { EmptyState } from "../components/common/EmptyState";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { KpiCard } from "../components/common/KpiCard";
import { ChartCard } from "../components/common/ChartCard";
import { CommunityBarChart } from "../components/charts/CommunityBarChart";
import { PlatformBreakdownChart } from "../components/charts/PlatformBreakdownChart";
import { ActionTip } from "../components/common/ActionTip";
import { useToast } from "../components/common/Toast";
import { useI18n, type TranslationKey } from "../i18n";
import type { Discussion } from "../types";
import { utcDate } from "../utils/time";

type Translate = ReturnType<typeof useI18n>["t"];

const PLATFORM_BADGE: Record<string, string> = {
  reddit: "bg-orange-100 text-orange-700",
  hackernews: "bg-orange-50 text-orange-600",
  twitter: "bg-sky-100 text-sky-700",
  stackoverflow: "bg-yellow-100 text-yellow-700",
  github: "bg-indigo-100 text-indigo-700",
  youtube: "bg-rose-100 text-rose-700",
  producthunt: "bg-amber-100 text-amber-800",
};

const INTENT_BADGE: Record<string, string> = {
  direct_mention: "bg-emerald-100 text-emerald-700",
  competitor_mention: "bg-violet-100 text-violet-700",
  opportunity: "bg-amber-100 text-amber-700",
};

const INTENT_LABEL_BADGE: Record<string, string> = {
  lead: "bg-emerald-100 text-emerald-800 ring-1 ring-emerald-300",
  competitor_mention: "bg-violet-100 text-violet-800 ring-1 ring-violet-300",
  complaint: "bg-rose-100 text-rose-800 ring-1 ring-rose-300",
  question: "bg-sky-100 text-sky-800 ring-1 ring-sky-300",
  feature_request: "bg-indigo-100 text-indigo-800 ring-1 ring-indigo-300",
  noise: "bg-zinc-100 text-zinc-500",
};

const INTENT_ORDER: Record<string, number> = {
  direct_mention: 0,
  competitor_mention: 1,
  opportunity: 2,
};

const ALERT_INTENT_OPTIONS = [
  "lead",
  "competitor_mention",
  "complaint",
  "question",
  "feature_request",
] as const;

function sortDiscussions(items: Discussion[]): Discussion[] {
  return [...items].sort((a, b) => {
    const breakoutDiff = Number(Boolean(b.is_breakout)) - Number(Boolean(a.is_breakout));
    if (breakoutDiff !== 0) return breakoutDiff;

    const relDiff = (b.relevance_score ?? 0) - (a.relevance_score ?? 0);
    if (relDiff !== 0) return relDiff;

    const intentDiff =
      (INTENT_ORDER[a.intent_type ?? "opportunity"] ?? 9) -
      (INTENT_ORDER[b.intent_type ?? "opportunity"] ?? 9);
    if (intentDiff !== 0) return intentDiff;

    const confidenceDiff = (b.confidence ?? 0) - (a.confidence ?? 0);
    if (confidenceDiff !== 0) return confidenceDiff;

    const engagementDiff = (b.engagement_score ?? 0) - (a.engagement_score ?? 0);
    if (engagementDiff !== 0) return engagementDiff;

    return (b.comments_count ?? 0) - (a.comments_count ?? 0);
  });
}

function getIntentLabel(t: Translate, intent: Discussion["intent_type"]) {
  switch (intent) {
    case "direct_mention":
      return t("community.intent.direct_mention");
    case "competitor_mention":
      return t("community.intent.competitor_mention");
    default:
      return t("community.intent.opportunity");
  }
}

function getClassifiedIntentText(t: Translate, label: string | null | undefined): string | null {
  if (!label) return null;
  const key = `xGrowth.community.intent.${label}` as TranslationKey;
  const translated = t(key);
  return translated === key ? label : translated;
}

function getSentimentText(t: Translate, sentiment: string | null | undefined): string | null {
  if (!sentiment) return null;
  const key = `xGrowth.community.sentiment.${sentiment}` as TranslationKey;
  const translated = t(key);
  return translated === key ? sentiment : translated;
}

function getSourceLabel(t: Translate, sourceKind: Discussion["source_kind"]) {
  switch (sourceKind) {
    case "post":
      return t("community.source.post");
    case "comment":
      return t("community.source.comment");
    case "external_search":
      return t("community.source.externalSearch");
    default:
      return t("community.source.unknown");
  }
}

export function CommunityPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data: summary, isLoading } = useProjectSummary(projectId);
  const { data: discussions } = useDiscussions(projectId);
  const { data: chart } = useCommunityChart(projectId);
  const { data: providersStatus } = useProvidersStatus();
  const discoverMutation = useDiscoverTrends(projectId);
  const classifyMutation = useClassifyCommunity(projectId);
  const { t } = useI18n();
  const toast = useToast();

  // Trend discovery state
  const [trendTopic, setTrendTopic] = useState("");
  const [trendWindow, setTrendWindow] = useState<number>(30);
  const [trendMode, setTrendMode] = useState<"discovery" | "summary" | "comparative">("discovery");

  // X Volume state
  const [volumeQuery, setVolumeQuery] = useState("");
  const [volumeEnabled, setVolumeEnabled] = useState(false);
  const activeVolumeQuery = volumeQuery.trim() || summary?.project.brand_name || "";
  const volumeQueryResult = useXVolume(projectId, activeVolumeQuery, "day", volumeEnabled);

  // Filter & Providers pill state
  const [showProvidersList, setShowProvidersList] = useState(false);
  const [discussionFilter, setDiscussionFilter] = useState<"all" | "leads" | "breakout">("all");
  const leadsQuery = useCommunityLeads(
    projectId,
    { min_relevance: 50, limit: 100, intent_label: "all" },
    discussionFilter === "leads",
  );

  // Alert drawer state
  const [alertsOpen, setAlertsOpen] = useState(false);
  const alertsQuery = useAlerts(projectId, alertsOpen);
  const createAlertMutation = useCreateAlertRule(projectId);
  const deleteAlertMutation = useDeleteAlertRule(projectId);
  const [alertName, setAlertName] = useState("");
  const [alertChannel, setAlertChannel] = useState<"webhook" | "slack" | "discord">("slack");
  const [alertUrl, setAlertUrl] = useState("");
  const [alertSecret, setAlertSecret] = useState("");
  const [alertMinRel, setAlertMinRel] = useState(60);
  const [alertSpike, setAlertSpike] = useState(2.0);
  const [alertLabels, setAlertLabels] = useState<string[]>(["lead", "competitor_mention", "complaint"]);
  const [alertError, setAlertError] = useState("");

  if (isLoading) return <ProjectSubpageSkeleton />;
  if (!summary) return <ErrorAlert message={t("common.projectNotFound")} />;

  const latestHits = chart?.scan_hits?.[chart.scan_hits.length - 1] ?? 0;
  const prevHits = chart?.scan_hits?.[chart.scan_hits.length - 2];
  const hitsDelta =
    prevHits != null && prevHits > 0
      ? ((latestHits - prevHits) / prevHits) * 100
      : null;

  const avgEngagement =
    discussions?.length
      ? discussions.reduce((s, d) => s + (d.engagement_score ?? 0), 0) / discussions.length
      : null;

  const platformCount = discussions?.length
    ? new Set(discussions.map((d) => d.platform)).size
    : 0;

  const maxEngagement = discussions?.length
    ? Math.max(...discussions.map((d) => d.engagement_score ?? 0), 1)
    : 1;

  const providers = providersStatus?.providers ?? [];
  const enabledProvidersCount = providers.filter((p) => p.is_enabled).length;
  const xRateLimits = Object.values(providersStatus?.x_api?.rate_limits ?? {});
  const primaryRateLimit = xRateLimits[0];

  const rawItems: Discussion[] =
    discussionFilter === "leads"
      ? (leadsQuery.data?.leads ?? [])
      : discussionFilter === "breakout"
        ? (discussions ?? []).filter((d) => d.is_breakout)
        : (discussions ?? []);

  const sorted = sortDiscussions(rawItems);
  const directMentions = sorted.filter((d) => d.intent_type !== "opportunity");
  const opportunityThreads = sorted.filter((d) => d.intent_type === "opportunity");

  const handleDiscover = () => {
    discoverMutation.mutate(
      {
        topic: trendTopic.trim() || summary.project.brand_name,
        time_window_days: trendWindow,
        mode: trendMode,
      },
      {
        onError: (err) => toast.error(err instanceof Error ? err.message : String(err)),
      },
    );
  };

  const handleClassify = () => {
    classifyMutation.mutate(undefined, {
      onSuccess: (res) => {
        toast.success(
          t("xGrowth.community.classifySuccess", { count: res.classified_count }),
        );
      },
      onError: (err) => toast.error(err instanceof Error ? err.message : String(err)),
    });
  };

  const handleCreateAlert = (e: React.FormEvent) => {
    e.preventDefault();
    setAlertError("");
    createAlertMutation.mutate(
      {
        name: alertName.trim(),
        channel_type: alertChannel,
        webhook_url: alertUrl.trim(),
        secret: alertSecret.trim() || undefined,
        labels: alertLabels,
        min_relevance: alertMinRel,
        spike_multiplier: alertSpike,
      },
      {
        onSuccess: () => {
          setAlertName("");
          setAlertUrl("");
          setAlertSecret("");
          toast.success(t("xGrowth.alerts.createdToast"));
        },
        onError: (err) => {
          setAlertError(err instanceof Error ? err.message : String(err));
        },
      },
    );
  };

  const toggleAlertLabel = (lbl: string) => {
    setAlertLabels((prev) =>
      prev.includes(lbl) ? prev.filter((item) => item !== lbl) : [...prev, lbl],
    );
  };

  const renderDiscussionList = (items: Discussion[]) => (
    <div className="space-y-2">
      {items.map((d) => {
        const badgeClass =
          PLATFORM_BADGE[d.platform.toLowerCase()] ?? "bg-zinc-100 text-zinc-600";
        const intentClass =
          INTENT_BADGE[d.intent_type ?? "opportunity"] ?? "bg-zinc-100 text-zinc-600";
        const classifiedBadgeClass =
          INTENT_LABEL_BADGE[d.intent_label ?? ""] ?? "bg-zinc-100 text-zinc-600";
        const classifiedLabel = getClassifiedIntentText(t, d.intent_label);
        const sentimentLabel = getSentimentText(t, d.sentiment);
        const engRatio = (d.engagement_score ?? 0) / maxEngagement;
        const barColor =
          engRatio > 0.7
            ? "bg-emerald-500"
            : engRatio > 0.4
              ? "bg-amber-400"
              : "bg-zinc-300";
        const confidence = d.confidence != null ? `${Math.round(d.confidence * 100)}%` : "n/a";
        return (
          <div
            key={`${d.platform}-${d.detail_id}-${d.id}`}
            className="rounded-lg border border-zinc-100 px-3 py-3 transition-colors hover:bg-zinc-50"
          >
            <div className="flex flex-wrap items-center gap-2">
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${badgeClass}`}>
                {d.platform}
              </span>
              {d.is_breakout ? (
                <span className="inline-flex items-center gap-1 rounded-full bg-rose-100 px-2.5 py-0.5 text-xs font-semibold text-rose-700 ring-1 ring-rose-300">
                  <Zap size={11} />
                  {t("xGrowth.community.breakoutBadge")}
                </span>
              ) : null}
              {classifiedLabel ? (
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${classifiedBadgeClass}`}>
                  {classifiedLabel}
                </span>
              ) : (
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${intentClass}`}>
                  {getIntentLabel(t, d.intent_type)}
                </span>
              )}
              {d.relevance_score != null && d.relevance_score > 0 ? (
                <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-800">
                  {t("xGrowth.community.relevance", { score: Math.round(d.relevance_score) })}
                </span>
              ) : null}
              {sentimentLabel ? (
                <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  {sentimentLabel}
                </span>
              ) : null}
              <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-600">
                {t("community.confidence")}: {confidence}
              </span>
              <span className="rounded-full bg-zinc-100 px-2.5 py-0.5 text-xs font-medium text-zinc-600">
                {getSourceLabel(t, d.source_kind)}
              </span>
            </div>

            <div className="mt-2 min-w-0">
              <a
                href={d.url}
                target="_blank"
                rel="noopener noreferrer"
                className="flex items-center gap-1 text-sm font-medium text-blue-600 hover:underline"
              >
                <span className="truncate">{d.title}</span>
                <ExternalLink size={12} className="shrink-0" />
              </a>
              {d.intent_summary ? (
                <p className="mt-1 rounded-md bg-slate-50 px-2.5 py-1.5 text-xs text-slate-700">
                  {d.intent_summary}
                </p>
              ) : null}
              {d.match_reason ? (
                <p className="mt-1 text-xs text-zinc-500">{d.match_reason}</p>
              ) : null}
            </div>

            <div className="mt-3 flex flex-wrap items-center gap-3">
              {d.source_kind === "external_search" ? (
                <span className="rounded-full bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-600">
                  {t("community.externalSearchNoMetrics")}
                </span>
              ) : (
                <>
                  <div className="flex w-24 items-center gap-2">
                    <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-zinc-100">
                      <div
                        className={`h-full rounded-full ${barColor} transition-all duration-500`}
                        style={{ width: `${engRatio * 100}%` }}
                      />
                    </div>
                    <span className="w-8 text-right font-mono text-xs text-zinc-500">
                      {d.engagement_score ?? 0}
                    </span>
                  </div>
                  <div className="flex items-center gap-1 text-xs text-zinc-400">
                    <MessageCircle size={12} />
                    {d.comments_count ?? 0}
                  </div>
                </>
              )}
              {d.matched_query ? (
                <code className="rounded bg-zinc-100 px-2 py-0.5 text-[11px] text-zinc-600">
                  {d.matched_query}
                </code>
              ) : null}
            </div>
          </div>
        );
      })}
    </div>
  );

  const volumeBuckets = volumeQueryResult.data?.buckets ?? [];
  const maxVolumeBucket = Math.max(...volumeBuckets.map((b) => b.tweet_count), 1);

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
      <ProjectHeader project={summary.project} summary={summary} />
      <ProjectTabs projectId={projectId} />

      <div className="space-y-6">
        {/* Top Action & Provider Status Bar */}
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-200/80 bg-white px-4 py-3 shadow-sm">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => setShowProvidersList((v) => !v)}
              className="inline-flex items-center gap-2 rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 transition hover:bg-slate-100"
            >
              <Radio size={13} className="text-emerald-600" />
              <span>{t("xGrowth.providers.title")}:</span>
              <span className="font-semibold text-slate-900">
                {t("xGrowth.providers.enabledCount", {
                  enabled: enabledProvidersCount,
                  total: providers.length,
                })}
              </span>
            </button>

            <span
              className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-medium ${
                providersStatus?.x_api?.bearer_configured
                  ? "bg-sky-50 text-sky-700"
                  : "bg-zinc-100 text-zinc-500"
              }`}
            >
              {primaryRateLimit
                ? t("xGrowth.providers.xRateLimit", {
                    remaining: primaryRateLimit.remaining,
                    limit: primaryRateLimit.limit,
                  })
                : providersStatus?.x_api?.bearer_configured
                  ? t("xGrowth.providers.xConfigured")
                  : t("xGrowth.providers.xUnconfigured")}
            </span>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleClassify}
              disabled={classifyMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:opacity-60"
            >
              {classifyMutation.isPending ? (
                <Loader2 size={13} className="animate-spin" />
              ) : (
                <Sparkles size={13} />
              )}
              {classifyMutation.isPending
                ? t("xGrowth.community.classifying")
                : t("xGrowth.community.classifyBtn")}
            </button>
            <button
              type="button"
              onClick={() => setAlertsOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-xs transition hover:bg-slate-50"
            >
              <Bell size={13} className="text-amber-600" />
              {t("xGrowth.alerts.openBtn")}
            </button>
          </div>
        </div>

        {showProvidersList && providers.length > 0 && (
          <div className="grid grid-cols-2 gap-2 rounded-2xl border border-slate-200 bg-slate-50/70 p-3 sm:grid-cols-4 lg:grid-cols-6">
            {providers.map((p) => (
              <div
                key={p.name}
                className="flex items-center justify-between rounded-lg border border-slate-200/80 bg-white px-2.5 py-1.5 text-xs"
              >
                <span className="truncate font-medium text-slate-700">{p.name}</span>
                <span
                  className={`ml-2 shrink-0 rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                    p.is_enabled
                      ? "bg-emerald-50 text-emerald-700"
                      : "bg-zinc-100 text-zinc-500"
                  }`}
                >
                  {p.is_enabled
                    ? t("xGrowth.providers.statusEnabled")
                    : t("xGrowth.providers.statusStub")}
                </span>
              </div>
            ))}
          </div>
        )}

        {classifyMutation.data?.spike?.is_spike ? (
          <div className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-semibold text-rose-800">
            <Flame size={15} className="text-rose-600" />
            {t("xGrowth.community.spikeDetected", {
              ratio: String(
                classifyMutation.data.spike.ratio ??
                  classifyMutation.data.spike.spike_ratio ??
                  2,
              ),
            })}
          </div>
        ) : null}

        {/* KPI Cards */}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
          <KpiCard
            icon={Users}
            label={t("community.trackedDiscussions")}
            value={discussions?.length ?? 0}
            accentBg="bg-amber-50"
            accentText="text-amber-600"
          />
          <KpiCard
            icon={MessageCircle}
            label={t("community.latestHits")}
            value={latestHits}
            delta={hitsDelta}
            accentBg="bg-amber-50"
            accentText="text-amber-600"
          />
          <KpiCard
            icon={Flame}
            label={t("community.avgEngagement")}
            value={avgEngagement != null ? avgEngagement.toFixed(1) : null}
            accentBg="bg-amber-50"
            accentText="text-amber-600"
          />
          <KpiCard
            icon={Layers}
            label={t("community.platforms")}
            value={platformCount}
            accentBg="bg-amber-50"
            accentText="text-amber-600"
          />
        </div>

        {/* Viral Trend Research & Discovery Panel + X Volume */}
        <section className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <div className="flex items-center gap-2">
                <TrendingUp size={18} className="text-amber-600" />
                <h2 className="text-base font-semibold text-slate-900">
                  {t("xGrowth.trends.title")}
                </h2>
              </div>
              <p className="mt-1 text-xs text-slate-500">
                {t("xGrowth.trends.subtitle")}
              </p>
            </div>
          </div>

          <div className="mt-4 flex flex-wrap items-center gap-2">
            <input
              type="text"
              value={trendTopic}
              onChange={(e) => setTrendTopic(e.target.value)}
              placeholder={t("xGrowth.trends.topicPlaceholder")}
              className="min-w-[220px] flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400 focus:border-amber-400 focus:outline-none"
            />
            <select
              value={trendWindow}
              onChange={(e) => setTrendWindow(Number(e.target.value))}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value={7}>{t("xGrowth.trends.window7")}</option>
              <option value={30}>{t("xGrowth.trends.window30")}</option>
              <option value={90}>{t("xGrowth.trends.window90")}</option>
            </select>
            <select
              value={trendMode}
              onChange={(e) =>
                setTrendMode(e.target.value as "discovery" | "summary" | "comparative")
              }
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
            >
              <option value="discovery">{t("xGrowth.trends.modeDiscovery")}</option>
              <option value="summary">{t("xGrowth.trends.modeSummary")}</option>
              <option value="comparative">{t("xGrowth.trends.modeComparative")}</option>
            </select>
            <button
              type="button"
              onClick={handleDiscover}
              disabled={discoverMutation.isPending}
              className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
            >
              {discoverMutation.isPending ? (
                <Loader2 size={14} className="animate-spin" />
              ) : (
                <Sparkles size={14} />
              )}
              {discoverMutation.isPending
                ? t("xGrowth.trends.discovering")
                : t("xGrowth.trends.discoverBtn")}
            </button>
          </div>

          {discoverMutation.data?.briefing ? (
            <div className="mt-4 rounded-xl border border-amber-200/80 bg-amber-50/40 p-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wider text-amber-800">
                  {t("xGrowth.trends.briefingTitle")} · {discoverMutation.data.topic}
                </span>
                <span className="rounded-full bg-white px-2.5 py-0.5 text-[11px] font-medium text-amber-700">
                  {discoverMutation.data.time_window_days}d · {discoverMutation.data.mode}
                </span>
              </div>
              <pre className="max-h-96 overflow-y-auto whitespace-pre-wrap font-sans text-xs leading-6 text-slate-800">
                {discoverMutation.data.briefing}
              </pre>
            </div>
          ) : (
            <p className="mt-3 text-xs text-slate-400">{t("xGrowth.trends.empty")}</p>
          )}

          {/* Optional X Volume pulse */}
          <div className="mt-4 border-t border-slate-100 pt-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="text-xs font-semibold text-slate-700">
                {t("xGrowth.volume.title")}
              </span>
              <div className="flex items-center gap-2">
                <input
                  type="text"
                  value={volumeQuery}
                  onChange={(e) => setVolumeQuery(e.target.value)}
                  placeholder={t("xGrowth.volume.queryPlaceholder")}
                  className="rounded-lg border border-slate-200 px-2.5 py-1 text-xs text-slate-700"
                />
                <button
                  type="button"
                  onClick={() => {
                    if (volumeEnabled) {
                      volumeQueryResult.refetch();
                    } else {
                      setVolumeEnabled(true);
                    }
                  }}
                  disabled={volumeQueryResult.isFetching}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:bg-slate-100 disabled:opacity-60"
                >
                  {volumeQueryResult.isFetching
                    ? t("xGrowth.volume.loading")
                    : t("xGrowth.volume.fetchBtn")}
                </button>
              </div>
            </div>

            {volumeQueryResult.data && (
              <div className="mt-3">
                {!volumeQueryResult.data.ok ? (
                  <p className="text-xs text-slate-500">
                    {t("xGrowth.volume.unavailable")}: {volumeQueryResult.data.error}
                  </p>
                ) : (
                  <div>
                    <p className="mb-2 text-xs font-medium text-slate-600">
                      {t("xGrowth.volume.total", {
                        count: volumeQueryResult.data.total_tweet_count,
                      })}
                    </p>
                    {volumeBuckets.length > 0 && (
                      <div className="flex h-16 items-end gap-1.5 rounded-lg bg-slate-50 p-2">
                        {volumeBuckets.map((b) => (
                          <div
                            key={b.start}
                            className="flex flex-1 flex-col items-center gap-1"
                            title={`${b.start.slice(0, 10)}: ${b.tweet_count}`}
                          >
                            <div
                              className="w-full rounded-t bg-sky-500/80 transition-all"
                              style={{
                                height: `${Math.max(6, (b.tweet_count / maxVolumeBucket) * 40)}px`,
                              }}
                            />
                            <span className="text-[9px] text-slate-400">
                              {b.start.slice(5, 10)}
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        </section>

        {/* Charts Row */}
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {chart?.scan_labels?.length ? (
            <ChartCard title={t("community.scanHistory")} accentBorder="border-l-amber-500">
              <CommunityBarChart data={chart} />
            </ChartCard>
          ) : null}
          {chart?.platform_labels?.length ? (
            <ChartCard title={t("community.platformBreakdown")} accentBorder="border-l-amber-500">
              <PlatformBreakdownChart
                labels={chart.platform_labels}
                counts={chart.platform_counts}
              />
            </ChartCard>
          ) : null}
        </div>

        {/* Enhanced Discussion List with Intent Filters */}
        <ChartCard
          title={t("community.trackedDiscussions")}
          subtitle={sorted.length ? `${sorted.length} discussions` : undefined}
          accentBorder="border-l-amber-500"
        >
          <div className="mb-4 flex flex-wrap items-center gap-2">
            {(["all", "leads", "breakout"] as const).map((mode) => {
              const active = discussionFilter === mode;
              const labelKey =
                mode === "all"
                  ? "xGrowth.community.filterAll"
                  : mode === "leads"
                    ? "xGrowth.community.filterLeads"
                    : "xGrowth.community.filterBreakout";
              return (
                <button
                  key={mode}
                  type="button"
                  onClick={() => setDiscussionFilter(mode)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    active
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {t(labelKey)}
                </button>
              );
            })}
          </div>

          {!sorted.length ? (
            <EmptyState
              title={
                discussionFilter === "leads"
                  ? t("xGrowth.community.noLeads")
                  : t("community.noDiscussions")
              }
              description={t("community.noDiscussionsDesc")}
            />
          ) : (
            <div className="space-y-6">
              {directMentions.length ? (
                <section className="space-y-3">
                  <div>
                    <h3 className="text-sm font-semibold text-zinc-900">
                      {t("community.directMentions")}
                    </h3>
                    <p className="text-xs text-zinc-500">
                      {t("community.directMentionsDesc")}
                    </p>
                  </div>
                  {renderDiscussionList(directMentions)}
                </section>
              ) : null}
              {opportunityThreads.length ? (
                <section className="space-y-3">
                  <div>
                    <h3 className="text-sm font-semibold text-zinc-900">
                      {t("community.opportunityThreads")}
                    </h3>
                    <p className="text-xs text-zinc-500">
                      {t("community.opportunityThreadsDesc")}
                    </p>
                  </div>
                  {renderDiscussionList(opportunityThreads)}
                </section>
              ) : null}
            </div>
          )}
        </ChartCard>
      </div>

      {/* Action Tips */}
      {!discussions?.length ? (
        <ActionTip
          title={t("actionTip.communityNone")}
          severity="warning"
          actionLabel={t("chat.title")}
          actionTo={`/chat?project_id=${projectId}`}
        />
      ) : discussions.length >= 5 ? (
        <ActionTip
          title={t("actionTip.communityActive")}
          severity="success"
          actionLabel={t("nav.approvals")}
          actionTo="/approvals"
        />
      ) : null}

      {/* Webhook / Slack / Discord Alert Rules Drawer */}
      {alertsOpen && (
        <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-xs">
          <div className="flex h-full w-full max-w-lg flex-col bg-white shadow-2xl">
            <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4">
              <div>
                <h2 className="text-base font-semibold text-slate-900">
                  {t("xGrowth.alerts.drawerTitle")}
                </h2>
                <p className="mt-1 text-xs text-slate-500">
                  {t("xGrowth.alerts.drawerSubtitle")}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setAlertsOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                aria-label={t("xGrowth.alerts.close")}
              >
                <X size={18} />
              </button>
            </div>

            <div className="flex-1 space-y-6 overflow-y-auto p-6">
              <form onSubmit={handleCreateAlert} className="space-y-3 rounded-2xl border border-slate-200 bg-slate-50/70 p-4">
                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    {t("xGrowth.alerts.nameLabel")}
                  </label>
                  <input
                    type="text"
                    required
                    value={alertName}
                    onChange={(e) => setAlertName(e.target.value)}
                    placeholder={t("xGrowth.alerts.namePlaceholder")}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      {t("xGrowth.alerts.channelLabel")}
                    </label>
                    <select
                      value={alertChannel}
                      onChange={(e) =>
                        setAlertChannel(e.target.value as "webhook" | "slack" | "discord")
                      }
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                    >
                      <option value="slack">Slack</option>
                      <option value="discord">Discord</option>
                      <option value="webhook">Webhook (HMAC)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      {t("xGrowth.alerts.minRelevanceLabel")}
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={alertMinRel}
                      onChange={(e) => setAlertMinRel(Number(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-medium text-slate-700">
                    {t("xGrowth.alerts.webhookLabel")}
                  </label>
                  <input
                    type="url"
                    required
                    value={alertUrl}
                    onChange={(e) => setAlertUrl(e.target.value)}
                    placeholder={t("xGrowth.alerts.webhookPlaceholder")}
                    className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                  />
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      {t("xGrowth.alerts.secretLabel")}
                    </label>
                    <input
                      type="password"
                      value={alertSecret}
                      onChange={(e) => setAlertSecret(e.target.value)}
                      placeholder={t("xGrowth.alerts.secretPlaceholder")}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                    />
                  </div>
                  <div>
                    <label className="block text-xs font-medium text-slate-700">
                      {t("xGrowth.alerts.spikeLabel")}
                    </label>
                    <input
                      type="number"
                      min={1}
                      step={0.5}
                      value={alertSpike}
                      onChange={(e) => setAlertSpike(Number(e.target.value))}
                      className="mt-1 w-full rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-sm"
                    />
                  </div>
                </div>

                <div>
                  <span className="block text-xs font-medium text-slate-700">
                    {t("xGrowth.alerts.labelsLabel")}
                  </span>
                  <div className="mt-1.5 flex flex-wrap gap-1.5">
                    {ALERT_INTENT_OPTIONS.map((lbl) => {
                      const active = alertLabels.includes(lbl);
                      return (
                        <button
                          key={lbl}
                          type="button"
                          onClick={() => toggleAlertLabel(lbl)}
                          className={`rounded-full px-2.5 py-0.5 text-xs font-medium transition ${
                            active
                              ? "bg-slate-900 text-white"
                              : "bg-white text-slate-600 ring-1 ring-slate-200"
                          }`}
                        >
                          {getClassifiedIntentText(t, lbl) ?? lbl}
                        </button>
                      );
                    })}
                  </div>
                </div>

                {alertError ? <ErrorAlert message={alertError} /> : null}

                <button
                  type="submit"
                  disabled={createAlertMutation.isPending}
                  className="inline-flex w-full items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
                >
                  {createAlertMutation.isPending
                    ? t("xGrowth.alerts.creating")
                    : t("xGrowth.alerts.createBtn")}
                </button>
              </form>

              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {t("xGrowth.alerts.activeRules")}
                </h3>
                {!alertsQuery.data?.rules?.length ? (
                  <p className="text-xs text-slate-400">{t("xGrowth.alerts.noRules")}</p>
                ) : (
                  <div className="space-y-2">
                    {alertsQuery.data.rules.map((rule) => (
                      <div
                        key={rule.id}
                        className="flex items-start justify-between gap-3 rounded-xl border border-slate-200 p-3"
                      >
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-2">
                            <span className="rounded bg-slate-100 px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700">
                              {rule.channel_type}
                            </span>
                            <span className="truncate text-sm font-semibold text-slate-900">
                              {rule.name}
                            </span>
                          </div>
                          <p className="mt-1 truncate text-xs text-slate-500">
                            {rule.webhook_url}
                          </p>
                          <div className="mt-1.5 flex flex-wrap gap-1">
                            {rule.labels.map((lbl) => (
                              <span
                                key={lbl}
                                className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-medium text-indigo-700"
                              >
                                {getClassifiedIntentText(t, lbl) ?? lbl}
                              </span>
                            ))}
                            <span className="text-[10px] text-slate-400">
                              rel≥{rule.min_relevance} · {rule.spike_multiplier}x
                            </span>
                          </div>
                        </div>
                        <button
                          type="button"
                          onClick={() =>
                            deleteAlertMutation.mutate(rule.id, {
                              onSuccess: () => toast.info(t("xGrowth.alerts.deletedToast")),
                            })
                          }
                          className="rounded-lg p-1.5 text-rose-500 hover:bg-rose-50"
                          title={t("xGrowth.alerts.deleteBtn")}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    ))}
                  </div>
                )}
              </div>

              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                  {t("xGrowth.alerts.recentDeliveries")}
                </h3>
                {!alertsQuery.data?.deliveries?.length ? (
                  <p className="text-xs text-slate-400">{t("xGrowth.alerts.noDeliveries")}</p>
                ) : (
                  <div className="space-y-1.5">
                    {alertsQuery.data.deliveries.slice(0, 10).map((deliv) => (
                      <div
                        key={deliv.id}
                        className="flex items-center justify-between rounded-lg border border-slate-100 px-3 py-2 text-xs"
                      >
                        <div>
                          <span className="font-medium text-slate-700">{deliv.trigger_kind}</span>
                          {deliv.error ? (
                            <p className="text-[11px] text-rose-600">{deliv.error}</p>
                          ) : null}
                        </div>
                        <div className="text-right">
                          <span
                            className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                              deliv.status === "sent"
                                ? "bg-emerald-50 text-emerald-700"
                                : "bg-rose-50 text-rose-700"
                            }`}
                          >
                            {deliv.status}
                          </span>
                          <p className="mt-0.5 text-[10px] text-slate-400">
                            {utcDate(deliv.created_at).toLocaleString()}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
