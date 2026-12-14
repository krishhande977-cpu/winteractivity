import asyncio
import hashlib
import hmac
import json
import os
import sys

import httpx
import pytest

# Ensure backend root is on path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

os.environ["AUTO_SQLITE_FALLBACK"] = "true"
os.environ["SQLITE_FALLBACK_PATH"] = "./test_deploybot.db"
os.environ["DATABASE_URL"] = "sqlite:///./test_deploybot.db"
os.environ["DEMO_MODE"] = "true"

from app.core.config import get_settings  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed_service import seed_demo_data  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    if os.path.exists("./test_deploybot.db"):
        os.remove("./test_deploybot.db")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield
    engine.dispose()
    if os.path.exists("./test_deploybot.db"):
        os.remove("./test_deploybot.db")


def _run(coro):
    return asyncio.run(coro)


def test_health():
    async def _go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/health")
            assert resp.status_code == 200
            assert resp.json()["status"] == "ok"

    _run(_go())


def test_auth_dashboard_and_mcp_bridge():
    async def _go():
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            login_resp = await client.post(
                "/api/v1/auth/login",
                json={"email": "demo@deploybot.dev", "password": "DeployBot123!"},
            )
            assert login_resp.status_code == 200
            token = login_resp.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            stats_resp = await client.get("/api/v1/dashboard/stats", headers=headers)
            assert stats_resp.status_code == 200
            stats = stats_resp.json()
            assert stats["total_builds"] >= 20
            assert stats["failed_builds"] >= 5
            assert len(stats["trends"]) == 10

            # Test direct AI analyzer
            analyze_resp = await client.post(
                "/api/v1/builds/analyze-direct",
                headers=headers,
                json={
                    "raw_logs": "ERROR: failed to solve: COPY failed: stat dist: file does not exist",
                    "workflow_name": "Docker CI",
                    "repository_name": "acme-cloud/payment-gateway",
                },
            )
            assert analyze_resp.status_code == 200
            assert analyze_resp.json()["error_category"] == "Docker & Container"

            # Test MCP bridge tools
            mcp_resp = await client.post(
                "/api/v1/mcp/execute",
                headers=headers,
                json={"tool": "get_repository_stats", "arguments": {}},
            )
            assert mcp_resp.status_code == 200
            assert len(mcp_resp.json()["result"]) >= 4

    _run(_go())


def test_github_webhook_hmac_and_analysis():
    async def _go():
        settings = get_settings()
        payload = {
            "action": "completed",
            "repository": {
                "id": 99999,
                "full_name": "acme-cloud/payment-gateway",
                "default_branch": "main",
            },
            "workflow_run": {
                "id": 77777777,
                "name": "Payment Webhook CI",
                "run_number": 999,
                "head_branch": "main",
                "head_sha": "abcdef1234567890abcdef1234567890abcdef12",
                "status": "completed",
                "conclusion": "failure",
                "event": "push",
                "html_url": "https://github.com/acme-cloud/payment-gateway/actions/runs/77777777",
                "head_commit": {"message": "fix: update Dockerfile"},
                "actor": {"login": "tester"},
            },
            "raw_logs": "ERROR: failed to solve: COPY failed: stat /var/lib/buildkit/dist: file does not exist\n##[error]Process completed with exit code 1.",
        }
        body = json.dumps(payload).encode("utf-8")
        sig = "sha256=" + hmac.new(
            settings.GITHUB_WEBHOOK_SECRET.encode("utf-8"),
            msg=body,
            digestmod=hashlib.sha256,
        ).hexdigest()

        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            bad_resp = await client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "workflow_run",
                    "X-Hub-Signature-256": "sha256=deadbeef",
                },
            )
            assert bad_resp.status_code == 401

            ok_resp = await client.post(
                "/api/v1/webhooks/github",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-GitHub-Event": "workflow_run",
                    "X-Hub-Signature-256": sig,
                },
            )
            assert ok_resp.status_code == 200
            data = ok_resp.json()
            assert data["ok"] is True
            assert data["status"] == "failure"
            assert data["analysis_id"] is not None
            assert data["notifications_dispatched"] >= 2

    _run(_go())
