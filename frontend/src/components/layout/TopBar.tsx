import { ChevronDown, Globe, LogOut, Menu } from "lucide-react";
import { useAuth } from "../auth/useAuth";
import { useI18n } from "../../i18n";
import { LOCALE_LABELS, SUPPORTED_LOCALES, type Locale } from "../../i18n/locale";
import { NotificationBell } from "./NotificationBell";

export function TopBar({ onMenuClick }: { onMenuClick: () => void }) {
  const { isAuthenticated, logout } = useAuth();
  const { locale, setLocale, t } = useI18n();

  return (
    <header className="sticky top-0 z-20 flex h-16 items-center justify-between border-b border-slate-200/70 bg-white/85 px-4 backdrop-blur-xl transition-colors duration-300">
      <button
        type="button"
        aria-label="Open navigation menu"
        className="rounded-xl p-2 text-slate-500 transition-all hover:bg-slate-100 hover:text-slate-900 active:scale-95 lg:hidden"
        onClick={onMenuClick}
      >
        <Menu size={20} />
      </button>
      <div className="flex-1" />
      <div className="flex items-center gap-2 sm:gap-2.5 pr-1 lg:pr-3">
        <NotificationBell />
        <label className="group relative flex items-center rounded-xl border border-slate-200/80 bg-white text-xs font-medium text-slate-600 transition-colors hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900">
          <Globe size={15} className="pointer-events-none absolute left-2.5 text-slate-400 transition-transform group-hover:rotate-12" />
          <select
            aria-label="Select language"
            value={locale}
            onChange={(event) => setLocale(event.target.value as Locale)}
            className="h-9 cursor-pointer appearance-none rounded-xl bg-transparent pl-8 pr-7 text-xs font-semibold outline-none"
          >
            {SUPPORTED_LOCALES.map((item) => (
              <option key={item} value={item}>
                {LOCALE_LABELS[item]}
              </option>
            ))}
          </select>
          <ChevronDown size={13} className="pointer-events-none absolute right-2 text-slate-400" />
        </label>
        {isAuthenticated && (
          <button
            type="button"
            onClick={logout}
            className="group flex items-center gap-1.5 rounded-xl px-2.5 py-2 text-xs font-medium text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 active:scale-95"
          >
            <LogOut size={15} className="transition-transform group-hover:-translate-x-0.5" />
            <span className="hidden sm:inline">{t("common.logout")}</span>
          </button>
        )}
      </div>
    </header>
  );
}
