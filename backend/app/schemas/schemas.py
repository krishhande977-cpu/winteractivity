from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, EmailStr, Field


# ---- Auth ----
class UserRegister(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: str = Field(min_length=6, max_length=128)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    id: int
    email: str
    full_name: str
    role: str
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# ---- Repositories ----
class RepositoryCreate(BaseModel):
    full_name: str = Field(..., pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", description="owner/repo")
    default_branch: str = "main"
    description: str = ""
    webhook_secret: str = ""


class RepositoryUpdate(BaseModel):
    default_branch: Optional[str] = None
    description: Optional[str] = None
    webhook_secret: Optional[str] = None
    is_active: Optional[bool] = None


class RepositoryOut(BaseModel):
    id: int
    owner: str
    name: str
    full_name: str
    default_branch: str
    github_repo_id: Optional[int]
    description: str
    is_active: bool
    created_at: datetime
    total_builds: int = 0
    failed_builds: int = 0
    success_rate: float = 0.0
    last_build_status: Optional[str] = None
    last_build_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


# ---- Failure Analysis ----
class FailureAnalysisOut(BaseModel):
    id: int
    build_id: int
    error_category: str
    severity: str
    root_cause: str
    plain_english_explanation: str
    suggested_fix: str
    code_snippet: str
    affected_file: str
    confidence_score: float
    llm_provider: str
    model_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


# ---- Notification Logs ----
class NotificationLogOut(BaseModel):
    id: int
    build_id: Optional[int]
    channel: str
    status: str
    recipient: str
    payload_preview: str
    response_code: Optional[int]
    error_message: str
    sent_at: datetime

    model_config = {"from_attributes": True}


# ---- Builds ----
class BuildOut(BaseModel):
    id: int
    repository_id: int
    repository_full_name: str = ""
    workflow_name: str
    run_id: str
    run_number: int
    branch: str
    commit_sha: str
    commit_message: str
    actor: str
    status: str
    conclusion: str
    triggered_event: str
    html_url: str
    started_at: datetime
    completed_at: Optional[datetime]
    duration_seconds: int
    log_summary: str
    created_at: datetime
    analysis: Optional[FailureAnalysisOut] = None

    model_config = {"from_attributes": True}


class BuildDetailOut(BuildOut):
    raw_logs: str = ""
    notifications: List[NotificationLogOut] = []


class BuildListOut(BaseModel):
    items: List[BuildOut]
    total: int
    page: int
    page_size: int


class ManualLogIngestRequest(BaseModel):
    repository_id: Optional[int] = None
    repository_full_name: str = "acme-cloud/payment-service"
    workflow_name: str = "CI Pipeline"
    branch: str = "main"
    commit_sha: str = "manual-check"
    commit_message: str = "Manual pipeline log analysis"
    raw_logs: str = Field(min_length=10)
    notify: bool = False


class AnalyzeDirectRequest(BaseModel):
    raw_logs: str = Field(min_length=10)
    workflow_name: str = "CI/CD Workflow"
    repository_name: str = "custom/repository"


class AnalyzeDirectOut(BaseModel):
    error_category: str
    severity: str
    root_cause: str
    plain_english_explanation: str
    suggested_fix: str
    code_snippet: str
    affected_file: str
    confidence_score: float
    llm_provider: str
    model_name: str


# ---- Dashboard ----
class TrendPoint(BaseModel):
    date: str
    total: int
    success: int
    failure: int
    success_rate: float


class CategoryBreakdown(BaseModel):
    category: str
    count: int


class RepoHealth(BaseModel):
    id: int
    full_name: str
    total_builds: int
    success_builds: int
    failed_builds: int
    success_rate: float
    last_status: Optional[str] = None


class DashboardStatsOut(BaseModel):
    total_builds: int
    successful_builds: int
    failed_builds: int
    in_progress_builds: int
    success_rate: float
    avg_duration_seconds: float
    total_repositories: int
    total_analyses: int
    total_notifications_sent: int
    db_backend: str
    llm_mode: str
    trends: List[TrendPoint]
    failure_categories: List[CategoryBreakdown]
    repo_health: List[RepoHealth]
    recent_builds: List[BuildOut]


# ---- Integrations & Notifications ----
class IntegrationSettingsOut(BaseModel):
    github_token_configured: bool
    github_webhook_secret_configured: bool
    llm_provider: str
    openai_configured: bool
    gemini_configured: bool
    n8n_webhook_url: str
    n8n_enabled: bool
    slack_webhook_url_masked: str
    slack_enabled: bool
    telegram_configured: bool
    telegram_chat_id: str
    telegram_enabled: bool


class IntegrationSettingsUpdate(BaseModel):
    n8n_webhook_url: Optional[str] = None
    n8n_enabled: Optional[bool] = None
    slack_webhook_url: Optional[str] = None
    slack_enabled: Optional[bool] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    telegram_enabled: Optional[bool] = None
    llm_provider: Optional[str] = None


class TestNotificationRequest(BaseModel):
    channel: str = Field(..., pattern=r"^(slack|telegram|n8n)$")
    build_id: Optional[int] = None
    custom_message: Optional[str] = None


class SimulateFailureRequest(BaseModel):
    scenario: str = "docker_build"  # docker_build | pytest_db | typescript_error | npm_dependency | k8s_oom | random
    branch: str = "main"
    notify: bool = True
