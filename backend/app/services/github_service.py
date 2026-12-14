import io
import logging
import random
import uuid
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.entities import Build, FailureAnalysis, Repository
from app.services.ai_analyzer import analyze_failure_logs

logger = logging.getLogger(__name__)


SIMULATION_SCENARIOS: Dict[str, Dict[str, str]] = {
    "docker_build": {
        "workflow_name": "Build & Push Docker Image",
        "commit_message": "chore(docker): optimize production container layers",
        "raw_logs": (
            "2026-12-08T09:10:01Z ##[group]Run actions/checkout@v4\n"
            "2026-12-08T09:10:03Z Checking out ref refs/heads/main\n"
            "2026-12-08T09:10:05Z ##[group]Run docker/build-push-action@v6\n"
            "2026-12-08T09:10:08Z #5 [internal] load build context\n"
            "2026-12-08T09:10:09Z #7 [stage-1 3/5] COPY package*.json ./\n"
            "2026-12-08T09:10:11Z #8 [stage-1 4/5] RUN npm ci --omit=dev\n"
            "2026-12-08T09:10:24Z #9 [stage-1 5/5] COPY dist/ ./dist/\n"
            "2026-12-08T09:10:24Z ERROR: failed to solve: failed to compute cache key: failed to calculate checksum of ref: \"/dist\": not found\n"
            "2026-12-08T09:10:24Z stat /var/lib/buildkit/runc-overlayfs/dist: file does not exist\n"
            "2026-12-08T09:10:25Z Error: buildx failed with: ERROR: failed to solve: COPY failed: stat dist: file does not exist\n"
            "2026-12-08T09:10:25Z ##[error]Process completed with exit code 1.\n"
        ),
    },
    "pytest_db": {
        "workflow_name": "Backend API & Migration Tests",
        "commit_message": "feat(db): add invoice ledger Alembic migration",
        "raw_logs": (
            "2026-12-08T08:42:10Z ##[group]Set up Python 3.11\n"
            "2026-12-08T08:42:14Z Installed fastapi, sqlalchemy, alembic, psycopg, pytest\n"
            "2026-12-08T08:42:16Z ##[group]Run Alembic Migrations & Pytest\n"
            "2026-12-08T08:42:17Z INFO  [alembic.runtime.migration] Context impl PostgresqlImpl.\n"
            "2026-12-08T08:42:18Z sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection failed: connection to server at \"localhost\" (127.0.0.1), port 5432 failed: Connection refused\n"
            "2026-12-08T08:42:18Z \tIs the server running on that host and accepting TCP/IP connections?\n"
            "2026-12-08T08:42:19Z FAILED tests/test_billing.py::test_create_invoice - psycopg.OperationalError: connection refused on port 5432\n"
            "2026-12-08T08:42:19Z ##[error]Process completed with exit code 1.\n"
        ),
    },
    "typescript_error": {
        "workflow_name": "Frontend Next.js CI",
        "commit_message": "feat(ui): add build duration sparkline tooltip",
        "raw_logs": (
            "2026-12-08T07:15:02Z ##[group]Run npm ci && npm run build\n"
            "2026-12-08T07:15:18Z added 482 packages in 15s\n"
            "2026-12-08T07:15:20Z    ▲ Next.js 15.1.0\n"
            "2026-12-08T07:15:21Z    Creating an optimized production build ...\n"
            "2026-12-08T07:15:29Z Failed to compile.\n"
            "2026-12-08T07:15:29Z src/components/BuildChart.tsx(48,27): error TS2345: Argument of type 'string | undefined' is not assignable to parameter of type 'string'.\n"
            "2026-12-08T07:15:29Z   Type 'undefined' is not assignable to type 'string'.\n"
            "2026-12-08T07:15:30Z ##[error]Process completed with exit code 1.\n"
        ),
    },
    "npm_dependency": {
        "workflow_name": "Web App Dependency & Unit Tests",
        "commit_message": "chore(deps): bump lucide-react and chart packages",
        "raw_logs": (
            "2026-12-08T06:04:11Z ##[group]Run npm ci\n"
            "2026-12-08T06:04:14Z npm ERR! code ERESOLVE\n"
            "2026-12-08T06:04:14Z npm ERR! ERESOLVE unable to resolve dependency tree\n"
            "2026-12-08T06:04:14Z npm ERR! While resolving: deploybot-web@1.2.0\n"
            "2026-12-08T06:04:14Z npm ERR! Found: react@19.0.0\n"
            "2026-12-08T06:04:14Z npm ERR! Could not resolve dependency: peer react@\"^18.0.0\" from recharts@2.12.7\n"
            "2026-12-08T06:04:14Z npm ERR! Fix the upstream dependency conflict, or retry with --legacy-peer-deps\n"
            "2026-12-08T06:04:15Z ##[error]Process completed with exit code 1.\n"
        ),
    },
    "k8s_oom": {
        "workflow_name": "Production Bundle & E2E",
        "commit_message": "perf(analytics): add full log indexing bundle",
        "raw_logs": (
            "2026-12-08T05:22:00Z ##[group]Run NODE_ENV=production npm run build\n"
            "2026-12-08T05:23:12Z <--- Last few GCs --->\n"
            "2026-12-08T05:23:12Z [1842:0x5f32100] 71244 ms: Mark-Compact 2041.2 (2082.5) -> 2039.8 (2083.0) MB\n"
            "2026-12-08T05:23:13Z FATAL ERROR: Reached heap limit Allocation failed - JavaScript heap out of memory\n"
            "2026-12-08T05:23:14Z Aborted (core dumped) - exit code 137\n"
            "2026-12-08T05:23:14Z ##[error]Process completed with exit code 137.\n"
        ),
    },
}


def summarize_logs(raw_logs: str) -> str:
    lines = [l.strip() for l in raw_logs.splitlines() if l.strip()]
    err_lines = [
        l for l in lines if any(k in l.lower() for k in ("error", "failed", "fatal", "exception", "eresolve"))
    ]
    if err_lines:
        return " | ".join(err_lines[:2])[:480]
    if lines:
        return " | ".join(lines[-2:])[:480]
    return "No log lines captured."


async def fetch_github_workflow_logs(owner: str, repo: str, run_id: str) -> Optional[str]:
    """Fetch and extract GitHub Actions workflow run logs ZIP if GITHUB_TOKEN is configured."""
    settings = get_settings()
    if not settings.GITHUB_TOKEN:
        return None

    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs/{run_id}/logs"
    headers = {
        "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    try:
        async with httpx.AsyncClient(timeout=25.0, follow_redirects=True) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                logger.warning("GitHub logs fetch returned %s for %s/%s run %s", resp.status_code, owner, repo, run_id)
                return None
            buf = io.BytesIO(resp.content)
            extracted_chunks: List[str] = []
            with zipfile.ZipFile(buf) as zf:
                for name in zf.namelist()[:12]:
                    if name.endswith(".txt"):
                        content = zf.read(name).decode("utf-8", errors="replace")
                        extracted_chunks.append(f"=== {name} ===\n{content}")
            combined = "\n".join(extracted_chunks)
            return combined[:45000] if combined else None
    except Exception as exc:
        logger.warning("Failed fetching GitHub Actions logs: %s", exc)
        return None


async def fetch_recent_github_runs(owner: str, repo: str, limit: int = 5) -> Optional[List[Dict[str, Any]]]:
    settings = get_settings()
    if not settings.GITHUB_TOKEN:
        return None
    url = f"https://api.github.com/repos/{owner}/{repo}/actions/runs?per_page={limit}"
    headers = {
        "Authorization": f"Bearer {settings.GITHUB_TOKEN}",
        "Accept": "application/vnd.github+json",
    }
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            resp = await client.get(url, headers=headers)
            if resp.status_code != 200:
                return None
            return resp.json().get("workflow_runs", [])
    except Exception as exc:
        logger.warning("Failed fetching GitHub runs: %s", exc)
        return None


async def run_and_store_analysis(db: Session, build: Build, repo_full_name: str, preferred_provider: Optional[str] = None) -> FailureAnalysis:
    result = await analyze_failure_logs(
        raw_logs=build.raw_logs or build.log_summary or "Build failed with exit code 1",
        repo_name=repo_full_name,
        workflow_name=build.workflow_name,
        preferred_provider=preferred_provider,
    )
    existing = db.query(FailureAnalysis).filter(FailureAnalysis.build_id == build.id).first()
    if existing:
        existing.error_category = result.error_category
        existing.severity = result.severity
        existing.root_cause = result.root_cause
        existing.plain_english_explanation = result.plain_english_explanation
        existing.suggested_fix = result.suggested_fix
        existing.code_snippet = result.code_snippet
        existing.affected_file = result.affected_file
        existing.confidence_score = result.confidence_score
        existing.llm_provider = result.llm_provider
        existing.model_name = result.model_name
        db.commit()
        db.refresh(existing)
        return existing

    analysis = FailureAnalysis(
        build_id=build.id,
        error_category=result.error_category,
        severity=result.severity,
        root_cause=result.root_cause,
        plain_english_explanation=result.plain_english_explanation,
        suggested_fix=result.suggested_fix,
        code_snippet=result.code_snippet,
        affected_file=result.affected_file,
        confidence_score=result.confidence_score,
        llm_provider=result.llm_provider,
        model_name=result.model_name,
    )
    db.add(analysis)
    db.commit()
    db.refresh(analysis)
    return analysis


async def create_simulated_failure_build(
    db: Session,
    repo: Repository,
    scenario: str = "docker_build",
    branch: str = "main",
) -> Tuple[Build, FailureAnalysis]:
    if scenario == "random" or scenario not in SIMULATION_SCENARIOS:
        scenario = random.choice(list(SIMULATION_SCENARIOS.keys()))

    tpl = SIMULATION_SCENARIOS[scenario]
    now = datetime.now(timezone.utc)
    last_build = (
        db.query(Build)
        .filter(Build.repository_id == repo.id)
        .order_by(Build.run_number.desc())
        .first()
    )
    next_num = (last_build.run_number + 1) if last_build else 101
    sha = uuid.uuid4().hex[:40]
    run_id = str(random.randint(9000000000, 9999999999))

    build = Build(
        repository_id=repo.id,
        workflow_name=tpl["workflow_name"],
        run_id=run_id,
        run_number=next_num,
        branch=branch or repo.default_branch,
        commit_sha=sha,
        commit_message=tpl["commit_message"],
        actor="yogesh-dev",
        status="failure",
        conclusion="failure",
        triggered_event="push",
        html_url=f"https://github.com/{repo.full_name}/actions/runs/{run_id}",
        started_at=now,
        completed_at=now,
        duration_seconds=random.randint(38, 145),
        raw_logs=tpl["raw_logs"],
        log_summary=summarize_logs(tpl["raw_logs"]),
        created_at=now,
    )
    db.add(build)
    db.commit()
    db.refresh(build)

    analysis = await run_and_store_analysis(db, build, repo.full_name)
    return build, analysis
