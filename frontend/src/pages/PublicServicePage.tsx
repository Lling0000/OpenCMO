import { useState } from "react";
import {
  ArrowRight,
  ArrowUpRight,
  Bot,
  Check,
  CheckCircle2,
  Copy,
  GitBranch,
  Github,
  Globe,
  LayoutDashboard,
  Mail,
  Search,
  ServerCog,
  ShieldCheck,
  Terminal,
  Users,
  type LucideIcon,
} from "lucide-react";
import { Link } from "react-router";
import { SiteFooter } from "../components/layout/SiteFooter";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SectionReveal } from "../components/marketing/SectionReveal";
import { PUBLIC_HOME_NAV } from "../content/marketing";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import { useI18n } from "../i18n";
import type { TranslationKey } from "../i18n";
import { getLocalizedPublicPath } from "../utils/publicRoutes";

const GITHUB_REPO_URL = "https://github.com/Lling0000/OpenCMO";
const CONTACT_EMAIL = "867762462f@gmail.com";

const QUICKSTART_ZH = `git clone https://github.com/Lling0000/OpenCMO.git
cd OpenCMO && pip install -e ".[all]"
opencmo-web  # 打开本地 SEO + GEO 增长控制台`;

const QUICKSTART_EN = `git clone https://github.com/Lling0000/OpenCMO.git
cd OpenCMO && pip install -e ".[all]"
opencmo-web  # Launch your local SEO + GEO console`;

export type PublicServicePageKind = "open-source" | "contact";

type PageSection = {
  icon: LucideIcon;
  title: TranslationKey;
  description: TranslationKey;
  accent: string;
};

type ContactRoute = {
  icon: LucideIcon;
  title: TranslationKey;
  body: TranslationKey;
  cta: TranslationKey;
  href: string;
  accent: string;
};

type ServicePageContent = {
  path: string;
  metaTitle: TranslationKey;
  metaDescription: TranslationKey;
  eyebrow: TranslationKey;
  title: TranslationKey;
  subtitle: TranslationKey;
  primaryCta: TranslationKey;
  primaryHref: string;
  secondaryCta: TranslationKey;
  secondaryHref: string;
  highlights: TranslationKey[];
  sectionEyebrow: TranslationKey;
  sectionTitle: TranslationKey;
  sectionSubtitle: TranslationKey;
  sections: PageSection[];
  detailTitle: TranslationKey;
  detailSubtitle: TranslationKey;
  details: TranslationKey[];
  fieldTitle: TranslationKey;
  fields: TranslationKey[];
  noteTitle: TranslationKey;
  noteBody: TranslationKey;
  finalTitle: TranslationKey;
  finalSubtitle: TranslationKey;
};

const CONTACT_PROOFS = [
  "service.contact.heroProofEmail",
  "service.contact.heroProofPrivate",
  "service.contact.heroProofWorkspace",
] as const;

const CONTACT_ROUTES: ContactRoute[] = [
  {
    icon: Mail,
    title: "service.contact.routeEmailTitle",
    body: "service.contact.routeEmailBody",
    cta: "service.contact.routeEmailCta",
    href: `mailto:${CONTACT_EMAIL}`,
    accent: "bg-[#c96f45]/18 text-[#e49b76]",
  },
  {
    icon: ServerCog,
    title: "service.contact.routePrivateTitle",
    body: "service.contact.routePrivateBody",
    cta: "service.contact.routePrivateCta",
    href: "/services",
    accent: "bg-[#86c8bc]/18 text-[#86c8bc]",
  },
  {
    icon: LayoutDashboard,
    title: "service.contact.routeWorkspaceTitle",
    body: "service.contact.routeWorkspaceBody",
    cta: "service.contact.routeWorkspaceCta",
    href: "/console",
    accent: "bg-indigo-400/18 text-indigo-300",
  },
];

const PAGE_CONTENT: Record<PublicServicePageKind, ServicePageContent> = {
  "open-source": {
    path: "/open-source",
    metaTitle: "service.openSource.metaTitle",
    metaDescription: "service.openSource.metaDescription",
    eyebrow: "service.openSource.eyebrow",
    title: "service.openSource.title",
    subtitle: "service.openSource.subtitle",
    primaryCta: "service.openSource.repoCta",
    primaryHref: GITHUB_REPO_URL,
    secondaryCta: "landing.workspaceCta",
    secondaryHref: "/signup",
    highlights: [
      "service.openSource.highlight1",
      "service.openSource.highlight2",
      "service.openSource.highlight3",
    ],
    sectionEyebrow: "service.openSource.sectionEyebrow",
    sectionTitle: "service.openSource.sectionTitle",
    sectionSubtitle: "service.openSource.sectionSubtitle",
    sections: [
      {
        icon: Search,
        title: "service.openSource.seoTitle",
        description: "service.openSource.seoDesc",
        accent: "bg-sky-400/15 text-sky-300",
      },
      {
        icon: Bot,
        title: "service.openSource.geoTitle",
        description: "service.openSource.geoDesc",
        accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
      },
      {
        icon: Globe,
        title: "service.openSource.serpTitle",
        description: "service.openSource.serpDesc",
        accent: "bg-amber-400/15 text-amber-300",
      },
      {
        icon: Users,
        title: "service.openSource.communityTitle",
        description: "service.openSource.communityDesc",
        accent: "bg-indigo-400/15 text-indigo-300",
      },
      {
        icon: GitBranch,
        title: "service.openSource.methodTitle",
        description: "service.openSource.methodDesc",
        accent: "bg-[#c96f45]/18 text-[#e49b76]",
      },
      {
        icon: ShieldCheck,
        title: "service.openSource.proofTitle",
        description: "service.openSource.proofDesc",
        accent: "bg-emerald-400/15 text-emerald-300",
      },
    ],
    detailTitle: "service.openSource.detailTitle",
    detailSubtitle: "service.openSource.detailSubtitle",
    details: [
      "service.openSource.detail1",
      "service.openSource.detail2",
      "service.openSource.detail3",
      "service.openSource.detail4",
    ],
    fieldTitle: "service.openSource.fieldTitle",
    fields: [
      "service.openSource.field1",
      "service.openSource.field2",
      "service.openSource.field3",
      "service.openSource.field4",
    ],
    noteTitle: "service.openSource.noteTitle",
    noteBody: "service.openSource.noteBody",
    finalTitle: "service.openSource.finalTitle",
    finalSubtitle: "service.openSource.finalSubtitle",
  },
  contact: {
    path: "/contact",
    metaTitle: "service.contact.metaTitle",
    metaDescription: "service.contact.metaDescription",
    eyebrow: "service.contact.eyebrow",
    title: "service.contact.title",
    subtitle: "service.contact.subtitle",
    primaryCta: "landing.emailCta",
    primaryHref: `mailto:${CONTACT_EMAIL}`,
    secondaryCta: "landing.heroPrimaryCta",
    secondaryHref: "/services",
    highlights: [
      "service.contact.highlight1",
      "service.contact.highlight2",
      "service.contact.highlight3",
    ],
    sectionEyebrow: "service.contact.sectionEyebrow",
    sectionTitle: "service.contact.sectionTitle",
    sectionSubtitle: "service.contact.sectionSubtitle",
    sections: [
      {
        icon: Search,
        title: "service.contact.seoTitle",
        description: "service.contact.seoDesc",
        accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
      },
    ],
    detailTitle: "service.contact.detailTitle",
    detailSubtitle: "service.contact.detailSubtitle",
    details: [
      "service.contact.detail1",
      "service.contact.detail2",
      "service.contact.detail3",
      "service.contact.detail4",
    ],
    fieldTitle: "service.contact.fieldTitle",
    fields: [
      "service.contact.field1",
      "service.contact.field2",
      "service.contact.field3",
      "service.contact.field4",
    ],
    noteTitle: "service.contact.noteTitle",
    noteBody: "service.contact.noteBody",
    finalTitle: "service.contact.finalTitle",
    finalSubtitle: "service.contact.finalSubtitle",
  },
};

function ContactPage({ content }: { content: ServicePageContent }) {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const seoLocale = usePublicSeoLocale();
  const servicesPath = getLocalizedPublicPath("/services", seoLocale);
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

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main>
        <section className="relative border-b border-white/[0.08] bg-hero-spotlight">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 lg:grid-cols-[minmax(0,1fr)_410px] lg:px-8 lg:py-24">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                {t(content.eyebrow)}
              </p>
              <h1 className="font-display text-balance whitespace-pre-line mt-4 max-w-3xl text-4xl font-semibold leading-[1.14] tracking-tight text-white sm:text-5xl lg:text-[3.35rem]">
                {t(content.title)}
              </h1>
              <p className="mt-6 max-w-2xl text-base leading-8 text-white/68 sm:text-lg">
                {t(content.subtitle)}
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-3">
                <a
                  href={`mailto:${CONTACT_EMAIL}`}
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-colors hover:bg-white"
                >
                  <Mail size={16} />
                  {t(content.primaryCta)}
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
                  to={servicesPath}
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  <ServerCog size={16} />
                  {t(content.secondaryCta)}
                  <ArrowRight size={14} />
                </Link>
              </div>

              <div className="mt-7 flex flex-wrap gap-2">
                {CONTACT_PROOFS.map((key) => (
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
                {t(content.fieldTitle)}
              </p>
              <p className="mt-3 text-sm leading-6 text-white/70">
                {t("service.contact.fieldSubtitle")}
              </p>
              <div className="mt-5 grid gap-2.5">
                {content.fields.map((key) => (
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
          <SectionReveal>
            <div className="max-w-3xl">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                {t(content.sectionEyebrow)}
              </p>
              <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t(content.sectionTitle)}
              </h2>
              <p className="mt-4 text-base leading-7 text-white/66">
                {t(content.sectionSubtitle)}
              </p>
            </div>
          </SectionReveal>

          <div className="mt-10 grid gap-4 lg:grid-cols-3">
            {CONTACT_ROUTES.map((item, index) => {
              const Icon = item.icon;
              const routeHref = item.href === "/services" ? servicesPath : item.href;
              const isExternal = routeHref.startsWith("http") || routeHref.startsWith("mailto:");

              const cardContent = (
                <div className="flex h-full flex-col justify-between">
                  <div>
                    <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${item.accent}`}>
                      <Icon size={19} />
                    </div>
                    <h3 className="mt-5 font-display text-xl font-semibold text-white">{t(item.title)}</h3>
                    <p className="mt-2.5 text-sm leading-7 text-white/66">{t(item.body)}</p>
                  </div>
                  <span className="mt-6 inline-flex items-center gap-2 text-sm font-semibold text-[#f7ecde]">
                    {t(item.cta)}
                    <ArrowRight size={14} />
                  </span>
                </div>
              );

              return (
                <SectionReveal key={item.title} delay={index * 0.04}>
                  {isExternal ? (
                    <a
                      href={routeHref}
                      className="block h-full rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/20 hover:bg-white/[0.06]"
                    >
                      {cardContent}
                    </a>
                  ) : (
                    <Link
                      to={routeHref}
                      className="block h-full rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/20 hover:bg-white/[0.06]"
                    >
                      {cardContent}
                    </Link>
                  )}
                </SectionReveal>
              );
            })}
          </div>
        </section>

        <section className="border-y border-white/[0.08] bg-[#06101b]">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-20 lg:grid-cols-[360px_minmax(0,1fr)] lg:px-8 lg:py-24">
            <SectionReveal>
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                  {t(content.noteTitle)}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t(content.detailTitle)}
                </h2>
                <p className="mt-4 text-base leading-7 text-white/66">
                  {t(content.detailSubtitle)}
                </p>
              </div>
            </SectionReveal>

            <div className="grid gap-3 sm:grid-cols-2">
              {content.details.map((key, index) => (
                <SectionReveal key={key} delay={index * 0.04}>
                  <div className="h-full rounded-2xl border border-white/[0.08] bg-white/[0.03] px-5 py-5 transition-colors hover:border-white/16 hover:bg-white/[0.05]">
                    <span className="inline-flex h-7 w-7 items-center justify-center rounded-lg bg-white/[0.08] font-display text-xs font-semibold text-[#f7ecde] tabular-nums">
                      0{index + 1}
                    </span>
                    <p className="mt-3.5 text-sm leading-7 text-white/78">{t(key)}</p>
                  </div>
                </SectionReveal>
              ))}
            </div>
          </div>
        </section>

        <section className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
          <SectionReveal>
            <div className="grid gap-8 rounded-[1.75rem] border border-white/10 bg-white/[0.04] p-7 lg:grid-cols-[minmax(0,0.92fr)_minmax(0,1.08fr)] lg:p-10">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {t("service.contact.emailLabel")}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t(content.finalTitle)}
                </h2>
                <p className="mt-4 text-base leading-7 text-white/66">
                  {t(content.noteBody)}
                </p>
              </div>
              <div className="flex flex-col justify-center border-t border-white/10 pt-6 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-0">
                <p className="text-base leading-8 text-white/72">
                  {t(content.finalSubtitle)}
                </p>
                <div className="mt-7 flex flex-wrap gap-3">
                  <a
                    href={`mailto:${CONTACT_EMAIL}`}
                    className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] transition-colors hover:bg-white"
                  >
                    <Mail size={16} />
                    {t(content.primaryCta)}
                  </a>
                  <Link
                    to={servicesPath}
                    className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                  >
                    {t(content.secondaryCta)}
                    <ArrowRight size={14} />
                  </Link>
                </div>
              </div>
            </div>
          </SectionReveal>
        </section>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}

export function PublicServicePage({ kind }: { kind: PublicServicePageKind }) {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const seoLocale = usePublicSeoLocale();
  const content = PAGE_CONTENT[kind];
  const [copiedCmd, setCopiedCmd] = useState(false);

  usePublicPageMetadata({
    title: t(content.metaTitle),
    description: t(content.metaDescription),
    basePath: content.path,
  });

  if (kind === "contact") {
    return <ContactPage content={content} />;
  }

  const servicesPath = getLocalizedPublicPath("/services", seoLocale);
  const sampleAuditPath = getLocalizedPublicPath("/sample-audit", seoLocale);

  const handleCopyQuickstart = async () => {
    try {
      await navigator.clipboard.writeText(isZh ? QUICKSTART_ZH : QUICKSTART_EN);
      setCopiedCmd(true);
      setTimeout(() => setCopiedCmd(false), 2000);
    } catch {
      // Clipboard API may be unavailable
    }
  };

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main>
        {/* Hero with interactive Apache 2.0 Quickstart Terminal */}
        <section className="relative border-b border-white/[0.08] bg-hero-spotlight">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-16 lg:grid-cols-[minmax(0,1.08fr)_minmax(0,0.92fr)] lg:items-center lg:px-8 lg:py-24">
            <div className="min-w-0">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                {t(content.eyebrow)}
              </p>
              <h1 className="font-display text-balance whitespace-pre-line mt-4 max-w-3xl text-4xl font-semibold leading-[1.14] tracking-tight text-white sm:text-5xl lg:text-[3.35rem]">
                {t(content.title)}
              </h1>
              <p className="mt-6 max-w-2xl text-base leading-8 text-white/68 sm:text-lg">
                {t(content.subtitle)}
              </p>

              <div className="mt-9 flex flex-wrap items-center gap-3">
                <a
                  href={GITHUB_REPO_URL}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-colors hover:bg-white"
                >
                  <Github size={16} />
                  {t(content.primaryCta)}
                  <ArrowUpRight size={15} />
                </a>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-2 whitespace-nowrap rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                >
                  <LayoutDashboard size={16} />
                  {t(content.secondaryCta)}
                  <ArrowRight size={14} />
                </Link>
              </div>

              <div className="mt-7 grid gap-2.5 sm:grid-cols-3">
                {content.highlights.map((key, index) => (
                  <div
                    key={key}
                    className="rounded-2xl border border-white/[0.08] bg-white/[0.03] px-4 py-3.5"
                  >
                    <p className="font-mono text-[11px] font-bold text-[#e49b76]">0{index + 1}</p>
                    <p className="mt-1.5 text-xs leading-5 text-white/75">{t(key)}</p>
                  </div>
                ))}
              </div>
            </div>

            <aside className="min-w-0 rounded-3xl border border-white/12 bg-[#0b1624]/95 p-5 shadow-[0_24px_80px_rgba(0,0,0,0.45)] backdrop-blur-xl sm:p-6">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-2 rounded-full bg-[#c96f45]/20 px-3 py-1 text-xs font-semibold text-[#e49b76]">
                  <Terminal size={13} />
                  {isZh ? "Apache 2.0 快速启动" : "Apache 2.0 Quickstart"}
                </span>
                <span className="font-mono text-[11px] text-white/45">Python 3.11+ · BYOK</span>
              </div>

              <div className="mt-4 overflow-hidden rounded-2xl border border-white/10 bg-[#050c15]">
                <div className="flex items-center justify-between border-b border-white/10 px-4 py-2 text-[11px] text-white/45">
                  <span className="font-mono">zsh</span>
                  <button
                    type="button"
                    onClick={handleCopyQuickstart}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-white/10 bg-white/[0.05] px-2.5 py-1 font-sans text-xs font-medium text-white/80 transition hover:bg-white/[0.12] hover:text-white"
                  >
                    {copiedCmd ? <Check size={12} className="text-emerald-400" /> : <Copy size={12} />}
                    {copiedCmd ? (isZh ? "已复制" : "Copied") : isZh ? "复制命令" : "Copy"}
                  </button>
                </div>
                <pre className="overflow-x-auto p-4 font-mono text-xs leading-6 text-[#86c8bc]">
                  <code>{isZh ? QUICKSTART_ZH : QUICKSTART_EN}</code>
                </pre>
              </div>

              <div className="mt-4 space-y-2">
                <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-white/45">
                  {t(content.fieldTitle)}
                </p>
                {content.fields.map((key) => (
                  <div
                    key={key}
                    className="flex items-center gap-2.5 rounded-xl border border-white/[0.06] bg-white/[0.03] px-3.5 py-2.5 text-xs text-white/80"
                  >
                    <CheckCircle2 size={14} className="shrink-0 text-[#86c8bc]" />
                    <span>{t(key)}</span>
                  </div>
                ))}
              </div>
            </aside>
          </div>
        </section>

        {/* 6 Modular Open-Source Engines */}
        <section className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
          <SectionReveal>
            <div className="max-w-3xl">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                {t(content.sectionEyebrow)}
              </p>
              <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t(content.sectionTitle)}
              </h2>
              <p className="mt-4 text-base leading-7 text-white/66">
                {t(content.sectionSubtitle)}
              </p>
            </div>
          </SectionReveal>

          <div className="mt-10 grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {content.sections.map((section, index) => {
              const Icon = section.icon;
              return (
                <SectionReveal key={section.title} delay={index * 0.04}>
                  <article className="h-full rounded-2xl border border-white/[0.08] bg-white/[0.03] p-6 transition-colors hover:border-white/18 hover:bg-white/[0.05]">
                    <div className={`flex h-11 w-11 items-center justify-center rounded-xl ${section.accent}`}>
                      <Icon size={19} />
                    </div>
                    <h3 className="mt-5 font-display text-xl font-semibold text-white">{t(section.title)}</h3>
                    <p className="mt-2.5 text-sm leading-7 text-white/66">{t(section.description)}</p>
                  </article>
                </SectionReveal>
              );
            })}
          </div>
        </section>

        {/* Why Open-Source vs Closed GEO SaaS */}
        <section className="border-y border-white/[0.08] bg-[#06101b]">
          <div className="mx-auto grid max-w-7xl gap-10 px-4 py-20 lg:grid-cols-[minmax(0,0.95fr)_minmax(0,1.05fr)] lg:px-8 lg:py-24">
            <SectionReveal>
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                  {isZh ? "开源优势" : "WHY OPEN SOURCE"}
                </p>
                <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t(content.detailTitle)}
                </h2>
                <p className="mt-4 text-base leading-7 text-white/66">
                  {t(content.detailSubtitle)}
                </p>
                <div className="mt-7 flex flex-wrap gap-3">
                  <Link
                    to={sampleAuditPath}
                    className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-2.5 text-xs font-semibold text-white/90 transition hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {t("landing.sampleCta")}
                    <ArrowRight size={13} />
                  </Link>
                  <Link
                    to={servicesPath}
                    className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-2.5 text-xs font-semibold text-white/90 transition hover:border-white/28 hover:bg-white/[0.1]"
                  >
                    {t("landing.navServices")}
                    <ArrowRight size={13} />
                  </Link>
                </div>
              </div>
            </SectionReveal>

            <div className="grid gap-3">
              {content.details.map((key, idx) => (
                <SectionReveal key={key} delay={idx * 0.04}>
                  <div className="flex items-start gap-3.5 rounded-2xl border border-white/[0.08] bg-white/[0.03] px-5 py-4">
                    <CheckCircle2 size={17} className="mt-0.5 shrink-0 text-[#86c8bc]" />
                    <p className="text-sm leading-7 text-white/82">{t(key)}</p>
                  </div>
                </SectionReveal>
              ))}
            </div>
          </div>
        </section>

        {/* Bottom CTA */}
        <section className="mx-auto max-w-7xl px-4 py-20 lg:px-8 lg:py-24">
          <SectionReveal>
            <div className="grid gap-8 rounded-[1.75rem] border border-white/10 bg-white/[0.04] p-7 lg:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)] lg:p-10">
              <div>
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {t(content.noteTitle)}
                </p>
                <p className="mt-4 text-base leading-8 text-white/68">{t(content.noteBody)}</p>
              </div>
              <div className="flex flex-col justify-center border-t border-white/10 pt-6 lg:border-l lg:border-t-0 lg:pl-8 lg:pt-0">
                <h2 className="font-display text-balance text-3xl font-semibold text-white">
                  {t(content.finalTitle)}
                </h2>
                <p className="mt-3 text-base leading-7 text-white/68">{t(content.finalSubtitle)}</p>
                <div className="mt-7 flex flex-wrap gap-3">
                  <a
                    href={GITHUB_REPO_URL}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3.5 text-sm font-semibold text-[#081b2b] transition-colors hover:bg-white"
                  >
                    <Github size={16} />
                    {t(content.primaryCta)}
                    <ArrowUpRight size={14} />
                  </a>
                  <Link
                    to="/signup"
                    className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-6 py-3.5 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
                  >
                    {t(content.secondaryCta)}
                    <ArrowRight size={14} />
                  </Link>
                </div>
              </div>
            </div>
          </SectionReveal>
        </section>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}
