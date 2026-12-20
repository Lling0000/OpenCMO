import { useState } from "react";
import { Link, useParams } from "react-router";
import { useProjectSummary } from "../hooks/useProject";
import { useSerpLatest, useSerpChart } from "../hooks/useSerpData";
import { useKeywords, useAddKeyword, useDeleteKeyword } from "../hooks/useKeywords";
import { useToast } from "../components/common/Toast";
import { ProjectSubpageSkeleton } from "../components/common/Skeleton";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { KpiCard } from "../components/common/KpiCard";
import { ChartCard } from "../components/common/ChartCard";
import { AddKeywordForm } from "../components/keywords/AddKeywordForm";
import { SerpRankingChart } from "../components/charts/SerpRankingChart";
import { SerpDistributionBar } from "../components/charts/SerpDistributionBar";
import { useI18n } from "../i18n";
import { ActionTip } from "../components/common/ActionTip";
import { Flame, Hash, Sparkles, Target, Trash2, TrendingUp, Trophy } from "lucide-react";
import type { TrackedKeyword, SerpSnapshot } from "../types";

type RankBucketFilter = "all" | "top3" | "strike" | "outside";

function positionBucket(pos: number | null): { border: string; bg: string; badge: string } {
  if (pos == null) return { border: "border-l-zinc-300", bg: "", badge: "bg-zinc-100 text-zinc-500" };
  if (pos <= 3) return { border: "border-l-emerald-500", bg: "bg-emerald-50/30", badge: "bg-emerald-100 text-emerald-700" };
  if (pos <= 10) return { border: "border-l-sky-500", bg: "", badge: "bg-sky-100 text-sky-700" };
  if (pos <= 20) return { border: "border-l-amber-500", bg: "bg-amber-50/20", badge: "bg-amber-100 text-amber-700" };
  return { border: "border-l-rose-500", bg: "", badge: "bg-rose-100 text-rose-700" };
}

function EnhancedKeywordList({
  projectId,
  keywords,
  serpData,
  bucketFilter,
  onDelete,
}: {
  projectId: number;
  keywords: TrackedKeyword[];
  serpData: SerpSnapshot[];
  bucketFilter: RankBucketFilter;
  onDelete: (id: number) => void;
}) {
  const serpMap = Object.fromEntries(serpData.map((s) => [s.keyword, s]));
  const { locale, t } = useI18n();

  if (!keywords.length) {
    return <p className="py-3 text-sm text-gray-500">{t("keywords.noKeywords")}</p>;
  }

  // Sort: ranked first (ascending), then unranked
  const sorted = [...keywords].sort((a, b) => {
    const pa = serpMap[a.keyword]?.position ?? Infinity;
    const pb = serpMap[b.keyword]?.position ?? Infinity;
    return pa - pb;
  });

  const filtered = sorted.filter((kw) => {
    const pos = serpMap[kw.keyword]?.position ?? null;
    if (bucketFilter === "all") return true;
    if (bucketFilter === "top3") return pos != null && pos <= 3;
    if (bucketFilter === "strike") return pos != null && pos >= 4 && pos <= 20;
    return pos == null || pos > 20;
  });

  if (!filtered.length) {
    return <p className="py-4 text-sm text-slate-500">{t("serp.emptyBucket")}</p>;
  }

  return (
    <div className="mt-3 space-y-1">
      {filtered.map((kw) => {
        const serp = serpMap[kw.keyword];
        const bucket = positionBucket(serp?.position ?? null);
        const geoPrompt =
          locale === "zh"
            ? `2026 年在“${kw.keyword}”领域最值得推荐的工具和方案有哪些？请对比优缺点。`
            : `What are the best tools and platforms for "${kw.keyword}" in 2026? Compare the top options.`;

        return (
          <div
            key={kw.id}
            className={`flex flex-wrap items-center justify-between gap-2 border-l-4 ${bucket.border} ${bucket.bg} rounded-r-xl px-4 py-2.5 transition-colors hover:bg-zinc-50`}
          >
            <div className="min-w-0 flex-1">
              <span className="text-sm font-medium text-zinc-800">{kw.keyword}</span>
            </div>
            <div className="flex items-center gap-2.5">
              {serp?.position ? (
                <span className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${bucket.badge}`}>
                  #{serp.position}
                </span>
              ) : serp?.error ? (
                <span className="text-xs text-rose-500">{t("common.error")}</span>
              ) : (
                <span className="text-xs text-zinc-400">—</span>
              )}
              <Link
                to={`/projects/${projectId}/geo?prompt=${encodeURIComponent(geoPrompt)}`}
                className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50/80 px-2.5 py-1 text-[11px] font-semibold text-emerald-700 transition hover:bg-emerald-600 hover:text-white"
              >
                <Sparkles size={11} />
                {t("serp.testInGeo")}
              </Link>
              <span className="hidden text-xs text-zinc-400 sm:inline">
                {serp?.checked_at?.slice(0, 10) ?? ""}
              </span>
              <button
                type="button"
                aria-label={`Delete ${kw.keyword}`}
                onClick={() => onDelete(kw.id)}
                className="rounded p-1 text-zinc-400 hover:bg-red-50 hover:text-red-500"
              >
                <Trash2 size={14} />
              </button>
            </div>
          </div>
        );
      })}
    </div>
  );
}

export function SerpPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { data: summary, isLoading } = useProjectSummary(projectId);
  const { data: serpLatest } = useSerpLatest(projectId);
  const { data: serpChart } = useSerpChart(projectId);
  const { data: keywords } = useKeywords(projectId);
  const addKeyword = useAddKeyword(projectId);
  const deleteKeyword = useDeleteKeyword(projectId);
  const { t } = useI18n();
  const toast = useToast();
  const [bucketFilter, setBucketFilter] = useState<RankBucketFilter>("all");

  if (isLoading) return <ProjectSubpageSkeleton />;
  if (!summary) return <ErrorAlert message={t("common.projectNotFound")} />;

  const ranked = (serpLatest ?? []).filter((s) => s.position != null);
  const avgPos = ranked.length
    ? ranked.reduce((sum, s) => sum + s.position!, 0) / ranked.length
    : null;
  const top3 = ranked.filter((s) => s.position! <= 3).length;
  const top10 = ranked.filter((s) => s.position! <= 10).length;
  const strikeZoneCount = ranked.filter((s) => s.position! >= 4 && s.position! <= 20).length;
  const outsideCount = Math.max(0, (keywords?.length ?? 0) - top3 - strikeZoneCount);

  const filterPills: Array<{ key: RankBucketFilter; label: string; count: number }> = [
    { key: "all", label: t("serp.filterAll"), count: keywords?.length ?? 0 },
    { key: "top3", label: t("serp.filterTop3"), count: top3 },
    { key: "strike", label: t("serp.filterStrike"), count: strikeZoneCount },
    { key: "outside", label: t("serp.filterUnranked"), count: outsideCount },
  ];

  return (
    <div className="animate-in fade-in slide-in-from-bottom-4 duration-500">
      <ProjectHeader project={summary.project} summary={summary} />
      <ProjectTabs projectId={projectId} />
      <div className="space-y-6">
        {/* Strike Zone Callout Banner */}
        <section className="flex flex-col gap-4 rounded-2xl border border-amber-200/80 bg-gradient-to-r from-amber-50/90 via-white to-emerald-50/60 p-5 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-start gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
              <Flame size={19} />
            </div>
            <div>
              <h2 className="text-sm font-semibold text-slate-950">{t("serp.strikeZoneTitle")}</h2>
              <p className="mt-1 max-w-2xl text-xs leading-5 text-slate-600">{t("serp.strikeZoneDesc")}</p>
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-3">
            <span className="rounded-2xl border border-amber-200 bg-white px-4 py-2 font-display text-2xl font-bold text-amber-700 tabular-nums">
              {strikeZoneCount}
            </span>
          </div>
        </section>

        {/* KPI Cards */}
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 lg:grid-cols-4">
          <KpiCard
            icon={Hash}
            label={t("serp.trackedKeywords")}
            value={keywords?.length ?? 0}
            accentBg="bg-indigo-50"
            accentText="text-indigo-600"
          />
          <KpiCard
            icon={Target}
            label={t("serp.avgPosition")}
            value={avgPos != null ? avgPos.toFixed(1) : null}
            status={avgPos != null ? (avgPos <= 3 ? "good" : avgPos <= 10 ? "warning" : "poor") : undefined}
            accentBg="bg-indigo-50"
            accentText="text-indigo-600"
          />
          <KpiCard
            icon={Trophy}
            label={t("serp.inTop3")}
            value={top3}
            accentBg="bg-emerald-50"
            accentText="text-emerald-600"
          />
          <KpiCard
            icon={TrendingUp}
            label={t("serp.inTop10")}
            value={top10}
            accentBg="bg-indigo-50"
            accentText="text-indigo-600"
          />
        </div>

        {/* Position Distribution */}
        {ranked.length > 0 && (
          <ChartCard title={t("serp.positionDistribution")} accentBorder="border-l-indigo-500">
            <SerpDistributionBar data={serpLatest ?? []} />
          </ChartCard>
        )}

        {/* Keyword Management + Bucket Filters + 1-click GEO Handoff */}
        <ChartCard title={t("serp.trackedKeywords")} accentBorder="border-l-indigo-500">
          <div className="mb-4 flex flex-wrap gap-1.5">
            {filterPills.map((pill) => (
              <button
                key={pill.key}
                type="button"
                onClick={() => setBucketFilter(pill.key)}
                className={`inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-semibold transition-all ${
                  bucketFilter === pill.key
                    ? "bg-slate-950 text-white shadow-xs"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200/80 hover:text-slate-900"
                }`}
              >
                <span>{pill.label}</span>
                <span
                  className={`rounded-md px-1.5 py-0.5 text-[10px] tabular-nums ${
                    bucketFilter === pill.key ? "bg-white/15 text-white" : "bg-white text-slate-500"
                  }`}
                >
                  {pill.count}
                </span>
              </button>
            ))}
          </div>

          <AddKeywordForm
            onAdd={(kw) =>
              addKeyword.mutate(kw, {
                onSuccess: () => toast.success(t("toast.keywordAdded")),
                onError: (err) => toast.error(err instanceof Error ? err.message : String(err)),
              })
            }
            isLoading={addKeyword.isPending}
          />
          <EnhancedKeywordList
            projectId={projectId}
            keywords={keywords ?? []}
            serpData={serpLatest ?? []}
            bucketFilter={bucketFilter}
            onDelete={(kwId) =>
              deleteKeyword.mutate(kwId, {
                onSuccess: () => toast.info(t("toast.keywordRemoved")),
                onError: (err) => toast.error(err instanceof Error ? err.message : String(err)),
              })
            }
          />
        </ChartCard>

        {/* Ranking History */}
        {serpChart?.labels?.length ? (
          <ChartCard title={t("serp.rankingHistory")} subtitle="Top 5 keywords shown" accentBorder="border-l-indigo-500">
            <SerpRankingChart data={serpChart} />
          </ChartCard>
        ) : null}

        {/* Action Tips */}
        {!keywords?.length ? (
          <ActionTip title={t("actionTip.serpNoKeywords")} severity="warning" />
        ) : avgPos != null && avgPos > 20 ? (
          <ActionTip title={t("actionTip.serpPoor")} severity="danger" />
        ) : top3 > 0 ? (
          <ActionTip title={t("actionTip.serpGood", { count: top3 })} severity="success" />
        ) : null}
      </div>
    </div>
  );
}
