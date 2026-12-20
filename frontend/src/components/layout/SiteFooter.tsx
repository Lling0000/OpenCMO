import { ExternalLink, Github, Link2, Mail, Sparkles } from "lucide-react";
import { Link } from "react-router";
import {
  getBlogIndexPath,
  getContactPath,
  getLandingPath,
  getOpenSourcePath,
  getSampleAuditPath,
  getServicesPath,
} from "../../content/marketing";
import { useSiteStats } from "../../hooks/useSiteStats";
import { usePublicSeoLocale } from "../../hooks/usePublicSeoLocale";
import { useI18n } from "../../i18n";
import { getSeoLocaleFromLocale } from "../../utils/publicRoutes";

const GITHUB_REPO = "https://github.com/Lling0000/OpenCMO";
const CONTACT_EMAIL = "867762462f@gmail.com";
const FRIEND_LINKS = [
  {
    href: "https://okara.ai/",
    labelKey: "siteFooter.okara",
  },
] as const;

type SiteFooterProps = {
  variant?: "workspace" | "public";
};

export function SiteFooter({ variant = "workspace" }: SiteFooterProps) {
  const { t, locale } = useI18n();
  const { data: siteStats, isLoading: statsLoading } = useSiteStats();
  const publicSeoLocale = usePublicSeoLocale();
  const seoLocale = variant === "public" ? publicSeoLocale : getSeoLocaleFromLocale(locale);
  const numberFormatter = new Intl.NumberFormat(locale === "zh" ? "zh-CN" : locale);
  const landingHref = getLandingPath(seoLocale);
  const blogHref = getBlogIndexPath(seoLocale);
  const servicesHref = getServicesPath(seoLocale);
  const openSourceHref = getOpenSourcePath(seoLocale);
  const sampleAuditHref = getSampleAuditPath(seoLocale);
  const contactHref = getContactPath(seoLocale);

  const formatStat = (value: number | undefined) => {
    if (statsLoading || value === undefined) return "—";
    return numberFormatter.format(value);
  };

  if (variant === "public") {
    return (
      <footer className="pb-24 pt-10 sm:pb-16">
        <div className="overflow-hidden rounded-[2rem] border border-white/[0.08] bg-[#060f19] text-white shadow-[0_24px_80px_rgba(0,0,0,0.32)]">
          <div className="grid gap-10 px-6 py-9 sm:px-9 sm:py-11 lg:grid-cols-[minmax(0,1.25fr)_minmax(0,0.85fr)_minmax(0,0.95fr)]">
            {/* Brand column */}
            <div>
              <Link to={landingHref} className="group flex w-fit items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#d97c52] to-[#b85a32] text-white shadow-[0_8px_24px_rgba(201,111,69,0.28)]">
                  <Sparkles size={17} />
                </div>
                <div>
                  <p className="font-display text-xl font-semibold tracking-tight text-white">aidCMO</p>
                  <p className="text-xs text-white/45">OpenCMO · Apache 2.0</p>
                </div>
              </Link>

              <p className="mt-4 max-w-md text-sm leading-7 text-white/62">
                {t("siteFooter.description")}
              </p>

              <div className="mt-6 flex flex-wrap items-center gap-2.5">
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-4 py-2 text-xs font-semibold text-[#081b2b] transition-colors hover:bg-white"
                >
                  {t("landing.workspaceCta")}
                </Link>
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="inline-flex items-center gap-1.5 rounded-full border border-white/12 bg-white/[0.04] px-4 py-2 text-xs font-semibold text-white/80 transition-colors hover:border-white/25 hover:bg-white/[0.08] hover:text-white"
                >
                  <Mail size={13} />
                  {CONTACT_EMAIL}
                </a>
              </div>
            </div>

            {/* Links column */}
            <div className="grid grid-cols-2 gap-6 text-sm">
              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-white/40">
                  OpenCMO
                </p>
                <ul className="mt-3.5 space-y-2.5 text-white/68">
                  <li>
                    <Link to={servicesHref} className="transition-colors hover:text-white">
                      {t("landing.navServices")}
                    </Link>
                  </li>
                  <li>
                    <Link to={openSourceHref} className="transition-colors hover:text-white">
                      {t("landing.navOpenSource")}
                    </Link>
                  </li>
                  <li>
                    <Link to={sampleAuditHref} className="transition-colors hover:text-white">
                      {t("landing.sampleCta")}
                    </Link>
                  </li>
                  <li>
                    <Link to={blogHref} className="transition-colors hover:text-white">
                      {t("landing.navBlog")}
                    </Link>
                  </li>
                  <li>
                    <Link to={contactHref} className="transition-colors hover:text-white">
                      {t("landing.navContact")}
                    </Link>
                  </li>
                </ul>
              </div>

              <div>
                <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-white/40">
                  {t("siteFooter.friendLinks")}
                </p>
                <ul className="mt-3.5 space-y-2.5 text-white/68">
                  <li>
                    <a
                      href={GITHUB_REPO}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-center gap-1.5 transition-colors hover:text-white"
                    >
                      <Github size={14} />
                      <span>{t("siteFooter.sourceCode")}</span>
                      <ExternalLink size={11} className="opacity-60" />
                    </a>
                  </li>
                  {FRIEND_LINKS.map((link) => (
                    <li key={link.href}>
                      <a
                        href={link.href}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1.5 transition-colors hover:text-white"
                      >
                        <Link2 size={14} />
                        <span>{t(link.labelKey)}</span>
                        <ExternalLink size={11} className="opacity-60" />
                      </a>
                    </li>
                  ))}
                </ul>
              </div>
            </div>

            {/* Live stats column */}
            <div className="flex flex-col justify-between gap-4">
              <div className="flex items-center gap-2 text-[11px] font-semibold uppercase tracking-[0.2em] text-white/45">
                <span className="h-2 w-2 rounded-full bg-emerald-400/90 shadow-[0_0_8px_rgba(52,211,153,0.7)]" />
                {t("siteFooter.liveStats")}
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-2xl border border-white/[0.08] bg-white/[0.03] px-4 py-4">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/45">
                    {t("siteFooter.totalVisits")}
                  </p>
                  <p className="mt-2.5 font-display text-2xl font-semibold tracking-tight text-white tabular-nums">
                    {formatStat(siteStats?.total_visits)}
                  </p>
                </div>
                <div className="rounded-2xl border border-white/[0.08] bg-white/[0.03] px-4 py-4">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/45">
                    {t("siteFooter.uniqueVisitors")}
                  </p>
                  <p className="mt-2.5 font-display text-2xl font-semibold tracking-tight text-white tabular-nums">
                    {formatStat(siteStats?.unique_visitors)}
                  </p>
                </div>
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-white/[0.07] px-6 py-4 text-xs text-white/42 sm:px-9">
            <p>© {new Date().getFullYear()} aidCMO · OpenCMO</p>
            <p>{t("landing.headerTagline")}</p>
          </div>
        </div>
      </footer>
    );
  }

  return (
    <footer className="mt-10 border-t border-slate-200/80 pt-6 pb-8 text-sm text-slate-500">
      <div className="grid gap-6 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,0.8fr)]">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
          <div className="space-y-2">
            <p className="text-sm font-semibold text-slate-900">OpenCMO</p>
            <p className="max-w-sm leading-6 text-slate-500">
              {t("siteFooter.description")}
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <a
              href={GITHUB_REPO}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-slate-300 hover:text-slate-900"
            >
              <Github size={14} />
              {t("siteFooter.sourceCode")}
            </a>
            {FRIEND_LINKS.map((link) => (
              <a
                key={link.href}
                href={link.href}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-3 py-2 text-sm font-medium text-slate-700 transition-colors hover:border-slate-300 hover:text-slate-900"
              >
                <Link2 size={14} />
                {t(link.labelKey)}
              </a>
            ))}
          </div>
        </div>

        <div className="grid grid-cols-2 gap-3">
          <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">
              {t("siteFooter.totalVisits")}
            </p>
            <p className="mt-2 text-lg font-semibold text-slate-900 tabular-nums">
              {formatStat(siteStats?.total_visits)}
            </p>
          </div>
          <div className="rounded-2xl border border-slate-200 bg-white px-4 py-3">
            <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-slate-400">
              {t("siteFooter.uniqueVisitors")}
            </p>
            <p className="mt-2 text-lg font-semibold text-slate-900 tabular-nums">
              {formatStat(siteStats?.unique_visitors)}
            </p>
          </div>
        </div>
      </div>
    </footer>
  );
}
