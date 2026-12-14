import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import verify_github_signature
from app.db.session import get_db
from app.models.entities import Build, Repository
from app.services.github_service import (
    fetch_github_workflow_logs,
    run_and_store_analysis,
    summarize_logs,
)
from app.services.notification_service import dispatch_failure_notifications, get_effective_integrations

router = APIRouter(prefix="/webhooks", tags=["GitHub Webhooks"])


@router.post("/github", status_code=status.HTTP_200_OK)
async def github_webhook_receiver(
    request: Request,
    x_github_event: str = Header(default="workflow_run"),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> Dict[str, Any]:
    raw_body = await request.body()
    settings = get_settings()

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload.")

    if x_github_event == "ping":
        return {"ok": True, "event": "ping", "message": "DeployBot webhook connected successfully."}

    repo_data = payload.get("repository") or {}
    full_name = repo_data.get("full_name")
    if not full_name:
        raise HTTPException(status_code=400, detail="Missing repository.full_name in webhook payload.")

    repo = db.query(Repository).filter(Repository.full_name == full_name).first()
    secret = repo.webhook_secret if repo and repo.webhook_secret else settings.GITHUB_WEBHOOK_SECRET

    # Enforce HMAC signature verification when header is supplied or repo enforces a secret
    if x_hub_signature_256 is not None:
        if not verify_github_signature(raw_body, x_hub_signature_256, secret):
            raise HTTPException(status_code=401, detail="Invalid X-Hub-Signature-256 signature.")

    if not repo:
        owner, name = full_name.split("/", 1) if "/" in full_name else ("github", full_name)
        repo = Repository(
            owner=owner,
            name=name,
            full_name=full_name,
            default_branch=repo_data.get("default_branch", "main"),
            github_repo_id=repo_data.get("id"),
            webhook_secret=settings.GITHUB_WEBHOOK_SECRET,
            description=repo_data.get("description") or "Connected via GitHub Webhook",
            is_active=True,
        )
        db.add(repo)
        db.commit()
        db.refresh(repo)

    if x_github_event not in ("workflow_run", "workflow_job"):
        return {"ok": True, "ignored": True, "event": x_github_event}

    wf_run = payload.get("workflow_run") or payload.get("workflow_job") or {}
    action = payload.get("action", "completed")
    run_id = str(wf_run.get("id") or uuid.uuid4().hex[:10])
    conclusion = wf_run.get("conclusion") or ""
    raw_status = wf_run.get("status") or "completed"

    if raw_status != "completed":
        normalized_status = "in_progress"
    elif conclusion == "success":
        normalized_status = "success"
    elif conclusion in ("cancelled", "skipped"):
        normalized_status = "cancelled"
    else:
        normalized_status = "failure"

    # Fetch logs from GitHub API if token is set, else use inline payload logs or fallback summary
    inline_logs = payload.get("raw_logs") or wf_run.get("logs") or ""
    if not inline_logs and normalized_status == "failure":
        inline_logs = await fetch_github_workflow_logs(repo.owner, repo.name, run_id) or ""

    if not inline_logs:
        inline_logs = (
            f"GitHub Actions {x_github_event} ({action}) for {full_name}\n"
            f"Workflow: {wf_run.get('name', 'CI')}\n"
            f"Status: {raw_status} | Conclusion: {conclusion or 'pending'}\n"
            f"Branch: {wf_run.get('head_branch', repo.default_branch)}"
        )

    now = datetime.now(timezone.utc)
    existing = db.query(Build).filter(Build.run_id == run_id).first()
    if existing:
        existing.status = normalized_status
        existing.conclusion = conclusion or normalized_status
        existing.completed_at = now if raw_status == "completed" else None
        if inline_logs:
            existing.raw_logs = inline_logs
            existing.log_summary = summarize_logs(inline_logs)
        db.commit()
        db.refresh(existing)
        build = existing
    else:
        head_commit = wf_run.get("head_commit") or {}
        actor = (wf_run.get("actor") or payload.get("sender") or {}).get("login", "github-actions")
        build = Build(
            repository_id=repo.id,
            workflow_name=wf_run.get("name") or (payload.get("workflow") or {}).get("name") or "GitHub Actions CI",
            run_id=run_id,
            run_number=int(wf_run.get("run_number") or 1),
            branch=wf_run.get("head_branch") or repo.default_branch,
            commit_sha=wf_run.get("head_sha") or uuid.uuid4().hex[:40],
            commit_message=(head_commit.get("message") or "Triggered via GitHub Webhook")[:490],
            actor=actor,
            status=normalized_status,
            conclusion=conclusion or normalized_status,
            triggered_event=wf_run.get("event") or x_github_event,
            html_url=wf_run.get("html_url") or "",
            started_at=now,
            completed_at=now if raw_status == "completed" else None,
            duration_seconds=int(payload.get("duration_seconds") or 65),
            raw_logs=inline_logs,
            log_summary=summarize_logs(inline_logs),
            created_at=now,
        )
        db.add(build)
        db.commit()
        db.refresh(build)

    analysis_id = None
    notifications_dispatched = 0
    if normalized_status == "failure":
        cfg = get_effective_integrations(db)
        analysis = await run_and_store_analysis(
            db=db,
            build=build,
            repo_full_name=repo.full_name,
            preferred_provider=cfg["llm_provider"],
        )
        analysis_id = analysis.id
        logs = await dispatch_failure_notifications(
            db=db,
            build=build,
            repo_full_name=repo.full_name,
            analysis=analysis,
        )
        notifications_dispatched = len(logs)

    return {
        "ok": True,
        "build_id": build.id,
        "status": build.status,
        "analysis_id": analysis_id,
        "notifications_dispatched": notifications_dispatched,
    }
