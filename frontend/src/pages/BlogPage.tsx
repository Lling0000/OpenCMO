import { useMemo, useState } from "react";
import { ArrowRight, ArrowUpRight, BookOpenText, Orbit, Radar, Sparkles } from "lucide-react";
import { motion } from "framer-motion";
import { Link } from "react-router";
import { SiteFooter } from "../components/layout/SiteFooter";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SectionReveal } from "../components/marketing/SectionReveal";
import {
  BLOG_ARTICLES,
  BLOG_DECISION_ARTICLE_SLUGS,
  BLOG_FEATURED_ARTICLE_SLUG,
  BLOG_PRINCIPLES,
  BLOG_READER_PATHS,
  PUBLIC_HOME_NAV,
  getLandingPath,
  getLocalizedBlogArticlePath,
} from "../content/marketing";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import { useI18n } from "../i18n";

type TopicFilter = "all" | "geo" | "decision" | "product" | "fundamentals";

const TOPIC_MAP: Record<string, TopicFilter> = {
  "geo-ai-search-playbook-2026": "geo",
  "visibility-operating-system": "geo",
  "crawler-readable-brand-surface": "geo",
  "opencmo-vs-mautic-posthog": "decision",
  "who-should-use-opencmo": "decision",
  "first-30-days-with-opencmo": "decision",
  "ai-cmo-workspace": "product",
  "inside-opencmo-workspace": "product",
  "what-is-a-cmo": "fundamentals",
  "what-is-product-marketing": "fundamentals",
  "what-is-go-to-market-strategy": "fundamentals",
  "what-is-brand-positioning": "fundamentals",
  "demand-generation-vs-lead-generation": "fundamentals",
};

export function BlogPage() {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const seoLocale = usePublicSeoLocale();
  const [topic, setTopic] = useState<TopicFilter>("all");

  const featuredArticle =
    BLOG_ARTICLES.find((article) => article.slug === BLOG_FEATURED_ARTICLE_SLUG) ?? BLOG_ARTICLES[0]!;
  const decisionArticles = BLOG_ARTICLES.filter((article) =>
    BLOG_DECISION_ARTICLE_SLUGS.includes(article.slug as (typeof BLOG_DECISION_ARTICLE_SLUGS)[number]),
  );

  const filteredArticles = useMemo(() => {
    if (topic === "all") return BLOG_ARTICLES;
    return BLOG_ARTICLES.filter((article) => TOPIC_MAP[article.slug] === topic);
  }, [topic]);

  usePublicPageMetadata({
    title: t("blog.metaTitle"),
    description: t("blog.metaDescription"),
    basePath: "/blog",
  });

  const filters: Array<{ id: TopicFilter; zh: string; en: string }> = [
    { id: "all", zh: `全部 (${BLOG_ARTICLES.length})`, en: `All (${BLOG_ARTICLES.length})` },
    { id: "geo", zh: "GEO 与 AI 搜索", en: "GEO & AI Search" },
    { id: "decision", zh: "选型与落地", en: "Comparisons & Rollout" },
    { id: "product", zh: "产品架构", en: "Product & Console" },
    { id: "fundamentals", zh: "CMO 与增长基础", en: "Marketing Fundamentals" },
  ];

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main className="overflow-hidden pb-16">
        {/* Hero + Featured Article */}
        <section className="relative border-b border-white/[0.08] bg-hero-spotlight">
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-0 bg-hero-grid [mask-image:radial-gradient(ellipse_75%_60%_at_50%_15%,#000_25%,transparent_86%)]"
          />

          <div className="relative mx-auto grid max-w-7xl gap-10 px-4 py-14 lg:grid-cols-[minmax(0,0.88fr)_minmax(420px,1.12fr)] lg:items-center lg:px-8 lg:py-20">
            <motion.div
              initial={{ opacity: 0, y: 20 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.55, ease: [0.22, 1, 0.36, 1] }}
              className="flex flex-col justify-center"
            >
              <div className="inline-flex w-fit items-center gap-2 rounded-full border border-white/12 bg-white/[0.05] px-3.5 py-1 text-xs font-semibold tracking-wide text-[#e49b76]">
                <Sparkles size={13} />
                {t("blog.eyebrow")}
              </div>
              <h1 className="font-display text-balance whitespace-pre-line mt-5 text-3xl font-semibold leading-[1.16] tracking-tight text-white sm:text-4xl lg:text-[2.7rem]">
                {t("blog.title")}
              </h1>
              <p className="mt-5 max-w-2xl text-base leading-8 text-white/68 sm:text-lg">
                {t("blog.subtitle")}
              </p>
              <p className="mt-4 max-w-xl text-sm leading-7 text-white/50">
                {t("blog.editorNote")}
              </p>

              <div className="mt-8 flex flex-wrap gap-3">
                <Link
                  to={getLocalizedBlogArticlePath(featuredArticle.slug, seoLocale)}
                  className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3 text-sm font-semibold text-[#081b2b] shadow-[0_8px_24px_rgba(247,236,222,0.16)] transition-colors hover:bg-white"
                >
                  {t("blog.featuredLabel")}
                  <ArrowRight size={15} />
                </Link>
                <Link
                  to="/signup"
                  className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-6 py-3 text-sm font-semibold text-white/90 transition-colors hover:border-white/28 hover:bg-white/[0.1]"
                >
                  {t("blog.workspaceCta")}
                </Link>
              </div>

              <div className="mt-8 flex flex-wrap gap-x-6 gap-y-2 text-xs font-medium text-white/50">
                <div className="flex items-center gap-2">
                  <span>{t("blog.libraryTitle")}</span>
                  <span className="font-mono font-semibold text-white/85">{BLOG_ARTICLES.length}</span>
                </div>
                <div className="flex items-center gap-2">
                  <span>{t("blog.buyingTrackEyebrow")}</span>
                  <span className="font-mono font-semibold text-[#86c8bc]">{decisionArticles.length}</span>
                </div>
              </div>
            </motion.div>

            <motion.article
              initial={{ opacity: 0, y: 24 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.6, delay: 0.08, ease: [0.22, 1, 0.36, 1] }}
              className="relative overflow-hidden rounded-[2rem] border border-white/14 bg-[#0b1624]/95 p-6 shadow-[0_32px_100px_rgba(0,0,0,0.48)] backdrop-blur-xl sm:p-7"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-white/10 pb-4">
                <div className="flex items-center gap-2.5 text-xs font-semibold text-[#86c8bc]">
                  <BookOpenText size={15} />
                  <span>{t(featuredArticle.category)}</span>
                  <span className="text-white/25">·</span>
                  <span className="text-[#e49b76]">{t("blog.featuredLabel")}</span>
                </div>
                <span className="rounded-full border border-white/12 bg-white/[0.05] px-3 py-1 font-mono text-xs font-semibold text-white/70">
                  {featuredArticle.index}
                </span>
              </div>

              <h2 className="font-display mt-5 text-2xl font-semibold leading-tight tracking-tight text-white sm:text-3xl">
                {t(featuredArticle.title)}
              </h2>
              <p className="mt-3 text-sm leading-7 text-white/68">
                {t(featuredArticle.summary)}
              </p>

              <div className="mt-5 space-y-2.5">
                {featuredArticle.takeawayKeys.map((key, index) => (
                  <div
                    key={key}
                    className="grid gap-3 rounded-2xl border border-white/[0.08] bg-white/[0.03] px-4 py-3 sm:grid-cols-[36px_minmax(0,1fr)] sm:items-start"
                  >
                    <span className="font-mono text-xs font-bold text-[#86c8bc]">
                      0{index + 1}
                    </span>
                    <p className="text-xs leading-6 text-white/80">{t(key)}</p>
                  </div>
                ))}
              </div>

              <div className="mt-5 flex flex-wrap items-center justify-between gap-4 border-t border-white/10 pt-5">
                <span className="text-xs font-medium text-white/55">{t(featuredArticle.readTime)}</span>
                <Link
                  to={getLocalizedBlogArticlePath(featuredArticle.slug, seoLocale)}
                  className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#f7ecde] transition-colors hover:text-white"
                >
                  {t("blog.readArticleCta")}
                  <ArrowUpRight size={15} />
                </Link>
              </div>
            </motion.article>
          </div>
        </section>

        {/* Decision & Playbook Track */}
        <section className="mx-auto max-w-7xl px-4 pt-16 lg:px-8 lg:pt-20">
          <SectionReveal>
            <div className="max-w-3xl">
              <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                {t("blog.buyingTrackEyebrow")}
              </p>
              <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                {t("blog.buyingTrackTitle")}
              </h2>
              <p className="mt-3 text-base leading-7 text-white/64">
                {t("blog.buyingTrackSubtitle")}
              </p>
            </div>
          </SectionReveal>

          <div className="mt-10 grid gap-4 lg:grid-cols-3">
            {decisionArticles.map((article, index) => (
              <SectionReveal key={article.slug} delay={index * 0.05}>
                <Link
                  to={getLocalizedBlogArticlePath(article.slug, seoLocale)}
                  className="group flex h-full flex-col justify-between rounded-3xl border border-white/10 bg-gradient-to-b from-white/[0.05] to-white/[0.02] p-6 transition-all hover:border-white/22 hover:bg-white/[0.06]"
                >
                  <div>
                    <div className="flex items-center justify-between gap-3">
                      <span className="rounded-full border border-white/10 bg-white/[0.05] px-3 py-0.5 text-[11px] font-semibold text-[#86c8bc]">
                        {t(article.category)}
                      </span>
                      <span className="font-mono text-xs text-white/45">{article.index}</span>
                    </div>
                    <h3 className="font-display mt-4 text-xl font-semibold leading-7 text-white group-hover:text-[#f7ecde]">
                      {t(article.title)}
                    </h3>
                    <p className="mt-3 text-sm leading-6 text-white/64">
                      {t(article.summary)}
                    </p>
                    <div className="mt-4 rounded-2xl border border-white/[0.08] bg-[#07111c]/80 p-3.5 text-xs leading-6 text-white/75">
                      {t(article.highlight)}
                    </div>
                  </div>
                  <div className="mt-5 flex items-center justify-between border-t border-white/10 pt-4 text-xs font-semibold text-white/60">
                    <span>{t(article.readTime)}</span>
                    <span className="inline-flex items-center gap-1.5 text-[#f7ecde] transition-transform group-hover:translate-x-0.5">
                      {t("blog.readArticleCta")}
                      <ArrowRight size={14} />
                    </span>
                  </div>
                </Link>
              </SectionReveal>
            ))}
          </div>
        </section>

        {/* Full Article Directory with Interactive Topic Filter */}
        <section className="mx-auto max-w-7xl px-4 pt-20 lg:px-8">
          <SectionReveal>
            <div className="flex flex-col gap-5 border-b border-white/10 pb-6 lg:flex-row lg:items-end lg:justify-between">
              <div className="max-w-3xl">
                <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                  {t("blog.libraryTitle")}
                </p>
                <h2 className="font-display mt-2.5 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
                  {t("blog.librarySubtitle")}
                </h2>
              </div>
              <div className="flex flex-wrap gap-2">
                {filters.map((item) => {
                  const active = topic === item.id;
                  return (
                    <button
                      key={item.id}
                      type="button"
                      onClick={() => setTopic(item.id)}
                      className={`rounded-full border px-3.5 py-1.5 text-xs font-semibold transition-all ${
                        active
                          ? "border-[#f7ecde] bg-[#f7ecde] text-[#07111c]"
                          : "border-white/12 bg-white/[0.04] text-white/70 hover:border-white/25 hover:text-white"
                      }`}
                    >
                      {isZh ? item.zh : item.en}
                    </button>
                  );
                })}
              </div>
            </div>
          </SectionReveal>

          <div className="mt-8 overflow-hidden rounded-3xl border border-white/10 bg-[#0b1624]/75">
            {filteredArticles.map((article) => (
              <Link
                key={article.slug}
                to={getLocalizedBlogArticlePath(article.slug, seoLocale)}
                className="group grid gap-4 border-t border-white/[0.07] px-6 py-5 transition-colors first:border-t-0 hover:bg-white/[0.04] sm:px-7 lg:grid-cols-[96px_minmax(0,0.9fr)_minmax(0,1.1fr)_auto] lg:items-center"
              >
                <div className="flex items-center justify-between gap-3 lg:block">
                  <div className="font-mono text-2xl font-semibold text-white/30">
                    {article.index}
                  </div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.16em] text-[#86c8bc]">
                    {t(article.category)}
                  </p>
                </div>

                <div>
                  <h3 className="font-display text-lg font-semibold leading-6 text-white group-hover:text-[#f7ecde]">
                    {t(article.title)}
                  </h3>
                  <p className="mt-1.5 text-xs font-medium text-white/45">{t(article.readTime)}</p>
                </div>

                <p className="text-sm leading-6 text-white/64">{t(article.summary)}</p>

                <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#f7ecde] transition-transform group-hover:translate-x-0.5">
                  {t("blog.readArticleCta")}
                  <ArrowUpRight size={14} />
                </span>
              </Link>
            ))}
          </div>
        </section>

        {/* Editorial Principles & Reader Paths */}
        <section className="mx-auto max-w-7xl px-4 pt-20 lg:px-8">
          <SectionReveal>
            <div className="overflow-hidden rounded-[2rem] border border-white/10 bg-white/[0.03]">
              <div className="grid gap-10 px-6 py-8 lg:grid-cols-[minmax(0,1fr)_minmax(320px,0.94fr)] lg:px-8 lg:py-10">
                <div>
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#c96f45]/18 text-[#e49b76]">
                      <Orbit size={18} />
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
                        {t("blog.principlesEyebrow")}
                      </p>
                      <h2 className="font-display mt-1 text-2xl font-semibold tracking-tight text-white">
                        {t("blog.principlesTitle")}
                      </h2>
                    </div>
                  </div>

                  <div className="mt-6">
                    {BLOG_PRINCIPLES.map((item, index) => (
                      <div
                        key={item.title}
                        className="grid gap-3 border-t border-white/[0.08] py-4 sm:grid-cols-[44px_minmax(0,1fr)]"
                      >
                        <div className="font-mono text-lg font-semibold text-[#86c8bc]">
                          0{index + 1}
                        </div>
                        <div>
                          <h3 className="font-display text-lg font-semibold text-white">
                            {t(item.title)}
                          </h3>
                          <p className="mt-2 text-sm leading-7 text-white/64">
                            {t(item.description)}
                          </p>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>

                <div className="rounded-3xl border border-white/10 bg-[#06101b] p-6">
                  <div className="flex items-center gap-3">
                    <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[#86c8bc]/15 text-[#86c8bc]">
                      <Radar size={18} />
                    </div>
                    <div>
                      <p className="text-[11px] font-semibold uppercase tracking-[0.2em] text-[#86c8bc]">
                        {t("blog.readingPathsEyebrow")}
                      </p>
                      <h2 className="font-display mt-1 text-2xl font-semibold tracking-tight text-white">
                        {t("blog.readingPathsTitle")}
                      </h2>
                    </div>
                  </div>

                  <div className="mt-6 space-y-3">
                    {BLOG_READER_PATHS.map((item) => (
                      <div key={item.title} className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-4">
                        <h3 className="font-display text-base font-semibold text-white">
                          {t(item.title)}
                        </h3>
                        <p className="mt-1.5 text-xs leading-6 text-white/64">
                          {t(item.description)}
                        </p>
                      </div>
                    ))}
                  </div>

                  <div className="mt-6 flex items-center justify-between border-t border-white/10 pt-5">
                    <Link
                      to={getLandingPath(seoLocale)}
                      className="inline-flex items-center gap-1.5 text-xs font-semibold text-white/70 transition hover:text-white"
                    >
                      {t("blog.homeCta")}
                      <ArrowUpRight size={14} />
                    </Link>
                    <Link
                      to="/signup"
                      className="inline-flex items-center gap-1.5 rounded-full bg-[#f7ecde] px-4 py-2 text-xs font-semibold text-[#081b2b] transition hover:bg-white"
                    >
                      {t("landing.workspaceCta")}
                      <ArrowRight size={13} />
                    </Link>
                  </div>
                </div>
              </div>
            </div>
          </SectionReveal>
        </section>

        <div className="mx-auto max-w-7xl px-4 pt-14 lg:px-8">
          <SiteFooter variant="public" />
        </div>
      </main>
    </div>
  );
}
