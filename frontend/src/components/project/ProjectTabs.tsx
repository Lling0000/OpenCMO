import { useEffect, useRef, useState } from "react";
import { Link, useLocation } from "react-router";
import {
  BarChart3,
  BookOpen,
  ChevronDown,
  FileText,
  Gauge,
  Github,
  LayoutDashboard,
  MessageSquare,
  MoreHorizontal,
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

interface MoreGroup {
  labelKey: TranslationKey;
  items: NavTab[];
}

const PRIMARY_TABS: NavTab[] = [
  { path: "", labelKey: "project.overview", icon: LayoutDashboard },
  { path: "/geo", labelKey: "project.geo", icon: Sparkles, badge: "AI" },
  { path: "/seo", labelKey: "project.seo", icon: Gauge },
  { path: "/serp", labelKey: "project.serp", icon: Search },
  { path: "/community", labelKey: "project.community", icon: MessageSquare },
  { path: "/content", labelKey: "project.content", icon: PenTool },
];

const MORE_TOOL_GROUPS: MoreGroup[] = [
  {
    labelKey: "project.moreGroupInsights",
    items: [
      { path: "/reports", labelKey: "project.reports", icon: FileText },
      { path: "/graph", labelKey: "project.graph", icon: Network },
      { path: "/performance", labelKey: "project.performance", icon: BarChart3 },
    ],
  },
  {
    labelKey: "project.moreGroupAssets",
    items: [
      { path: "/brand-kit", labelKey: "project.brandKit", icon: Palette },
      { path: "/knowledge", labelKey: "knowledge.title", icon: BookOpen },
    ],
  },
  {
    labelKey: "project.moreGroupOps",
    items: [
      { path: "/monitors", labelKey: "project.monitors", icon: Radio },
      { path: "/github-leads", labelKey: "project.githubLeads", icon: Github },
    ],
  },
];

const ALL_MORE_ITEMS: NavTab[] = MORE_TOOL_GROUPS.flatMap((group) => group.items);

export function ProjectTabs({ projectId }: { projectId: number }) {
  const { pathname } = useLocation();
  const { t } = useI18n();
  const base = `/projects/${projectId}`;
  const [moreOpen, setMoreOpen] = useState(false);
  const dropdownRef = useRef<HTMLDivElement>(null);

  const activeMoreTab = ALL_MORE_ITEMS.find((item) => pathname === `${base}${item.path}`);

  useEffect(() => {
    setMoreOpen(false);
  }, [pathname]);

  useEffect(() => {
    if (!moreOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target as Node)) {
        setMoreOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMoreOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [moreOpen]);

  const ActiveMoreIcon = activeMoreTab?.icon ?? MoreHorizontal;

  return (
    <nav aria-label="Project navigation" className="mb-5">
      <div className="flex items-center justify-between gap-2 rounded-2xl border border-slate-200/80 bg-white/95 p-1.5 shadow-xs">
        {/* Single-row 6 primary tabs */}
        <div className="flex min-w-0 flex-1 items-center gap-1 overflow-x-auto">
          {PRIMARY_TABS.map(({ path, labelKey, icon: Icon, badge }) => {
            const to = `${base}${path}`;
            const active = pathname === to;
            return (
              <Link
                key={path || "overview"}
                to={to}
                className={`inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-xl px-3.5 py-2 text-xs font-semibold transition-all duration-150 sm:text-[13px] ${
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

        {/* Grouped "More tools" dropdown outside overflow-x container */}
        <div ref={dropdownRef} className="relative shrink-0">
          <button
            type="button"
            aria-haspopup="menu"
            aria-expanded={moreOpen}
            onClick={() => setMoreOpen((open) => !open)}
            className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-xl px-3 py-2 text-xs font-semibold transition-all duration-150 sm:text-[13px] ${
              activeMoreTab
                ? "bg-slate-950 text-white shadow-sm"
                : moreOpen
                  ? "bg-slate-100 text-slate-950"
                  : "text-slate-600 hover:bg-slate-100/80 hover:text-slate-950"
            }`}
          >
            <ActiveMoreIcon
              size={14}
              className={activeMoreTab ? "text-[#e49b76]" : "text-slate-400"}
            />
            <span>{activeMoreTab ? t(activeMoreTab.labelKey) : t("project.moreTools")}</span>
            <ChevronDown
              size={13}
              className={`transition-transform duration-150 ${
                activeMoreTab ? "text-white/75" : "text-slate-400"
              } ${moreOpen ? "rotate-180" : ""}`}
            />
          </button>

          {moreOpen && (
            <div
              role="menu"
              className="absolute right-0 top-11 z-40 w-60 overflow-hidden rounded-2xl border border-slate-200/90 bg-white p-1.5 shadow-xl shadow-slate-900/10"
            >
              {MORE_TOOL_GROUPS.map((group, groupIndex) => (
                <div
                  key={group.labelKey}
                  className={groupIndex > 0 ? "mt-1.5 border-t border-slate-100 pt-1.5" : ""}
                >
                  <p className="px-2.5 py-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                    {t(group.labelKey)}
                  </p>
                  <div className="space-y-0.5">
                    {group.items.map(({ path, labelKey, icon: Icon }) => {
                      const to = `${base}${path}`;
                      const active = pathname === to;
                      return (
                        <Link
                          key={path}
                          to={to}
                          role="menuitem"
                          onClick={() => setMoreOpen(false)}
                          className={`flex items-center gap-2.5 rounded-xl px-2.5 py-2 text-xs font-medium transition-colors ${
                            active
                              ? "bg-slate-950 text-white"
                              : "text-slate-600 hover:bg-slate-100 hover:text-slate-950"
                          }`}
                        >
                          <Icon
                            size={14}
                            className={active ? "text-[#e49b76]" : "text-slate-400"}
                          />
                          <span className="truncate">{t(labelKey)}</span>
                        </Link>
                      );
                    })}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </nav>
  );
}
