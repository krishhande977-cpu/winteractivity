import json
import logging
from typing import Any, Dict, List, Optional

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Build, FailureAnalysis, IntegrationConfig, NotificationLog

logger = logging.getLogger(__name__)


def _get_config_value(db: Session, key: str, default: str = "") -> tuple[str, bool]:
    row = db.query(IntegrationConfig).filter(IntegrationConfig.key == key).first()
    if row is not None:
        return row.value, row.is_enabled
    return default, bool(default)


def set_config_value(db: Session, key: str, value: Optional[str] = None, is_enabled: Optional[bool] = None) -> None:
    row = db.query(IntegrationConfig).filter(IntegrationConfig.key == key).first()
    if row is None:
        row = IntegrationConfig(
            key=key,
            value=value or "",
            is_enabled=True if is_enabled is None else is_enabled,
        )
        db.add(row)
    else:
        if value is not None:
            row.value = value
        if is_enabled is not None:
            row.is_enabled = is_enabled
    db.commit()


def get_effective_integrations(db: Session) -> Dict[str, Any]:
    settings = get_settings()
    n8n_url, n8n_enabled = _get_config_value(db, "n8n_webhook_url", settings.N8N_WEBHOOK_URL)
    slack_url, slack_enabled = _get_config_value(db, "slack_webhook_url", settings.SLACK_WEBHOOK_URL)
    tg_token, tg_enabled = _get_config_value(db, "telegram_bot_token", settings.TELEGRAM_BOT_TOKEN)
    tg_chat, _ = _get_config_value(db, "telegram_chat_id", settings.TELEGRAM_CHAT_ID)
    llm_provider, _ = _get_config_value(db, "llm_provider", settings.LLM_PROVIDER)

    return {
        "n8n_webhook_url": n8n_url,
        "n8n_enabled": n8n_enabled,
        "slack_webhook_url": slack_url,
        "slack_enabled": slack_enabled,
        "telegram_bot_token": tg_token,
        "telegram_chat_id": tg_chat,
        "telegram_enabled": tg_enabled,
        "llm_provider": llm_provider or settings.LLM_PROVIDER,
    }


def build_failure_report_payload(
    build: Optional[Build],
    repo_full_name: str,
    analysis: Optional[FailureAnalysis],
    custom_message: Optional[str] = None,
) -> Dict[str, Any]:
    if build is None:
        return {
            "event": "deploybot.test_alert",
            "repository": repo_full_name,
            "workflow": "DeployBot Integration Test",
            "branch": "main",
            "commit_sha": "test-0001",
            "status": "failure",
            "severity": "high",
            "error_category": "Configuration & Secrets",
            "root_cause": custom_message or "Test alert triggered from DeployBot Automation Center.",
            "plain_english_explanation": "This verifies end-to-end alert delivery from DeployBot to n8n / Slack / Telegram.",
            "suggested_fix": "No action needed — integration is healthy!",
            "html_url": "http://localhost:3000/automations",
        }

    return {
        "event": "deploybot.pipeline_failure",
        "build_id": build.id,
        "repository": repo_full_name,
        "workflow": build.workflow_name,
        "run_number": build.run_number,
        "branch": build.branch,
        "commit_sha": build.commit_sha[:8],
        "commit_message": build.commit_message,
        "actor": build.actor,
        "status": build.status,
        "duration_seconds": build.duration_seconds,
        "severity": analysis.severity if analysis else "high",
        "error_category": analysis.error_category if analysis else "Build & Compilation",
        "root_cause": analysis.root_cause if analysis else build.log_summary,
        "plain_english_explanation": analysis.plain_english_explanation if analysis else "",
        "suggested_fix": analysis.suggested_fix if analysis else "",
        "affected_file": analysis.affected_file if analysis else "",
        "html_url": build.html_url or f"http://localhost:3000/builds/{build.id}",
    }


async def _send_n8n(url: str, payload: Dict[str, Any]) -> tuple[str, Optional[int], str]:
    if not url:
        return "mocked", 200, "No N8N_WEBHOOK_URL configured — recorded simulated n8n trigger."
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(url, json=payload)
            if 200 <= resp.status_code < 300:
                return "sent", resp.status_code, ""
            return "failed", resp.status_code, resp.text[:300]
    except Exception as exc:
        return "failed", None, str(exc)[:300]


async def _send_slack(webhook_url: str, payload: Dict[str, Any]) -> tuple[str, Optional[int], str]:
    slack_body = {
        "text": f":rotating_light: *CI/CD Failure in `{payload['repository']}`* ({payload['branch']})",
        "blocks": [
            {
                "type": "header",
                "text": {"type": "plain_text", "text": f"DeployBot Alert: {payload['repository']}"},
            },
            {
                "type": "section",
                "fields": [
                    {"type": "mrkdwn", "text": f"*Workflow:*\n{payload['workflow']}"},
                    {"type": "mrkdwn", "text": f"*Category:*\n{payload['error_category']} ({payload['severity'].upper()})"},
                    {"type": "mrkdwn", "text": f"*Branch / Commit:*\n`{payload['branch']}` (`{payload['commit_sha']}`)"},
                    {"type": "mrkdwn", "text": f"*Affected File:*\n`{payload.get('affected_file') or 'N/A'}`"},
                ],
            },
            {
                "type": "section",
                "text": {"type": "mrkdwn", "text": f"*Root Cause:*\n{payload['root_cause']}\n\n*Suggested Fix:*\n{payload['suggested_fix'][:500]}"},
            },
        ],
    }
    if not webhook_url:
        return "mocked", 200, "No SLACK_WEBHOOK_URL configured — recorded simulated Slack Block Kit alert."
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(webhook_url, json=slack_body)
            if 200 <= resp.status_code < 300:
                return "sent", resp.status_code, ""
            return "failed", resp.status_code, resp.text[:300]
    except Exception as exc:
        return "failed", None, str(exc)[:300]


async def _send_telegram(bot_token: str, chat_id: str, payload: Dict[str, Any]) -> tuple[str, Optional[int], str]:
    text = (
        f"🚨 <b>DeployBot CI/CD Failure</b>\n"
        f"<b>Repo:</b> {payload['repository']} (<code>{payload['branch']}</code>)\n"
        f"<b>Workflow:</b> {payload['workflow']}\n"
        f"<b>Category:</b> {payload['error_category']} [{payload['severity'].upper()}]\n\n"
        f"<b>Root Cause:</b>\n{payload['root_cause']}\n\n"
        f"<b>Suggested Fix:</b>\n{payload['suggested_fix'][:600]}"
    )
    if not bot_token or not chat_id:
        return "mocked", 200, "No TELEGRAM_BOT_TOKEN/CHAT_ID configured — recorded simulated Telegram message."
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            )
            if 200 <= resp.status_code < 300:
                return "sent", resp.status_code, ""
            return "failed", resp.status_code, resp.text[:300]
    except Exception as exc:
        return "failed", None, str(exc)[:300]


async def dispatch_failure_notifications(
    db: Session,
    build: Optional[Build],
    repo_full_name: str,
    analysis: Optional[FailureAnalysis],
    channels: Optional[List[str]] = None,
    custom_message: Optional[str] = None,
) -> List[NotificationLog]:
    cfg = get_effective_integrations(db)
    payload = build_failure_report_payload(build, repo_full_name, analysis, custom_message)
    preview = json.dumps(payload, indent=2)[:1800]

    target_channels = channels or ["n8n", "slack", "telegram"]
    logs: List[NotificationLog] = []

    for ch in target_channels:
        if ch == "n8n" and (channels or cfg["n8n_enabled"] or not cfg["n8n_webhook_url"]):
            status, code, err = await _send_n8n(cfg["n8n_webhook_url"], payload)
            recipient = cfg["n8n_webhook_url"] or "n8n-webhook (demo)"
        elif ch == "slack" and (channels or cfg["slack_enabled"] or not cfg["slack_webhook_url"]):
            status, code, err = await _send_slack(cfg["slack_webhook_url"], payload)
            recipient = "#devops-alerts (Slack)"
        elif ch == "telegram" and (channels or cfg["telegram_enabled"] or not cfg["telegram_bot_token"]):
            status, code, err = await _send_telegram(cfg["telegram_bot_token"], cfg["telegram_chat_id"], payload)
            recipient = cfg["telegram_chat_id"] or "telegram-devops-chat (demo)"
        else:
            continue

        entry = NotificationLog(
            build_id=build.id if build else None,
            channel=ch,
            status=status,
            recipient=recipient[:255],
            payload_preview=preview,
            response_code=code,
            error_message=err,
        )
        db.add(entry)
        logs.append(entry)

    db.commit()
    for entry in logs:
        db.refresh(entry)
    return logs
