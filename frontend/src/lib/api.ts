export type CompetitorStatus = "active" | "paused" | "error";
export type ChangeCategory =
  | "pricing"
  | "product"
  | "hiring"
  | "messaging"
  | "leadership"
  | "other";
export type ChangeLlmStatus = "pending" | "done" | "failed" | "skipped";
export type ChangeCrmStatus = "pending" | "synced" | "failed" | "skipped";

export interface BusinessProfile {
  company_name: string;
  product: string;
  customers: string;
  price_point: string;
  differentiators: string;
  updated_at?: string | null;
}

export interface Competitor {
  id: string;
  name: string;
  url: string;
  css_selector: string | null;
  status: CompetitorStatus;
  last_checked_at: string | null;
  last_error: string | null;
  created_at: string;
  updated_at: string;
}

export interface CompetitorListItem extends Competitor {
  snapshot_count: number;
  change_count: number;
}

export interface CompetitorUpdate {
  name?: string | null;
  url?: string | null;
  css_selector?: string | null;
  status?: CompetitorStatus | null;
}

export interface SnapshotSummary {
  id: string;
  scraped_at: string;
  char_count: number;
  content_hash: string;
  http_status: number;
}

export interface Snapshot extends SnapshotSummary {
  clean_text: string;
}

export interface ChangeFeedItem {
  id: string;
  competitor_id: string;
  competitor_name: string;
  detected_at: string;
  similarity: number;
  is_meaningful: boolean;
  signals: string[];
  category: ChangeCategory | null;
  structured_diff: Record<string, unknown> | null;
  formatted_diff_lines: string[];
  is_read: boolean;
  impact_score: number | null;
  summary: string | null;
  recommended_action: string | null;
  llm_status: ChangeLlmStatus;
}

export interface ChangeDetail extends ChangeFeedItem {
  from_snapshot_id: string;
  to_snapshot_id: string;
  added_text: string;
  removed_text: string;
  impact_justification: string | null;
  detector_category: ChangeCategory | null;
  llm_error: string | null;
  llm_attempts: number;
  llm_model: string | null;
  enriched_at: string | null;
  crm_status: ChangeCrmStatus;
}

export interface CompetitorThesis {
  competitor_id: string;
  headline: string;
  narrative: string;
  recommended_focus: string;
  change_count: number;
  generated_at: string;
  llm_model: string;
}

export interface LlmStatusResponse {
  enabled: boolean;
  host: string;
  model: string;
  reachable: boolean;
  model_available: boolean;
}

export interface CrmStatusResponse {
  configured: boolean;
  pending: number;
  synced: number;
  failed: number;
}

export interface DashboardStats {
  competitors: number;
  meaningful_7d: number;
  high_impact_7d: number;
  unread: number;
  last_pipeline_run_at: string | null;
}

export interface PipelineResult {
  competitors: number;
  scraped: number;
  errors: number;
  changes: number;
  meaningful: number;
  filtered: number;
  scored: number;
  llm_errors: number;
  theses: number;
  synced: number;
  crm_failed: number;
}

export interface DigestSendResult {
  status: "sent" | "suppressed" | "not_configured";
  count: number;
}

export interface AuthConfig {
  auth_mode: "all" | "writes";
  key_required_for_writes: boolean;
}

export interface ScrapeResult extends SnapshotSummary {
  is_first: boolean;
  content_changed: boolean;
  change: {
    id: string;
    is_meaningful: boolean;
    signals: string[];
    category: ChangeCategory | null;
    similarity: number;
    formatted_diff_lines: string[];
  } | null;
}

export interface FeedParams {
  competitor_id?: string;
  category?: ChangeCategory;
  meaningful_only?: boolean;
  unread_only?: boolean;
  limit?: number;
  offset?: number;
  sort?: "newest" | "impact";
  min_impact?: number;
  since?: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

const API_BASE = "/api/v1";
const API_KEY_STORAGE_KEY = "competitor-radar-api-key";

export function getApiKey(): string {
  try {
    return window.localStorage.getItem(API_KEY_STORAGE_KEY) ?? "";
  } catch {
    return "";
  }
}

export function saveApiKey(value: string): void {
  try {
    if (value) window.localStorage.setItem(API_KEY_STORAGE_KEY, value);
    else window.localStorage.removeItem(API_KEY_STORAGE_KEY);
  } catch {
    throw new Error("Unable to save the API key in this browser.");
  }
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  const key = getApiKey();
  if (key) headers.set("X-API-Key", key);
  if (init.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const body: { detail?: unknown } = await response.json();
      if (typeof body.detail === "string") detail = body.detail;
      else if (Array.isArray(body.detail)) {
        detail = body.detail
          .map((item: { msg?: string }) => item.msg ?? "Invalid input")
          .join("; ");
      }
    } catch {
      // Keep the HTTP status message when the response is not JSON.
    }
    if (response.status === 401) {
      window.dispatchEvent(new CustomEvent("api-key-required"));
    }
    throw new ApiError(detail, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

function queryString(params: FeedParams): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined) search.set(key, String(value));
  });
  const result = search.toString();
  return result ? `?${result}` : "";
}

export const api = {
  getAuthConfig: () => request<AuthConfig>("/auth/config"),
  getProfile: () => request<BusinessProfile>("/profile"),
  saveProfile: (profile: BusinessProfile) =>
    request<BusinessProfile>("/profile", {
      method: "PUT",
      body: JSON.stringify({
        company_name: profile.company_name,
        product: profile.product,
        customers: profile.customers,
        price_point: profile.price_point,
        differentiators: profile.differentiators,
      }),
    }),
  getStats: () => request<DashboardStats>("/stats"),
  listCompetitors: () => request<CompetitorListItem[]>("/competitors"),
  getCompetitor: (id: string) => request<Competitor>(`/competitors/${id}`),
  addCompetitor: (body: { name: string; url: string; css_selector?: string | null }) =>
    request<Competitor>("/competitors", { method: "POST", body: JSON.stringify(body) }),
  updateCompetitor: (id: string, body: CompetitorUpdate) =>
    request<Competitor>(`/competitors/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  deleteCompetitor: (id: string) =>
    request<void>(`/competitors/${id}`, { method: "DELETE" }),
  scrapeCompetitor: (id: string) =>
    request<ScrapeResult>(`/competitors/${id}/scrape`, { method: "POST" }),
  listSnapshots: (id: string) => request<SnapshotSummary[]>(`/competitors/${id}/snapshots`),
  getSnapshot: (competitorId: string, snapshotId: string) =>
    request<Snapshot>(`/competitors/${competitorId}/snapshots/${snapshotId}`),
  listChanges: (params: FeedParams = {}) =>
    request<ChangeFeedItem[]>(`/changes${queryString(params)}`),
  listCompetitorChanges: (id: string, params: FeedParams = {}) =>
    request<ChangeFeedItem[]>(`/competitors/${id}/changes${queryString(params)}`),
  getChange: (id: string) => request<ChangeDetail>(`/changes/${id}`),
  markChangeRead: (id: string) =>
    request<{ id: string; is_read: boolean }>(`/changes/${id}/read`, { method: "POST" }),
  markAllRead: () => request<{ count: number }>("/changes/read-all", { method: "POST" }),
  getUnreadCount: () => request<{ count: number }>("/changes/unread-count"),
  enrichChange: (id: string) =>
    request<Pick<ChangeDetail, "id" | "impact_score" | "summary" | "recommended_action" | "llm_status">>(
      `/changes/${id}/enrich`,
      { method: "POST" },
    ),
  getThesis: (id: string) => request<CompetitorThesis>(`/competitors/${id}/thesis`),
  refreshThesis: (id: string) =>
    request<CompetitorThesis>(`/competitors/${id}/thesis/refresh`, { method: "POST" }),
  runPipeline: () => request<PipelineResult>("/pipeline/run", { method: "POST" }),
  getLlmStatus: () => request<LlmStatusResponse>("/llm/status"),
  getCrmStatus: () => request<CrmStatusResponse>("/crm/status"),
  syncCrm: () => request<{ synced: number; crm_failed: number }>("/crm/sync", { method: "POST" }),
  previewDigest: async (): Promise<string> => {
    const headers = new Headers();
    const key = getApiKey();
    if (key) headers.set("X-API-Key", key);
    const response = await fetch(`${API_BASE}/digest/preview`, { headers });
    if (!response.ok) {
      let detail = `Request failed (${response.status})`;
      try {
        const body: { detail?: string } = await response.json();
        detail = body.detail ?? detail;
      } catch {
        // Keep the HTTP status message when the response is not JSON.
      }
      if (response.status === 401) window.dispatchEvent(new CustomEvent("api-key-required"));
      throw new ApiError(detail, response.status);
    }
    return response.text();
  },
  sendDigest: () => request<DigestSendResult>("/digest/send", { method: "POST" }),
};
