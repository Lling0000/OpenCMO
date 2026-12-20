import { useState } from "react";
import { Link } from "react-router";
import {
  ArrowRight,
  Check,
  CheckCircle2,
  Code2,
  Copy,
  KeyRound,
  LayoutDashboard,
  Mail,
  ServerCog,
  ShieldCheck,
  Workflow,
  type LucideIcon,
} from "lucide-react";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SiteFooter } from "../components/layout/SiteFooter";
import { useI18n } from "../i18n";
import type { TranslationKey } from "../i18n";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { PUBLIC_HOME_NAV } from "../content/marketing";

const CONTACT_EMAIL = "867762462f@gmail.com";
const GITHUB_REPO_URL = "https://github.com/Lling0000/OpenCMO";

type ServiceCard = {
  icon: LucideIcon;
  title: TranslationKey;
  body: TranslationKey;
  accent: string;
};

const HERO_PROOFS = [
  "service.audit.heroProofPrivate",
  "service.audit.heroProofByok",
  "service.audit.heroProofWorkflow",
] as const;

const SCOPE_CARDS: ServiceCard[] = [
  {
    icon: ServerCog,
    title: "service.audit.scopeDeploymentTitle",
    body: "service.audit.scopeDeploymentBody",
    accent: "bg-[#c96f45]/18 text-[#e49b76]",
  },
  {
    icon: Workflow,
    title: "service.audit.scopeWorkflowTitle",
    body: "service.audit.scopeWorkflowBody",
    accent: "bg-[#86c8bc]/18 text-[#86c8bc]",
  },
  {
    icon: KeyRound,
    title: "service.audit.scopeByokTitle",
    body: "service.audit.scopeByokBody",
    accent: "bg-indigo-400/18 text-indigo-300",
  },
  {
    icon: ShieldCheck,
    title: "service.audit.scopeGovernanceTitle",
    body: "service.audit.scopeGovernanceBody",
    accent: "bg-amber-400/18 text-amber-300",
  },
];

const PROCESS_STEPS = [
  "service.audit.processStep1",
  "service.audit.processStep2",
  "service.audit.processStep3",
  "service.audit.processStep4",
] as const;

const BRIEF_FIELDS = [
  "service.audit.briefField1",
  "service.audit.briefField2",
  "service.audit.briefField3",
  "service.audit.briefField4",
] as const;

export function ServicesPage() {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const [copiedEmail, setCopiedEmail] = useState(false);

  const handleCopyEmail = async () => {
    try {
      await navigator.clipboard.writeText(CONTACT_EMAIL);
      setCopiedEmail(true);
      setTimeout(() => setCopiedEmail(false), 2000);
    } catch {
      // Clipboard API may be unavailable
    }
  };

  usePublicPageMetadata({
    title: t("service.audit.metaTitle"),
    description: t("service.audit.metaDescription"),
    basePath: "/services",
  });

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main>
        <section className="relative border-b border-white/[0.08] bg-hero-spotlight">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 lg:grid-cols-[minmax(0,1fr)_410px] lg:px-8 lg:py-24">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                {t("service.audit.eyebrow")}
              </p>
              <h1 className="font-display text-balance mt-4 max-w-3xl text-4xl font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl lg:text-[3.5rem]">
                {t("service.audit.heroTitle")}
              </h1>
              <p className="mt-6 max-w-2xl text-base leading-8 text-white/68 sm:text-lg">
                {t("service.audit.heroSubtitle")}
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-3">
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-colors hover:bg-white"
                >
                  <Mail size={16} />
                  {t("service.audit.heroCta")}
                </a>
                <button
                  type="button"
                  onClick={handleCopyEmail}
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-white/15 bg-white/[0.06] px-5 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  {copiedEmail ? <Check size={15} className="text-emerald-400" /> : <Copy size={15} />}
                  {copiedEmail
                    ? isZh
                      ? "已复制邮箱"
                      : "Email copied"
                    : isZh
                      ? "复制邮箱"
                      : "Copy email"}
                </button>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  <LayoutDashboard size={16} />
                  {t("service.audit.workspaceCta")}
                  <ArrowRight size={14} />
                </Link>
              </div>

              <div className="mt-5">
                <a
                  href={GITHUB_REPO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 text-sm font-semibold text-white/65 transition-colors hover:text-[#f7ecde]"
                >
                  <Code2 size={15} />
                  {t("service.audit.githubCta")}
                  <ArrowRight size={13} />
                </a>
              </div>

              <div className="mt-7 flex flex-wrap gap-2">
                {HERO_PROOFS.map((key) => (
                  <span
                    key={key}
                    className="inline-flex items-center gap-1.5 rounded-full border border-white/[0.09] bg-white/[0.04] px-3 py-1 text-xs font-medium text-white/68"
                  >
                    <span className="h-1.5 w-1.5 rounded-full bg-[#86c8bc]" />
                    {t(key)}
                  </span>
                ))}
              </div>
            </div>

            <aside className="self-end rounded-2xl border border-white/12 bg-white/[0.04] p-6 shadow-[0_20px_60px_rgba(0,0,0,0.3)] backdrop-blur-xl">
              <p className="text-xs font-semibold uppercase tracking-[0.18em] text-[#86c8bc]">
                {t("service.audit.briefTitle")}
              </p>
              <p className="mt-3 text-sm leading-6 text-white/70">
                {t("service.audit.briefSubtitle")}
              </p>
              <div className="mt-5 grid gap-2.5">
                {BRIEF_FIELDS.map((key) => (
                  <div
                    key={key}
                    className="flex items-start gap-3 rounded-xl border border-white/[0.06] bg-white/[0.04] px-4 py-3"
                  >
                    <CheckCircle2 size={16} className="mt-0.5 shrink-0 text-[#86c8bc]" />
                    <p className="text-sm leading-6 text-white/80">{t(key)}</p>
                  </div>
                ))}
              </div>
              <a
                href={`mailto:${CONTACT_EMAIL}`}
                className="mt-6 inline-flex w-full items-center justify-center gap-2 rounded-xl bg-[#f7ecde] px-5 py-3 text-sm font-semibold text-[#081b2b] transition-colors hover:bg-white"
              >
                {CONTACT_EMAIL}
                <ArrowRight size={14} />
              </a>
            </aside>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
          <div className="max-w-3xl">
            <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
              {t("service.audit.scopeEyebrow")}
            </p>
            <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
              {t("service.audit.scopeTitle")}
            </h2>
            <p className="mt-4 text-base leading-7 text-white/66">
              {t("service.audit.scopeSubtitle")}
            </p>
          </div>

          <div className="mt-10 grid gap-4 md:grid-cols-2">
            {SCOPE_CARDS.map((item) => {
              const Icon = item.icon;
              return (
                <article
                  key={item.title}
                  className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/16 hover:bg-white/[0.05]"
                >
                  <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${item.accent}`}>
                    <Icon size={19} />
                  </div>
                  <h3 className="mt-5 font-display text-xl font-semibold text-white">{t(item.title)}</h3>
                  <p className="mt-2.5 text-sm leading-7 text-white/66">{t(item.body)}</p>
                </article>
              );
            })}
          </div>
        </section>

        <section className="border-y border-white/[0.08] bg-[#06101b]">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-20 lg:grid-cols-[360px_minmax(0,1fr)] lg:px-8 lg:py-24">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                {t("service.audit.processEyebrow")}
              </p>
              <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t("service.audit.processTitle")}
              </h2>
              <p className="mt-4 text-base leading-7 text-white/66">
                {t("service.audit.processSubtitle")}
              </p>
            </div>

            <div className="grid gap-3 sm:grid-cols-2">
              {PROCESS_STEPS.map((key, index) => (
                <div
                  key={key}
                  className="rounded-2xl border border-white/[0.08] bg-white/[0.03] px-5 py-5 transition-colors hover:border-white/16 hover:bg-white/[0.05]"
                >
                  <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-white/[0.08] font-display text-xs font-semibold text-[#f7ecde] tabular-nums">
                    0{index + 1}
                  </span>
                  <p className="mt-3.5 text-sm leading-7 text-white/78">{t(key)}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
          <div className="grid gap-8 rounded-[1.75rem] border border-white/10 bg-white/[0.04] p-7 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:p-10">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                {t("service.audit.noteTitle")}
              </p>
              <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t("service.audit.finalTitle")}
              </h2>
              <p className="mt-4 text-base leading-7 text-white/66">
                {t("service.audit.noteBody")}
              </p>
            </div>
            <div className="flex flex-col justify-center border-t border-white/10 pt-6 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-0">
              <p className="text-base leading-8 text-white/72">
                {t("service.audit.finalSubtitle")}
              </p>
              <div className="mt-7 flex flex-wrap gap-3">
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] transition-colors hover:bg-white"
                >
                  <Mail size={16} />
                  {t("service.audit.heroCta")}
                </a>
                <Link
                  to="/console"
                  className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  {t("service.audit.workspaceCta")}
                  <ArrowRight size={14} />
                </Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}
