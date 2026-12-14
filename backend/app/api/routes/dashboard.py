from collections import defaultdict
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import ACTIVE_DB_BACKEND, get_db
from app.models.entities import (
    Build,
    FailureAnalysis,
    NotificationLog,
    Repository,
    User,
)
from app.schemas.schemas import (
    BuildOut,
    CategoryBreakdown,
    DashboardStatsOut,
    RepoHealth,
    TrendPoint,
)

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


def _to_build_out(b: Build) -> BuildOut:
    data = BuildOut.model_validate(b)
    data.repository_full_name = b.repository.full_name if b.repository else ""
    return data


@router.get("/stats", response_model=DashboardStatsOut)
def get_dashboard_stats(
    days: int = Query(10, ge=3, le=60),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    all_builds = (
        db.query(Build)
        .options(joinedload(Build.repository), joinedload(Build.analysis))
        .order_by(Build.created_at.desc())
        .all()
    )
    repos = db.query(Repository).order_by(Repository.created_at.desc()).all()
    total_analyses = db.query(FailureAnalysis).count()
    total_notifications = db.query(NotificationLog).count()

    total_builds = len(all_builds)
    successful = sum(1 for b in all_builds if b.status == "success")
    failed = sum(1 for b in all_builds if b.status == "failure")
    in_progress = sum(1 for b in all_builds if b.status in ("in_progress", "queued"))
    success_rate = round((successful / total_builds) * 100, 1) if total_builds > 0 else 0.0
    avg_duration = round(
        sum(b.duration_seconds for b in all_builds) / total_builds, 1
    ) if total_builds > 0 else 0.0

    # Daily trend buckets for last `days` days
    today = datetime.now(timezone.utc).date()
    day_buckets = {}
    for offset in range(days - 1, -1, -1):
        d = (today - timedelta(days=offset)).isoformat()
        day_buckets[d] = {"total": 0, "success": 0, "failure": 0}

    for b in all_builds:
        d = b.created_at.date().isoformat() if b.created_at else today.isoformat()
        if d in day_buckets:
            day_buckets[d]["total"] += 1
            if b.status == "success":
                day_buckets[d]["success"] += 1
            elif b.status == "failure":
                day_buckets[d]["failure"] += 1

    trends = []
    for d, counts in day_buckets.items():
        t = counts["total"]
        sr = round((counts["success"] / t) * 100, 1) if t > 0 else 0.0
        trends.append(
            TrendPoint(
                date=d,
                total=t,
                success=counts["success"],
                failure=counts["failure"],
                success_rate=sr,
            )
        )

    # Error categories
    cat_counts = defaultdict(int)
    for b in all_builds:
        if b.analysis:
            cat_counts[b.analysis.error_category] += 1
    failure_categories = [
        CategoryBreakdown(category=cat, count=cnt)
        for cat, cnt in sorted(cat_counts.items(), key=lambda x: x[1], reverse=True)
    ]

    # Repository health
    repo_builds_map = defaultdict(list)
    for b in all_builds:
        repo_builds_map[b.repository_id].append(b)

    repo_health = []
    for r in repos:
        rb = repo_builds_map.get(r.id, [])
        rb_total = len(rb)
        rb_succ = sum(1 for x in rb if x.status == "success")
        rb_fail = sum(1 for x in rb if x.status == "failure")
        rb_rate = round((rb_succ / rb_total) * 100, 1) if rb_total > 0 else 0.0
        repo_health.append(
            RepoHealth(
                id=r.id,
                full_name=r.full_name,
                total_builds=rb_total,
                success_builds=rb_succ,
                failed_builds=rb_fail,
                success_rate=rb_rate,
                last_status=rb[0].status if rb else None,
            )
        )

    llm_mode = "openai" if settings.OPENAI_API_KEY else ("gemini" if settings.GEMINI_API_KEY else "intelligent-mock")

    return DashboardStatsOut(
        total_builds=total_builds,
        successful_builds=successful,
        failed_builds=failed,
        in_progress_builds=in_progress,
        success_rate=success_rate,
        avg_duration_seconds=avg_duration,
        total_repositories=len(repos),
        total_analyses=total_analyses,
        total_notifications_sent=total_notifications,
        db_backend=ACTIVE_DB_BACKEND,
        llm_mode=llm_mode,
        trends=trends,
        failure_categories=failure_categories,
        repo_health=repo_health,
        recent_builds=[_to_build_out(b) for b in all_builds[:8]],
    )
