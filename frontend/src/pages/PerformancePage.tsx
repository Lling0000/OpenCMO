import { useState } from "react";
import { useParams } from "react-router";
import {
  BarChart3,
  ThumbsUp,
  MessageCircle,
  Repeat2,
  Eye,
  RefreshCw,
  Plus,
  Trash2,
  ExternalLink,
  Globe,
  Bookmark,
  Quote,
  AlertTriangle,
  TrendingUp,
  Ban,
} from "lucide-react";
import {
  usePerformance,
  useRefreshMetrics,
  useAddManualTracking,
  useDeleteManualTracking,
} from "../hooks/usePerformance";
import { useProjectSummary } from "../hooks/useProject";
import { LoadingSpinner } from "../components/common/LoadingSpinner";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { useI18n } from "../i18n";
import type { TranslationKey } from "../i18n";
import { utcDate } from "../utils/time";

function StatCard({
  icon: Icon,
  label,
  value,
  color,
}: {
  icon: React.ElementType;
  label: string;
  value: number;
  color: string;
}) {
  return (
    <div className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm">
      <div className="flex items-center gap-3">
        <div className={`flex h-10 w-10 items-center justify-center rounded-xl ${color}`}>
          <Icon size={18} className="text-white" />
        </div>
        <div>
          <p className="text-2xl font-bold text-slate-900">{value.toLocaleString()}</p>
          <p className="text-xs text-slate-500">{label}</p>
        </div>
      </div>
    </div>
  );
}

const PLATFORM_COLORS: Record<string, string> = {
  reddit: "bg-orange-500",
  twitter: "bg-sky-500",
  blog: "bg-violet-500",
  other: "bg-slate-500",
};

const PLATFORM_LABEL_KEYS: Record<string, TranslationKey> = {
  reddit: "perf.platformReddit",
  twitter: "perf.platformTwitter",
  blog: "perf.platformBlog",
  other: "perf.platformOther",
};

function enumFallback(value: string) {
  return value.replace(/_/g, " ");
}

function formatRatioPct(ratio: number | undefined): string {
  if (typeof ratio !== "number" || Number.isNaN(ratio)) return "0.0%";
  return `${(ratio * 100).toFixed(1)}%`;
}

export function PerformancePage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data: projectSummary, isLoading: loadingProject } = useProjectSummary(projectId);
  const { data, isLoading, error } = usePerformance(projectId);
  const refreshMutation = useRefreshMetrics();
  const addManual = useAddManualTracking(projectId);
  const deleteManual = useDeleteManualTracking(projectId);
  const { t } = useI18n();

  const [showForm, setShowForm] = useState(false);
  const [formData, setFormData] = useState({ platform: "other", url: "", title: "", notes: "" });

  if (loadingProject || isLoading) return <LoadingSpinner />;
  if (!projectSummary) return <ErrorAlert message={t("common.projectNotFound")} />;
  if (error) return <ErrorAlert message={error.message} />;
  if (!data) return null;

  const { summary, x_audit: xAudit, approvals, manual } = data;

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-700 ease-out">
      <ProjectHeader project={projectSummary.project} summary={projectSummary} />
      <ProjectTabs projectId={projectId} />
      <div className="mb-8 flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-zinc-900">
            {t("perf.title")}
          </h1>
          <p className="mt-1 text-sm text-zinc-500">
            {t("perf.subtitle")}
          </p>
        </div>
        <button
          onClick={() => setShowForm(!showForm)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2.5 text-sm font-semibold text-white shadow-lg transition hover:bg-slate-800 active:scale-95"
        >
          <Plus size={16} />
          {t("perf.trackUrl")}
        </button>
      </div>

      {/* Summary Stats */}
      <div className="mb-4 grid grid-cols-2 gap-4 sm:grid-cols-4">
        <StatCard
          icon={BarChart3}
          label={t("perf.totalPublished")}
          value={summary.total_published}
          color="bg-violet-500"
        />
        <StatCard
          icon={ThumbsUp}
          label={t("perf.totalLikes")}
          value={summary.total_likes}
          color="bg-rose-500"
        />
        <StatCard
          icon={MessageCircle}
          label={t("perf.totalComments")}
          value={summary.total_comments}
          color="bg-blue-500"
        />
        <StatCard
          icon={Repeat2}
          label={t("perf.totalShares")}
          value={summary.total_retweets}
          color="bg-emerald-500"
        />
      </div>

      {/* X Deep Metrics Row */}
      <div className="mb-8 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <StatCard
          icon={Bookmark}
          label={t("xGrowth.perf.totalBookmarks")}
          value={summary.total_bookmarks ?? 0}
          color="bg-amber-500"
        />
        <StatCard
          icon={Quote}
          label={t("xGrowth.perf.totalQuotes")}
          value={summary.total_quotes ?? 0}
          color="bg-sky-500"
        />
        <StatCard
          icon={Eye}
          label={t("xGrowth.perf.totalImpressions")}
          value={summary.total_impressions ?? 0}
          color="bg-indigo-500"
        />
      </div>

      {/* X Performance Audit Card */}
      {xAudit && (
        <section className="mb-8 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-sm">
          <div className="mb-4 flex flex-wrap items-start justify-between gap-3">
            <div>
              <h2 className="text-base font-semibold text-slate-900">
                {t("xGrowth.perf.auditTitle")}
              </h2>
              <p className="mt-0.5 text-xs text-slate-500">
                {t("xGrowth.perf.auditSubtitle")}
              </p>
            </div>
          </div>

          {!xAudit.sufficient_sample && (
            <div className="mb-4 flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50/80 px-4 py-3 text-xs text-amber-900">
              <AlertTriangle size={16} className="mt-0.5 shrink-0 text-amber-600" />
              <div>
                <p className="font-semibold">
                  {t("xGrowth.perf.sampleHonesty", { count: xAudit.total_posts })}
                </p>
                {xAudit.sample_warning && (
                  <p className="mt-0.5 text-amber-800">{xAudit.sample_warning}</p>
                )}
              </div>
            </div>
          )}

          {/* Derived Ratios */}
          <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                {t("xGrowth.perf.engagementRate")}
              </p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {formatRatioPct(xAudit.ratios.engagement_rate)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                {t("xGrowth.perf.replyRatio")}
              </p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {formatRatioPct(xAudit.ratios.reply_ratio)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                {t("xGrowth.perf.bookmarkRatio")}
              </p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {formatRatioPct(xAudit.ratios.bookmark_ratio)}
              </p>
            </div>
            <div className="rounded-xl border border-slate-200/70 bg-slate-50/70 p-3">
              <p className="text-[11px] font-medium text-slate-500">
                {t("xGrowth.perf.quoteRate")}
              </p>
              <p className="mt-1 text-lg font-bold text-slate-900">
                {formatRatioPct(xAudit.ratios.quote_rate)}
              </p>
            </div>
          </div>

          {/* Directives: Do More & Stop */}
          <div className="grid gap-4 md:grid-cols-2">
            <div className="rounded-xl border border-emerald-200/80 bg-emerald-50/40 p-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-emerald-800">
                <TrendingUp size={14} />
                {t("xGrowth.perf.doMore")}
              </div>
              <ul className="list-disc space-y-1 pl-4 text-xs text-emerald-900">
                {xAudit.directives.do_more.map((line, idx) => (
                  <li key={idx}>{line}</li>
                ))}
              </ul>
            </div>

            <div className="rounded-xl border border-rose-200/80 bg-rose-50/40 p-4">
              <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold text-rose-800">
                <Ban size={14} />
                {t("xGrowth.perf.stopDoing")}
              </div>
              <ul className="list-disc space-y-1 pl-4 text-xs text-rose-900">
                {xAudit.directives.stop.map((line, idx) => (
                  <li key={idx}>{line}</li>
                ))}
              </ul>
            </div>
          </div>

          {/* Top & Bottom Posts if available */}
          {(xAudit.top_posts.length > 0 || xAudit.bottom_posts.length > 0) && (
            <div className="mt-5 grid gap-4 md:grid-cols-2">
              {xAudit.top_posts.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    {t("xGrowth.perf.topPosts")}
                  </p>
                  <div className="space-y-2">
                    {xAudit.top_posts.map((p) => (
                      <div
                        key={p.approval_id}
                        className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs"
                      >
                        <p className="line-clamp-2 font-medium text-slate-800">
                          {p.content_preview || p.title}
                        </p>
                        <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-slate-500">
                          <span>♥ {p.like_count}</span>
                          <span>💬 {p.reply_count}</span>
                          <span>🔖 {p.bookmark_count}</span>
                          <span>🔁 {p.quote_count}</span>
                          <span>👁 {p.impression_count}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {xAudit.bottom_posts.length > 0 && (
                <div>
                  <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">
                    {t("xGrowth.perf.bottomPosts")}
                  </p>
                  <div className="space-y-2">
                    {xAudit.bottom_posts.map((p) => (
                      <div
                        key={p.approval_id}
                        className="rounded-xl border border-slate-200/80 bg-slate-50/50 p-3 text-xs"
                      >
                        <p className="line-clamp-2 font-medium text-slate-800">
                          {p.content_preview || p.title}
                        </p>
                        <div className="mt-1.5 flex flex-wrap gap-3 text-[11px] text-slate-500">
                          <span>♥ {p.like_count}</span>
                          <span>💬 {p.reply_count}</span>
                          <span>🔖 {p.bookmark_count}</span>
                          <span>👁 {p.impression_count}</span>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </section>
      )}

      {/* Manual tracking form */}
      {showForm && (
        <div className="mb-6 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm animate-in fade-in slide-in-from-top-2 duration-300">
          <h3 className="mb-3 text-sm font-semibold text-slate-800">{t("perf.trackExternal")}</h3>
          <div className="grid gap-3 sm:grid-cols-2">
            <select
              value={formData.platform}
              onChange={(e) => setFormData({ ...formData, platform: e.target.value })}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            >
              <option value="reddit">{t("perf.platformReddit")}</option>
              <option value="twitter">{t("perf.platformTwitter")}</option>
              <option value="blog">{t("perf.platformBlog")}</option>
              <option value="other">{t("perf.platformOther")}</option>
            </select>
            <input
              type="url"
              placeholder="https://..."
              value={formData.url}
              onChange={(e) => setFormData({ ...formData, url: e.target.value })}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder={t("perf.titleOptional")}
              value={formData.title}
              onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
            <input
              type="text"
              placeholder={t("perf.notesOptional")}
              value={formData.notes}
              onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
              className="rounded-lg border border-slate-200 px-3 py-2 text-sm"
            />
          </div>
          <div className="mt-3 flex justify-end gap-2">
            <button
              onClick={() => setShowForm(false)}
              className="rounded-lg px-3 py-1.5 text-sm text-slate-500 hover:bg-slate-100"
            >
              {t("common.cancel")}
            </button>
            <button
              disabled={!formData.url || addManual.isPending}
              onClick={() => {
                addManual.mutate(formData, {
                  onSuccess: () => {
                    setShowForm(false);
                    setFormData({ platform: "other", url: "", title: "", notes: "" });
                  },
                });
              }}
              className="rounded-lg bg-slate-900 px-4 py-1.5 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:opacity-50"
            >
              {addManual.isPending ? t("perf.adding") : t("perf.add")}
            </button>
          </div>
        </div>
      )}

      {/* Published Content */}
      {approvals.length > 0 && (
        <div className="mb-8">
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-widest text-slate-500">
            {t("perf.publishedVia")}
          </h2>
          <div className="space-y-3">
            {approvals.map((item) => {
              const m = item.post_metrics || {};
              const hasMetrics = Object.keys(m).length > 0;
              return (
                <div
                  key={item.id}
                  className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm transition hover:shadow-md"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="min-w-0 flex-1">
                      <div className="mb-1 flex items-center gap-2">
                        <span
                          className={`inline-flex h-5 items-center rounded-md px-2 text-[10px] font-bold uppercase text-white ${
                            PLATFORM_COLORS[item.channel] || "bg-slate-500"
                          }`}
                        >
                          {PLATFORM_LABEL_KEYS[item.channel]
                            ? t(PLATFORM_LABEL_KEYS[item.channel]!)
                            : enumFallback(item.channel)}
                        </span>
                        <span className="text-[10px] text-slate-400">
                          {item.decided_at ? utcDate(item.decided_at).toLocaleDateString() : ""}
                        </span>
                      </div>
                      <h3 className="truncate text-sm font-semibold text-slate-800">
                        {item.title || t("perf.untitled")}
                      </h3>
                      {hasMetrics && (
                        <div className="mt-2 flex flex-wrap gap-4">
                          {m.score != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <ThumbsUp size={12} /> {m.score}
                            </span>
                          )}
                          {m.like_count != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <ThumbsUp size={12} /> {m.like_count}
                            </span>
                          )}
                          {(m.num_comments != null || m.reply_count != null) && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <MessageCircle size={12} /> {m.num_comments ?? m.reply_count ?? 0}
                            </span>
                          )}
                          {m.retweet_count != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <Repeat2 size={12} /> {m.retweet_count}
                            </span>
                          )}
                          {m.bookmark_count != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <Bookmark size={12} /> {m.bookmark_count}
                            </span>
                          )}
                          {m.quote_count != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <Quote size={12} /> {m.quote_count}
                            </span>
                          )}
                          {m.impression_count != null && (
                            <span className="inline-flex items-center gap-1 text-xs text-slate-600">
                              <Eye size={12} /> {m.impression_count}
                            </span>
                          )}
                        </div>
                      )}
                    </div>
                    <div className="flex items-center gap-1.5">
                      {Boolean(item.publish_result?.url) && (
                        <a
                          href={item.publish_result?.url as string}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                        >
                          <ExternalLink size={14} />
                        </a>
                      )}
                      <button
                        onClick={() => refreshMutation.mutate(item.id)}
                        disabled={refreshMutation.isPending}
                        className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                        title={t("perf.refreshMetrics")}
                      >
                        <RefreshCw
                          size={14}
                          className={refreshMutation.isPending ? "animate-spin" : ""}
                        />
                      </button>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Manual Tracking */}
      {manual.length > 0 && (
        <div>
          <h2 className="mb-4 text-sm font-semibold uppercase tracking-widest text-slate-500">
            {t("perf.manuallyTracked")}
          </h2>
          <div className="space-y-3">
            {manual.map((item) => (
              <div
                key={item.id}
                className="rounded-2xl border border-slate-200/70 bg-white p-4 shadow-sm"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="min-w-0 flex-1">
                    <div className="mb-1 flex items-center gap-2">
                      <span
                        className={`inline-flex h-5 items-center rounded-md px-2 text-[10px] font-bold uppercase text-white ${
                          PLATFORM_COLORS[item.platform] || "bg-slate-500"
                        }`}
                      >
                        {item.platform}
                      </span>
                    </div>
                    <h3 className="truncate text-sm font-semibold text-slate-800">
                      {item.title || item.url}
                    </h3>
                    {item.notes && (
                      <p className="mt-1 text-xs text-slate-500">{item.notes}</p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <a
                      href={item.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-lg p-2 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
                    >
                      <ExternalLink size={14} />
                    </a>
                    <button
                      onClick={() => deleteManual.mutate(item.id)}
                      className="rounded-lg p-2 text-red-400 hover:bg-red-50 hover:text-red-600"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Empty state */}
      {approvals.length === 0 && manual.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50/50 p-12 text-center">
          <Globe className="mx-auto h-12 w-12 text-slate-300" />
          <h3 className="mt-4 text-sm font-semibold text-slate-700">{t("perf.emptyTitle")}</h3>
          <p className="mt-1 text-xs text-slate-500">
            {t("perf.emptyDesc")}
          </p>
        </div>
      )}
    </div>
  );
}
