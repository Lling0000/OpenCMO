import { ArrowLeft, ArrowRight, ArrowUpRight, NotebookPen, ScrollText, Sparkles } from "lucide-react";
import { Link, Navigate, useParams } from "react-router";
import { SiteFooter } from "../components/layout/SiteFooter";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SectionReveal } from "../components/marketing/SectionReveal";
import {
  BLOG_ARTICLES,
  PUBLIC_HOME_NAV,
  findBlogArticleBySlug,
  getBlogIndexPath,
  getLocalizedBlogArticlePath,
  getSampleAuditPath,
} from "../content/marketing";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { usePublicSeoLocale } from "../hooks/usePublicSeoLocale";
import { useI18n } from "../i18n";

export function BlogArticlePage() {
  const { slug = "" } = useParams();
  const { t, locale } = useI18n();
  const isZh = locale === "zh";
  const seoLocale = usePublicSeoLocale();
  const article = findBlogArticleBySlug(slug);

  usePublicPageMetadata({
    title: article ? `${t(article.title)} | OpenCMO Blog` : t("blog.metaTitle"),
    description: article ? t(article.summary) : t("blog.metaDescription"),
    basePath: article ? `/blog/${article.slug}` : "/blog",
  });

  if (!article) {
    return <Navigate to={getBlogIndexPath(seoLocale)} replace />;
  }

  const relatedArticles = BLOG_ARTICLES.filter((item) => item.slug !== article.slug).slice(0, 3);
  const sampleAuditHref = getSampleAuditPath(seoLocale);

  return (
    <div className="min-h-screen bg-[#07111c] text-white">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main className="pb-16">
        {/* Article Hero */}
        <section className="relative overflow-hidden border-b border-white/[0.08] bg-hero-spotlight">
          <div className="relative mx-auto max-w-5xl px-4 py-14 lg:px-8 lg:py-20">
            <Link
              to={getBlogIndexPath(seoLocale)}
              className="inline-flex items-center gap-2 rounded-full border border-white/14 bg-white/[0.05] px-4 py-2 text-xs font-semibold text-white/85 transition-colors hover:border-white/28 hover:bg-white/[0.1] hover:text-white"
            >
              <ArrowLeft size={14} />
              {t("landing.navBlog")}
            </Link>

            <article className="mt-7">
              <div className="flex flex-wrap items-center gap-3 text-xs text-[#e49b76]">
                <span className="rounded-full border border-[#86c8bc]/30 bg-[#86c8bc]/12 px-3 py-1 font-semibold uppercase tracking-[0.16em] text-[#86c8bc]">
                  {t(article.category)}
                </span>
                <span className="inline-flex items-center gap-1.5 text-white/60">
                  <NotebookPen size={14} />
                  {t(article.readTime)}
                </span>
              </div>

              <h1 className="font-display text-balance mt-5 max-w-4xl text-3xl font-semibold leading-[1.12] tracking-tight text-white sm:text-5xl">
                {t(article.title)}
              </h1>
              <p className="mt-5 max-w-3xl text-base leading-8 text-white/70 sm:text-lg">
                {t(article.summary)}
              </p>
              <div className="mt-6 rounded-2xl border border-[#86c8bc]/25 bg-[#86c8bc]/[0.07] p-5 text-sm leading-7 text-emerald-100 sm:text-base">
                {t(article.highlight)}
              </div>
            </article>
          </div>
        </section>

        {/* Body + Sticky Reader Sidebar */}
        <SectionReveal className="mx-auto max-w-5xl px-4 pt-12 lg:px-8">
          <div className="grid gap-6 lg:grid-cols-[290px_minmax(0,1fr)]">
            <aside className="space-y-4 lg:sticky lg:top-24 lg:self-start">
              <div className="rounded-2xl border border-white/10 bg-white/[0.04] p-5">
                <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#e49b76]">
                  {t("blog.audienceLabel")}
                </p>
                <p className="mt-2.5 text-xs leading-6 text-white/75">
                  {t(article.audience)}
                </p>
                <div className="mt-4 border-t border-white/10 pt-4">
                  <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#86c8bc]">
                    {t("blog.thesisLabel")}
                  </p>
                  <p className="mt-2.5 text-xs leading-6 text-white/78">
                    {t(article.thesis)}
                  </p>
                </div>
              </div>

              <div className="rounded-2xl border border-white/10 bg-white/[0.03] p-5">
                <div className="flex items-center gap-2 text-xs font-semibold text-white/90">
                  <ScrollText size={14} className="text-[#86c8bc]" />
                  <span>{t("blog.takeawaysLabel")}</span>
                </div>
                <ul className="mt-3.5 space-y-2.5">
                  {article.takeawayKeys.map((key, idx) => (
                    <li key={key} className="flex items-start gap-2.5 text-xs leading-6 text-white/70">
                      <span className="font-mono font-bold text-[#86c8bc]">0{idx + 1}</span>
                      <span>{t(key)}</span>
                    </li>
                  ))}
                </ul>
              </div>

              {/* Contextual Product CTA */}
              <div className="rounded-2xl border border-[#c96f45]/35 bg-gradient-to-b from-[#c96f45]/15 to-white/[0.03] p-5">
                <div className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-[0.16em] text-[#e49b76]">
                  <Sparkles size={13} />
                  {isZh ? "立即用你的网站实测" : "Test your site free"}
                </div>
                <p className="mt-2 text-xs leading-6 text-white/75">
                  {isZh
                    ? "免邀请码免费试用 OpenCMO：同步查清技术 SEO、豆包/DeepSeek/ChatGPT 8 大引擎引用份额与信源缺口。"
                    : "Start a free trial with zero invite code: audit technical SEO and 8-engine AI citations (Doubao, DeepSeek, ChatGPT, Perplexity)."}
                </p>
                <div className="mt-4 flex flex-col gap-2">
                  <Link
                    to="/signup"
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-full bg-[#f7ecde] px-4 py-2.5 text-xs font-semibold text-[#081b2b] transition hover:bg-white"
                  >
                    {isZh ? "免费检测我的网站" : "Audit my website free"}
                    <ArrowRight size={13} />
                  </Link>
                  <Link
                    to={sampleAuditHref}
                    className="inline-flex w-full items-center justify-center gap-1.5 rounded-full border border-white/15 bg-white/[0.05] px-4 py-2 text-xs font-semibold text-white/85 transition hover:border-white/25 hover:text-white"
                  >
                    {t("landing.sampleCta")}
                  </Link>
                </div>
              </div>
            </aside>

            <article className="rounded-3xl border border-white/10 bg-[#0b1624]/90 p-6 shadow-[0_18px_60px_rgba(0,0,0,0.28)] sm:p-9">
              <div className="space-y-8">
                {article.sections.map((section, idx) => (
                  <section
                    key={section.title}
                    className="border-b border-white/[0.08] pb-8 last:border-none last:pb-0"
                  >
                    <p className="font-mono text-[11px] font-semibold text-[#86c8bc]">0{idx + 1}</p>
                    <h2 className="font-display mt-2 text-2xl font-semibold tracking-tight text-white sm:text-[1.75rem]">
                      {t(section.title)}
                    </h2>
                    <p className="mt-4 text-base leading-8 text-white/76">
                      {t(section.body)}
                    </p>
                  </section>
                ))}
              </div>
            </article>
          </div>
        </SectionReveal>

        {/* Related Articles */}
        <SectionReveal className="mx-auto max-w-5xl px-4 pt-16 lg:px-8">
          <div className="flex flex-col gap-4 border-b border-white/10 pb-6 lg:flex-row lg:items-end lg:justify-between">
            <div className="max-w-3xl">
              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-[#e49b76]">
                {t("blog.libraryTitle")}
              </p>
              <h2 className="font-display mt-2.5 text-2xl font-semibold tracking-tight text-white sm:text-3xl">
                {t("blog.deepDiveSubtitle")}
              </h2>
            </div>
            <Link
              to={getBlogIndexPath(seoLocale)}
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-[#f7ecde] transition-colors hover:text-white"
            >
              {t("landing.navBlog")}
              <ArrowUpRight size={15} />
            </Link>
          </div>

          <div className="mt-8 grid gap-4 md:grid-cols-3">
            {relatedArticles.map((item) => (
              <Link
                key={item.slug}
                to={getLocalizedBlogArticlePath(item.slug, seoLocale)}
                className="group flex flex-col justify-between rounded-2xl border border-white/10 bg-white/[0.03] p-5 transition-all hover:border-white/22 hover:bg-white/[0.06]"
              >
                <div>
                  <p className="text-[11px] font-semibold uppercase tracking-[0.18em] text-[#86c8bc]">
                    {t(item.category)}
                  </p>
                  <h3 className="font-display mt-3 text-lg font-semibold leading-6 tracking-tight text-white group-hover:text-[#f7ecde]">
                    {t(item.title)}
                  </h3>
                  <p className="mt-2.5 line-clamp-3 text-xs leading-6 text-white/64">
                    {t(item.summary)}
                  </p>
                </div>
                <div className="mt-4 flex items-center justify-between border-t border-white/10 pt-3.5 text-xs font-semibold text-white/60">
                  <span>{t(item.readTime)}</span>
                  <span className="inline-flex items-center gap-1 text-[#f7ecde]">
                    {t("blog.readArticleCta")}
                    <ArrowUpRight size={14} className="transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </SectionReveal>

        <div className="mx-auto max-w-5xl px-4 pt-12 lg:px-8">
          <SiteFooter variant="public" />
        </div>
      </main>
    </div>
  );
}
