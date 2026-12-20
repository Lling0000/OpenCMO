import { useState } from "react";
import { Link, useParams } from "react-router";
import {
  ArrowRight,
  ExternalLink,
  FileText,
  Gauge,
  Hash,
  MessageSquare,
  PauseCircle,
  PlayCircle,
  Search,
  Sparkles,
  Users,
} from "lucide-react";
import { useProjectSummary, useSetProjectPause } from "../hooks/useProject";
import { LoadingSpinner } from "../components/common/LoadingSpinner";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { ScorePanel } from "../components/project/ScorePanel";
import { ScanHistoryTable } from "../components/project/ScanHistoryTable";
import { CampaignTimeline } from "../components/project/CampaignTimeline";
import { ActionFeed } from "../components/project/ActionFeed";
import { InsightBanner } from "../components/dashboard/InsightBanner";
import { useI18n } from "../i18n";
import { BlogGenerateButton } from "../components/project/BlogGenerateButton";
import { AgentActionQueue } from "../components/project/AgentActionQueue";
import { ProjectChatPanel } from "../components/project/ProjectChatPanel";
import { ProjectConsoleStatus } from "../components/project/ProjectConsoleStatus";

function normalizeHost(url: string) {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

export function ProjectPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data, isLoading, error } = useProjectSummary(projectId);
  const { t } = useI18n();
  const setPause = useSetProjectPause();
  const [chatPrompt, setChatPrompt] = useState<string | undefined>();

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorAlert message={error.message} />;
  if (!data) return <ErrorAlert message={t("common.projectNotFound")} />;

  const {
    project,
    latest,
    previous,
    latest_monitoring,
    latest_reports,
    is_paused,
    keyword_count,
    competitor_count,
    pending_approvals,
    blog_drafts_count,
  } = data;
  const categoryLabel = project.category === "auto" ? t("project.categoryAuto") : project.category;
  const host = normalizeHost(project.url);
  const keywordCount = keyword_count ?? 0;
  const competitorCount = competitor_count ?? 0;
  const pendingApprovals = pending_approvals ?? 0;
  const blogDraftsCount = blog_drafts_count ?? 0;
  const handleTogglePause = () => {
    setPause.mutate({ id: project.id, pause: !is_paused });
  };

  const verticalLaunchers = [
    {
      to: `/projects/${projectId}/geo`,
      icon: Sparkles,
      title: t("project.geo"),
      desc: t("project.quickLaunchGeoDesc"),
      accent: "bg-emerald-50 text-emerald-700 border-emerald-200/70",
      badge: "GEO",
    },
    {
      to: `/projects/${projectId}/seo`,
      icon: Gauge,
      title: t("project.seo"),
      desc: t("project.quickLaunchSeoDesc"),
      accent: "bg-sky-50 text-sky-700 border-sky-200/70",
      badge: "SEO",
    },
    {
      to: `/projects/${projectId}/serp`,
      icon: Search,
      title: t("project.serp"),
      desc: t("project.quickLaunchSerpDesc"),
      accent: "bg-indigo-50 text-indigo-700 border-indigo-200/70",
      badge: `${keywordCount}`,
    },
    {
      to: `/projects/${projectId}/community`,
      icon: MessageSquare,
      title: t("project.community"),
      desc: t("project.quickLaunchCommunityDesc"),
      accent: "bg-amber-50 text-amber-700 border-amber-200/70",
      badge: `${competitorCount}`,
    },
  ];

  return (
    <div className="space-y-5">
      <ProjectConsoleStatus
        project={project}
        latest={latest}
        latestMonitoring={latest_monitoring}
        isPaused={is_paused}
        pendingApprovals={pendingApprovals}
      />
      <ProjectTabs projectId={projectId} />

      {/* Spacious 2-Zone Executive SEO + GEO Command Center */}
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.45fr)_minmax(380px,0.85fr)]">
        {/* Left Main Analytics & Action Column */}
        <div className="min-w-0 space-y-5">
          {/* Compact Project Identity & Controls Bar */}
          <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-5 shadow-xs">
            <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h1 className="break-words text-xl font-semibold tracking-tight text-slate-950 sm:text-2xl">
                    {project.brand_name}
                  </h1>
                  <span className="rounded-full border border-slate-200 bg-slate-50 px-2.5 py-0.5 text-xs font-medium text-slate-600">
                    {categoryLabel}
                  </span>
                </div>
                <a
                  href={project.url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="mt-1 inline-flex max-w-full items-center gap-1.5 text-sm font-medium text-slate-500 transition-colors hover:text-slate-900"
                >
                  <span className="truncate">{host}</span>
                  <ExternalLink size={13} className="shrink-0" />
                </a>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  onClick={handleTogglePause}
                  disabled={setPause.isPending}
                  className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition-colors ${
                    is_paused
                      ? "border-emerald-200 bg-emerald-50 text-emerald-700 hover:bg-emerald-100"
                      : "border-amber-200 bg-amber-50 text-amber-700 hover:bg-amber-100"
                  }`}
                >
                  {is_paused ? <PlayCircle size={14} /> : <PauseCircle size={14} />}
                  {is_paused ? t("projectHeader.resume") : t("projectHeader.pause")}
                </button>
                <BlogGenerateButton projectId={projectId} />
              </div>
            </div>

            <div className="mt-4 grid grid-cols-3 gap-2.5 border-t border-slate-100 pt-4 text-xs">
              <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2">
                <Users size={14} className="shrink-0 text-slate-400" />
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                    {t("commandCenter.company.competitors")}
                  </p>
                  <p className="font-semibold text-slate-900 tabular-nums">{competitorCount}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2">
                <Hash size={14} className="shrink-0 text-slate-400" />
                <div>
                  <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                    {t("commandCenter.company.keywords")}
                  </p>
                  <p className="font-semibold text-slate-900 tabular-nums">{keywordCount}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 rounded-xl bg-slate-50 px-3 py-2">
                <FileText size={14} className="shrink-0 text-slate-400" />
                <div className="min-w-0">
                  <p className="truncate text-[10px] font-semibold uppercase tracking-wide text-slate-400">
                    {t("commandCenter.company.review")}
                  </p>
                  <p className="truncate font-semibold text-slate-900">
                    {t("commandCenter.company.reviewValue", {
                      approvals: pendingApprovals,
                      drafts: blogDraftsCount,
                    })}
                  </p>
                </div>
              </div>
            </div>
          </section>

          {/* 6-Metric Score Panel in clean 3x2 grid */}
          <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-5 shadow-xs">
            <div className="mb-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">
                {t("commandCenter.analytics.title")}
              </p>
              <p className="mt-1 text-sm text-slate-500">{t("commandCenter.analytics.subtitle")}</p>
            </div>
            <ScorePanel
              latest={latest}
              previous={previous}
              latestMonitoring={latest_monitoring}
              projectId={projectId}
              compact
            />
          </section>

          {/* Vertical SEO & GEO Quick-Launch Grid */}
          <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-5 shadow-xs">
            <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">
              {t("project.quickLaunchEyebrow")}
            </p>
            <div className="mt-3 grid gap-3 sm:grid-cols-2">
              {verticalLaunchers.map((card) => {
                const Icon = card.icon;
                return (
                  <Link
                    key={card.to}
                    to={card.to}
                    className="group flex items-start justify-between gap-3 rounded-2xl border border-slate-200/80 bg-slate-50/60 p-4 transition-all hover:border-slate-900/30 hover:bg-white hover:shadow-sm"
                  >
                    <div className="flex items-start gap-3">
                      <span
                        className={`inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border ${card.accent}`}
                      >
                        <Icon size={16} />
                      </span>
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-950">{card.title}</h3>
                          <span className="rounded-md bg-white px-1.5 py-0.5 text-[10px] font-bold text-slate-500 ring-1 ring-slate-200">
                            {card.badge}
                          </span>
                        </div>
                        <p className="mt-1 text-xs leading-5 text-slate-500">{card.desc}</p>
                      </div>
                    </div>
                    <ArrowRight
                      size={15}
                      className="mt-1 shrink-0 text-slate-300 transition-transform group-hover:translate-x-0.5 group-hover:text-slate-900"
                    />
                  </Link>
                );
              })}
            </div>
          </section>

          <InsightBanner projectId={projectId} />

          <AgentActionQueue
            projectId={projectId}
            latest={latest}
            latestMonitoring={latest_monitoring}
            latestReports={latest_reports}
            pendingApprovals={pendingApprovals}
            blogDraftsCount={blogDraftsCount}
            competitorCount={competitorCount}
            keywordCount={keywordCount}
            onDiscuss={setChatPrompt}
          />

          <div className="grid gap-4 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-4 shadow-xs">
              <CampaignTimeline projectId={projectId} />
            </section>
            <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-4 shadow-xs">
              <ActionFeed projectId={projectId} />
            </section>
          </div>
        </div>

        {/* Right Sticky AI CMO Chat Panel (spacious width) */}
        <aside className="min-h-[640px] min-w-0 xl:sticky xl:top-20 xl:h-[calc(100vh-6.5rem)]">
          <ProjectChatPanel
            projectId={projectId}
            projectName={project.brand_name}
            initialPrompt={chatPrompt}
            onPromptConsumed={() => setChatPrompt(undefined)}
          />
        </aside>
      </div>

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(360px,0.45fr)]">
        <details className="group rounded-2xl border border-slate-200/80 bg-white/90 p-5 shadow-xs">
          <summary className="cursor-pointer text-sm font-semibold text-slate-500 transition hover:text-slate-700">
            {t("commandCenter.scanHistory")}
          </summary>
          <div className="mt-4">
            <ScanHistoryTable latest={latest} />
          </div>
        </details>

        <section className="rounded-2xl border border-slate-200/80 bg-white/90 p-5 text-sm leading-6 text-slate-600 shadow-xs">
          <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">
            {t("commandCenter.reviewGuardrail.title")}
          </p>
          <p className="mt-2">{t("commandCenter.reviewGuardrail.body")}</p>
        </section>
      </div>
    </div>
  );
}
