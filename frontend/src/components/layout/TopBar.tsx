import { useEffect, useRef, useState } from "react";
import { Check, ChevronDown, Globe, LogOut, Menu } from "lucide-react";
import { useAuth } from "../auth/useAuth";
import { useI18n } from "../../i18n";
import { LOCALE_LABELS, SUPPORTED_LOCALES, type Locale } from "../../i18n/locale";
import { NotificationBell } from "./NotificationBell";

export function TopBar({ onMenuClick }: { onMenuClick: () => void }) {
  const { isAuthenticated, logout } = useAuth();
  const { locale, setLocale, t } = useI18n();
  const [langMenuOpen, setLangMenuOpen] = useState(false);
  const langMenuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!langMenuOpen) return;
    const handleClickOutside = (event: MouseEvent) => {
      if (langMenuRef.current && !langMenuRef.current.contains(event.target as Node)) {
        setLangMenuOpen(false);
      }
    };
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setLangMenuOpen(false);
    };
    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, [langMenuOpen]);

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-slate-200/70 bg-white/85 px-4 backdrop-blur-xl transition-colors duration-300">
      <button
        type="button"
        aria-label="Open navigation menu"
        className="rounded-xl p-2 text-slate-500 transition-all hover:bg-slate-100 hover:text-slate-900 active:scale-95 lg:hidden"
        onClick={onMenuClick}
      >
        <Menu size={20} />
      </button>
      <div className="flex-1" />
      <div className="flex items-center gap-2 pr-1 lg:pr-3">
        <NotificationBell />

        {/* Single unified language switcher */}
        <div ref={langMenuRef} className="relative">
          <button
            type="button"
            aria-label="Select language"
            aria-haspopup="menu"
            aria-expanded={langMenuOpen}
            onClick={() => setLangMenuOpen((open) => !open)}
            className="inline-flex h-8 items-center gap-1.5 rounded-xl border border-slate-200/80 bg-white px-2.5 text-xs font-semibold text-slate-600 transition-colors hover:border-slate-300 hover:bg-slate-50 hover:text-slate-900"
          >
            <Globe size={14} className="text-slate-400" />
            <span>{LOCALE_LABELS[locale]}</span>
            <ChevronDown
              size={13}
              className={`text-slate-400 transition-transform duration-200 ${langMenuOpen ? "rotate-180" : ""}`}
            />
          </button>

          {langMenuOpen && (
            <div
              role="menu"
              className="absolute right-0 top-10 z-40 w-36 overflow-hidden rounded-xl border border-slate-200/90 bg-white p-1 shadow-xl shadow-slate-900/10"
            >
              {SUPPORTED_LOCALES.map((item: Locale) => {
                const active = item === locale;
                return (
                  <button
                    key={item}
                    type="button"
                    role="menuitemradio"
                    aria-checked={active}
                    onClick={() => {
                      setLocale(item);
                      setLangMenuOpen(false);
                    }}
                    className={`flex w-full items-center justify-between rounded-lg px-2.5 py-2 text-left text-xs font-medium transition-colors ${
                      active
                        ? "bg-slate-900 text-white"
                        : "text-slate-600 hover:bg-slate-100 hover:text-slate-900"
                    }`}
                  >
                    <span>{LOCALE_LABELS[item]}</span>
                    {active && <Check size={13} />}
                  </button>
                );
              })}
            </div>
          )}
        </div>

        {isAuthenticated && (
          <button
            type="button"
            onClick={logout}
            className="group flex h-8 items-center gap-1.5 rounded-xl px-2.5 text-xs font-medium text-slate-500 transition-colors hover:bg-slate-100 hover:text-slate-900 active:scale-95"
          >
            <LogOut size={14} className="transition-transform group-hover:-translate-x-0.5" />
            <span className="hidden sm:inline">{t("common.logout")}</span>
          </button>
        )}
      </div>
    </header>
  );
}
