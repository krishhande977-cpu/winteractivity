from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.db.session import get_db
from app.models.entities import Build, NotificationLog, User
from app.schemas.schemas import (
    IntegrationSettingsOut,
    IntegrationSettingsUpdate,
    NotificationLogOut,
    TestNotificationRequest,
)
from app.services.notification_service import (
    dispatch_failure_notifications,
    get_effective_integrations,
    set_config_value,
)

router = APIRouter(tags=["Notifications & Integrations"])


def _mask_secret(val: str) -> str:
    if not val:
        return ""
    if len(val) <= 12:
        return "*" * len(val)
    return f"{val[:8]}...{val[-4:]}"


@router.get("/notifications", response_model=List[NotificationLogOut])
def list_notifications(
    limit: int = Query(30, ge=1, le=100),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    rows = (
        db.query(NotificationLog)
        .order_by(NotificationLog.sent_at.desc())
        .limit(limit)
        .all()
    )
    return [NotificationLogOut.model_validate(r) for r in rows]


@router.post("/notifications/test", response_model=List[NotificationLogOut])
async def test_notification_channel(
    payload: TestNotificationRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    build = None
    repo_name = "acme-cloud/payment-gateway"
    analysis = None

    if payload.build_id:
        build = (
            db.query(Build)
            .options(joinedload(Build.repository), joinedload(Build.analysis))
            .filter(Build.id == payload.build_id)
            .first()
        )
        if not build:
            raise HTTPException(status_code=404, detail="Build not found.")
        repo_name = build.repository.full_name if build.repository else repo_name
        analysis = build.analysis

    logs = await dispatch_failure_notifications(
        db=db,
        build=build,
        repo_full_name=repo_name,
        analysis=analysis,
        channels=[payload.channel],
        custom_message=payload.custom_message,
    )
    return [NotificationLogOut.model_validate(l) for l in logs]


@router.get("/integrations", response_model=IntegrationSettingsOut)
def get_integrations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    settings = get_settings()
    cfg = get_effective_integrations(db)
    return IntegrationSettingsOut(
        github_token_configured=bool(settings.GITHUB_TOKEN),
        github_webhook_secret_configured=bool(settings.GITHUB_WEBHOOK_SECRET),
        llm_provider=cfg["llm_provider"],
        openai_configured=bool(settings.OPENAI_API_KEY),
        gemini_configured=bool(settings.GEMINI_API_KEY),
        n8n_webhook_url=cfg["n8n_webhook_url"],
        n8n_enabled=cfg["n8n_enabled"],
        slack_webhook_url_masked=_mask_secret(cfg["slack_webhook_url"]),
        slack_enabled=cfg["slack_enabled"],
        telegram_configured=bool(cfg["telegram_bot_token"] and cfg["telegram_chat_id"]),
        telegram_chat_id=cfg["telegram_chat_id"],
        telegram_enabled=cfg["telegram_enabled"],
    )


@router.put("/integrations", response_model=IntegrationSettingsOut)
def update_integrations(
    payload: IntegrationSettingsUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if payload.n8n_webhook_url is not None or payload.n8n_enabled is not None:
        set_config_value(db, "n8n_webhook_url", payload.n8n_webhook_url, payload.n8n_enabled)
    if payload.slack_webhook_url is not None or payload.slack_enabled is not None:
        set_config_value(db, "slack_webhook_url", payload.slack_webhook_url, payload.slack_enabled)
    if payload.telegram_bot_token is not None or payload.telegram_enabled is not None:
        set_config_value(db, "telegram_bot_token", payload.telegram_bot_token, payload.telegram_enabled)
    if payload.telegram_chat_id is not None:
        set_config_value(db, "telegram_chat_id", payload.telegram_chat_id, None)
    if payload.llm_provider is not None:
        set_config_value(db, "llm_provider", payload.llm_provider, True)

    return get_integrations(db=db, current_user=current_user)
