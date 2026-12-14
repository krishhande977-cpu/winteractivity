import random
import uuid
from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import or_
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import Build, Repository, User
from app.schemas.schemas import (
    AnalyzeDirectOut,
    AnalyzeDirectRequest,
    BuildDetailOut,
    BuildListOut,
    BuildOut,
    FailureAnalysisOut,
    ManualLogIngestRequest,
)
from app.services.ai_analyzer import analyze_failure_logs
from app.services.github_service import run_and_store_analysis, summarize_logs
from app.services.notification_service import dispatch_failure_notifications, get_effective_integrations

router = APIRouter(prefix="/builds", tags=["Builds & Failure Analysis"])


def _serialize_build(b: Build) -> BuildOut:
    out = BuildOut.model_validate(b)
    out.repository_full_name = b.repository.full_name if b.repository else ""
    return out


@router.get("", response_model=BuildListOut)
def list_builds(
    repository_id: Optional[int] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    branch: Optional[str] = Query(None),
    search: Optional[str] = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(15, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    query = db.query(Build).options(joinedload(Build.repository), joinedload(Build.analysis))

    if repository_id:
        query = query.filter(Build.repository_id == repository_id)
    if status_filter and status_filter != "all":
        query = query.filter(Build.status == status_filter)
    if branch:
        query = query.filter(Build.branch.ilike(f"%{branch}%"))
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Build.workflow_name.ilike(pattern),
                Build.commit_message.ilike(pattern),
                Build.commit_sha.ilike(pattern),
                Build.branch.ilike(pattern),
                Build.log_summary.ilike(pattern),
            )
        )

    total = query.count()
    items = (
        query.order_by(Build.created_at.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
        .all()
    )

    return BuildListOut(
        items=[_serialize_build(b) for b in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{build_id}", response_model=BuildDetailOut)
def get_build_detail(
    build_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    build = (
        db.query(Build)
        .options(
            joinedload(Build.repository),
            joinedload(Build.analysis),
            joinedload(Build.notifications),
        )
        .filter(Build.id == build_id)
        .first()
    )
    if not build:
        raise HTTPException(status_code=404, detail="Build not found.")

    out = BuildDetailOut.model_validate(build)
    out.repository_full_name = build.repository.full_name if build.repository else ""
    return out


@router.post("/{build_id}/analyze", response_model=FailureAnalysisOut)
async def analyze_existing_build(
    build_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    build = (
        db.query(Build)
        .options(joinedload(Build.repository))
        .filter(Build.id == build_id)
        .first()
    )
    if not build:
        raise HTTPException(status_code=404, detail="Build not found.")

    cfg = get_effective_integrations(db)
    repo_name = build.repository.full_name if build.repository else "unknown/repo"
    analysis = await run_and_store_analysis(
        db=db,
        build=build,
        repo_full_name=repo_name,
        preferred_provider=cfg["llm_provider"],
    )
    return FailureAnalysisOut.model_validate(analysis)


@router.post("/ingest", response_model=BuildDetailOut, status_code=status.HTTP_201_CREATED)
async def ingest_manual_build_log(
    payload: ManualLogIngestRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = None
    if payload.repository_id:
        repo = db.query(Repository).filter(Repository.id == payload.repository_id).first()
    if not repo:
        repo = db.query(Repository).filter(Repository.full_name == payload.repository_full_name).first()
    if not repo:
        owner, name = (
            payload.repository_full_name.split("/", 1)
            if "/" in payload.repository_full_name
            else ("custom", payload.repository_full_name)
        )
        repo = Repository(
            owner=owner,
            name=name,
            full_name=f"{owner}/{name}",
            default_branch=payload.branch or "main",
            description="Auto-created from manual build log ingestion",
            user_id=current_user.id,
        )
        db.add(repo)
        db.commit()
        db.refresh(repo)

    now = datetime.now(timezone.utc)
    run_id = str(random.randint(9200000000, 9999999999))
    last_build = db.query(Build).filter(Build.repository_id == repo.id).order_by(Build.run_number.desc()).first()
    next_num = (last_build.run_number + 1) if last_build else 1

    b = Build(
        repository_id=repo.id,
        workflow_name=payload.workflow_name,
        run_id=run_id,
        run_number=next_num,
        branch=payload.branch,
        commit_sha=payload.commit_sha or uuid.uuid4().hex[:12],
        commit_message=payload.commit_message,
        actor=current_user.full_name,
        status="failure",
        conclusion="failure",
        triggered_event="manual_ingest",
        html_url="",
        started_at=now,
        completed_at=now,
        duration_seconds=45,
        raw_logs=payload.raw_logs,
        log_summary=summarize_logs(payload.raw_logs),
        created_at=now,
    )
    db.add(b)
    db.commit()
    db.refresh(b)

    cfg = get_effective_integrations(db)
    analysis = await run_and_store_analysis(
        db=db,
        build=b,
        repo_full_name=repo.full_name,
        preferred_provider=cfg["llm_provider"],
    )

    if payload.notify:
        await dispatch_failure_notifications(db, b, repo.full_name, analysis)

    fresh = (
        db.query(Build)
        .options(
            joinedload(Build.repository),
            joinedload(Build.analysis),
            joinedload(Build.notifications),
        )
        .filter(Build.id == b.id)
        .first()
    )
    out = BuildDetailOut.model_validate(fresh)
    out.repository_full_name = repo.full_name
    return out


@router.post("/analyze-direct", response_model=AnalyzeDirectOut)
async def analyze_raw_log_direct(
    payload: AnalyzeDirectRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cfg = get_effective_integrations(db)
    result = await analyze_failure_logs(
        raw_logs=payload.raw_logs,
        repo_name=payload.repository_name,
        workflow_name=payload.workflow_name,
        preferred_provider=cfg["llm_provider"],
    )
    return AnalyzeDirectOut(**result.__dict__)
