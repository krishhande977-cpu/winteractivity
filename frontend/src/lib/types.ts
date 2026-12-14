export interface User {
  id: number;
  email: string;
  full_name: string;
  role: string;
  is_active: boolean;
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface FailureAnalysis {
  id: number;
  build_id: number;
  error_category: string;
  severity: "critical" | "high" | "medium" | "low" | string;
  root_cause: string;
  plain_english_explanation: string;
  suggested_fix: string;
  code_snippet: string;
  affected_file: string;
  confidence_score: number;
  llm_provider: string;
  model_name: string;
  created_at: string;
}

export interface NotificationLog {
  id: number;
  build_id: number | null;
  channel: "slack" | "telegram" | "n8n" | string;
  status: "sent" | "failed" | "mocked" | string;
  recipient: string;
  payload_preview: string;
  response_code: number | null;
  error_message: string;
  sent_at: string;
}

export interface Build {
  id: number;
  repository_id: number;
  repository_full_name: string;
  workflow_name: string;
  run_id: string;
  run_number: number;
  branch: string;
  commit_sha: string;
  commit_message: string;
  actor: string;
  status: "success" | "failure" | "in_progress" | "cancelled" | string;
  conclusion: string;
  triggered_event: string;
  html_url: string;
  started_at: string;
  completed_at: string | null;
  duration_seconds: number;
  log_summary: string;
  created_at: string;
  analysis: FailureAnalysis | null;
}

export interface BuildDetail extends Build {
  raw_logs: string;
  notifications: NotificationLog[];
}

export interface BuildListResponse {
  items: Build[];
  total: number;
  page: number;
  page_size: number;
}

export interface Repository {
  id: number;
  owner: string;
  name: string;
  full_name: string;
  default_branch: string;
  github_repo_id: number | null;
  description: string;
  is_active: boolean;
  created_at: string;
  total_builds: number;
  failed_builds: number;
  success_rate: number;
  last_build_status: string | null;
  last_build_at: string | null;
}

export interface TrendPoint {
  date: string;
  total: number;
  success: number;
  failure: number;
  success_rate: number;
}

export interface CategoryBreakdown {
  category: string;
  count: number;
}

export interface RepoHealth {
  id: number;
  full_name: string;
  total_builds: number;
  success_builds: number;
  failed_builds: number;
  success_rate: number;
  last_status: string | null;
}

export interface DashboardStats {
  total_builds: number;
  successful_builds: number;
  failed_builds: number;
  in_progress_builds: number;
  success_rate: number;
  avg_duration_seconds: number;
  total_repositories: number;
  total_analyses: number;
  total_notifications_sent: number;
  db_backend: string;
  llm_mode: string;
  trends: TrendPoint[];
  failure_categories: CategoryBreakdown[];
  repo_health: RepoHealth[];
  recent_builds: Build[];
}

export interface IntegrationSettings {
  github_token_configured: boolean;
  github_webhook_secret_configured: boolean;
  llm_provider: string;
  openai_configured: boolean;
  gemini_configured: boolean;
  n8n_webhook_url: string;
  n8n_enabled: boolean;
  slack_webhook_url_masked: string;
  slack_enabled: boolean;
  telegram_configured: boolean;
  telegram_chat_id: string;
  telegram_enabled: boolean;
}

export interface DirectAnalysisResult {
  error_category: string;
  severity: string;
  root_cause: string;
  plain_english_explanation: string;
  suggested_fix: string;
  code_snippet: string;
  affected_file: string;
  confidence_score: number;
  llm_provider: string;
  model_name: string;
}

export interface MCPToolSpec {
  name: string;
  description: string;
  parameters: Record<string, string>;
}
