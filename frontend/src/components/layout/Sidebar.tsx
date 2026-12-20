import { useState } from "react";
import { Link, useLocation } from "react-router";
import {
  LayoutDashboard,
  MessageSquare,
  CheckSquare,
  FolderOpen,
  ShieldCheck,
  Settings,
  Sparkles,
  X,
} from "lucide-react";
import { useQuery } from "@tanstack/react-query";
import { listProjects } from "../../api/projects";
import { useSettings } from "../../hooks/useSettings";
import { getEffectiveKeyStatus } from "../../api/userKeys";
import { useI18n } from "../../i18n";
import type { TranslationKey } from "../../i18n";
import { SettingsDialog } from "../settings/SettingsDialog";
import { useAuth } from "../auth/useAuth";
import { formatPlanLabel } from "../../utils/plan";

const NAV: { to: string; labelKey: TranslationKey; icon: typeof LayoutDashboard }[] = [
  { to: "/console", labelKey: "nav.dashboard", icon: LayoutDashboard },
  { to: "/approvals", labelKey: "nav.approvals", icon: CheckSquare },
  { to: "/chat", labelKey: "nav.aiChat", icon: MessageSquare },
];

export function Sidebar({
  open,
  onClose,
}: {
  open: boolean;
  onClose: () => void;
}) {
  const { pathname } = useLocation();
  const { t } = useI18n();
  const { isAdmin, account } = useAuth();
  const [showSettings, setShowSettings] = useState(false);
  const settingsQuery = useSettings();
  const keyStatus = getEffectiveKeyStatus(settingsQuery.data);
  const needsSetup = !keyStatus.effective.llm;
  const { data: projects } = useQuery({
    queryKey: ["projects"],
    queryFn: listProjects,
  });

  return (
    <>
      <aside
        className={`fixed inset-y-0 left-0 z-30 flex w-64 transform flex-col border-r border-slate-200/80 bg-[#f8fafc] transition-transform duration-200 lg:static lg:translate-x-0 ${
          open ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-14 shrink-0 items-center justify-between border-b border-slate-200/60 px-4">
          <Link to="/console" className="group flex items-center gap-2.5 leading-tight" onClick={onClose}>
            <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-gradient-to-br from-[#d97c52] to-[#b85a32] text-white shadow-sm transition-transform group-hover:scale-105">
              <Sparkles size={15} />
            </span>
            <span className="font-display text-base font-semibold tracking-tight text-slate-900">OpenCMO</span>
          </Link>
          <button
            type="button"
            aria-label="Close sidebar"
            className="rounded-lg p-1 text-slate-400 transition-colors hover:bg-slate-200/60 hover:text-slate-800 lg:hidden"
            onClick={onClose}
          >
            <X size={18} />
          </button>
        </div>

        <nav className="shrink-0 space-y-1 p-3">
          {[...NAV, ...(isAdmin ? [{ to: "/admin", labelKey: "trial.adminNav" as TranslationKey, icon: ShieldCheck }] : [])].map(({ to, labelKey, icon: Icon }) => {
            const active = to === "/console" ? pathname === to || pathname === "/workspace" : pathname.startsWith(to);
            return (
              <Link
                key={to}
                to={to}
                onClick={onClose}
                className={`flex items-center gap-3 rounded-xl px-3 py-2 text-[13.5px] font-medium transition-all duration-150 ${
                  active
                    ? "bg-slate-900 text-white shadow-sm"
                    : "text-slate-600 hover:bg-slate-200/60 hover:text-slate-900 active:scale-[0.98]"
                }`}
              >
                <Icon size={17} className={`shrink-0 transition-colors ${active ? "text-[#f7ecde]" : "text-slate-400"}`} />
                {t(labelKey)}
              </Link>
            );
          })}
        </nav>

        <div className="flex-1 overflow-y-auto px-3 pt-2 pb-2">
          {projects && projects.length > 0 && (
            <div className="border-t border-slate-200/70 pt-3">
              <p className="mb-1.5 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
                {t("nav.projects")}
              </p>
              <div className="space-y-0.5">
                {projects.map((p) => {
                  const projectActive =
                    pathname === `/projects/${p.id}` || pathname.startsWith(`/projects/${p.id}/`);
                  return (
                    <Link
                      key={p.id}
                      to={`/projects/${p.id}`}
                      onClick={onClose}
                      className={`group flex items-center gap-2 rounded-lg px-3 py-1.5 text-[13px] transition-all duration-200 ${
                        projectActive
                          ? "bg-slate-900/[0.07] font-semibold text-slate-950"
                          : "text-slate-600 hover:bg-black/[0.03] hover:text-slate-900"
                      }`}
                    >
                      <FolderOpen
                        size={14}
                        className={`shrink-0 transition-colors ${
                          projectActive ? "text-slate-900" : "text-slate-400 group-hover:text-slate-600"
                        }`}
                      />
                      <span className="truncate">{p.brand_name}</span>
                    </Link>
                  );
                })}
              </div>
            </div>
          )}
        </div>

        {/* Settings button at bottom */}
        <div className="shrink-0 border-t border-slate-200/60 p-3">
          {account && (
            <div className="mb-2 rounded-xl bg-white px-3 py-2 text-xs text-slate-500 ring-1 ring-slate-200/80">
              <p className="truncate font-semibold text-slate-700">{account.name}</p>
              <p className="mt-0.5 text-[11px] text-slate-500">{formatPlanLabel(account.plan, t)}</p>
            </div>
          )}
          <button
            onClick={() => setShowSettings(true)}
            className="group flex w-full items-center gap-3 rounded-lg px-3 py-2 text-[14px] font-medium text-slate-600 transition-all duration-200 hover:bg-black/[0.03] hover:text-slate-900 active:scale-[0.98]"
          >
            <span className="relative">
              <Settings size={18} className="transition-transform group-hover:rotate-45 text-slate-500 group-hover:text-slate-700" />
              {needsSetup && (
                <span className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-rose-500" />
              )}
            </span>
            {t("settings.title")}
          </button>
        </div>
      </aside>

      {showSettings && <SettingsDialog onClose={() => setShowSettings(false)} />}
    </>
  );
}
