import { useEffect, useState } from "react";
import { ChevronUp, Eye, Loader2, PlusCircle } from "lucide-react";
import { useParams } from "react-router";
import { useMonitors, useDeleteMonitor, useCreateMonitor } from "../hooks/useMonitors";
import { useProjectSummary } from "../hooks/useProject";
import { useTaskPoll } from "../hooks/useTasks";
import { MonitorList } from "../components/monitors/MonitorList";
import { MonitorForm } from "../components/monitors/MonitorForm";
import { AnalysisDialog } from "../components/monitors/AnalysisDialog";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { ProjectHeaderSkeleton, ListRowSkeleton, SkeletonFrame } from "../components/common/Skeleton";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { EmptyState } from "../components/common/EmptyState";
import { useToast } from "../components/common/Toast";
import { useI18n } from "../i18n";
import { normalizeWebsiteUrl } from "../utils/url";

export function ProjectMonitorsPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data, isLoading: projectLoading, error } = useProjectSummary(projectId);
  const { data: allMonitors, isLoading: monitorsLoading } = useMonitors();
  const deleteMonitor = useDeleteMonitor();
  const createMonitor = useCreateMonitor();
  const { t, locale } = useI18n();
  const toast = useToast();
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [selectedTaskUrl, setSelectedTaskUrl] = useState<string | null>(null);
  const [dialogOpen, setDialogOpen] = useState(false);
  const [showAddForm, setShowAddForm] = useState(false);
  const { data: taskData } = useTaskPoll(selectedTaskId);
  const taskDone = taskData?.status === "completed" || taskData?.status === "failed";

  const monitors = allMonitors?.filter((m) => m.project_id === projectId) ?? [];

  useEffect(() => {
    if (!taskDone || !selectedTaskId || dialogOpen) return;
    const timeoutId = window.setTimeout(() => {
      setSelectedTaskId(null);
      setSelectedTaskUrl(null);
    }, 3000);
    return () => window.clearTimeout(timeoutId);
  }, [dialogOpen, selectedTaskId, taskDone]);

  if (projectLoading || monitorsLoading) {
    return (
      <SkeletonFrame className="space-y-5">
        <ProjectHeaderSkeleton />
        <ListRowSkeleton rows={3} />
      </SkeletonFrame>
    );
  }
  if (error || !data) return <ErrorAlert message={t("common.projectNotFound")} />;

  const handleTaskCreated = (taskId: string, url: string) => {
    setSelectedTaskId(taskId);
    setSelectedTaskUrl(url);
    setDialogOpen(true);
  };

  const handleCreateMonitor = async (payload: { url: string; cron_expr: string }) => {
    try {
      const sameProjectUrl =
        normalizeWebsiteUrl(payload.url).replace(/\/+$/, "") ===
        normalizeWebsiteUrl(data.project.url).replace(/\/+$/, "");
      const result = await createMonitor.mutateAsync({
        ...payload,
        ...(sameProjectUrl ? { brand: data.project.brand_name } : {}),
        locale: monitors[0]?.locale ?? locale,
      });
      toast.success(t("toast.monitorAdded"));
      setShowAddForm(false);
      if (result.task_id) {
        toast.info(t("toast.scanStarted"));
        handleTaskCreated(result.task_id, payload.url);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : String(err));
      throw err;
    }
  };

  return (
    <div>
      <ProjectHeader project={data.project} summary={data} />
      <ProjectTabs projectId={projectId} />

      <div className="space-y-4">
        {selectedTaskId && selectedTaskUrl && !dialogOpen && !taskDone && (
          <button
            type="button"
            onClick={() => setDialogOpen(true)}
            className="flex w-full items-center gap-3 rounded-xl bg-indigo-50 px-4 py-3 text-sm text-indigo-700 ring-1 ring-inset ring-indigo-200 transition-colors hover:bg-indigo-100"
          >
            <Loader2 size={16} className="animate-spin" />
            <span className="flex-1 truncate text-left">
              {t("monitors.aiAnalyzing")}: {selectedTaskUrl}
            </span>
            <span className="flex items-center gap-1 text-xs font-medium">
              <Eye size={14} />
              {t("monitors.viewDetails")}
            </span>
          </button>
        )}

        {monitors.length === 0 ? (
          <div className="space-y-4">
            <EmptyState
              title={t("monitors.noMonitors")}
              description={t("monitors.noMonitorsDesc")}
            />
            <MonitorForm
              onSubmit={handleCreateMonitor}
              isLoading={createMonitor.isPending}
              initialUrl={data.project.url}
            />
          </div>
        ) : (
          <div className="space-y-4">
            <MonitorList
              monitors={monitors}
              onDelete={(monitorId) =>
                deleteMonitor.mutate(monitorId, {
                  onSuccess: () => toast.info(t("toast.monitorRemoved")),
                  onError: (err) =>
                    toast.error(err instanceof Error ? err.message : String(err)),
                })
              }
              onTaskCreated={handleTaskCreated}
            />

            <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs">
              <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900">{t("monitors.addAnotherTitle")}</h2>
                  <p className="mt-0.5 text-sm text-slate-500">{t("monitors.addAnotherDesc")}</p>
                </div>
                <button
                  type="button"
                  aria-expanded={showAddForm}
                  onClick={() => setShowAddForm((open) => !open)}
                  className="inline-flex shrink-0 items-center gap-1.5 rounded-xl bg-slate-950 px-3.5 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-slate-800"
                >
                  {showAddForm ? <ChevronUp size={14} /> : <PlusCircle size={14} />}
                  <span>{showAddForm ? t("monitors.hideForm") : t("monitors.addMonitorCta")}</span>
                </button>
              </div>
              {showAddForm && (
                <div className="mt-4 border-t border-slate-100 pt-4">
                  <MonitorForm
                    onSubmit={handleCreateMonitor}
                    isLoading={createMonitor.isPending}
                    initialUrl={data.project.url}
                  />
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      {selectedTaskId && dialogOpen && (
        <AnalysisDialog
          taskId={selectedTaskId}
          url={selectedTaskUrl ?? ""}
          projectId={projectId}
          onClose={() => setDialogOpen(false)}
        />
      )}
    </div>
  );
}
