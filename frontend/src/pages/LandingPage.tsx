import { useState, type FormEvent } from "react";
import {
  Activity,
  ArrowRight,
  BarChart3,
  CheckCircle2,
  ExternalLink,
  FileSearch,
  Github,
  Globe,
  Layers,
  Lock,
  MessageSquareText,
  Search,
  ShieldCheck,
  Sparkles,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { Link, useNavigate } from "react-router";
import { SiteFooter } from "../components/layout/SiteFooter";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SectionReveal } from "../components/marketing/SectionReveal";
import { BuiltInOpen } from "../components/marketing/BuiltInOpen";
import { useAuth } from "../components/auth/useAuth";
import {
  PUBLIC_HOME_NAV,
  getContactPath,
  getSampleAuditPath,
} from "../content/marketing";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import { useI18n } from "../i18n";
import { normalizeWebsiteUrl } from "../utils/url";

const GITHUB_REPO_URL = "https://github.com/Lling0000/OpenCMO";
const CONTACT_EMAIL = "867762462f@gmail.com";

const SIGNAL_LANES: Array<{
  key: "landing.boardStream1" | "landing.boardStream2" | "landing.boardStream3";
  icon: LucideIcon;
  accent: string;
}> = [
  {
    key: "landing.boardStream1",
    icon: Lock,
    accent: "bg-[#c96f45]/15 text-[#e49b76]",
  },
  {
    key: "landing.boardStream2",
    icon: Zap,
    accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
  },
  {
    key: "landing.boardStream3",
    icon: ShieldCheck,
    accent: "bg-indigo-400/15 text-indigo-300",
  },
];

const PIPELINE_STAGES = [
  "landing.stage1",
  "landing.stage2",
  "landing.stage3",
  "landing.stage4",
  "landing.stage5",
  "landing.stage6",
] as const;

const HERO_BADGES = [
  "landing.heroBadgeOpenSource",
  "landing.heroBadgeLicense",
  "landing.heroBadgeSelfHost",
  "landing.heroBadgeByok",
] as const;

const PRODUCT_METRICS = [
  {
    label: "landing.productMetricSeoLabel",
    value: "14",
    detail: "landing.productMetricSeoDetail",
  },
  {
    label: "landing.productMetricAiLabel",
    value: "3",
    detail: "landing.productMetricAiDetail",
  },
  {
    label: "landing.productMetricCommunityLabel",
    value: "3",
    detail: "landing.productMetricCommunityDetail",
  },
] as const;

const PRODUCT_SURFACES: Array<{
  icon: LucideIcon;
  title: string;
  body: string;
  accent: string;
}> = [
  {
    icon: Search,
    title: "landing.productSurfaceSeoTitle",
    body: "landing.productSurfaceSeoBody",
    accent: "bg-sky-50 text-sky-600",
  },
  {
    icon: Globe,
    title: "landing.productSurfaceAiTitle",
    body: "landing.productSurfaceAiBody",
    accent: "bg-emerald-50 text-emerald-600",
  },
  {
    icon: MessageSquareText,
    title: "landing.productSurfaceCommunityTitle",
    body: "landing.productSurfaceCommunityBody",
    accent: "bg-amber-50 text-amber-700",
  },
] as const;

const PRODUCT_ACTIONS = [
  "landing.productAction1",
  "landing.productAction2",
  "landing.productAction3",
] as const;

const PRODUCT_CARDS: Array<{
  icon: LucideIcon;
  title: "landing.productCardProjectTitle" | "landing.productCardScanTitle" | "landing.productCardReviewTitle";
  body: "landing.productCardProjectDesc" | "landing.productCardScanDesc" | "landing.productCardReviewDesc";
  accent: string;
}> = [
  {
    icon: Layers,
    title: "landing.productCardProjectTitle",
    body: "landing.productCardProjectDesc",
    accent: "bg-[#c96f45]/15 text-[#e49b76]",
  },
  {
    icon: ShieldCheck,
    title: "landing.productCardScanTitle",
    body: "landing.productCardScanDesc",
    accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
  },
  {
    icon: BarChart3,
    title: "landing.productCardReviewTitle",
    body: "landing.productCardReviewDesc",
    accent: "bg-indigo-400/15 text-indigo-300",
  },
];

function ProductConsolePreview({ consoleHref = "/console" }: { consoleHref?: string }) {
  const { t } = useI18n();

  return (
    <div className="relative mx-auto mt-14 max-w-6xl">
      {/* Subtle warm ambient halo behind console preview */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -inset-x-6 -top-8 bottom-8 rounded-[3rem] bg-[radial-gradient(ellipse_at_top,rgba(201,111,69,0.22),rgba(134,200,188,0.08)_45%,transparent_75%)] blur-2xl"
      />

      <div className="relative overflow-hidden rounded-[1.75rem] border border-white/15 bg-[#f8fafc] text-slate-950 shadow-[0_32px_100px_rgba(0,0,0,0.48)]">
        {/* Browser window chrome bar */}
        <div className="flex items-center justify-between gap-3 border-b border-slate-200/80 bg-slate-100/90 px-4 py-2.5 sm:px-5">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 rounded-full bg-rose-400/85" />
            <span className="h-2.5 w-2.5 rounded-full bg-amber-400/85" />
            <span className="h-2.5 w-2.5 rounded-full bg-emerald-400/85" />
          </div>
          <div className="hidden rounded-full border border-slate-200/90 bg-white px-4 py-1 text-[11px] font-medium text-slate-500 sm:inline-flex sm:items-center sm:gap-1.5">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-500" />
            <span>aidcmo.com/console</span>
          </div>
          <div className="w-10" aria-hidden="true" />
        </div>

        {/* App preview header */}
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 bg-white px-5 py-4">
          <div className="flex min-w-0 items-center gap-3">
            <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#082032] to-[#133854] text-white shadow-sm">
              <Activity size={18} />
            </div>
            <div className="min-w-0 text-left">
              <p className="text-sm font-semibold text-slate-950">{t("landing.productPreviewTitle")}</p>
              <p className="truncate text-xs text-slate-500">{t("landing.productPreviewProject")}</p>
            </div>
          </div>
          <Link
            to={consoleHref}
            className="inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full bg-[#082032] px-4 py-2 text-xs font-semibold text-white transition-colors hover:bg-[#11314a] sm:text-sm"
          >
            {t("landing.workspaceCta")}
            <ArrowRight size={14} />
          </Link>
        </div>

        <div className="grid gap-0 lg:grid-cols-[270px_minmax(0,1fr)]">
          <aside className="border-b border-slate-200 bg-slate-50/90 p-5 lg:border-b-0 lg:border-r">
            <p className="text-left text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">
              {t("landing.productPreviewSidebarTitle")}
            </p>
            <div className="mt-3.5 space-y-2.5">
              {PRODUCT_SURFACES.map((item) => {
                const Icon = item.icon;
                return (
                  <div
                    key={item.title}
                    className="flex items-start gap-3 rounded-xl border border-slate-200/70 bg-white px-3.5 py-3 shadow-[0_1px_2px_rgba(15,23,42,0.03)]"
                  >
                    <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${item.accent}`}>
                      <Icon size={15} />
                    </div>
                    <div className="min-w-0 text-left">
                      <p className="text-sm font-semibold text-slate-900">{t(item.title as never)}</p>
                      <p className="mt-1 text-xs leading-5 text-slate-500">{t(item.body as never)}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </aside>

          <div className="p-5 sm:p-6">
            <div className="grid gap-3 sm:grid-cols-3">
              {PRODUCT_METRICS.map((item) => (
                <div
                  key={item.label}
                  className="rounded-2xl border border-slate-200/80 bg-white p-4 text-left shadow-[0_1px_3px_rgba(15,23,42,0.03)]"
                >
                  <p className="text-xs font-semibold text-slate-500">{t(item.label as never)}</p>
                  <p className="mt-2.5 font-display text-3xl font-semibold text-slate-950 tabular-nums">
                    {item.value}
                  </p>
                  <p className="mt-1 text-xs leading-5 text-slate-500">{t(item.detail as never)}</p>
                </div>
              ))}
            </div>

            <div className="mt-5 grid gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
              <section className="rounded-2xl border border-slate-200/80 bg-white p-5 text-left shadow-[0_1px_3px_rgba(15,23,42,0.03)]">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                      {t("landing.productPreviewPipelineLabel")}
                    </p>
                    <h2 className="mt-1.5 text-lg font-semibold text-slate-950 sm:text-xl">
                      {t("landing.productPreviewPipelineTitle")}
                    </h2>
                  </div>
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-[#c96f45]/10 text-[#c96f45]">
                    <BarChart3 size={18} />
                  </div>
                </div>
                <div className="mt-4 grid gap-2 sm:grid-cols-3">
                  {["landing.stage2", "landing.stage4", "landing.stage6"].map((key, index) => (
                    <div key={key} className="rounded-xl border border-slate-100 bg-slate-50/90 px-3.5 py-3">
                      <p className="text-[11px] font-semibold text-slate-400 tabular-nums">0{index + 1}</p>
                      <p className="mt-1.5 text-sm font-semibold text-slate-800">{t(key as never)}</p>
                    </div>
                  ))}
                </div>
                <div className="mt-4 space-y-2">
                  {PRODUCT_ACTIONS.map((key) => (
                    <div
                      key={key}
                      className="flex items-start gap-2.5 rounded-xl border border-emerald-200/60 bg-emerald-50/60 px-3.5 py-2.5"
                    >
                      <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-emerald-600" />
                      <p className="text-xs leading-6 text-slate-700 sm:text-sm">{t(key)}</p>
                    </div>
                  ))}
                </div>
              </section>

              <section className="flex flex-col justify-between rounded-2xl border border-slate-800 bg-gradient-to-br from-[#081f31] to-[#0c2b42] p-5 text-left text-white shadow-sm">
                <div>
                  <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white/10 text-[#f7ecde]">
                    <MessageSquareText size={18} />
                  </div>
                  <h2 className="mt-5 font-display text-xl font-semibold">{t("landing.productPreviewReportTitle")}</h2>
                  <p className="mt-3 text-sm leading-6 text-white/70">{t("landing.productPreviewReportBody")}</p>
                </div>
                <div className="mt-5 rounded-xl border border-white/12 bg-white/[0.07] px-3.5 py-3">
                  <div className="flex items-center gap-1.5">
                    <span className="h-2 w-2 rounded-full bg-amber-400" />
                    <p className="text-[11px] font-semibold uppercase tracking-[0.14em] text-white/55">
                      {t("landing.productPreviewReviewLabel")}
                    </p>
                  </div>
                  <p className="mt-1.5 text-sm font-semibold text-white">{t("landing.productPreviewReviewValue")}</p>
                </div>
              </section>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

export function LandingPage() {
  const { t } = useI18n();
  const auth = useAuth();
  const seoLocale = usePublicSeoLocale();
  const navigate = useNavigate();
  const [homepageUrl, setHomepageUrl] = useState("");
  const normalizedHomepageUrl = homepageUrl.trim() ? normalizeWebsiteUrl(homepageUrl.trim()) : "";
  const consoleTarget = normalizedHomepageUrl
    ? `/console?url=${encodeURIComponent(normalizedHomepageUrl)}`
    : "/console";
  const consoleHref = auth.isAuthenticated
    ? consoleTarget
    : normalizedHomepageUrl
      ? `/signup?url=${encodeURIComponent(normalizedHomepageUrl)}`
      : "/signup";
  const sampleAuditHref = getSampleAuditPath(seoLocale);

  usePublicPageMetadata({
    title: t("landing.metaTitle"),
    description: t("landing.metaDescription"),
    basePath: "/",
  });

  const handleHeroUrlSubmit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    navigate(consoleHref);
  };

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" consoleHref={consoleHref} />

      <main className="overflow-hidden">
        {/* Hero ----------------------------------------------------- */}
        <section className="relative bg-hero-spotlight">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_75%_60%_at_50%_15%,#000_25%,transparent_85%)]"
          />

          <div className="relative mx-auto max-w-7xl px-4 pb-16 pt-14 text-center sm:pb-20 sm:pt-20 lg:px-8">
            <div className="inline-flex items-center gap-2 rounded-full border border-white/12 bg-white/[0.05] px-4 py-1.5 text-xs font-semibold tracking-wide text-[#f7ecde] backdrop-blur">
              <Sparkles size={13} className="text-[#e49b76]" />
              <span>{t("landing.heroEyebrow")}</span>
            </div>

            <h1 className="font-display text-balance whitespace-pre-line mx-auto mt-6 max-w-4xl text-4xl font-semibold leading-[1.14] tracking-tight text-white sm:text-5xl lg:text-[3.75rem]">
              {t("landing.heroTitle")}
            </h1>

            <p className="text-balance mx-auto mt-6 max-w-2xl text-base leading-7 text-white/68 sm:text-lg sm:leading-8">
              {t("landing.heroSubtitle")}
            </p>

            {/* Primary URL Command Bar */}
            <form onSubmit={handleHeroUrlSubmit} className="mx-auto mt-9 max-w-2xl">
              <div className="flex flex-col gap-2.5 rounded-2xl border border-white/15 bg-white/[0.07] p-2 shadow-[0_20px_60px_rgba(0,0,0,0.34)] backdrop-blur-xl transition-all focus-within:border-[#c96f45]/70 focus-within:bg-white/[0.09] sm:flex-row sm:items-center sm:rounded-full">
                <div className="flex min-w-0 flex-1 items-center gap-3 rounded-xl bg-white px-4 py-3 text-left text-slate-950 sm:rounded-full">
                  <Search size={18} className="shrink-0 text-slate-400" />
                  <input
                    value={homepageUrl}
                    onChange={(event) => setHomepageUrl(event.target.value)}
                    type="text"
                    inputMode="url"
                    aria-label={t("landing.heroUrlPlaceholder")}
                    placeholder={t("landing.heroUrlPlaceholder")}
                    className="min-w-0 flex-1 bg-transparent text-sm font-medium text-slate-950 outline-none placeholder:text-slate-400 sm:text-base"
                  />
                </div>
                <button
                  type="submit"
                  className="inline-flex min-h-12 shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-xl bg-gradient-to-r from-[#f7ecde] to-[#f1dec5] px-6 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.2)] transition-all hover:from-white hover:to-[#f7ecde] active:scale-[0.99] sm:rounded-full"
                >
                  {t("landing.heroUrlCta")}
                  <ArrowRight size={15} />
                </button>
              </div>
            </form>

            <p className="mx-auto mt-4 max-w-xl text-xs leading-6 text-white/52 sm:text-sm">
              {t("landing.heroTrialNote")}
            </p>

            {/* Clean secondary actions — no duplicate Start free trial CTA */}
            <div className="mt-7 flex flex-wrap items-center justify-center gap-3">
              <Link
                to={sampleAuditHref}
                className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-2.5 text-sm font-semibold text-white/90 transition-all hover:border-white/28 hover:bg-white/[0.11] hover:text-white"
              >
                <FileSearch size={15} className="text-[#86c8bc]" />
                {t("landing.sampleCta")}
                <ArrowRight size={14} className="opacity-75" />
              </Link>
              <a
                href={GITHUB_REPO_URL}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 rounded-full border border-white/12 bg-transparent px-5 py-2.5 text-sm font-semibold text-white/75 transition-all hover:border-white/25 hover:bg-white/[0.06] hover:text-white"
              >
                <Github size={15} />
                {t("landing.heroSecondaryCta")}
                <ExternalLink size={13} className="opacity-70" />
              </a>
            </div>

            <div className="mt-7 flex flex-wrap items-center justify-center gap-2">
              {HERO_BADGES.map((key) => (
                <span
                  key={key}
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.09] bg-white/[0.03] px-3 py-1 text-xs font-medium text-white/65"
                >
                  <span className="h-1.5 w-1.5 rounded-full bg-[#86c8bc]" />
                  {t(key)}
                </span>
              ))}
            </div>

            {/* 2026 AI Search & GEO Engine Coverage Strip */}
            <div className="mx-auto mt-5 flex max-w-3xl flex-wrap items-center justify-center gap-x-3 gap-y-1.5 text-[11px] font-medium text-white/48">
              <span className="uppercase tracking-[0.14em] text-[#e49b76]/85">GEO Engines</span>
              <span aria-hidden="true" className="text-white/20">·</span>
              {["ChatGPT Search", "Perplexity", "Claude", "Gemini / AI Mode", "DeepSeek", "豆包", "Kimi"].map((engine) => (
                <span
                  key={engine}
                  className="rounded-md border border-white/[0.07] bg-white/[0.025] px-2 py-0.5 text-white/65"
                >
                  {engine}
                </span>
              ))}
            </div>

            <ProductConsolePreview consoleHref={consoleHref} />
          </div>
        </section>

        {/* Built in the open --------------------------------------- */}
        <BuiltInOpen />

        {/* What OpenCMO does --------------------------------------- */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {t("landing.signalBoardEyebrow")}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t("landing.signalBoardTitle")}
                </h2>
                <p className="mt-4 text-base leading-7 text-white/66">
                  {t("landing.signalBoardSummary")}
                </p>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {SIGNAL_LANES.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <SectionReveal key={item.key} delay={idx * 0.05}>
                    <div className="h-full rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/16 hover:bg-white/[0.05]">
                      <div className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${item.accent}`}>
                        <Icon size={18} />
                      </div>
                      <p className="mt-4 text-sm leading-7 text-white/78 sm:text-base">{t(item.key)}</p>
                    </div>
                  </SectionReveal>
                );
              })}
            </div>
          </div>
        </section>

        {/* Pipeline ------------------------------------------------ */}
        <section className="border-y border-white/[0.07] bg-[#06101b]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                {t("landing.boardStagesTitle")}
              </p>
              <h2 className="font-display text-balance mt-3 max-w-2xl text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t("landing.metricPipelineValue")} · {t("landing.metricChannelsValue")}
              </h2>
            </SectionReveal>

            <div className="mt-10 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {PIPELINE_STAGES.map((key, idx) => (
                <SectionReveal key={key} delay={idx * 0.04}>
                  <div className="flex items-center gap-3.5 rounded-2xl border border-white/[0.08] bg-white/[0.03] px-5 py-4 transition-colors hover:border-white/16 hover:bg-white/[0.05]">
                    <span className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-white/[0.08] font-display text-xs font-semibold text-[#f7ecde] tabular-nums">
                      0{idx + 1}
                    </span>
                    <span className="text-sm font-semibold text-white/88">
                      {t(key)}
                    </span>
                  </div>
                </SectionReveal>
              ))}
            </div>
          </div>
        </section>

        {/* Product workflow ----------------------------------------- */}
        <section className="bg-[#07111c]">
          <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
            <SectionReveal>
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {t("landing.productSectionEyebrow")}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t("landing.productSectionTitle")}
                </h2>
                <p className="mt-4 text-base leading-7 text-white/66">
                  {t("landing.productSectionSubtitle")}
                </p>
              </div>
            </SectionReveal>

            <div className="mt-10 grid gap-4 lg:grid-cols-3">
              {PRODUCT_CARDS.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <SectionReveal key={item.title} delay={idx * 0.05}>
                    <div className="flex h-full flex-col rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/16 hover:bg-white/[0.05]">
                      <div className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${item.accent}`}>
                        <Icon size={18} />
                      </div>
                      <h3 className="mt-5 font-display text-xl font-semibold text-white">{t(item.title)}</h3>
                      <p className="mt-2.5 flex-1 text-sm leading-6 text-white/64">{t(item.body)}</p>
                      <Link
                        to={consoleHref}
                        className="mt-6 inline-flex w-fit items-center gap-1.5 text-sm font-semibold text-[#f7ecde] transition-colors hover:text-white"
                      >
                        {t("landing.workspaceCta")}
                        <ArrowRight size={14} />
                      </Link>
                    </div>
                  </SectionReveal>
                );
              })}
            </div>
          </div>
        </section>

        {/* Final CTA ----------------------------------------------- */}
        <section className="relative border-t border-white/[0.07] bg-[#06101b]">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-[radial-gradient(50%_60%_at_50%_0%,rgba(201,111,69,0.14),transparent_75%)]"
          />
          <div className="relative mx-auto max-w-5xl px-4 py-20 text-center lg:px-8 lg:py-24">
            <SectionReveal>
              <h2 className="font-display text-balance whitespace-pre-line text-3xl font-semibold tracking-tight text-white sm:text-4xl lg:text-5xl">
                {t("landing.finalProductTitle")}
              </h2>
              <p className="text-balance mx-auto mt-5 max-w-2xl text-base leading-7 text-white/66">
                {t("landing.finalProductSubtitle")}
              </p>
              <div className="mt-9 flex flex-wrap items-center justify-center gap-3">
                <Link
                  to={consoleHref}
                  className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-7 py-3.5 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.18)] transition-all hover:bg-white"
                >
                  {t("landing.workspaceCta")}
                  <ArrowRight size={16} />
                </Link>
                <Link
                  to={getContactPath(seoLocale)}
                  className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-7 py-3.5 text-sm font-semibold text-white/90 transition-all hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  {t("landing.contactCta")}
                </Link>
                <a
                  href={GITHUB_REPO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 px-3 py-2 text-sm font-semibold text-white/65 transition-colors hover:text-white"
                >
                  {t("landing.heroSecondaryCta")}
                  <ExternalLink size={14} />
                </a>
              </div>
              <p className="mt-9 text-sm text-white/50">
                {t("landing.emailLabel")} ·{" "}
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="font-medium text-white/85 underline-offset-4 hover:text-white hover:underline"
                >
                  {CONTACT_EMAIL}
                </a>
              </p>
            </SectionReveal>
          </div>
        </section>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}
