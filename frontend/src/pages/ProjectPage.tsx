import { useEffect, useState } from "react";
import { useParams } from "react-router";
import { ChevronDown, ChevronUp, History, PanelRightOpen, Rocket } from "lucide-react";
import { useProjectSummary } from "../hooks/useProject";
import { useCampaigns } from "../hooks/useCampaigns";
import { LoadingSpinner } from "../components/common/LoadingSpinner";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { ScorePanel } from "../components/project/ScorePanel";
import { ProjectNextActions } from "../components/project/ProjectNextActions";
import { ScanHistoryTable } from "../components/project/ScanHistoryTable";
import { CampaignTimeline } from "../components/project/CampaignTimeline";
import { ProjectChatPanel } from "../components/project/ProjectChatPanel";
import { useI18n } from "../i18n";

export function ProjectPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data, isLoading, error } = useProjectSummary(projectId);
  const { data: campaigns } = useCampaigns(projectId);
  const { t } = useI18n();

  const [chatPrompt, setChatPrompt] = useState<string | undefined>();
  const [aiPanelOpen, setAiPanelOpen] = useState<boolean>(() => {
    const saved = localStorage.getItem("opencmo_ai_panel_open");
    return saved !== "false";
  });
  const [chatFocusSignal, setChatFocusSignal] = useState(0);
  const [scanTriggerSignal, setScanTriggerSignal] = useState(0);
  const [historyOpen, setHistoryOpen] = useState(false);
  const [historyTab, setHistoryTab] = useState<"scans" | "campaigns">("scans");

  useEffect(() => {
    setChatPrompt(undefined);
  }, [projectId]);

  if (isLoading) return <LoadingSpinner />;
  if (error) return <ErrorAlert message={error.message} />;
  if (!data) return <ErrorAlert message={t("common.projectNotFound")} />;

  const {
    project,
    latest,
    previous,
    latest_monitoring,
    latest_reports,
    keyword_count,
    competitor_count,
    pending_approvals,
    blog_drafts_count,
  } = data;

  const keywordCount = keyword_count ?? 0;
  const competitorCount = competitor_count ?? 0;
  const pendingApprovals = pending_approvals ?? 0;
  const blogDraftsCount = blog_drafts_count ?? 0;

  const setPanelState = (open: boolean) => {
    setAiPanelOpen(open);
    localStorage.setItem("opencmo_ai_panel_open", String(open));
  };

  const handleOpenAndFocusAi = (prompt?: string) => {
    setPanelState(true);
    if (prompt) {
      setChatPrompt(prompt);
    }
    setChatFocusSignal((n) => n + 1);
  };

  return (
    <div>
      <ProjectHeader
        project={project}
        summary={data}
        onAskAi={() => handleOpenAndFocusAi()}
        scanTriggerSignal={scanTriggerSignal}
      />
      <ProjectTabs projectId={projectId} />

      <div
        className={`grid gap-5 ${
          aiPanelOpen ? "xl:grid-cols-[minmax(0,1fr)_350px] 2xl:grid-cols-[minmax(0,1fr)_380px]" : ""
        }`}
      >
        {/* Left Main 3-Layer Closed-Loop Canvas */}
        <div className="min-w-0 space-y-4">
          {/* Layer 1: 4 Clickable Core KPI Cards (GEO First) */}
          <section className="rounded-2xl border border-slate-200/80 bg-white/95 p-4 shadow-xs">
            <div className="mb-3 flex items-start justify-between gap-3">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-slate-400">
                  {t("commandCenter.analytics.title")}
                </p>
                <p className="mt-1 text-xs text-slate-500">
                  {t("commandCenter.analytics.subtitle")}
                </p>
              </div>
              {!aiPanelOpen && (
                <button
                  type="button"
                  onClick={() => handleOpenAndFocusAi()}
                  className="hidden shrink-0 items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 transition-colors hover:bg-indigo-100 xl:inline-flex"
                >
                  <PanelRightOpen size={14} />
                  <span>{t("overview.expandAiPanel")}</span>
                </button>
              )}
            </div>
            <ScorePanel
              latest={latest}
              previous={previous}
              latestMonitoring={latest_monitoring}
              projectId={projectId}
              keywordCount={keywordCount}
            />
          </section>

          {/* Layer 2: Unified Next Priority Actions (Cold-Start Checklist OR Active Top 3 + Collapsible Specialist Agents) */}
          <ProjectNextActions
            projectId={projectId}
            latest={latest}
            latestMonitoring={latest_monitoring}
            latestReports={latest_reports}
            pendingApprovals={pendingApprovals}
            blogDraftsCount={blogDraftsCount}
            competitorCount={competitorCount}
            keywordCount={keywordCount}
            onTriggerScan={() => setScanTriggerSignal((n) => n + 1)}
            onDiscuss={(prompt) => handleOpenAndFocusAi(prompt)}
          />

          {/* Layer 3: Compact Collapsible Bottom Panel (Scan History & Campaigns Tabs) */}
          <section className="overflow-hidden rounded-2xl border border-slate-200/80 bg-white/95 shadow-xs">
            <button
              type="button"
              aria-expanded={historyOpen}
              onClick={() => setHistoryOpen((open) => !open)}
              className="flex w-full items-center justify-between px-5 py-3.5 text-left transition-colors hover:bg-slate-50/80"
            >
              <span className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                <History size={14} className="text-slate-400" />
                <span>{t("overview.historySectionTitle")}</span>
              </span>
              {historyOpen ? (
                <ChevronUp size={15} className="text-slate-400" />
              ) : (
                <ChevronDown size={15} className="text-slate-400" />
              )}
            </button>

            {historyOpen && (
              <div className="border-t border-slate-100 p-4">
                <div className="mb-4 inline-flex items-center rounded-xl border border-slate-200/80 bg-slate-50 p-1">
                  <button
                    type="button"
                    onClick={() => setHistoryTab("scans")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      historyTab === "scans"
                        ? "bg-slate-900 text-white shadow-2xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    <History size={13} />
                    {t("overview.tabScanHistory")}
                  </button>
                  <button
                    type="button"
                    onClick={() => setHistoryTab("campaigns")}
                    className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition-colors ${
                      historyTab === "campaigns"
                        ? "bg-slate-900 text-white shadow-2xs"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    <Rocket size={13} />
                    {t("overview.tabCampaigns")}
                  </button>
                </div>

                {historyTab === "scans" ? (
                  <ScanHistoryTable latest={latest} />
                ) : campaigns && campaigns.length > 0 ? (
                  <CampaignTimeline projectId={projectId} />
                ) : (
                  <p className="rounded-xl border border-dashed border-slate-200 px-4 py-6 text-center text-xs text-slate-500">
                    {t("overview.noCampaigns")}
                  </p>
                )}
              </div>
            )}
          </section>
        </div>

        {/* Right Sticky Collapsible AI CMO Assistant Panel */}
        {aiPanelOpen && (
          <aside className="h-[520px] min-w-0 xl:sticky xl:top-4 xl:h-[calc(100vh-14.5rem)] xl:min-h-[460px] xl:max-h-[700px]">
            <ProjectChatPanel
              projectId={projectId}
              projectName={project.brand_name}
              initialPrompt={chatPrompt}
              onPromptConsumed={() => setChatPrompt(undefined)}
              onCollapse={() => setPanelState(false)}
              focusSignal={chatFocusSignal}
            />
          </aside>
        )}
      </div>
    </div>
  );
}
