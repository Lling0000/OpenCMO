import { Link, useLocation } from "react-router";
import {
  Activity,
  BarChart3,
  BookOpen,
  FileText,
  Gauge,
  Github,
  LayoutDashboard,
  MessageSquare,
  Network,
  Palette,
  PenTool,
  Radio,
  Search,
  Sparkles,
  type LucideIcon,
} from "lucide-react";
import { useI18n } from "../../i18n";
import type { TranslationKey } from "../../i18n";

interface NavTab {
  path: string;
  labelKey: TranslationKey;
  icon: LucideIcon;
  badge?: string;
}

const PRIMARY_SEO_GEO_TABS: NavTab[] = [
  { path: "", labelKey: "project.overview", icon: LayoutDashboard },
  { path: "/geo", labelKey: "project.geo", icon: Sparkles, badge: "GEO" },
  { path: "/seo", labelKey: "project.seo", icon: Gauge },
  { path: "/serp", labelKey: "project.serp", icon: Search },
  { path: "/community", labelKey: "project.community", icon: MessageSquare },
  { path: "/graph", labelKey: "project.graph", icon: Network },
  { path: "/reports", labelKey: "project.reports", icon: FileText },
];

const SECONDARY_OPS_TABS: NavTab[] = [
  { path: "/content", labelKey: "project.content", icon: PenTool },
  { path: "/knowledge", labelKey: "knowledge.title", icon: BookOpen },
  { path: "/brand-kit", labelKey: "project.brandKit", icon: Palette },
  { path: "/monitors", labelKey: "project.monitors", icon: Radio },
  { path: "/performance", labelKey: "project.performance", icon: BarChart3 },
  { path: "/github-leads", labelKey: "project.githubLeads", icon: Github },
];

export function ProjectTabs({ projectId }: { projectId: number }) {
  const { pathname } = useLocation();
  const { t } = useI18n();
  const base = `/projects/${projectId}`;

  return (
    <nav aria-label="Project navigation" className="mb-6 space-y-2">
      {/* Primary Vertical SEO + GEO Workflow Bar */}
      <div className="flex items-center gap-1 overflow-x-auto rounded-2xl border border-slate-200/80 bg-white/95 p-1.5 shadow-xs">
        {PRIMARY_SEO_GEO_TABS.map(({ path, labelKey, icon: Icon, badge }) => {
          const to = `${base}${path}`;
          const active = pathname === to;
          return (
            <Link
              key={path || "overview"}
              to={to}
              className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-xl px-3.5 py-2 text-xs font-semibold transition-all duration-200 sm:text-[13px] ${
                active
                  ? "bg-slate-950 text-white shadow-sm"
                  : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-950"
              }`}
            >
              <Icon size={14} className={active ? "text-[#86c8bc]" : "text-slate-400"} />
              <span>{t(labelKey)}</span>
              {badge && (
                <span
                  className={`rounded-md px-1.5 py-0.5 text-[10px] font-bold tracking-wide ${
                    active
                      ? "bg-[#c96f45]/25 text-[#f7ecde]"
                      : "bg-emerald-50 text-emerald-700"
                  }`}
                >
                  {badge}
                </span>
              )}
            </Link>
          );
        })}
      </div>

      {/* Compact Secondary Operations & Assets Strip */}
      <div className="flex flex-wrap items-center gap-1.5 px-0.5">
        <span className="mr-1 inline-flex items-center gap-1 text-[11px] font-semibold uppercase tracking-[0.14em] text-slate-400">
          <Activity size={12} />
          {t("project.tabGroupExecute")}
        </span>
        {SECONDARY_OPS_TABS.map(({ path, labelKey, icon: Icon }) => {
          const to = `${base}${path}`;
          const active = pathname === to;
          return (
            <Link
              key={path}
              to={to}
              className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-lg border px-2.5 py-1 text-xs font-medium transition-all ${
                active
                  ? "border-slate-900 bg-slate-900 text-white shadow-xs"
                  : "border-slate-200/80 bg-white/80 text-slate-600 hover:border-slate-300 hover:bg-white hover:text-slate-950"
              }`}
            >
              <Icon size={12} className={active ? "text-[#e49b76]" : "text-slate-400"} />
              <span>{t(labelKey)}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
