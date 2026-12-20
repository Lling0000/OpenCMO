import { apiJson } from "./client";
import type {
  AlertsListResponse,
  CommunityClassifyResponse,
  CommunityLeadsResponse,
  CreateAlertRulePayload,
  ProvidersStatusResponse,
  SocialAlertRule,
  TrendDiscoverRequest,
  TrendDiscoverResponse,
  XCalendarGeneratePayload,
  XCalendarGenerateResponse,
  XCalendarListResponse,
  XCalendarQueueResponse,
  XCheckResponse,
  XPerformanceAudit,
  XVolumeResponse,
} from "../types";

export function getProvidersStatus(): Promise<ProvidersStatusResponse> {
  return apiJson<ProvidersStatusResponse>("/providers/status");
}

export function discoverTrends(
  projectId: number,
  payload: TrendDiscoverRequest,
): Promise<TrendDiscoverResponse> {
  return apiJson<TrendDiscoverResponse>(`/projects/${projectId}/trends/discover`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function getXVolume(
  projectId: number,
  query = "",
  granularity: "minute" | "hour" | "day" = "day",
): Promise<XVolumeResponse> {
  const params = new URLSearchParams();
  if (query.trim()) params.set("query", query.trim());
  params.set("granularity", granularity);
  return apiJson<XVolumeResponse>(`/projects/${projectId}/x/volume?${params.toString()}`);
}

export function getCommunityLeads(
  projectId: number,
  options?: { min_relevance?: number; limit?: number; intent_label?: string },
): Promise<CommunityLeadsResponse> {
  const params = new URLSearchParams();
  if (options?.min_relevance != null) params.set("min_relevance", String(options.min_relevance));
  if (options?.limit != null) params.set("limit", String(options.limit));
  if (options?.intent_label) params.set("intent_label", options.intent_label);
  const qs = params.toString();
  return apiJson<CommunityLeadsResponse>(
    `/projects/${projectId}/community/leads${qs ? `?${qs}` : ""}`,
  );
}

export function classifyCommunityDiscussions(
  projectId: number,
): Promise<CommunityClassifyResponse> {
  return apiJson<CommunityClassifyResponse>(`/projects/${projectId}/community/classify`, {
    method: "POST",
    body: JSON.stringify({}),
  });
}

export function listAlerts(projectId: number): Promise<AlertsListResponse> {
  return apiJson<AlertsListResponse>(`/projects/${projectId}/alerts`);
}

export function createAlertRule(
  projectId: number,
  payload: CreateAlertRulePayload,
): Promise<SocialAlertRule> {
  return apiJson<SocialAlertRule>(`/projects/${projectId}/alerts`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function deleteAlertRule(
  projectId: number,
  ruleId: number,
): Promise<{ ok: boolean }> {
  return apiJson<{ ok: boolean }>(`/projects/${projectId}/alerts/${ruleId}`, {
    method: "DELETE",
  });
}

export function checkXDraft(payload: {
  text?: string;
  tweets?: string[];
  hashtag_rule?: string;
  auto_fix?: boolean;
  limit?: number;
}): Promise<XCheckResponse> {
  return apiJson<XCheckResponse>("/tools/x-check", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function listXCalendar(
  projectId: number,
  options?: { status?: string; channel?: string; limit?: number },
): Promise<XCalendarListResponse> {
  const params = new URLSearchParams();
  if (options?.status) params.set("status", options.status);
  if (options?.channel) params.set("channel", options.channel);
  if (options?.limit != null) params.set("limit", String(options.limit));
  const qs = params.toString();
  return apiJson<XCalendarListResponse>(
    `/projects/${projectId}/x/calendar${qs ? `?${qs}` : ""}`,
  );
}

export function generateXCalendar(
  projectId: number,
  payload: XCalendarGeneratePayload,
): Promise<XCalendarGenerateResponse> {
  return apiJson<XCalendarGenerateResponse>(`/projects/${projectId}/x/calendar/generate`, {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

export function queueXCalendarItem(
  projectId: number,
  itemId: number,
): Promise<XCalendarQueueResponse> {
  return apiJson<XCalendarQueueResponse>(
    `/projects/${projectId}/x/calendar/${itemId}/queue`,
    { method: "POST" },
  );
}

export function getXPerformanceAudit(projectId: number): Promise<XPerformanceAudit> {
  return apiJson<XPerformanceAudit>(`/projects/${projectId}/performance/x-audit`);
}
