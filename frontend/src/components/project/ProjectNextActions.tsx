import { useMemo, useState, type ElementType } from "react";
import { Link, useNavigate } from "react-router";
import { useQuery } from "@tanstack/react-query";
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Circle,
  FileCheck,
  FileText,
  Globe2,
  Info,
  Linkedin,
  MessageCircle,
  Newspaper,
  PenLine,
  Play,
  Search,
  Sparkles,
  Twitter,
  Users,
  Zap,
} from "lucide-react";
import { apiJson } from "../../api/client";
import { useInsights } from "../../hooks/useInsights";
import { useI18n, type TranslationKey } from "../../i18n";
import type { LatestReports, LatestScans, MonitoringSummary } from "../../types";

interface ActionFeedItem {
  type: "insight" | "approval" | "finding";
  id: number;
  severity: "critical" | "warning" | "info";
  title: string;
  summary: string;
  cta: "view_data" | "review_approval" | "generate_content" | "start_chat";
  action_route?: string;
  insight_id?: number;
  approval_id?: number;
  created_at: string;
}

interface UnifiedPriorityAction {
  key: string;
  rank: number;
  kind: "approval" | "finding" | "insight" | "recommendation";
  severity: "critical" | "warning" | "info";
  title: string;
  summary: string;
  ctaLabel: string;
  to?: string;
  ctaType: ActionFeedItem["cta"];
  insightId?: number;
  discussPrompt: string;
}

interface SpecialistAgentRow {
  key: string;
  titleKey: TranslationKey;
  statusKey: TranslationKey;
  count: number;
  countLabelKey: TranslationKey;
  icon: ElementType;
  tone: "ready" | "review" | "monitoring" | "setup";
  to: string;
  discussPromptKey: TranslationKey;
  overseasChannel?: boolean;
}

export interface ProjectNextActionsProps {
  projectId: number;
  latest: LatestScans;
  latestMonitoring?: MonitoringSummary | null;
  latestReports?: LatestReports;
  pendingApprovals?: number;
  blogDraftsCount?: number;
  competitorCount?: number;
  keywordCount?: number;
  onTriggerScan: () => void;
  onDiscuss?: (prompt: string) => void;
}

const k = (value: string) => value as TranslationKey;

const SEVERITY_BADGE: Record<"critical" | "warning" | "info", { icon: ElementType; color: string; border: string }> = {
  critical: { icon: AlertCircle, color: "text-rose-600 bg-rose-50", border: "border-l-rose-500" },
  warning: { icon: AlertTriangle, color: "text-amber-600 bg-amber-50", border: "border-l-amber-500" },
  info: { icon: Info, color: "text-sky-600 bg-sky-50", border: "border-l-sky-500" },
};

const AGENT_TONE: Record<SpecialistAgentRow["tone"], string> = {
  ready: "bg-emerald-50 text-emerald-700 ring-emerald-200",
  review: "bg-amber-50 text-amber-700 ring-amber-200",
  monitoring: "bg-sky-50 text-sky-700 ring-sky-200",
  setup: "bg-slate-50 text-slate-600 ring-slate-200",
};

const CHANNEL_MATCHERS: Record<string, string[]> = {
  seo: ["seo", "technical", "pagespeed", "site health"],
  geo: ["geo", "ai search", "ai-search", "answer engine", "visibility"],
  community: ["community", "forum", "discussion"],
  reddit: ["reddit", "subreddit"],
  twitter: ["twitter", "tweet", "x agent", "x/twitter"],
  linkedin: ["linkedin"],
  hackerNews: ["hacker news", "hackernews", "hn"],
  content: ["content", "blog", "article"],
  report: ["report", "brief"],
};

function countMatches(items: ActionFeedItem[], channel: string): number {
  const tokens = CHANNEL_MATCHERS[channel] ?? [];
  return items.filter((item) => {
    const haystack = [item.title, item.summary, item.action_route].filter(Boolean).join(" ").toLowerCase();
    return tokens.some((token) => haystack.includes(token));
  }).length;
}

function hasReadyReport(latestReports?: LatestReports): boolean {
  return Boolean(
    latestReports?.strategic?.human ||
      latestReports?.strategic?.agent ||
      latestReports?.periodic?.human ||
      latestReports?.periodic?.agent,
  );
}

export function ProjectNextActions({
  projectId,
  latest,
  latestMonitoring,
  latestReports,
  pendingApprovals = 0,
  blogDraftsCount = 0,
  competitorCount = 0,
  keywordCount = 0,
  onTriggerScan,
  onDiscuss,
}: ProjectNextActionsProps) {
  const { t, locale } = useI18n();
  const navigate = useNavigate();
  const [agentsExpanded, setAgentsExpanded] = useState(false);
  const [showInactiveChannels, setShowInactiveChannels] = useState(false);
  const [quickLoadingKey, setQuickLoadingKey] = useState<string | null>(null);

  const { data: feedItems = [] } = useQuery({
    queryKey: ["action-feed", projectId, locale],
    queryFn: () => apiJson<ActionFeedItem[]>(`/projects/${projectId}/action-feed?lang=${locale}`),
    retry: 1,
    staleTime: 60_000,
  });

  const { data: unreadInsights = [] } = useInsights(projectId, true);

  // Cold-start condition: missing GEO test OR 0 competitors OR <3 tracked keywords
  const hasGeoScan = Boolean(latest.geo);
  const hasCompetitors = competitorCount > 0;
  const hasEnoughKeywords = keywordCount >= 3;
  const isColdStart = !hasGeoScan || !hasCompetitors || !hasEnoughKeywords;

  const coldStartSteps = [
    {
      key: "scan",
      done: hasGeoScan,
      title: t("overview.stepScanTitle"),
      desc: t("overview.stepScanDesc"),
      ctaLabel: t("overview.stepScanCta"),
      onClick: onTriggerScan,
      secondaryTo: `/projects/${projectId}/geo`,
      secondaryLabel: t("overview.stepScanCtaGeo"),
    },
    {
      key: "competitors",
      done: hasCompetitors,
      title: t("overview.stepCompetitorTitle"),
      desc: t("overview.stepCompetitorDesc"),
      ctaLabel: t("overview.stepCompetitorCta"),
      to: `/projects/${projectId}/graph`,
    },
    {
      key: "keywords",
      done: hasEnoughKeywords,
      title: t("overview.stepKeywordsTitle"),
      desc: t("overview.stepKeywordsDesc"),
      ctaLabel: t("overview.stepKeywordsCta"),
      to: `/projects/${projectId}/serp`,
    },
  ];
  const completedSteps = coldStartSteps.filter((step) => step.done).length;
  const progressPercent = Math.round((completedSteps / coldStartSteps.length) * 100);

  // Deduplicated & prioritized Top 3 actions (approvals > findings/insights > recommendations)
  const topActions = useMemo<UnifiedPriorityAction[]>(() => {
    const seenTitles = new Set<string>();
    const seenInsightIds = new Set<number>();
    const list: UnifiedPriorityAction[] = [];

    const addIfUnique = (item: UnifiedPriorityAction) => {
      if (item.insightId != null && seenInsightIds.has(item.insightId)) return;
      const normalizedTitle = item.title.trim().toLowerCase();
      if (seenTitles.has(normalizedTitle)) return;
      if (item.insightId != null) seenInsightIds.add(item.insightId);
      seenTitles.add(normalizedTitle);
      list.push(item);
    };

    const severityRank = (sev: "critical" | "warning" | "info") =>
      sev === "critical" ? 1 : sev === "warning" ? 2 : 3;

    for (const item of feedItems) {
      const isApproval = item.type === "approval" || item.cta === "review_approval";
      const rank = isApproval ? 0 : severityRank(item.severity);
      const ctaLabel =
        item.cta === "review_approval"
          ? t("actionFeed.reviewDraft")
          : item.cta === "generate_content"
            ? t("actionFeed.generateFix")
            : item.cta === "start_chat"
              ? t("actionFeed.discuss")
              : t("actionFeed.viewDetails");

      addIfUnique({
        key: `${item.type}-${item.id}`,
        rank,
        kind: isApproval ? "approval" : item.type === "finding" ? "finding" : "insight",
        severity: item.severity,
        title: item.title,
        summary: item.summary,
        ctaLabel,
        to: isApproval ? "/approvals" : item.action_route,
        ctaType: item.cta,
        insightId: item.insight_id,
        discussPrompt: `${item.title}\n${item.summary}`,
      });
    }

    for (const insight of unreadInsights) {
      const route =
        typeof insight.action_params?.route === "string" && insight.action_params.route.length > 0
          ? insight.action_params.route
          : undefined;
      addIfUnique({
        key: `unread-insight-${insight.id}`,
        rank: severityRank(insight.severity),
        kind: "insight",
        severity: insight.severity,
        title: insight.title,
        summary: insight.summary,
        ctaLabel: t("insights.view"),
        to: route ?? `/projects/${projectId}/reports`,
        ctaType: "view_data",
        insightId: insight.id,
        discussPrompt: `${insight.title}\n${insight.summary}`,
      });
    }

    if (pendingApprovals > 0 && !list.some((item) => item.kind === "approval")) {
      addIfUnique({
        key: "pending-approvals-summary",
        rank: 0,
        kind: "approval",
        severity: "warning",
        title: t("projectCard.pendingApprovals", { count: pendingApprovals }),
        summary: t("actionFeed.recommendReviewApproval"),
        ctaLabel: t("actionFeed.reviewDraft"),
        to: "/approvals",
        ctaType: "review_approval",
        discussPrompt: t("commandCenter.agentQueue.prompt.content"),
      });
    }

    return list.sort((a, b) => a.rank - b.rank).slice(0, 3);
  }, [feedItems, pendingApprovals, projectId, t, unreadInsights]);

  // Specialist agents (core always visible when expanded; overseas channels hidden by default when count === 0)
  const specialistRows = useMemo<SpecialistAgentRow[]>(() => {
    const communityHits = latest.community?.total_hits ?? 0;
    const rawSeoScore = latest.seo?.health_score ?? latest.seo?.score ?? latest.seo?.performance_score;
    const seoScorePct = rawSeoScore != null ? (rawSeoScore <= 1 ? rawSeoScore * 100 : rawSeoScore) : null;
    const seoIssues = countMatches(feedItems, "seo") || (seoScorePct != null && seoScorePct < 90 ? 1 : 0);
    const geoSignals = countMatches(feedItems, "geo") || (latest.geo ? 1 : 0);
    const reportReady = hasReadyReport(latestReports);
    const reportCount =
      countMatches(feedItems, "report") ||
      (latestMonitoring?.recommendations_count ?? 0) ||
      (latestMonitoring?.findings_count ?? 0);

    const redditCount = countMatches(feedItems, "reddit");
    const twitterCount = countMatches(feedItems, "twitter");
    const linkedinCount = countMatches(feedItems, "linkedin");
    const hnCount = countMatches(feedItems, "hackerNews");

    return [
      {
        key: "geo",
        titleKey: k("commandCenter.agentQueue.agent.geo.title"),
        statusKey: latest.geo
          ? k("commandCenter.agentQueue.status.visibilityReady")
          : k("commandCenter.agentQueue.status.needsScan"),
        count: geoSignals,
        countLabelKey: k("commandCenter.agentQueue.count.signals"),
        icon: Globe2,
        tone: latest.geo ? "ready" : "setup",
        to: `/projects/${projectId}/geo`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.geo"),
      },
      {
        key: "seo",
        titleKey: k("commandCenter.agentQueue.agent.seo.title"),
        statusKey:
          seoIssues > 0
            ? k("commandCenter.agentQueue.status.fixesQueued")
            : latest.seo
              ? k("commandCenter.agentQueue.status.monitoring")
              : k("commandCenter.agentQueue.status.needsScan"),
        count: seoIssues,
        countLabelKey: k("commandCenter.agentQueue.count.fixes"),
        icon: Search,
        tone: seoIssues > 0 ? "review" : latest.seo ? "monitoring" : "setup",
        to: `/projects/${projectId}/seo`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.seo"),
      },
      {
        key: "community",
        titleKey: k("commandCenter.agentQueue.agent.community.title"),
        statusKey:
          communityHits > 0
            ? k("commandCenter.agentQueue.status.opportunitiesReady")
            : k("commandCenter.agentQueue.status.monitoring"),
        count: countMatches(feedItems, "community") || communityHits,
        countLabelKey: k("commandCenter.agentQueue.count.threads"),
        icon: Users,
        tone: communityHits > 0 ? "ready" : "monitoring",
        to: `/projects/${projectId}/community`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.community"),
      },
      {
        key: "content",
        titleKey: k("commandCenter.agentQueue.agent.content.title"),
        statusKey:
          blogDraftsCount > 0
            ? k("commandCenter.agentQueue.status.draftsReady")
            : k("commandCenter.agentQueue.status.canGenerate"),
        count: countMatches(feedItems, "content") || blogDraftsCount,
        countLabelKey: k("commandCenter.agentQueue.count.drafts"),
        icon: PenLine,
        tone: blogDraftsCount > 0 ? "review" : "monitoring",
        to: `/projects/${projectId}/content`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.content"),
      },
      {
        key: "report",
        titleKey: k("commandCenter.agentQueue.agent.report.title"),
        statusKey: reportReady
          ? k("commandCenter.agentQueue.status.reportReady")
          : latestMonitoring
            ? k("commandCenter.agentQueue.status.briefQueued")
            : k("commandCenter.agentQueue.status.needsScan"),
        count: reportCount,
        countLabelKey: k("commandCenter.agentQueue.count.actions"),
        icon: FileText,
        tone: reportReady ? "ready" : latestMonitoring ? "monitoring" : "setup",
        to: `/projects/${projectId}/reports`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.report"),
      },
      // Overseas social channels — hidden by default when empty
      {
        key: "reddit",
        titleKey: k("commandCenter.agentQueue.agent.reddit.title"),
        statusKey: k("commandCenter.agentQueue.status.opportunitiesReady"),
        count: redditCount,
        countLabelKey: k("commandCenter.agentQueue.count.opportunities"),
        icon: MessageCircle,
        tone: redditCount > 0 ? "ready" : "setup",
        to: `/projects/${projectId}/community`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.reddit"),
        overseasChannel: true,
      },
      {
        key: "twitter",
        titleKey: k("commandCenter.agentQueue.agent.twitter.title"),
        statusKey: k("commandCenter.agentQueue.status.canGenerate"),
        count: twitterCount,
        countLabelKey: k("commandCenter.agentQueue.count.drafts"),
        icon: Twitter,
        tone: twitterCount > 0 ? "review" : "setup",
        to: `/projects/${projectId}/content`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.twitter"),
        overseasChannel: true,
      },
      {
        key: "linkedin",
        titleKey: k("commandCenter.agentQueue.agent.linkedin.title"),
        statusKey: k("commandCenter.agentQueue.status.canGenerate"),
        count: linkedinCount,
        countLabelKey: k("commandCenter.agentQueue.count.drafts"),
        icon: Linkedin,
        tone: linkedinCount > 0 ? "review" : "setup",
        to: `/projects/${projectId}/content`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.linkedin"),
        overseasChannel: true,
      },
      {
        key: "hackerNews",
        titleKey: k("commandCenter.agentQueue.agent.hackerNews.title"),
        statusKey: k("commandCenter.agentQueue.status.opportunitiesReady"),
        count: hnCount,
        countLabelKey: k("commandCenter.agentQueue.count.opportunities"),
        icon: Newspaper,
        tone: hnCount > 0 ? "ready" : "setup",
        to: `/projects/${projectId}/community`,
        discussPromptKey: k("commandCenter.agentQueue.prompt.hackerNews"),
        overseasChannel: true,
      },
    ];
  }, [blogDraftsCount, feedItems, latest, latestMonitoring, latestReports, projectId]);

  const hiddenOverseasCount = specialistRows.filter(
    (row) => row.overseasChannel && row.count === 0,
  ).length;

  const visibleSpecialistRows = specialistRows.filter(
    (row) => !row.overseasChannel || row.count > 0 || showInactiveChannels,
  );

  const handleActionClick = async (action: UnifiedPriorityAction) => {
    if (action.ctaType === "generate_content") {
      if (action.insightId) {
        setQuickLoadingKey(action.key);
        try {
          await apiJson(`/projects/${projectId}/quick-generate`, {
            method: "POST",
            body: JSON.stringify({ insight_id: action.insightId }),
          });
          navigate("/approvals");
        } catch {
          navigate(action.to ?? `/projects/${projectId}/content`);
        } finally {
          setQuickLoadingKey(null);
        }
      } else {
        navigate(action.to ?? `/projects/${projectId}/content`);
      }
      return;
    }
    if (action.ctaType === "start_chat") {
      if (onDiscuss) {
        onDiscuss(action.discussPrompt);
      } else {
        navigate(`/chat?project_id=${projectId}`);
      }
      return;
    }
    if (action.to) {
      navigate(action.to);
    }
  };

  return (
    <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white/95 shadow-xs">
      {/* Header */}
      <div className="flex flex-col gap-3 border-b border-slate-100 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-slate-950 text-white">
            <Zap size={15} />
          </span>
          <div className="min-w-0">
            <h2 className="text-sm font-semibold text-slate-950">
              {isColdStart ? t("overview.coldStartTitle") : t("overview.nextActionsTitle")}
            </h2>
            <p className="mt-0.5 text-xs text-slate-500">
              {isColdStart ? t("overview.coldStartSubtitle") : t("overview.nextActionsSubtitle")}
            </p>
          </div>
        </div>

        {isColdStart && (
          <div className="flex shrink-0 items-center gap-2.5">
            <span className="text-xs font-semibold text-slate-700 tabular-nums">
              {t("overview.coldStartProgress", { done: completedSteps, total: coldStartSteps.length })}
            </span>
            <div className="h-2 w-24 overflow-hidden rounded-full bg-slate-100">
              <div
                className="h-full rounded-full bg-emerald-500 transition-all duration-500"
                style={{ width: `${Math.max(progressPercent, 8)}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Main Body: Cold-Start Goal Gradient Checklist OR Active Top 3 Priority Actions */}
      <div className="p-5">
        {isColdStart ? (
          <div className="space-y-3">
            {pendingApprovals > 0 && (
              <div className="flex items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-3.5 py-2.5 text-xs">
                <span className="flex items-center gap-2 font-semibold text-amber-900">
                  <FileCheck size={14} className="text-amber-600" />
                  {t("projectCard.pendingApprovals", { count: pendingApprovals })}
                </span>
                <Link
                  to="/approvals"
                  className="inline-flex items-center gap-1 font-semibold text-amber-800 hover:text-amber-950"
                >
                  {t("actionFeed.reviewDraft")}
                  <ArrowRight size={12} />
                </Link>
              </div>
            )}

            {coldStartSteps.map((step, index) => (
              <div
                key={step.key}
                className={`flex flex-col gap-3 rounded-xl border p-3.5 transition-colors sm:flex-row sm:items-center sm:justify-between ${
                  step.done
                    ? "border-emerald-200/70 bg-emerald-50/35"
                    : "border-slate-200/80 bg-slate-50/50 hover:border-slate-300 hover:bg-white"
                }`}
              >
                <div className="flex min-w-0 items-start gap-3">
                  <span className="mt-0.5 shrink-0">
                    {step.done ? (
                      <CheckCircle2 size={18} className="text-emerald-600" />
                    ) : (
                      <span className="flex h-5 w-5 items-center justify-center rounded-full border border-slate-300 bg-white text-[11px] font-bold text-slate-600">
                        {index + 1}
                      </span>
                    )}
                  </span>
                  <div className="min-w-0">
                    <p
                      className={`text-sm font-semibold ${
                        step.done ? "text-emerald-900 line-through decoration-emerald-400/70" : "text-slate-900"
                      }`}
                    >
                      {step.title}
                    </p>
                    <p className="mt-0.5 text-xs leading-5 text-slate-500">{step.desc}</p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-2 pl-8 sm:pl-0">
                  {step.done ? (
                    <span className="inline-flex items-center gap-1 rounded-lg bg-emerald-100 px-2.5 py-1 text-xs font-semibold text-emerald-700">
                      {t("overview.stepDone")}
                    </span>
                  ) : step.onClick ? (
                    <>
                      <button
                        type="button"
                        onClick={step.onClick}
                        className="inline-flex items-center gap-1.5 rounded-xl bg-slate-950 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800"
                      >
                        <Play size={11} className="fill-current" />
                        {step.ctaLabel}
                      </button>
                      {step.secondaryTo && step.secondaryLabel && (
                        <Link
                          to={step.secondaryTo}
                          className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 transition-colors hover:border-slate-300 hover:bg-slate-50"
                        >
                          {step.secondaryLabel}
                        </Link>
                      )}
                    </>
                  ) : step.to ? (
                    <Link
                      to={step.to}
                      className="inline-flex items-center gap-1 rounded-xl bg-slate-950 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800"
                    >
                      {step.ctaLabel}
                      <ArrowRight size={12} />
                    </Link>
                  ) : null}
                </div>
              </div>
            ))}
          </div>
        ) : topActions.length > 0 ? (
          <div className="space-y-3">
            {topActions.map((action) => {
              const sev = SEVERITY_BADGE[action.severity];
              const SevIcon = sev.icon;
              const isBusy = quickLoadingKey === action.key;

              return (
                <div
                  key={action.key}
                  className={`flex flex-col gap-3 rounded-xl border border-slate-200/80 border-l-4 bg-white p-4 transition-all hover:border-slate-300 sm:flex-row sm:items-center sm:justify-between ${sev.border}`}
                >
                  <div className="flex min-w-0 items-start gap-3">
                    <span className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${sev.color}`}>
                      <SevIcon size={15} />
                    </span>
                    <div className="min-w-0">
                      <h3 className="text-sm font-semibold text-slate-950">{action.title}</h3>
                      <p className="mt-1 line-clamp-2 text-xs leading-5 text-slate-600">
                        {action.summary}
                      </p>
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center gap-2 pl-11 sm:pl-0">
                    {onDiscuss && action.ctaType !== "start_chat" && (
                      <button
                        type="button"
                        onClick={() => onDiscuss(action.discussPrompt)}
                        className="inline-flex items-center gap-1 rounded-xl border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-600 transition-colors hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
                      >
                        <Sparkles size={12} />
                        {t("commandCenter.agentQueue.cta.discuss")}
                      </button>
                    )}
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => void handleActionClick(action)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-slate-950 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-slate-800 disabled:opacity-50"
                    >
                      {action.ctaLabel}
                      <ArrowRight size={12} />
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        ) : (
          <div className="flex items-center gap-3 rounded-xl border border-slate-200/80 bg-slate-50/60 px-4 py-4 text-xs text-slate-600">
            <Circle size={14} className="shrink-0 text-slate-400" />
            <span>{t("overview.topPriorityEmpty")}</span>
          </div>
        )}
      </div>

      {/* Collapsible Specialist Channel Agents Disclosure */}
      <div className="border-t border-slate-100 bg-slate-50/40">
        <button
          type="button"
          aria-expanded={agentsExpanded}
          onClick={() => setAgentsExpanded((open) => !open)}
          className="flex w-full items-center justify-between px-5 py-3 text-left text-xs font-semibold text-slate-600 transition-colors hover:bg-slate-50 hover:text-slate-950"
        >
          <span className="inline-flex items-center gap-2">
            <Sparkles size={13} className="text-indigo-500" />
            <span>{t("overview.specialistAgentsToggle")}</span>
            <span className="rounded-full bg-slate-200/70 px-2 py-0.5 text-[10px] font-bold text-slate-600">
              {visibleSpecialistRows.length}
            </span>
          </span>
          {agentsExpanded ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
        </button>

        {agentsExpanded && (
          <div className="border-t border-slate-100 bg-white divide-y divide-slate-100">
            {visibleSpecialistRows.map((row) => {
              const Icon = row.icon;
              return (
                <div
                  key={row.key}
                  className="flex flex-wrap items-center justify-between gap-2 px-5 py-2.5 text-xs"
                >
                  <div className="flex min-w-0 items-center gap-2.5">
                    <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-slate-100 text-slate-600">
                      <Icon size={14} />
                    </span>
                    <span className="font-semibold text-slate-800">{t(row.titleKey)}</span>
                    <span className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ring-1 ${AGENT_TONE[row.tone]}`}>
                      {t(row.statusKey)}
                    </span>
                    {row.count > 0 && (
                      <span className="text-slate-500 tabular-nums">
                        {row.count} {t(row.countLabelKey)}
                      </span>
                    )}
                  </div>

                  <div className="flex items-center gap-1.5">
                    <Link
                      to={row.to}
                      className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:border-slate-300 hover:text-slate-950"
                    >
                      {t("commandCenter.agentQueue.cta.viewDetails")}
                    </Link>
                    {onDiscuss && (
                      <button
                        type="button"
                        onClick={() => onDiscuss(t(row.discussPromptKey))}
                        className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-slate-600 hover:border-slate-300 hover:text-slate-950"
                      >
                        {t("commandCenter.agentQueue.cta.discuss")}
                      </button>
                    )}
                  </div>
                </div>
              );
            })}

            {hiddenOverseasCount > 0 && (
              <div className="px-5 py-2 text-right">
                <button
                  type="button"
                  onClick={() => setShowInactiveChannels((show) => !show)}
                  className="text-[11px] font-medium text-slate-500 hover:text-slate-800"
                >
                  {showInactiveChannels
                    ? t("overview.specialistAgentsHideMore")
                    : t("overview.specialistAgentsShowMore", { count: hiddenOverseasCount })}
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </section>
  );
}
