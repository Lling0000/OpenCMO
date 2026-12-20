import { useState, type MouseEvent } from "react";
import { ChevronDown, ExternalLink, Github, LayoutDashboard, Mail, Menu, Sparkles, X } from "lucide-react";
import { Link, useLocation, useNavigate } from "react-router";
import { useI18n } from "../../i18n";
import { LOCALE_LABELS, SUPPORTED_LOCALES, type Locale } from "../../i18n/locale";
import type { PublicNavItem } from "../../content/marketing";
import {
  getLocalizedCurrentPublicPath,
  getLocalizedPublicPath,
  isPublicRoutePath,
  stripPublicLocalePrefix,
} from "../../utils/publicRoutes";

const GITHUB_REPO = "https://github.com/Lling0000/OpenCMO";
const CONTACT_EMAIL = "867762462f@gmail.com";

type PublicSiteHeaderProps = {
  items: PublicNavItem[];
  theme?: "dark" | "light";
  consoleHref?: string;
};

function PublicNavLink({
  href,
  label,
  className,
  onNavigate,
}: {
  href: string;
  label: string;
  className: string;
  onNavigate?: () => void;
}) {
  if (href.startsWith("#")) {
    const scrollToSection = (event: MouseEvent<HTMLAnchorElement>) => {
      const target = document.getElementById(href.slice(1));
      if (!target) return;

      event.preventDefault();
      target.scrollIntoView({ behavior: "smooth", block: "start" });
      window.history.replaceState(null, "", href);
      onNavigate?.();
    };

    return (
      <a href={href} className={className} onClick={scrollToSection}>
        {label}
      </a>
    );
  }

  return (
    <Link to={href} className={className} onClick={onNavigate}>
      {label}
    </Link>
  );
}

export function PublicSiteHeader({
  items,
  theme = "dark",
  consoleHref = "/console",
}: PublicSiteHeaderProps) {
  const { t, locale, setLocale } = useI18n();
  const location = useLocation();
  const navigate = useNavigate();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const isPublicRoute = isPublicRoutePath(location.pathname);
  const stripped = stripPublicLocalePrefix(location.pathname);
  const publicLocale = stripped.routeLocale ?? "zh";

  const handleLocaleChange = (next: Locale) => {
    if (isPublicRoute) {
      const nextSeoLocale = next === "zh" ? "zh" : "en";
      const localizedPath = getLocalizedCurrentPublicPath(location.pathname, nextSeoLocale);
      setLocale(nextSeoLocale);
      if (localizedPath) {
        navigate(`${localizedPath}${location.search}${location.hash}`);
      }
      return;
    }

    setLocale(next);
  };

  const activeLocale = isPublicRoute ? publicLocale : locale;

  const publicHref = (href: string) => {
    if (href === "/workspace" || href === "/console") {
      return consoleHref;
    }
    if (href.startsWith("#") || !isPublicRoute) {
      return href;
    }
    if (!isPublicRoutePath(href)) {
      return href;
    }
    return getLocalizedPublicPath(href, publicLocale);
  };

  const isNavActive = (rawHref: string) => {
    if (rawHref.startsWith("#") || rawHref === "/console" || rawHref === "/workspace") {
      return false;
    }
    const normalizedCurrent = stripped.barePath.replace(/\/+$/, "") || "/";
    const normalizedTarget = rawHref.replace(/\/+$/, "") || "/";
    if (normalizedTarget === "/") {
      return normalizedCurrent === "/";
    }
    return normalizedCurrent === normalizedTarget || normalizedCurrent.startsWith(`${normalizedTarget}/`);
  };

  const homeHref = isPublicRoute ? getLocalizedPublicPath("/", publicLocale) : "/";
  const isDark = theme === "dark";

  const wrapperClass = isDark
    ? "border-white/[0.08] bg-[#07111c]/82 text-white backdrop-blur-xl"
    : "border-slate-900/[0.07] bg-white/85 text-slate-950 backdrop-blur-xl";
  const brandIconClass = isDark
    ? "bg-gradient-to-br from-[#d97c52] to-[#b85a32] text-white shadow-[0_8px_24px_rgba(201,111,69,0.34)] ring-1 ring-white/15"
    : "bg-gradient-to-br from-[#082032] to-[#12344d] text-white shadow-[0_8px_20px_rgba(8,32,50,0.16)]";
  const brandMetaClass = isDark ? "text-white/50" : "text-slate-500";
  const navBaseClass = isDark
    ? "rounded-full px-3 py-1.5 text-sm font-medium transition-colors"
    : "rounded-full px-3 py-1.5 text-sm font-medium transition-colors";
  const navIdleClass = isDark
    ? "text-white/70 hover:bg-white/[0.06] hover:text-white"
    : "text-slate-600 hover:bg-slate-900/[0.05] hover:text-slate-950";
  const navActiveClass = isDark
    ? "bg-white/[0.1] text-white"
    : "bg-slate-900/[0.07] text-slate-950 font-semibold";
  const githubClass = isDark
    ? "border-white/12 bg-white/[0.04] text-white/80 hover:border-white/25 hover:bg-white/[0.09] hover:text-white"
    : "border-slate-200 bg-white text-slate-700 hover:border-slate-300 hover:bg-slate-50 hover:text-slate-950";
  const consoleClass = isDark
    ? "bg-[#f7ecde] text-[#081b2b] shadow-[0_6px_20px_rgba(247,236,222,0.16)] hover:bg-white"
    : "bg-[#082032] text-white shadow-[0_6px_18px_rgba(8,32,50,0.18)] hover:bg-[#102f47]";
  const mobileBtnClass = isDark
    ? "border-white/12 bg-white/[0.05] text-white/85 hover:bg-white/[0.1]"
    : "border-slate-200 bg-white text-slate-700 hover:bg-slate-100";

  return (
    <header className={`sticky top-0 z-30 border-b ${wrapperClass}`}>
      <div className="mx-auto flex h-[68px] max-w-7xl items-center justify-between gap-3 px-4 lg:px-8">
        <Link
          to={homeHref}
          onClick={() => setMobileMenuOpen(false)}
          className="group flex min-w-0 shrink-0 items-center gap-2.5"
        >
          <div
            className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${brandIconClass}`}
          >
            <Sparkles size={17} />
          </div>
          <div className="min-w-0 leading-tight">
            <p className="font-display text-base font-semibold tracking-tight">aidCMO</p>
            <p className={`hidden truncate text-[11px] font-medium sm:block ${brandMetaClass}`}>
              {CONTACT_EMAIL}
            </p>
          </div>
        </Link>

        <nav className="hidden items-center gap-1 lg:flex" aria-label="Primary">
          {items.map((item) => {
            const active = isNavActive(item.href);
            return (
              <PublicNavLink
                key={`${item.href}:${item.label}`}
                href={publicHref(item.href)}
                label={t(item.label)}
                className={`${navBaseClass} ${active ? navActiveClass : navIdleClass}`}
              />
            );
          })}
        </nav>

        <div className="flex shrink-0 items-center gap-2">
          {isPublicRoute ? (
            <div
              role="group"
              aria-label="Language"
              className={`inline-flex items-center rounded-full border p-0.5 text-xs font-semibold ${
                isDark
                  ? "border-white/12 bg-white/[0.05]"
                  : "border-slate-200 bg-slate-100/80"
              }`}
            >
              {(["zh", "en"] as const).map((code) => {
                const selected = activeLocale === code;
                return (
                  <button
                    key={code}
                    type="button"
                    onClick={() => handleLocaleChange(code)}
                    aria-pressed={selected}
                    className={`rounded-full px-2.5 py-1 text-xs font-semibold transition-all ${
                      selected
                        ? isDark
                          ? "bg-white/18 text-white shadow-sm"
                          : "bg-white text-slate-950 shadow-sm"
                        : isDark
                          ? "text-white/55 hover:text-white/85"
                          : "text-slate-500 hover:text-slate-900"
                    }`}
                  >
                    {LOCALE_LABELS[code]}
                  </button>
                );
              })}
            </div>
          ) : (
            <label
              className={`relative inline-flex items-center rounded-full border text-xs font-semibold transition-colors ${
                isDark
                  ? "border-white/15 bg-white/6 text-white/80 hover:border-white/25 hover:text-white"
                  : "border-slate-200 bg-white/80 text-slate-700 hover:border-slate-300 hover:text-slate-950"
              }`}
            >
              <select
                aria-label="Select language"
                value={activeLocale}
                onChange={(event) => handleLocaleChange(event.target.value as Locale)}
                className="h-8 cursor-pointer appearance-none rounded-full bg-transparent pl-3 pr-7 text-xs font-semibold outline-none"
              >
                {SUPPORTED_LOCALES.map((item) => (
                  <option key={item} value={item} className="text-slate-900">
                    {LOCALE_LABELS[item]}
                  </option>
                ))}
              </select>
              <ChevronDown size={13} className="pointer-events-none absolute right-2.5 opacity-70" />
            </label>
          )}

          <a
            href={GITHUB_REPO}
            target="_blank"
            rel="noopener noreferrer"
            className={`hidden items-center gap-1.5 whitespace-nowrap rounded-full border px-3.5 py-2 text-xs font-semibold transition-all sm:inline-flex ${githubClass}`}
          >
            <Github size={14} />
            <span>{t("siteFooter.sourceCode")}</span>
          </a>

          <Link
            to={consoleHref}
            className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-3.5 py-2 text-xs font-semibold transition-all sm:px-4 sm:py-2 sm:text-sm ${consoleClass}`}
          >
            <LayoutDashboard size={15} className="hidden sm:block" />
            <span>{t("landing.workspaceCta")}</span>
          </Link>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-label={mobileMenuOpen ? "Close menu" : "Open menu"}
            aria-expanded={mobileMenuOpen}
            className={`inline-flex h-9 w-9 items-center justify-center rounded-full border transition-colors lg:hidden ${mobileBtnClass}`}
          >
            {mobileMenuOpen ? <X size={18} /> : <Menu size={18} />}
          </button>
        </div>
      </div>

      {/* Mobile navigation drawer */}
      {mobileMenuOpen ? (
        <div
          className={`border-t px-4 pb-5 pt-3 lg:hidden ${
            isDark
              ? "border-white/10 bg-[#07111c]/98 text-white"
              : "border-slate-200/80 bg-white/98 text-slate-950"
          }`}
        >
          <nav className="flex flex-col gap-1" aria-label="Mobile Primary">
            {items.map((item) => {
              const active = isNavActive(item.href);
              return (
                <PublicNavLink
                  key={`mobile:${item.href}:${item.label}`}
                  href={publicHref(item.href)}
                  label={t(item.label)}
                  onNavigate={() => setMobileMenuOpen(false)}
                  className={`flex items-center justify-between rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                    active
                      ? isDark
                        ? "bg-white/10 text-white"
                        : "bg-slate-100 text-slate-950 font-semibold"
                      : isDark
                        ? "text-white/75 hover:bg-white/[0.06] hover:text-white"
                        : "text-slate-700 hover:bg-slate-50 hover:text-slate-950"
                  }`}
                />
              );
            })}
          </nav>

          <div
            className={`mt-3 flex flex-wrap items-center gap-2 border-t pt-3 ${
              isDark ? "border-white/10" : "border-slate-200/80"
            }`}
          >
            <a
              href={GITHUB_REPO}
              target="_blank"
              rel="noopener noreferrer"
              className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold ${githubClass}`}
            >
              <Github size={14} />
              <span>{t("siteFooter.sourceCode")}</span>
              <ExternalLink size={12} />
            </a>
            <a
              href={`mailto:${CONTACT_EMAIL}`}
              className={`inline-flex items-center gap-1.5 rounded-full border px-3.5 py-2 text-xs font-semibold ${githubClass}`}
            >
              <Mail size={14} />
              <span>{CONTACT_EMAIL}</span>
            </a>
          </div>
        </div>
      ) : null}
    </header>
  );
}
