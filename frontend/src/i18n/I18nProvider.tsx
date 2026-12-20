import { createContext, useState, useCallback, useEffect, type ReactNode } from "react";
import { en, type TranslationKey as BaseTranslationKey } from "./locales/en";
import { zh } from "./locales/zh";
import { ja } from "./locales/ja";
import { ko } from "./locales/ko";
import { es } from "./locales/es";
import {
  socialGrowthEN,
  socialGrowthZH,
  type SocialGrowthKey,
} from "./locales/social_growth";
import {
  getDocumentLanguage,
  normalizeLocale,
  type Locale,
} from "./locale";

export type TranslationKey = BaseTranslationKey | SocialGrowthKey;

const mergedEN: Record<TranslationKey, string> = { ...en, ...socialGrowthEN };
const mergedZH: Partial<Record<TranslationKey, string>> = { ...zh, ...socialGrowthZH };

const dictionaries: Record<Locale, Partial<Record<TranslationKey, string>>> = {
  en: mergedEN,
  zh: mergedZH,
  ja,
  ko,
  es,
};

function getRouteLocale(): Locale | null {
  const firstSegment = window.location.pathname.split("/").filter(Boolean)[0];
  if (firstSegment === "en" || firstSegment === "zh") {
    return firstSegment;
  }
  return null;
}

function getInitialLocale(): Locale {
  const routeLocale = getRouteLocale();
  if (routeLocale) return routeLocale;

  const stored = localStorage.getItem("opencmo_lang");
  if (stored) return normalizeLocale(stored);
  return "zh";
}

export interface I18nContextValue {
  locale: Locale;
  setLocale: (locale: Locale) => void;
  t: (key: TranslationKey, params?: Record<string, string | number>) => string;
}

export const I18nContext = createContext<I18nContextValue | null>(null);

export function I18nProvider({ children }: { children: ReactNode }) {
  const [locale, setLocaleState] = useState<Locale>(getInitialLocale);

  const setLocale = useCallback((l: Locale) => {
    const nextLocale = normalizeLocale(l);
    setLocaleState(nextLocale);
    localStorage.setItem("opencmo_lang", nextLocale);
  }, []);

  useEffect(() => {
    document.documentElement.lang = getDocumentLanguage(locale);
    document.documentElement.dataset.locale = locale;
  }, [locale]);

  const t = useCallback(
    (key: TranslationKey, params?: Record<string, string | number>) => {
      let text = dictionaries[locale][key] ?? mergedEN[key];
      if (params) {
        for (const [k, v] of Object.entries(params)) {
          text = text.replaceAll(`{{${k}}}`, String(v));
        }
      }
      return text;
    },
    [locale],
  );

  return (
    <I18nContext.Provider value={{ locale, setLocale, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export type { Locale };
