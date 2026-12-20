import { useState } from "react";
import { Link } from "react-router";
import { ArrowUpRight, Gauge, Info, MessageSquare, Search, Sparkles, type LucideIcon } from "lucide-react";
import type { LatestScans, MonitoringSummary, ProjectSummary } from "../../types";
import { useGeoChart } from "../../hooks/useGeoData";
import { useSeoChart } from "../../hooks/useSeoData";
import { useI18n } from "../../i18n";
import {
  ScoreExplanationDrawer,
  type ScoreExplanationKind,
} from "./ScoreExplanationDrawer";

const TONES = {
  green: {
    card: "border-emerald-200/90 bg-emerald-50/45 hover:border-emerald-300 hover:bg-emerald-50/75",
    icon: "bg-emerald-100 text-emerald-700",
    subtext: "text-emerald-800/80",
  },
  blue: {
    card: "border-sky-200/90 bg-sky-50/45 hover:border-sky-300 hover:bg-sky-50/75",
    icon: "bg-sky-100 text-sky-700",
    subtext: "text-sky-800/80",
  },
  purple: {
    card: "border-indigo-200/90 bg-indigo-50/45 hover:border-indigo-300 hover:bg-indigo-50/75",
    icon: "bg-indigo-100 text-indigo-700",
    subtext: "text-indigo-800/80",
  },
  amber: {
    card: "border-amber-200/90 bg-amber-50/45 hover:border-amber-300 hover:bg-amber-50/75",
    icon: "bg-amber-100 text-amber-700",
    subtext: "text-amber-900/80",
  },
  gray: {
    card: "border-slate-200/85 bg-slate-50/70 hover:border-slate-300 hover:bg-white",
    icon: "bg-slate-200/70 text-slate-600",
    subtext: "text-slate-600",
  },
};

function normalizePercent(value: number | null | undefined): number | null {
  if (value == null) return null;
  return Math.round(value <= 1 ? value * 100 : value);
}

function getPointDelta(current: number | null, previous: number | null): number | null {
  if (current == null || previous == null) return null;
  return current - previous;
}

function signed(value: number): string {
  if (value > 0) return `+${value}`;
  return String(value);
}

function KpiDrillCard({
  label,
  value,
  tone,
  subtext,
  icon: Icon,
  to,
  badge,
  onExplain,
  explainLabel,
}: {
  label: string;
  value: string;
  tone: keyof typeof TONES;
  subtext: string;
  icon: LucideIcon;
  to?: string;
  badge?: string;
  onExplain?: () => void;
  explainLabel?: string;
}) {
  const palette = TONES[tone];

  const body = (
    <div className="flex h-full flex-col justify-between">
      <div>
        <div className="flex items-center gap-2 pr-7">
          <span className={`inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-lg ${palette.icon}`}>
            <Icon size={14} />
          </span>
          {badge && (
            <span className="rounded bg-slate-900 px-1.5 py-0.5 text-[9px] font-bold tracking-wider text-white">
              {badge}
            </span>
          )}
        </div>

        <p className="mt-2.5 text-xs font-semibold tracking-wide text-slate-600">
          {label}
        </p>

        <p className="mt-1 text-2xl font-semibold tracking-tight text-slate-950 tabular-nums">
          {value}
        </p>
      </div>

      <div className="mt-2 flex items-end justify-between gap-1.5">
        <p className={`min-w-0 break-words text-[11.5px] leading-4 font-medium ${palette.subtext}`}>
          {subtext}
        </p>
        {to && (
          <ArrowUpRight
            size={14}
            className="shrink-0 text-slate-400 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-slate-900"
          />
        )}
      </div>
    </div>
  );

  return (
    <div className="relative min-w-0">
      {to ? (
        <Link
          to={to}
          className={`group block h-full rounded-2xl border p-3.5 transition-all duration-150 hover:shadow-sm ${palette.card}`}
        >
          {body}
        </Link>
      ) : (
        <article className={`h-full rounded-2xl border p-3.5 ${palette.card}`}>
          {body}
        </article>
      )}

      {onExplain ? (
        <button
          type="button"
          title={explainLabel}
          aria-label={explainLabel}
          onClick={onExplain}
          className="absolute right-3 top-3 inline-flex h-6 w-6 items-center justify-center rounded-full border border-slate-300/60 bg-white/85 text-slate-500 transition hover:border-slate-400 hover:bg-white hover:text-slate-900"
        >
          <Info size={13} />
        </button>
      ) : null}
    </div>
  );
}

export function ScorePanel({
  latest,
  previous,
  projectId,
  keywordCount,
}: {
  latest: LatestScans;
  previous?: ProjectSummary["previous"];
  latestMonitoring?: MonitoringSummary | null;
  projectId?: number;
  keywordCount?: number;
  compact?: boolean;
}) {
  const { t } = useI18n();
  const [selectedKind, setSelectedKind] = useState<ScoreExplanationKind | null>(null);
  const hasProjectId = projectId != null && Number.isFinite(projectId);
  const { data: seoChart } = useSeoChart(projectId ?? 0, hasProjectId);
  const { data: geoChart } = useGeoChart(projectId ?? 0, hasProjectId);

  const geoScore = latest.geo?.score ?? null;
  const previousGeoScore = previous?.geo?.score ?? null;
  const geoDelta = getPointDelta(geoScore, previousGeoScore);

  const seoScore = normalizePercent(latest.seo?.score);
  const previousSeoScore = normalizePercent(previous?.seo?.score);
  const seoDelta = getPointDelta(seoScore, previousSeoScore);

  const serpList = latest.serp ?? [];
  const trackedKeywords = Math.max(serpList.length, keywordCount ?? 0);
  const top10Count = serpList.filter((s) => s.position != null && s.position <= 10).length;
  const rankedCount = serpList.filter((s) => s.position != null).length;

  const communityHits = latest.community?.total_hits ?? null;

  const deltaText = (delta: number | null, fallback: string) =>
    delta != null ? t("score.vsPrevious", { value: signed(delta) }) : fallback;

  const explainLabel = t("score.explain");
  const base = hasProjectId ? `/projects/${projectId}` : undefined;

  return (
    <>
      <div className="grid grid-cols-2 gap-3 xl:grid-cols-4">
        {/* 1. GEO AI Visibility FIRST */}
        <KpiDrillCard
          label={t("score.geoScore")}
          badge="AI"
          icon={Sparkles}
          value={geoScore != null ? `${Math.round(geoScore)}/100` : "—"}
          tone={geoScore != null && geoScore >= 60 ? "green" : geoScore != null ? "amber" : "gray"}
          subtext={
            geoScore != null
              ? deltaText(geoDelta, t("score.geoFormulaShort"))
              : t("score.geoEmptyCta")
          }
          to={base ? `${base}/geo` : undefined}
          onExplain={() => setSelectedKind("geo")}
          explainLabel={explainLabel}
        />

        {/* 2. SEO Technical Score */}
        <KpiDrillCard
          label={t("score.seoScore")}
          icon={Gauge}
          value={seoScore != null ? `${seoScore}%` : "—"}
          tone={seoScore != null && seoScore >= 80 ? "green" : seoScore != null ? "amber" : "gray"}
          subtext={
            seoScore != null
              ? deltaText(seoDelta, t("score.seoFormulaShort"))
              : t("score.seoEmptyCta")
          }
          to={base ? `${base}/seo` : undefined}
          onExplain={() => setSelectedKind("seo")}
          explainLabel={explainLabel}
        />

        {/* 3. SERP Keywords */}
        <KpiDrillCard
          label={t("score.serpKeywords")}
          icon={Search}
          value={
            trackedKeywords > 0
              ? rankedCount > 0
                ? `${top10Count}/${trackedKeywords}`
                : String(trackedKeywords)
              : "—"
          }
          tone={top10Count > 0 ? "purple" : trackedKeywords > 0 ? "blue" : "gray"}
          subtext={
            trackedKeywords > 0
              ? rankedCount > 0
                ? t("score.serpTop10Detail", { top10: top10Count, total: trackedKeywords })
                : t("score.serpTrackedOnly", { count: trackedKeywords })
              : t("score.serpEmptyCta")
          }
          to={base ? `${base}/serp` : undefined}
        />

        {/* 4. Community Citation Hits */}
        <KpiDrillCard
          label={t("score.communityHits")}
          icon={MessageSquare}
          value={communityHits != null ? String(communityHits) : "—"}
          tone={communityHits != null && communityHits > 0 ? "blue" : "gray"}
          subtext={
            communityHits != null && communityHits > 0
              ? t("score.communityHitsDetail")
              : t("score.communityEmptyCta")
          }
          to={base ? `${base}/community` : undefined}
        />
      </div>

      <ScoreExplanationDrawer
        open={selectedKind != null}
        kind={selectedKind}
        latest={latest}
        previous={previous}
        seoChart={seoChart}
        geoChart={geoChart}
        onClose={() => setSelectedKind(null)}
      />
    </>
  );
}
