import { useState } from "react";
import { useParams } from "react-router";
import {
  AlertTriangle,
  Calendar,
  CheckCircle2,
  FileText,
  Globe,
  Loader2,
  PenLine,
  Send,
  ShieldCheck,
  Sparkles,
  Star,
  Wand2,
} from "lucide-react";
import { ProjectHeader } from "../components/project/ProjectHeader";
import { ProjectTabs } from "../components/project/ProjectTabs";
import { BlogGenerateButton } from "../components/project/BlogGenerateButton";
import { useBlogDrafts } from "../hooks/useBlogGen";
import { useProjectSummary } from "../hooks/useProject";
import {
  useGenerateXCalendar,
  useQueueXCalendarItem,
  useXCalendar,
  useXCheck,
} from "../hooks/useXGrowth";
import { LoadingSpinner } from "../components/common/LoadingSpinner";
import { ErrorAlert } from "../components/common/ErrorAlert";
import { useToast } from "../components/common/Toast";
import { useI18n } from "../i18n";
import { isLocale, LOCALE_LABELS } from "../i18n/locale";
import type { MarketingSkillId, XCalendarItem } from "../types";
import type { TranslationKey } from "../i18n";
import { utcDate } from "../utils/time";

const SKILL_LABEL_KEYS: Record<MarketingSkillId, TranslationKey> = {
  content_strategy: "blogGen.skill.content_strategy",
  copywriting: "blogGen.skill.copywriting",
  ai_seo: "blogGen.skill.ai_seo",
  competitor_alternatives: "blogGen.skill.competitor_alternatives",
  programmatic_seo: "blogGen.skill.programmatic_seo",
  directory_submissions: "blogGen.skill.directory_submissions",
};

const DRAFT_STATUS_LABEL_KEYS: Record<string, TranslationKey> = {
  pending: "content.status.pending",
  running: "content.status.running",
  completed: "content.status.completed",
  failed: "content.status.failed",
  draft: "content.status.draft",
  pending_review: "content.status.pendingReview",
  approved: "content.status.approved",
  rejected: "content.status.rejected",
};

const TIER_STYLES: Record<string, string> = {
  S: "bg-amber-100 text-amber-800 ring-1 ring-amber-300",
  A: "bg-emerald-100 text-emerald-800 ring-1 ring-emerald-300",
  B: "bg-slate-100 text-slate-700",
};

function enumFallback(value: string) {
  return value.replace(/_/g, " ");
}

function formatLanguage(value: string) {
  return isLocale(value) ? LOCALE_LABELS[value] : value.toUpperCase();
}

function extractCalendarTweets(item: XCalendarItem): string[] {
  const c = item.content;
  if (Array.isArray(c)) {
    return c.map((line) => String(line));
  }
  if (c && typeof c === "object") {
    if (Array.isArray(c.tweets) && c.tweets.length > 0) {
      return c.tweets.map((line) => String(line));
    }
    if (typeof c.text === "string" && c.text.trim()) {
      return [c.text];
    }
  }
  return [];
}

function ScoreBadge({ score, label }: { score: number; label: string }) {
  const color =
    score >= 80
      ? "text-emerald-700 bg-emerald-50"
      : score >= 60
        ? "text-amber-700 bg-amber-50"
        : "text-rose-700 bg-rose-50";
  return (
    <div className={`rounded-xl px-3 py-2 ${color}`}>
      <p className="text-[10px] font-semibold uppercase tracking-[0.16em] opacity-70">{label}</p>
      <p className="mt-0.5 text-lg font-bold">{score}</p>
    </div>
  );
}

export function ContentPage() {
  const { id } = useParams();
  const projectId = Number(id);
  const { t, locale } = useI18n();
  const toast = useToast();

  const { data: summary, isLoading: summaryLoading, error: summaryError } = useProjectSummary(projectId);
  const { data: drafts, isLoading: draftsLoading } = useBlogDrafts(projectId, locale);

  const [activeTab, setActiveTab] = useState<"blog" | "x">("blog");

  // X Linter state
  const [linterMode, setLinterMode] = useState<"single" | "thread">("single");
  const [linterInput, setLinterInput] = useState("");
  const [hashtagRule, setHashtagRule] = useState("0-1");
  const [autoFix, setAutoFix] = useState(true);
  const xCheckMutation = useXCheck();

  // X Calendar state
  const [calTopic, setCalTopic] = useState("");
  const [calHorizon, setCalHorizon] = useState<number>(7);
  const [calAudience, setCalAudience] = useState("founders");
  const [calGoal, setCalGoal] = useState("audience");
  const [queuingItemId, setQueuingItemId] = useState<number | null>(null);
  const calendarQuery = useXCalendar(projectId, activeTab === "x");
  const generateCalMutation = useGenerateXCalendar(projectId);
  const queueItemMutation = useQueueXCalendarItem(projectId);

  if (summaryLoading) return <LoadingSpinner />;
  if (summaryError) return <ErrorAlert message={summaryError.message} />;
  if (!summary) return <ErrorAlert message={t("common.projectNotFound")} />;

  const { project } = summary;

  const handleRunXCheck = () => {
    const raw = linterInput.trim();
    if (!raw) return;
    if (linterMode === "thread") {
      const blocks = raw
        .split(/\n\s*\n+/)
        .map((b) => b.trim())
        .filter(Boolean);
      xCheckMutation.mutate(
        { tweets: blocks.length ? blocks : [raw], hashtag_rule: hashtagRule, auto_fix: autoFix },
        { onError: (err) => toast.error(err instanceof Error ? err.message : String(err)) },
      );
    } else {
      xCheckMutation.mutate(
        { text: raw, hashtag_rule: hashtagRule, auto_fix: autoFix },
        { onError: (err) => toast.error(err instanceof Error ? err.message : String(err)) },
      );
    }
  };

  const handleApplyFix = () => {
    const res = xCheckMutation.data;
    if (!res) return;
    if (res.fixed_tweets && res.fixed_tweets.length > 0) {
      setLinterInput(res.fixed_tweets.join("\n\n"));
    } else if (res.fixed_text) {
      setLinterInput(res.fixed_text);
    }
  };

  const handleGenerateCalendar = () => {
    generateCalMutation.mutate(
      {
        topic: calTopic.trim(),
        horizon_days: calHorizon,
        audience_archetype: calAudience,
        goal: calGoal,
      },
      { onError: (err) => toast.error(err instanceof Error ? err.message : String(err)) },
    );
  };

  const handleQueueItem = (itemId: number) => {
    setQueuingItemId(itemId);
    queueItemMutation.mutate(itemId, {
      onSuccess: () => {
        toast.success(t("xGrowth.calendar.queuedToast"));
      },
      onError: (err) => toast.error(err instanceof Error ? err.message : String(err)),
      onSettled: () => setQueuingItemId(null),
    });
  };

  const xRes = xCheckMutation.data;
  const calendarItems = calendarQuery.data?.items ?? [];

  return (
    <div>
      <ProjectHeader project={project} summary={summary} />
      <ProjectTabs projectId={projectId} />

      {/* Workspace Mode Switcher */}
      <div className="mb-6 flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => setActiveTab("blog")}
          className={`inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-semibold transition ${
            activeTab === "blog"
              ? "bg-slate-900 text-white shadow-sm"
              : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          }`}
        >
          <FileText size={15} />
          {t("xGrowth.content.tabBlog")}
        </button>
        <button
          type="button"
          onClick={() => setActiveTab("x")}
          className={`inline-flex items-center gap-2 rounded-2xl px-4 py-2 text-sm font-semibold transition ${
            activeTab === "x"
              ? "bg-slate-900 text-white shadow-sm"
              : "border border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
          }`}
        >
          <Calendar size={15} />
          {t("xGrowth.content.tabX")}
        </button>
      </div>

      {activeTab === "blog" ? (
        <div className="space-y-6">
          {/* Generate section */}
          <section className="rounded-3xl border border-slate-200/80 bg-[radial-gradient(circle_at_top,_rgba(16,185,129,0.06),_transparent_40%),linear-gradient(180deg,#ffffff_0%,#f8fafc_100%)] p-6 shadow-sm">
            <div className="flex items-start gap-3">
              <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
                <PenLine size={18} />
              </div>
              <div className="flex-1">
                <h2 className="text-lg font-semibold tracking-tight text-slate-950">
                  {t("blogGen.title")}
                </h2>
                <p className="mt-1 text-sm text-slate-500">
                  {t("agents.contentWhy")}
                </p>
                <div className="mt-4">
                  <BlogGenerateButton projectId={projectId} />
                </div>
              </div>
            </div>
          </section>

          {/* Drafts list */}
          <section className="rounded-3xl border border-slate-200/80 bg-white/90 p-6 shadow-sm">
            <div className="mb-4">
              <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-slate-400">
                {t("content.draftsTitle")}
              </p>
              <p className="mt-1 text-sm text-slate-600">{t("content.draftsSubtitle")}</p>
            </div>

            {draftsLoading ? (
              <div className="py-8 text-center text-sm text-slate-400">{t("common.noData")}</div>
            ) : !drafts?.length ? (
              <div className="rounded-2xl border border-dashed border-slate-200 py-10 text-center">
                <FileText size={32} className="mx-auto text-slate-300" />
                <p className="mt-3 text-sm text-slate-400">{t("content.noDrafts")}</p>
              </div>
            ) : (
              <div className="space-y-3">
                {drafts.map((draft) => (
                  <article
                    key={draft.id}
                    className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-sm transition-colors hover:bg-slate-50/50"
                  >
                    <div className="flex items-start justify-between gap-3">
                      <div className="min-w-0 flex-1">
                        <div className="flex items-center gap-2">
                          <h3 className="text-sm font-semibold text-slate-900 truncate">
                            {draft.title || t("content.untitled")}
                          </h3>
                          <span className="shrink-0 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500 uppercase">
                            {t(`blogGen.style.${draft.style}` as TranslationKey)}
                          </span>
                          {draft.meta?.marketing_skill?.id && (
                            <span className="shrink-0 rounded-md bg-emerald-50 px-2 py-0.5 text-[10px] font-medium text-emerald-700">
                              {t(SKILL_LABEL_KEYS[draft.meta.marketing_skill.id])}
                            </span>
                          )}
                          <span className="shrink-0 flex items-center gap-1 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-500 uppercase">
                            <Globe size={10} />
                            {formatLanguage(draft.language)}
                          </span>
                        </div>
                        <p className="mt-1 text-xs text-slate-400">
                          {utcDate(draft.created_at).toLocaleDateString()} &middot; {DRAFT_STATUS_LABEL_KEYS[draft.status] ? t(DRAFT_STATUS_LABEL_KEYS[draft.status]!) : enumFallback(draft.status)}
                          {draft.paired_draft_id && ` \u00b7 ${t("content.bilingual")}`}
                        </p>
                        {draft.content_preview && (
                          <p className="mt-2 text-xs leading-5 text-slate-500 line-clamp-2">
                            {draft.content_preview}
                          </p>
                        )}
                      </div>

                      {draft.quality_scores?.overall != null && (
                        <div className="shrink-0 flex items-center gap-1 rounded-xl bg-slate-50 px-2.5 py-1.5">
                          <Star size={12} className="text-amber-500" />
                          <span className="text-sm font-bold text-slate-800">
                            {draft.quality_scores.overall}
                          </span>
                        </div>
                      )}
                    </div>

                    {draft.quality_scores?.seo != null && (
                      <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-5">
                        <ScoreBadge score={draft.quality_scores.seo} label={t("blogGen.scores.seo")} />
                        <ScoreBadge score={draft.quality_scores.readability} label={t("blogGen.scores.readability")} />
                        <ScoreBadge score={draft.quality_scores.keyword_coverage} label={t("blogGen.scores.keywords")} />
                        <ScoreBadge score={draft.quality_scores.structure} label={t("blogGen.scores.structure")} />
                        {typeof draft.quality_scores.framework === "number" && (
                          <ScoreBadge score={draft.quality_scores.framework} label={t("blogGen.scores.framework")} />
                        )}
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      ) : (
        <div className="space-y-6">
          {/* X Post & Thread Linter */}
          <section className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div className="flex items-start gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-sky-50 text-sky-600">
                  <ShieldCheck size={18} />
                </div>
                <div>
                  <h2 className="text-base font-semibold text-slate-900">
                    {t("xGrowth.linter.title")}
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {t("xGrowth.linter.subtitle")}
                  </p>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setLinterMode("single")}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    linterMode === "single"
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {t("xGrowth.linter.modeSingle")}
                </button>
                <button
                  type="button"
                  onClick={() => setLinterMode("thread")}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    linterMode === "thread"
                      ? "bg-slate-900 text-white"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {t("xGrowth.linter.modeThread")}
                </button>
              </div>
            </div>

            <div className="mt-4 space-y-3">
              <textarea
                rows={linterMode === "thread" ? 6 : 4}
                value={linterInput}
                onChange={(e) => setLinterInput(e.target.value)}
                placeholder={
                  linterMode === "thread"
                    ? t("xGrowth.linter.placeholderThread")
                    : t("xGrowth.linter.placeholderSingle")
                }
                className="w-full rounded-2xl border border-slate-200 p-3.5 text-sm text-slate-800 placeholder:text-slate-400 focus:border-sky-400 focus:outline-none"
              />

              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap items-center gap-4">
                  <label className="flex items-center gap-2 text-xs text-slate-600">
                    <span>{t("xGrowth.linter.hashtagRule")}:</span>
                    <select
                      value={hashtagRule}
                      onChange={(e) => setHashtagRule(e.target.value)}
                      className="rounded-lg border border-slate-200 bg-white px-2 py-1 text-xs"
                    >
                      <option value="0">0</option>
                      <option value="0-1">0-1</option>
                      <option value="0-2">0-2</option>
                    </select>
                  </label>
                  <label className="inline-flex items-center gap-2 text-xs text-slate-600">
                    <input
                      type="checkbox"
                      checked={autoFix}
                      onChange={(e) => setAutoFix(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    {t("xGrowth.linter.autoFix")}
                  </label>
                </div>

                <button
                  type="button"
                  onClick={handleRunXCheck}
                  disabled={!linterInput.trim() || xCheckMutation.isPending}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-slate-800 disabled:opacity-50"
                >
                  {xCheckMutation.isPending ? (
                    <Loader2 size={13} className="animate-spin" />
                  ) : (
                    <Wand2 size={13} />
                  )}
                  {xCheckMutation.isPending
                    ? t("xGrowth.linter.checking")
                    : t("xGrowth.linter.checkBtn")}
                </button>
              </div>

              {xRes && (
                <div
                  className={`rounded-2xl border p-4 ${
                    xRes.ok
                      ? "border-emerald-200 bg-emerald-50/50"
                      : "border-rose-200 bg-rose-50/50"
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {xRes.ok ? (
                        <CheckCircle2 size={16} className="text-emerald-600" />
                      ) : (
                        <AlertTriangle size={16} className="text-rose-600" />
                      )}
                      <span className="text-sm font-semibold text-slate-900">
                        {xRes.ok ? t("xGrowth.linter.passed") : t("xGrowth.linter.failed")}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 text-xs">
                      <span className="rounded-full bg-white px-2.5 py-0.5 font-mono font-semibold text-slate-700">
                        {t("xGrowth.linter.weighted", {
                          len: xRes.weighted_length,
                          limit: xRes.limit,
                        })}
                      </span>
                      <span className="rounded-full bg-white px-2.5 py-0.5 text-slate-600">
                        {t("xGrowth.linter.postsCount", { count: xRes.post_count })}
                      </span>
                    </div>
                  </div>

                  {xRes.errors.length > 0 && (
                    <div className="mt-3 space-y-1">
                      <p className="text-xs font-semibold text-rose-700">
                        {t("xGrowth.linter.errors")}
                      </p>
                      <ul className="list-disc space-y-0.5 pl-4 text-xs text-rose-700">
                        {xRes.errors.map((err, i) => (
                          <li key={i}>{err}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {xRes.warnings.length > 0 && (
                    <div className="mt-3 space-y-1">
                      <p className="text-xs font-semibold text-amber-800">
                        {t("xGrowth.linter.warnings")}
                      </p>
                      <ul className="list-disc space-y-0.5 pl-4 text-xs text-amber-700">
                        {xRes.warnings.map((w, i) => (
                          <li key={i}>{w}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  {xRes.slop_hits.length > 0 && (
                    <p className="mt-2 text-xs text-rose-700">
                      {t("xGrowth.linter.slopHits", { items: xRes.slop_hits.join(", ") })}
                    </p>
                  )}

                  {xRes.bait_hits.length > 0 && (
                    <p className="mt-1 text-xs text-rose-700">
                      {t("xGrowth.linter.baitHits", { items: xRes.bait_hits.join(", ") })}
                    </p>
                  )}

                  {(xRes.fixed_text || xRes.fixed_tweets?.length) && (
                    <div className="mt-3 rounded-xl border border-slate-200 bg-white p-3">
                      <div className="mb-1.5 flex items-center justify-between">
                        <span className="text-xs font-semibold text-slate-700">
                          {t("xGrowth.linter.fixedPreview")}
                        </span>
                        <button
                          type="button"
                          onClick={handleApplyFix}
                          className="rounded-lg bg-slate-900 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-slate-800"
                        >
                          {t("xGrowth.linter.applyFix")}
                        </button>
                      </div>
                      <pre className="whitespace-pre-wrap font-sans text-xs text-slate-700">
                        {xRes.fixed_tweets ? xRes.fixed_tweets.join("\n\n") : xRes.fixed_text}
                      </pre>
                    </div>
                  )}
                </div>
              )}
            </div>
          </section>

          {/* 7-14 Day X Content Calendar */}
          <section className="rounded-3xl border border-slate-200/80 bg-white p-6 shadow-sm">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                <Calendar size={18} />
              </div>
              <div className="flex-1">
                <h2 className="text-base font-semibold text-slate-900">
                  {t("xGrowth.calendar.title")}
                </h2>
                <p className="mt-0.5 text-xs text-slate-500">
                  {t("xGrowth.calendar.subtitle")}
                </p>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2">
              <input
                type="text"
                value={calTopic}
                onChange={(e) => setCalTopic(e.target.value)}
                placeholder={t("xGrowth.calendar.topicPlaceholder")}
                className="min-w-[200px] flex-1 rounded-xl border border-slate-200 px-3 py-2 text-sm text-slate-800 placeholder:text-slate-400"
              />
              <select
                value={calHorizon}
                onChange={(e) => setCalHorizon(Number(e.target.value))}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
              >
                <option value={7}>{t("xGrowth.calendar.horizon7")}</option>
                <option value={10}>{t("xGrowth.calendar.horizon10")}</option>
                <option value={14}>{t("xGrowth.calendar.horizon14")}</option>
              </select>
              <select
                value={calAudience}
                onChange={(e) => setCalAudience(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
              >
                <option value="founders">{t("xGrowth.calendar.audienceFounders")}</option>
                <option value="developers">{t("xGrowth.calendar.audienceDevelopers")}</option>
                <option value="ml_researchers">{t("xGrowth.calendar.audienceResearchers")}</option>
                <option value="designers">{t("xGrowth.calendar.audienceDesigners")}</option>
              </select>
              <select
                value={calGoal}
                onChange={(e) => setCalGoal(e.target.value)}
                className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700"
              >
                <option value="audience">{t("xGrowth.calendar.goalAudience")}</option>
                <option value="leads">{t("xGrowth.calendar.goalLeads")}</option>
                <option value="authority">{t("xGrowth.calendar.goalAuthority")}</option>
              </select>
              <button
                type="button"
                onClick={handleGenerateCalendar}
                disabled={generateCalMutation.isPending}
                className="inline-flex items-center gap-1.5 rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:opacity-60"
              >
                {generateCalMutation.isPending ? (
                  <Loader2 size={14} className="animate-spin" />
                ) : (
                  <Sparkles size={14} />
                )}
                {generateCalMutation.isPending
                  ? t("xGrowth.calendar.generating")
                  : t("xGrowth.calendar.generateBtn")}
              </button>
            </div>

            {calendarQuery.isLoading ? (
              <div className="py-8 text-center text-sm text-slate-400">{t("common.noData")}</div>
            ) : calendarItems.length === 0 ? (
              <div className="mt-5 rounded-2xl border border-dashed border-slate-200 py-10 text-center">
                <Calendar size={30} className="mx-auto text-slate-300" />
                <p className="mt-3 text-sm text-slate-400">{t("xGrowth.calendar.empty")}</p>
              </div>
            ) : (
              <div className="mt-5 space-y-3">
                {calendarItems.map((item) => {
                  const tweets = extractCalendarTweets(item);
                  const isQueued = item.status === "queued" && item.approval_id != null;
                  const isQueuing = queuingItemId === item.id;
                  return (
                    <article
                      key={item.id}
                      className="rounded-2xl border border-slate-200/80 bg-slate-50/40 p-4"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-full bg-slate-900 px-2.5 py-0.5 text-xs font-semibold text-white">
                            {t("xGrowth.calendar.dayLabel", { day: item.day_index })}
                          </span>
                          <span
                            className={`rounded-full px-2.5 py-0.5 text-xs font-bold ${
                              TIER_STYLES[item.tier] ?? "bg-slate-100 text-slate-700"
                            }`}
                          >
                            {t("xGrowth.calendar.tier", { tier: item.tier })}
                          </span>
                          <span className="rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-medium text-sky-700">
                            {item.post_format} · {item.post_type}
                          </span>
                          <span className="rounded-full bg-white px-2.5 py-0.5 text-xs text-slate-600 ring-1 ring-slate-200">
                            {t("xGrowth.calendar.hook")}: {item.hook_id}
                          </span>
                        </div>

                        <div className="flex items-center gap-2">
                          <span className="text-xs text-slate-400">
                            {t("xGrowth.calendar.scheduledAt")}:{" "}
                            {item.scheduled_at ? utcDate(item.scheduled_at).toLocaleString() : "-"}
                          </span>
                          {isQueued ? (
                            <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-700">
                              <CheckCircle2 size={12} />
                              {t("xGrowth.calendar.queued", { id: item.approval_id! })}
                            </span>
                          ) : (
                            <button
                              type="button"
                              onClick={() => handleQueueItem(item.id)}
                              disabled={isQueuing}
                              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-60"
                            >
                              {isQueuing ? (
                                <Loader2 size={12} className="animate-spin" />
                              ) : (
                                <Send size={12} />
                              )}
                              {isQueuing
                                ? t("xGrowth.calendar.queuing")
                                : t("xGrowth.calendar.queueBtn")}
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="mt-3 space-y-2 rounded-xl border border-slate-200/80 bg-white p-3">
                        {tweets.map((tweet, idx) => (
                          <p
                            key={idx}
                            className="whitespace-pre-wrap text-sm leading-6 text-slate-800"
                          >
                            {tweet}
                          </p>
                        ))}
                      </div>

                      <div className="mt-3 grid gap-2 text-xs text-slate-600 sm:grid-cols-2 lg:grid-cols-4">
                        {item.lever ? (
                          <div className="rounded-lg bg-white px-2.5 py-1.5 ring-1 ring-slate-200/70">
                            <span className="font-semibold text-slate-500">
                              {t("xGrowth.calendar.lever")}:{" "}
                            </span>
                            {item.lever}
                          </div>
                        ) : null}
                        {item.end_cta ? (
                          <div className="rounded-lg bg-white px-2.5 py-1.5 ring-1 ring-slate-200/70">
                            <span className="font-semibold text-slate-500">
                              {t("xGrowth.calendar.endCta")}:{" "}
                            </span>
                            {item.end_cta}
                          </div>
                        ) : null}
                        {item.visual_spec ? (
                          <div className="rounded-lg bg-white px-2.5 py-1.5 ring-1 ring-slate-200/70">
                            <span className="font-semibold text-slate-500">
                              {t("xGrowth.calendar.visualSpec")}:{" "}
                            </span>
                            {item.visual_spec}
                          </div>
                        ) : null}
                        {item.reply_link ? (
                          <div className="truncate rounded-lg bg-white px-2.5 py-1.5 ring-1 ring-slate-200/70">
                            <span className="font-semibold text-slate-500">
                              {t("xGrowth.calendar.replyLink")}:{" "}
                            </span>
                            {item.reply_link}
                          </div>
                        ) : null}
                      </div>
                    </article>
                  );
                })}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
