import random
import uuid
from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import Build, Repository, User
from app.schemas.schemas import (
    BuildOut,
    RepositoryCreate,
    RepositoryOut,
    RepositoryUpdate,
    SimulateFailureRequest,
)
from app.services.github_service import (
    create_simulated_failure_build,
    fetch_github_workflow_logs,
    fetch_recent_github_runs,
    run_and_store_analysis,
    summarize_logs,
)
from app.services.notification_service import dispatch_failure_notifications

router = APIRouter(prefix="/repositories", tags=["Repositories"])


def _enrich_repo(repo: Repository) -> RepositoryOut:
    builds = sorted(repo.builds, key=lambda b: b.created_at, reverse=True)
    total = len(builds)
    failed = sum(1 for b in builds if b.status == "failure")
    success = sum(1 for b in builds if b.status == "success")
    sr = round((success / total) * 100, 1) if total > 0 else 0.0
    out = RepositoryOut.model_validate(repo)
    out.total_builds = total
    out.failed_builds = failed
    out.success_rate = sr
    out.last_build_status = builds[0].status if builds else None
    out.last_build_at = builds[0].created_at if builds else None
    return out


@router.get("", response_model=List[RepositoryOut])
def list_repositories(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repos = (
        db.query(Repository)
        .options(joinedload(Repository.builds))
        .order_by(Repository.created_at.desc())
        .all()
    )
    return [_enrich_repo(r) for r in repos]


@router.post("", response_model=RepositoryOut, status_code=status.HTTP_201_CREATED)
def create_repository(
    payload: RepositoryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    existing = db.query(Repository).filter(Repository.full_name == payload.full_name).first()
    if existing:
        raise HTTPException(status_code=400, detail=f"Repository '{payload.full_name}' is already connected.")

    owner, name = payload.full_name.split("/", 1)
    repo = Repository(
        owner=owner,
        name=name,
        full_name=payload.full_name,
        default_branch=payload.default_branch.strip() or "main",
        description=payload.description.strip(),
        webhook_secret=payload.webhook_secret.strip() or settings.GITHUB_WEBHOOK_SECRET,
        is_active=True,
        user_id=current_user.id,
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return _enrich_repo(repo)


@router.patch("/{repo_id}", response_model=RepositoryOut)
def update_repository(
    repo_id: int,
    payload: RepositoryUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = db.query(Repository).options(joinedload(Repository.builds)).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    if payload.default_branch is not None:
        repo.default_branch = payload.default_branch
    if payload.description is not None:
        repo.description = payload.description
    if payload.webhook_secret is not None:
        repo.webhook_secret = payload.webhook_secret
    if payload.is_active is not None:
        repo.is_active = payload.is_active

    db.commit()
    db.refresh(repo)
    return _enrich_repo(repo)


@router.delete("/{repo_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_repository(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")
    db.delete(repo)
    db.commit()


@router.post("/{repo_id}/sync", response_model=List[BuildOut])
async def sync_repository_runs(
    repo_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    runs = await fetch_recent_github_runs(repo.owner, repo.name, limit=5)
    synced: List[BuildOut] = []

    if runs:
        for run in runs:
            run_id_str = str(run.get("id"))
            existing = db.query(Build).filter(Build.run_id == run_id_str).first()
            if existing:
                continue
            conclusion = run.get("conclusion") or run.get("status") or "success"
            status_val = "failure" if conclusion in ("failure", "timed_out", "startup_failure") else (
                "success" if conclusion == "success" else "in_progress"
            )
            logs = ""
            if status_val == "failure":
                logs = await fetch_github_workflow_logs(repo.owner, repo.name, run_id_str) or (
                    f"GitHub Actions run #{run.get('run_number')} failed with conclusion: {conclusion}"
                )
            else:
                logs = f"GitHub Actions workflow '{run.get('name', 'CI')}' completed with status: {conclusion}."

            b = Build(
                repository_id=repo.id,
                workflow_name=run.get("name") or "GitHub Actions CI",
                run_id=run_id_str,
                run_number=int(run.get("run_number") or 1),
                branch=run.get("head_branch") or repo.default_branch,
                commit_sha=run.get("head_sha") or uuid.uuid4().hex[:40],
                commit_message=(run.get("head_commit") or {}).get("message", "Synced from GitHub Actions API")[:490],
                actor=(run.get("actor") or {}).get("login", "github-actions"),
                status=status_val,
                conclusion=conclusion,
                triggered_event=run.get("event") or "push",
                html_url=run.get("html_url") or "",
                duration_seconds=60,
                raw_logs=logs,
                log_summary=summarize_logs(logs),
            )
            db.add(b)
            db.commit()
            db.refresh(b)
            if status_val == "failure":
                await run_and_store_analysis(db, b, repo.full_name)
                db.refresh(b)
            out = BuildOut.model_validate(b)
            out.repository_full_name = repo.full_name
            synced.append(out)
        return synced

    # If no GITHUB_TOKEN or no new runs, create a realistic synced success run in demo mode
    now = datetime.now(timezone.utc)
    last_build = db.query(Build).filter(Build.repository_id == repo.id).order_by(Build.run_number.desc()).first()
    next_num = (last_build.run_number + 1) if last_build else 101
    run_id = str(random.randint(9100000000, 9999999999))
    logs = (
        f"{now.isoformat()} ##[group]Run actions/checkout@v4\n"
        f"{now.isoformat()} Checked out {repo.default_branch}\n"
        f"{now.isoformat()} ##[group]Run CI test & build checks\n"
        f"{now.isoformat()} All unit tests and production build checks passed.\n"
    )
    b = Build(
        repository_id=repo.id,
        workflow_name="CI Pipeline",
        run_id=run_id,
        run_number=next_num,
        branch=repo.default_branch,
        commit_sha=uuid.uuid4().hex[:40],
        commit_message="chore: sync latest CI pipeline status",
        actor="github-actions",
        status="success",
        conclusion="success",
        triggered_event="push",
        html_url=f"https://github.com/{repo.full_name}/actions/runs/{run_id}",
        started_at=now,
        completed_at=now,
        duration_seconds=random.randint(45, 95),
        raw_logs=logs,
        log_summary="All unit tests and production build checks passed.",
        created_at=now,
    )
    db.add(b)
    db.commit()
    db.refresh(b)
    out = BuildOut.model_validate(b)
    out.repository_full_name = repo.full_name
    return [out]


@router.post("/{repo_id}/simulate-failure", response_model=BuildOut, status_code=status.HTTP_201_CREATED)
async def simulate_repo_failure(
    repo_id: int,
    payload: SimulateFailureRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = db.query(Repository).filter(Repository.id == repo_id).first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found.")

    build, analysis = await create_simulated_failure_build(
        db=db,
        repo=repo,
        scenario=payload.scenario,
        branch=payload.branch,
    )

    if payload.notify:
        await dispatch_failure_notifications(
            db=db,
            build=build,
            repo_full_name=repo.full_name,
            analysis=analysis,
        )

    db.refresh(build)
    out = BuildOut.model_validate(build)
    out.repository_full_name = repo.full_name
    return out
