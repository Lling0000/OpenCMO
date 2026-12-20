import { Code2, ExternalLink, GitFork, Github, KeyRound, Scale, Star, Users } from "lucide-react";
import { useI18n } from "../../i18n";
import { useGitHubStats } from "../../hooks/useGitHubStats";
import { utcDate } from "../../utils/time";

const GITHUB_REPO = "https://github.com/Lling0000/OpenCMO";

function relativeTimeFrom(iso: string, locale: string): string {
  try {
    const then = utcDate(iso).getTime();
    const now = Date.now();
    const diffSec = Math.round((now - then) / 1000);

    const rtf = new Intl.RelativeTimeFormat(locale === "zh" ? "zh-CN" : locale, {
      numeric: "auto",
    });

    const ranges: Array<[Intl.RelativeTimeFormatUnit, number]> = [
      ["year", 365 * 24 * 3600],
      ["month", 30 * 24 * 3600],
      ["week", 7 * 24 * 3600],
      ["day", 24 * 3600],
      ["hour", 3600],
      ["minute", 60],
    ];
    for (const [unit, secs] of ranges) {
      if (Math.abs(diffSec) >= secs) {
        return rtf.format(-Math.round(diffSec / secs), unit);
      }
    }
    return rtf.format(0, "second");
  } catch {
    return iso;
  }
}

function OpenSourceHighlights() {
  const { t } = useI18n();
  const highlights = [
    {
      icon: Scale,
      accent: "bg-[#c96f45]/15 text-[#e49b76]",
      title: t("landing.openSourceCardLicenseTitle"),
      desc: t("landing.openSourceCardLicenseDesc"),
    },
    {
      icon: KeyRound,
      accent: "bg-[#86c8bc]/15 text-[#86c8bc]",
      title: t("landing.openSourceCardQuickstartTitle"),
      desc: t("landing.openSourceCardQuickstartDesc"),
    },
    {
      icon: Code2,
      accent: "bg-indigo-400/15 text-indigo-300",
      title: t("landing.openSourceCardRepoTitle"),
      desc: t("landing.openSourceCardRepoDesc"),
    },
  ];

  return (
    <div className="mt-10 space-y-6">
      <div className="grid gap-4 sm:grid-cols-3">
        {highlights.map((item) => {
          const Icon = item.icon;
          return (
            <div
              key={item.title}
              className="rounded-2xl border border-white/[0.08] bg-white/[0.03] p-5 transition-colors hover:border-white/15 hover:bg-white/[0.05]"
            >
              <div className={`inline-flex h-10 w-10 items-center justify-center rounded-xl ${item.accent}`}>
                <Icon size={18} />
              </div>
              <h3 className="mt-4 font-display text-lg font-semibold text-white">{item.title}</h3>
              <p className="mt-2 text-sm leading-6 text-white/62">{item.desc}</p>
            </div>
          );
        })}
      </div>

      <a
        href={GITHUB_REPO}
        target="_blank"
        rel="noopener noreferrer"
        className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[0.06] px-5 py-2.5 text-sm font-semibold text-white/90 transition-all hover:border-white/25 hover:bg-white/[0.1] hover:text-white"
      >
        <Github size={16} />
        {t("landing.builtInOpen.fallbackStat")}
        <ExternalLink size={14} />
      </a>
    </div>
  );
}

function StatCard({
  icon,
  value,
  label,
}: {
  icon: React.ReactNode;
  value: string;
  label?: string;
}) {
  return (
    <div className="rounded-2xl border border-white/[0.09] bg-white/[0.04] px-6 py-5 transition-colors hover:border-white/18 hover:bg-white/[0.06]">
      <div className="flex items-center gap-3.5 text-white/80">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-white/[0.08] text-[#f7ecde]">
          {icon}
        </div>
        <div className="min-w-0">
          <p className="font-display text-2xl font-semibold tracking-tight text-white tabular-nums">{value}</p>
          {label ? <p className="text-xs text-white/60">{label}</p> : null}
        </div>
      </div>
    </div>
  );
}

export function BuiltInOpen() {
  const { t, locale } = useI18n();
  const { data, isError } = useGitHubStats();

  // Render live metrics only when all live GitHub fields are non-null.
  // Otherwise display verified open-source highlights with zero empty skeleton hang.
  const hasLiveStats =
    !isError
    && Boolean(data)
    && data!.stars !== null
    && data!.contributors !== null
    && data!.last_commit_iso !== null;

  return (
    <section className="border-y border-white/[0.07] bg-[#06101b]">
      <div className="mx-auto max-w-7xl px-4 py-20 lg:px-8">
        <div className="max-w-2xl">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-[#e49b76]">
            {t("landing.openSourceEyebrow")}
          </p>
          <h2 className="font-display text-balance mt-3 text-3xl font-semibold tracking-tight text-white sm:text-4xl">
            {t("landing.builtInOpen.title")}
          </h2>
          <p className="mt-4 text-base leading-7 text-white/66">
            {t("landing.builtInOpen.subtitle")}
          </p>
        </div>

        {hasLiveStats ? (
          <>
            <div className="mt-10 grid gap-4 sm:grid-cols-3">
              <StatCard
                icon={<Star size={18} />}
                value={t("landing.builtInOpen.statStars").replace(
                  "{count}",
                  String(data!.stars),
                )}
              />
              <StatCard
                icon={<GitFork size={18} />}
                value={t("landing.builtInOpen.statLastCommit").replace(
                  "{time}",
                  relativeTimeFrom(data!.last_commit_iso!, locale),
                )}
              />
              <StatCard
                icon={<Users size={18} />}
                value={t("landing.builtInOpen.statContributors").replace(
                  "{count}",
                  String(data!.contributors),
                )}
              />
            </div>
            <div className="mt-8">
              <a
                href={GITHUB_REPO}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-2 text-sm font-semibold text-white/80 transition-colors hover:text-[#f7ecde]"
              >
                {t("landing.builtInOpen.cta")}
              </a>
            </div>
          </>
        ) : (
          <OpenSourceHighlights />
        )}
      </div>
    </section>
  );
}
