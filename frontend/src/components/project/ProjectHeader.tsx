import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router";
import { useQueryClient } from "@tanstack/react-query";
import {
  AlertCircle,
  CheckCircle2,
  Clock3,
  ExternalLink,
  Eye,
  Loader2,
  MessageSquare,
  MoreHorizontal,
  PauseCircle,
  PenLine,
  Play,
  PlayCircle,
  Radar,
  Radio,
  RotateCw,
  X,
} from "lucide-react";
import type { LatestScans, MonitoringSummary, Project, ProjectSummary } from "../../types";
import { useI18n } from "../../i18n";
import { useSetProjectPause } from "../../hooks/useProject";
import { useCreateMonitor, useMonitors, useRunMonitor } from "../../hooks/useMonitors";
import { useTaskPoll } from "../../hooks/useTasks";
import { ApiError } from "../../api/client";
import { useToast } from "../common/Toast";
import { AnalysisDialog } from "../monitors/AnalysisDialog";
import { BlogGenerateButton } from "./BlogGenerateButton";
import { utcDate } from "../../utils/time";

type HeaderStatus = "running" | "paused" | "needsReview" | "completed" | "pending";

interface ProjectHeaderProps {
  project: Project;
  summary?: ProjectSummary;
  isPaused?: boolean;
  latest?: LatestScans;
  latestMonitoring?: MonitoringSummary | null;
  pendingApprovals?: number;
  onAskAi?: () => void;
  scanTriggerSignal?: number;
}

function normalizeHost(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return url;
  }
}

function parseTimestamp(value?: string | null): number | null {
  if (!value) return null;
  const timestamp = utcDate(value).getTime();
  return Number.isFinite(timestamp) ? timestamp : null;
}

function getLatestScanDate(
  latest?: LatestScans,
  latestMonitoring?: MonitoringSummary | null,
): Date | null {
  const timestamps = [
    parseTimestamp(latest?.seo?.scanned_at),
    parseTimestamp(latest?.geo?.scanned_at),
    parseTimestamp(latest?.community?.scanned_at),
    parseTimestamp(latestMonitoring?.completed_at),
    parseTimestamp(latestMonitoring?.created_at),
    ...(latest?.serp ?? []).map((snapshot) => parseTimestamp(snapshot.checked_at)),
  ].filter((value): value is number => value != null);

  if (timestamps.length === 0) return null;
  return new Date(Math.max(...timestamps));
}

function formatScanDate(date: Date, locale: string): string {
  return new Intl.DateTimeFormat(locale, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function ProjectHeader({
  project,
  summary,
  isPaused: isPausedProp,
  latest: latestProp,
  latestMonitoring: latestMonitoringProp,
  pendingApprovals: pendingApprovalsProp,
  onAskAi,
  scanTriggerSignal,
}: ProjectHeaderProps) {
  const { locale, t } = useI18n();
  const navigate = useNavigate();
  const qc = useQueryClient();
  const toast = useToast();

  const isPaused = isPausedProp ?? summary?.is_paused ?? false;
  const latest = latestProp ?? summary?.latest;
  const latestMonitoring = latestMonitoringProp ?? summary?.latest_monitoring ?? null;
  const pendingApprovals = pendingApprovalsProp ?? summary?.pending_approvals ?? 0;

  const setPause = useSetProjectPause();
  const { data: monitors, isLoading: monitorsLoading } = useMonitors();
  const runMonitor = useRunMonitor();
  const createMonitor = useCreateMonitor();

  const [activeTaskId, setActiveTaskId] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [conflictActive, setConflictActive] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [blogModalOpen, setBlogModalOpen] = useState(false);

  const menuRef = useRef<HTMLDivElement>(null);
  const handledTriggerRef = useRef<number>(scanTriggerSignal ?? 0);

  // Reset transient per-project state when navigating between projects
  useEffect(() => {
    setActiveTaskId(null);
    setDialogOpen(false);
    setConflictActive(false);
    setMenuOpen(false);
    setBlogModalOpen(false);
  }, [project.id]);

  // Prefer an enabled full monitor, then any enabled monitor, then any project monitor
  const projectMonitors = monitors?.filter((m) => m.project_id === project.id) ?? [];
  const projectMonitor =
    projectMonitors.find((m) => m.enabled && m.job_type === "full") ??
    projectMonitors.find((m) => m.enabled) ??
    projectMonitors[0];

  const monitoringIsActive =
    latestMonitoring?.status === "pending" || latestMonitoring?.status === "running";
  const monitoringActiveTaskId = monitoringIsActive ? (latestMonitoring?.task_id ?? null) : null;
  const trackedTaskId = activeTaskId ?? monitoringActiveTaskId;
  const { data: polledTask } = useTaskPoll(trackedTaskId);

  const polledIsTerminal =
    polledTask?.status === "completed" || polledTask?.status === "failed";
  const isTaskRunning =
    polledTask?.status === "pending" ||
    polledTask?.status === "running" ||
    (monitoringIsActive && !polledIsTerminal);

  useEffect(() => {
    if (!polledTask?.status) return;
    if (polledTask.status === "completed" || polledTask.status === "failed") {
      qc.invalidateQueries({ queryKey: ["project-summary", project.id] });
      qc.invalidateQueries({ queryKey: ["projects"] });
      qc.invalidateQueries({ queryKey: ["monitors"] });
      qc.invalidateQueries({ queryKey: ["action-feed", project.id] });
      qc.invalidateQueries({ queryKey: ["agent-action-queue", project.id] });
    }
  }, [polledTask?.status, project.id, qc]);

  useEffect(() => {
    if (!menuOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(event.target as Node)) {
        setMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [menuOpen]);

  useEffect(() => {
    if (!blogModalOpen) return;
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setBlogModalOpen(false);
    };
    document.addEventListener("keydown", handleKeyDown);
    return () => document.removeEventListener("keydown", handleKeyDown);
  }, [blogModalOpen]);

  const handleScanNow = async (force = false) => {
    if (monitorsLoading) return;
    setConflictActive(false);
    try {
      if (projectMonitor) {
        const record = await runMonitor.mutateAsync({
          id: projectMonitor.id,
          locale,
          force,
        });
        setActiveTaskId(record.task_id);
        setDialogOpen(true);
        toast.info(t("toast.scanStarted"));
      } else {
        const result = await createMonitor.mutateAsync({
          url: project.url,
          brand: project.brand_name,
          locale,
        });
        toast.success(t("toast.monitorAdded"));
        if (result.task_id) {
          setActiveTaskId(result.task_id);
          setDialogOpen(true);
        }
      }
      qc.invalidateQueries({ queryKey: ["project-summary", project.id] });
    } catch (err) {
      if (err instanceof ApiError && err.status === 409) {
        setConflictActive(true);
        const conflictTaskId =
          typeof (err.payload as { task_id?: unknown } | undefined)?.task_id === "string"
            ? (err.payload as { task_id: string }).task_id
            : monitoringActiveTaskId;
        if (conflictTaskId) {
          setActiveTaskId(conflictTaskId);
        }
        toast.info(t("projectHeader.alreadyRunning"));
        return;
      }
      toast.error(err instanceof Error ? err.message : String(err));
    }
  };

  useEffect(() => {
    if (scanTriggerSignal && scanTriggerSignal > handledTriggerRef.current) {
      handledTriggerRef.current = scanTriggerSignal;
      void handleScanNow(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scanTriggerSignal]);

  const handleTogglePause = () => {
    setMenuOpen(false);
    setPause.mutate({ id: project.id, pause: !isPaused });
  };

  const latestScanDate = getLatestScanDate(latest, latestMonitoring);
  const host = normalizeHost(project.url);
  const hasRealCategory = Boolean(project.category && project.category !== "auto");

  const status: HeaderStatus = isTaskRunning
    ? "running"
    : isPaused
      ? "paused"
      : pendingApprovals > 0
        ? "needsReview"
        : latestScanDate
          ? "completed"
          : "pending";

  const statusMeta: Record<
    HeaderStatus,
    { label: string; className: string; dot: string; icon: typeof CheckCircle2 }
  > = {
    running: {
      label: t("commandCenter.status.running"),
      className: "border-blue-200 bg-blue-50 text-blue-700 hover:bg-blue-100",
      dot: "bg-blue-500",
      icon: Radar,
    },
    paused: {
      label: t("commandCenter.status.paused"),
      className: "border-amber-200 bg-amber-50 text-amber-700",
      dot: "bg-amber-500",
      icon: PauseCircle,
    },
    needsReview: {
      label: t("projectHeader.statusNeedsReviewCount", { count: pendingApprovals }),
      className: "border-rose-200 bg-rose-50 text-rose-700 hover:bg-rose-100",
      dot: "bg-rose-500",
      icon: AlertCircle,
    },
    completed: {
      label: t("commandCenter.status.completed"),
      className: "border-emerald-200 bg-emerald-50 text-emerald-700",
      dot: "bg-emerald-500",
      icon: CheckCircle2,
    },
    pending: {
      label: t("projectHeader.statusPending"),
      className: "border-slate-200 bg-slate-50 text-slate-600",
      dot: "bg-slate-400",
      icon: Clock3,
    },
  };

  const currentStatus = statusMeta[status];
  const StatusIcon = currentStatus.icon;
  const scanBusy = runMonitor.isPending || createMonitor.isPending;

  const statusPillInner = (
    <>
      <span className="relative flex h-2 w-2 shrink-0">
        {status === "running" && (
          <span className={`absolute inline-flex h-full w-full animate-ping rounded-full ${currentStatus.dot} opacity-75`} />
        )}
        <span className={`relative inline-flex h-2 w-2 rounded-full ${currentStatus.dot}`} />
      </span>
      <StatusIcon size={12} className="shrink-0" />
      <span>{currentStatus.label}</span>
    </>
  );

  return (
    <>
      <section className="mb-3 rounded-2xl border border-slate-200/80 bg-white/95 px-4 py-3 shadow-xs">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
          {/* Left: Identity + single status pill + subtle schedule/update meta */}
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1.5">
              <h1 className="truncate text-lg font-semibold tracking-tight text-slate-950 sm:text-xl">
                {project.brand_name}
              </h1>

              {hasRealCategory && (
                <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                  {project.category}
                </span>
              )}

              {status === "running" && trackedTaskId ? (
                <button
                  type="button"
                  onClick={() => setDialogOpen(true)}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors ${currentStatus.className}`}
                >
                  {statusPillInner}
                </button>
              ) : status === "needsReview" ? (
                <Link
                  to="/approvals"
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold transition-colors ${currentStatus.className}`}
                >
                  {statusPillInner}
                </Link>
              ) : (
                <span
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${currentStatus.className}`}
                >
                  {statusPillInner}
                </span>
              )}
            </div>

            <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-slate-500">
              <a
                href={project.url}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex max-w-[260px] items-center gap-1 font-medium text-slate-500 transition-colors hover:text-slate-900"
              >
                <span className="truncate">{host}</span>
                <ExternalLink size={12} className="shrink-0" />
              </a>
              <span aria-hidden="true" className="text-slate-300">·</span>
              <span className="inline-flex items-center gap-1">
                <Clock3 size={12} className="text-slate-400" />
                {isPaused ? t("projectHeader.schedulePaused") : t("projectHeader.scheduleDaily")}
              </span>
              <span aria-hidden="true" className="text-slate-300">·</span>
              <span>
                {latestScanDate
                  ? t("projectHeader.lastUpdated", { time: formatScanDate(latestScanDate, locale) })
                  : t("projectHeader.neverScanned")}
              </span>
            </div>
          </div>

          {/* Right: Primary Scan Now CTA + Secondary Ask AI CMO + Overflow menu */}
          <div className="flex flex-wrap items-center gap-2 lg:shrink-0">
            {isTaskRunning && trackedTaskId ? (
              <button
                type="button"
                onClick={() => setDialogOpen(true)}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-indigo-600 px-3.5 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-indigo-700"
              >
                <Loader2 size={14} className="animate-spin" />
                <span>{t("projectHeader.viewProgress")}</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={() => void handleScanNow(false)}
                disabled={scanBusy || monitorsLoading}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-slate-950 px-3.5 text-xs font-semibold text-white shadow-xs transition-all hover:bg-slate-800 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-60"
              >
                {scanBusy ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <Play size={13} className="fill-current" />
                )}
                <span>{scanBusy ? t("projectHeader.scanning") : t("projectHeader.scanNow")}</span>
              </button>
            )}

            {onAskAi ? (
              <button
                type="button"
                onClick={onAskAi}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50/90 px-3.5 text-xs font-semibold text-indigo-700 transition-colors hover:border-indigo-300 hover:bg-indigo-100"
              >
                <MessageSquare size={14} />
                <span>{t("projectHeader.askAiCmo")}</span>
              </button>
            ) : (
              <Link
                to={`/chat?project_id=${project.id}`}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl border border-indigo-200 bg-indigo-50/90 px-3.5 text-xs font-semibold text-indigo-700 transition-colors hover:border-indigo-300 hover:bg-indigo-100"
              >
                <MessageSquare size={14} />
                <span>{t("projectHeader.askAiCmo")}</span>
              </Link>
            )}

            {/* Overflow menu */}
            <div ref={menuRef} className="relative">
              <button
                type="button"
                aria-label={t("projectHeader.moreActions")}
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl border border-slate-200/80 bg-white text-slate-600 transition-colors hover:border-slate-300 hover:bg-slate-50 hover:text-slate-950"
              >
                <MoreHorizontal size={16} />
              </button>

              {menuOpen && (
                <div
                  role="menu"
                  className="absolute right-0 top-11 z-40 w-48 overflow-hidden rounded-xl border border-slate-200/90 bg-white p-1 shadow-xl shadow-slate-900/10"
                >
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false);
                      setBlogModalOpen(true);
                    }}
                    className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-slate-950"
                  >
                    <PenLine size={14} className="text-emerald-600" />
                    <span>{t("projectHeader.generateBlog")}</span>
                  </button>

                  <button
                    type="button"
                    role="menuitem"
                    onClick={handleTogglePause}
                    disabled={setPause.isPending}
                    className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-slate-950 disabled:opacity-50"
                  >
                    {isPaused ? (
                      <PlayCircle size={14} className="text-emerald-600" />
                    ) : (
                      <PauseCircle size={14} className="text-amber-600" />
                    )}
                    <span>{isPaused ? t("projectHeader.resume") : t("projectHeader.pause")}</span>
                  </button>

                  <Link
                    to={`/projects/${project.id}/monitors`}
                    role="menuitem"
                    onClick={() => setMenuOpen(false)}
                    className="flex w-full items-center gap-2 rounded-lg px-2.5 py-2 text-left text-xs font-medium text-slate-700 transition-colors hover:bg-slate-100 hover:text-slate-950"
                  >
                    <Radio size={14} className="text-slate-400" />
                    <span>{t("projectHeader.manageMonitors")}</span>
                  </Link>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* 409 Conflict graceful inline strip */}
        {conflictActive && (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-amber-200 bg-amber-50/80 px-3 py-2 text-xs text-amber-900">
            <span>{t("projectHeader.alreadyRunning")}</span>
            <div className="flex items-center gap-2">
              {trackedTaskId && (
                <button
                  type="button"
                  onClick={() => setDialogOpen(true)}
                  className="inline-flex items-center gap-1 rounded-lg bg-white px-2.5 py-1 font-semibold text-slate-800 ring-1 ring-slate-200 hover:bg-slate-50"
                >
                  <Eye size={12} />
                  {t("projectHeader.viewProgress")}
                </button>
              )}
              <button
                type="button"
                disabled={scanBusy}
                onClick={() => void handleScanNow(true)}
                className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-2.5 py-1 font-semibold text-white hover:bg-amber-700 disabled:opacity-60"
              >
                <RotateCw size={12} />
                {t("projectHeader.forceRerun")}
              </button>
              <button
                type="button"
                aria-label="Dismiss"
                onClick={() => setConflictActive(false)}
                className="rounded p-1 text-amber-700/70 hover:bg-amber-100 hover:text-amber-900"
              >
                <X size={13} />
              </button>
            </div>
          </div>
        )}
      </section>

      {/* Live Scan Progress Dialog */}
      {trackedTaskId && dialogOpen && (
        <AnalysisDialog
          taskId={trackedTaskId}
          url={project.url}
          projectId={project.id}
          onClose={() => setDialogOpen(false)}
        />
      )}

      {/* Blog Generate Modal triggered from Overflow Menu */}
      {blogModalOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/50 p-4 backdrop-blur-xs"
          onClick={() => setBlogModalOpen(false)}
        >
          <div
            className="max-h-[90vh] w-full max-w-xl overflow-y-auto rounded-2xl border border-slate-200 bg-white p-5 shadow-2xl"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="mb-4 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-emerald-50 text-emerald-700">
                  <PenLine size={15} />
                </span>
                <div>
                  <h2 className="text-sm font-semibold text-slate-950">{t("blogGen.title")}</h2>
                  <p className="text-xs text-slate-500">{project.brand_name}</p>
                </div>
              </div>
              <button
                type="button"
                aria-label="Close"
                onClick={() => setBlogModalOpen(false)}
                className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
              >
                <X size={16} />
              </button>
            </div>
            <BlogGenerateButton
              projectId={project.id}
              defaultOpen
              onCancel={() => setBlogModalOpen(false)}
              onViewDrafts={() => {
                setBlogModalOpen(false);
                navigate(`/projects/${project.id}/content`);
              }}
            />
          </div>
        </div>
      )}
    </>
  );
}
