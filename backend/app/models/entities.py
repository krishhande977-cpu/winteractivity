from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), nullable=False)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(50), default="admin", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    repositories: Mapped[List["Repository"]] = relationship(
        "Repository", back_populates="owner_user", cascade="all, delete-orphan"
    )


class Repository(Base):
    __tablename__ = "repositories"
    __table_args__ = (UniqueConstraint("full_name", name="uq_repository_full_name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    owner: Mapped[str] = mapped_column(String(120), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    full_name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main", nullable=False)
    github_repo_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    webhook_secret: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    description: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)

    owner_user: Mapped[Optional["User"]] = relationship("User", back_populates="repositories")
    builds: Mapped[List["Build"]] = relationship(
        "Build", back_populates="repository", cascade="all, delete-orphan"
    )


class Build(Base):
    __tablename__ = "builds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    repository_id: Mapped[int] = mapped_column(
        ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False
    )
    workflow_name: Mapped[str] = mapped_column(String(255), nullable=False)
    run_id: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    run_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    branch: Mapped[str] = mapped_column(String(150), index=True, nullable=False)
    commit_sha: Mapped[str] = mapped_column(String(64), nullable=False)
    commit_message: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    actor: Mapped[str] = mapped_column(String(120), default="github-actions", nullable=False)
    status: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # success | failure | in_progress | cancelled
    conclusion: Mapped[str] = mapped_column(String(50), default="", nullable=False)
    triggered_event: Mapped[str] = mapped_column(String(80), default="push", nullable=False)
    html_url: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    duration_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    raw_logs: Mapped[str] = mapped_column(Text, default="", nullable=False)
    log_summary: Mapped[str] = mapped_column(String(1000), default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True, nullable=False)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="builds")
    analysis: Mapped[Optional["FailureAnalysis"]] = relationship(
        "FailureAnalysis", back_populates="build", uselist=False, cascade="all, delete-orphan"
    )
    notifications: Mapped[List["NotificationLog"]] = relationship(
        "NotificationLog", back_populates="build", cascade="all, delete-orphan"
    )


class FailureAnalysis(Base):
    __tablename__ = "failure_analyses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    build_id: Mapped[int] = mapped_column(
        ForeignKey("builds.id", ondelete="CASCADE"), unique=True, index=True, nullable=False
    )
    error_category: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(30), default="high", nullable=False)  # critical | high | medium | low
    root_cause: Mapped[str] = mapped_column(Text, nullable=False)
    plain_english_explanation: Mapped[str] = mapped_column(Text, nullable=False)
    suggested_fix: Mapped[str] = mapped_column(Text, nullable=False)
    code_snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    affected_file: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, default=0.9, nullable=False)
    llm_provider: Mapped[str] = mapped_column(String(80), default="mock", nullable=False)
    model_name: Mapped[str] = mapped_column(String(120), default="deploybot-heuristic-v1", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    build: Mapped["Build"] = relationship("Build", back_populates="analysis")


class NotificationLog(Base):
    __tablename__ = "notification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    build_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("builds.id", ondelete="CASCADE"), index=True, nullable=True
    )
    channel: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # slack | telegram | n8n
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # sent | failed | mocked
    recipient: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    payload_preview: Mapped[str] = mapped_column(Text, default="", nullable=False)
    response_code: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    build: Mapped[Optional["Build"]] = relationship("Build", back_populates="notifications")


class IntegrationConfig(Base):
    __tablename__ = "integration_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    key: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    value: Mapped[str] = mapped_column(Text, default="", nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)
