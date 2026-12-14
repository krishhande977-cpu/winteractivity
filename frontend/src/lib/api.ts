import type {
  Build,
  BuildDetail,
  BuildListResponse,
  DashboardStats,
  DirectAnalysisResult,
  FailureAnalysis,
  IntegrationSettings,
  MCPToolSpec,
  NotificationLog,
  Repository,
  TokenResponse,
  User,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN_KEY = "deploybot_access_token";

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const token = getStoredToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  if (res.status === 401 && typeof window !== "undefined") {
    setStoredToken(null);
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) {
        message = typeof err.detail === "string" ? err.detail : JSON.stringify(err.detail);
      }
    } catch {
      // ignore json parse error
    }
    throw new Error(message);
  }

  if (res.status === 204) {
    return undefined as T;
  }

  return res.json() as Promise<T>;
}

export const api = {
  // Auth
  login: (email: string, password: string) =>
    apiFetch<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  register: (email: string, full_name: string, password: string) =>
    apiFetch<TokenResponse>("/api/v1/auth/register", {
      method: "POST",
      body: JSON.stringify({ email, full_name, password }),
    }),

  getMe: () => apiFetch<User>("/api/v1/auth/me"),

  // Dashboard
  getDashboardStats: (days = 10) =>
    apiFetch<DashboardStats>(`/api/v1/dashboard/stats?days=${days}`),

  // Repositories
  listRepositories: () => apiFetch<Repository[]>("/api/v1/repositories"),

  createRepository: (payload: {
    full_name: string;
    default_branch?: string;
    description?: string;
    webhook_secret?: string;
  }) =>
    apiFetch<Repository>("/api/v1/repositories", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  updateRepository: (
    id: number,
    payload: { default_branch?: string; description?: string; is_active?: boolean }
  ) =>
    apiFetch<Repository>(`/api/v1/repositories/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),

  deleteRepository: (id: number) =>
    apiFetch<void>(`/api/v1/repositories/${id}`, { method: "DELETE" }),

  syncRepository: (id: number) =>
    apiFetch<Build[]>(`/api/v1/repositories/${id}/sync`, { method: "POST" }),

  simulateFailure: (
    repoId: number,
    payload: { scenario?: string; branch?: string; notify?: boolean }
  ) =>
    apiFetch<Build>(`/api/v1/repositories/${repoId}/simulate-failure`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Builds
  listBuilds: (params: {
    repository_id?: number;
    status?: string;
    branch?: string;
    search?: string;
    page?: number;
    page_size?: number;
  }) => {
    const qs = new URLSearchParams();
    if (params.repository_id) qs.set("repository_id", String(params.repository_id));
    if (params.status && params.status !== "all") qs.set("status", params.status);
    if (params.branch) qs.set("branch", params.branch);
    if (params.search) qs.set("search", params.search);
    qs.set("page", String(params.page ?? 1));
    qs.set("page_size", String(params.page_size ?? 12));
    return apiFetch<BuildListResponse>(`/api/v1/builds?${qs.toString()}`);
  },

  getBuildDetail: (id: number) => apiFetch<BuildDetail>(`/api/v1/builds/${id}`),

  reanalyzeBuild: (id: number) =>
    apiFetch<FailureAnalysis>(`/api/v1/builds/${id}/analyze`, { method: "POST" }),

  ingestBuildLog: (payload: {
    repository_id?: number;
    repository_full_name?: string;
    workflow_name: string;
    branch: string;
    commit_message?: string;
    raw_logs: string;
    notify?: boolean;
  }) =>
    apiFetch<BuildDetail>("/api/v1/builds/ingest", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  analyzeDirect: (payload: {
    raw_logs: string;
    workflow_name?: string;
    repository_name?: string;
  }) =>
    apiFetch<DirectAnalysisResult>("/api/v1/builds/analyze-direct", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Notifications & Integrations
  listNotifications: (limit = 30) =>
    apiFetch<NotificationLog[]>(`/api/v1/notifications?limit=${limit}`),

  testNotification: (payload: {
    channel: "slack" | "telegram" | "n8n";
    build_id?: number;
    custom_message?: string;
  }) =>
    apiFetch<NotificationLog[]>("/api/v1/notifications/test", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  getIntegrations: () => apiFetch<IntegrationSettings>("/api/v1/integrations"),

  updateIntegrations: (payload: Partial<{
    n8n_webhook_url: string;
    n8n_enabled: boolean;
    slack_webhook_url: string;
    slack_enabled: boolean;
    telegram_bot_token: string;
    telegram_chat_id: string;
    telegram_enabled: boolean;
    llm_provider: string;
  }>) =>
    apiFetch<IntegrationSettings>("/api/v1/integrations", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),

  // MCP Inspector
  listMcpTools: () =>
    apiFetch<{ server: string; transport: string; tools: MCPToolSpec[] }>("/api/v1/mcp/tools"),

  executeMcpTool: (tool: string, args: Record<string, unknown>) =>
    apiFetch<{ tool: string; result: unknown }>("/api/v1/mcp/execute", {
      method: "POST",
      body: JSON.stringify({ tool, arguments: args }),
    }),
};
