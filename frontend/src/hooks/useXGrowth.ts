import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  checkXDraft,
  classifyCommunityDiscussions,
  createAlertRule,
  deleteAlertRule,
  discoverTrends,
  generateXCalendar,
  getCommunityLeads,
  getProvidersStatus,
  getXPerformanceAudit,
  getXVolume,
  listAlerts,
  listXCalendar,
  queueXCalendarItem,
} from "../api/xGrowth";
import type {
  CreateAlertRulePayload,
  TrendDiscoverRequest,
  XCalendarGeneratePayload,
} from "../types";

export function useProvidersStatus() {
  return useQuery({
    queryKey: ["providers-status"],
    queryFn: getProvidersStatus,
    staleTime: 60_000,
  });
}

export function useDiscoverTrends(projectId: number) {
  return useMutation({
    mutationFn: (payload: TrendDiscoverRequest) => discoverTrends(projectId, payload),
  });
}

export function useXVolume(
  projectId: number,
  query: string,
  granularity: "minute" | "hour" | "day" = "day",
  enabled = false,
) {
  return useQuery({
    queryKey: ["x-volume", projectId, query, granularity],
    queryFn: () => getXVolume(projectId, query, granularity),
    enabled,
  });
}

export function useCommunityLeads(
  projectId: number,
  options?: { min_relevance?: number; limit?: number; intent_label?: string },
  enabled = true,
) {
  return useQuery({
    queryKey: ["community-leads", projectId, options],
    queryFn: () => getCommunityLeads(projectId, options),
    enabled,
  });
}

export function useClassifyCommunity(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => classifyCommunityDiscussions(projectId),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["discussions", projectId] }),
        qc.invalidateQueries({ queryKey: ["community-leads", projectId] }),
      ]);
    },
  });
}

export function useAlerts(projectId: number, enabled = true) {
  return useQuery({
    queryKey: ["alerts", projectId],
    queryFn: () => listAlerts(projectId),
    enabled,
  });
}

export function useCreateAlertRule(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: CreateAlertRulePayload) => createAlertRule(projectId, payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["alerts", projectId] });
    },
  });
}

export function useDeleteAlertRule(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (ruleId: number) => deleteAlertRule(projectId, ruleId),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["alerts", projectId] });
    },
  });
}

export function useXCheck() {
  return useMutation({
    mutationFn: (payload: {
      text?: string;
      tweets?: string[];
      hashtag_rule?: string;
      auto_fix?: boolean;
      limit?: number;
    }) => checkXDraft(payload),
  });
}

export function useXCalendar(projectId: number, enabled = true) {
  return useQuery({
    queryKey: ["x-calendar", projectId],
    queryFn: () => listXCalendar(projectId),
    enabled,
  });
}

export function useGenerateXCalendar(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (payload: XCalendarGeneratePayload) =>
      generateXCalendar(projectId, payload),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: ["x-calendar", projectId] });
    },
  });
}

export function useQueueXCalendarItem(projectId: number) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (itemId: number) => queueXCalendarItem(projectId, itemId),
    onSuccess: async () => {
      await Promise.all([
        qc.invalidateQueries({ queryKey: ["x-calendar", projectId] }),
        qc.invalidateQueries({ queryKey: ["approvals"] }),
        qc.invalidateQueries({ queryKey: ["project-summary", projectId] }),
      ]);
    },
  });
}

export function useXPerformanceAudit(projectId: number) {
  return useQuery({
    queryKey: ["x-performance-audit", projectId],
    queryFn: () => getXPerformanceAudit(projectId),
  });
}
