import { ArrowRight, CheckCircle2, Github, Sparkles } from "lucide-react";
import { Link } from "react-router";
import { PublicSiteHeader } from "../components/marketing/PublicSiteHeader";
import { SiteFooter } from "../components/layout/SiteFooter";
import { HostedWaitlist } from "../components/marketing/HostedWaitlist";
import { useI18n } from "../i18n";
import { usePublicPageMetadata } from "../hooks/usePublicPageMetadata";
import { PUBLIC_HOME_NAV } from "../content/marketing";

const GITHUB_REPO_URL = "https://github.com/Lling0000/OpenCMO";

/**
 * Standalone /hosted page: promotes the live no-invite-code free trial first,
 * and preserves the waitlist form for team/high-quota hosted notifications.
 */
export function HostedWaitlistPage() {
  const { t, locale } = useI18n();
  const isZh = locale === "zh";

  usePublicPageMetadata({
    title: t("landing.hosted.title"),
    description: t("landing.hosted.subtitle"),
    basePath: "/hosted",
  });

  return (
    <div className="min-h-screen bg-[#07111c] text-white bg-hero-spotlight">
      <PublicSiteHeader items={PUBLIC_HOME_NAV} theme="dark" />

      <main className="mx-auto max-w-5xl px-4 py-16 lg:px-8 lg:py-24">
        {/* Live Free Trial Callout */}
        <div className="mx-auto max-w-2xl rounded-3xl border border-[#86c8bc]/35 bg-[#86c8bc]/[0.08] p-6 text-center shadow-[0_20px_60px_rgba(0,0,0,0.3)] sm:p-8">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#86c8bc]/35 bg-[#86c8bc]/15 px-3.5 py-1 text-xs font-semibold text-[#86c8bc]">
            <Sparkles size={13} />
            {isZh ? "个人托管版已开放 · 免邀请码直接注册" : "Personal Hosted Trial Is Live · Zero Invite Code"}
          </div>
          <h1 className="font-display mt-4 text-3xl font-semibold leading-tight text-white sm:text-4xl">
            {isZh
              ? "不用等待，现在就能免费开启你的 SEO + GEO 控制台。"
              : "No wait needed—launch your personal SEO + GEO console right now."}
          </h1>
          <p className="mt-3 text-sm leading-6 text-white/70">
            {isZh
              ? "无需信用卡、无需邀请码，注册即得 14 天免费试用（支持 3 个项目、每日 3 次全渠道扫描，覆盖豆包等 8 大 AI 引擎）。"
              : "No credit card or invite code required—get an isolated 14-day trial with 3 projects and 3 daily scans across Doubao + 7 AI engines."}
          </p>
          <div className="mt-6 flex flex-wrap items-center justify-center gap-3">
            <Link
              to="/signup"
              className="inline-flex items-center gap-2 rounded-full bg-[#f7ecde] px-6 py-3 text-sm font-semibold text-[#081b2b] transition hover:bg-white"
            >
              {isZh ? "立即免费试用" : "Start free trial now"}
              <ArrowRight size={15} />
            </Link>
            <a
              href={GITHUB_REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-3 text-sm font-semibold text-white/90 transition hover:border-white/28 hover:bg-white/[0.1]"
            >
              <Github size={15} />
              {isZh ? "开源自部署 (Apache 2.0)" : "Self-host (Apache 2.0)"}
            </a>
          </div>
          <div className="mt-5 flex flex-wrap items-center justify-center gap-4 text-xs text-white/60">
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 size={13} className="text-[#86c8bc]" />
              {isZh ? "豆包 · DeepSeek · 通义千问 · Kimi" : "Doubao · DeepSeek · Qwen · Kimi"}
            </span>
            <span className="inline-flex items-center gap-1.5">
              <CheckCircle2 size={13} className="text-[#86c8bc]" />
              {isZh ? "ChatGPT · 谷歌 Gemini · Claude · Perplexity" : "ChatGPT · Google Gemini · Claude · Perplexity"}
            </span>
          </div>
        </div>

        {/* Team / High-Quota Notification Form */}
        <div className="mt-10">
          <HostedWaitlist variant="page" headingAs="h2" />
        </div>
      </main>

      <div className="mx-auto max-w-7xl px-4 lg:px-8">
        <SiteFooter variant="public" />
      </div>
    </div>
  );
}
