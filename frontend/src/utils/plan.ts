import type { TranslationKey } from "../i18n";

const PLAN_KEY_MAP: Record<string, TranslationKey> = {
  free_trial: "plan.freeTrial",
  trial: "plan.freeTrial",
  free: "plan.free",
  starter: "plan.starter",
  pro: "plan.pro",
  growth: "plan.growth",
  team: "plan.team",
  enterprise: "plan.enterprise",
  custom: "plan.custom",
};

export function formatPlanLabel(
  plan: string | null | undefined,
  t: (key: TranslationKey) => string,
): string {
  if (!plan) return "";
  const normalized = plan.trim().toLowerCase();
  const key = PLAN_KEY_MAP[normalized];
  if (key) return t(key);
  return plan.replace(/_/g, " ");
}
