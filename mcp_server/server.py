"""DeployBot MCP (Model Context Protocol) Server.

Exposes CI/CD build history, failure diagnostics, and repository statistics
to AI coding agents (Antigravity, Claude Desktop, Cursor) over stdio.
"""
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

from mcp.server.fastmcp import FastMCP
from sqlalchemy.orm import joinedload

# Allow importing backend app modules regardless of CWD
BACKEND_DIR = Path(__file__).resolve().parent.parent / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

# Default fallback DB path relative to backend if not already set
if not os.environ.get("SQLITE_FALLBACK_PATH"):
    os.environ["SQLITE_FALLBACK_PATH"] = str(BACKEND_DIR / "deploybot_local.db")

from app.db.session import SessionLocal  # noqa: E402
from app.models.entities import Build, FailureAnalysis, Repository  # noqa: E402

mcp = FastMCP("DeployBot")


def _format_build_summary(b: Build) -> Dict[str, Any]:
    return {
        "build_id": b.id,
        "repository": b.repository.full_name if b.repository else "unknown",
        "workflow_name": b.workflow_name,
        "run_number": b.run_number,
        "branch": b.branch,
        "commit_sha": b.commit_sha[:10],
        "commit_message": b.commit_message,
        "actor": b.actor,
        "status": b.status,
        "duration_seconds": b.duration_seconds,
        "created_at": b.created_at.isoformat() if b.created_at else None,
        "has_ai_analysis": b.analysis is not None,
        "error_category": b.analysis.error_category if b.analysis else None,
    }


@mcp.tool()
def get_recent_builds(limit: int = 10, repository: Optional[str] = None) -> str:
    """Retrieve recent CI/CD builds across all repositories or filtered by repository (owner/repo)."""
    db = SessionLocal()
    try:
        q = db.query(Build).options(joinedload(Build.repository), joinedload(Build.analysis))
        if repository:
            q = q.join(Repository).filter(Repository.full_name.ilike(f"%{repository}%"))
        builds = q.order_by(Build.created_at.desc()).limit(max(1, min(limit, 50))).all()
        return json.dumps([_format_build_summary(b) for b in builds], indent=2)
    finally:
        db.close()


@mcp.tool()
def get_failed_builds(limit: int = 10, repository: Optional[str] = None) -> str:
    """Retrieve failed CI/CD builds along with their AI error category and root cause summary."""
    db = SessionLocal()
    try:
        q = (
            db.query(Build)
            .options(joinedload(Build.repository), joinedload(Build.analysis))
            .filter(Build.status == "failure")
        )
        if repository:
            q = q.join(Repository).filter(Repository.full_name.ilike(f"%{repository}%"))
        builds = q.order_by(Build.created_at.desc()).limit(max(1, min(limit, 50))).all()
        results: List[Dict[str, Any]] = []
        for b in builds:
            item = _format_build_summary(b)
            item["log_summary"] = b.log_summary
            if b.analysis:
                item["severity"] = b.analysis.severity
                item["root_cause"] = b.analysis.root_cause
            results.append(item)
        return json.dumps(results, indent=2)
    finally:
        db.close()


@mcp.tool()
def get_build_details(build_id: int) -> str:
    """Retrieve full details, metadata, and raw pipeline logs for a specific build ID."""
    db = SessionLocal()
    try:
        b = (
            db.query(Build)
            .options(joinedload(Build.repository), joinedload(Build.analysis))
            .filter(Build.id == build_id)
            .first()
        )
        if not b:
            return json.dumps({"error": f"Build #{build_id} not found."})
        data = _format_build_summary(b)
        data.update(
            {
                "run_id": b.run_id,
                "triggered_event": b.triggered_event,
                "html_url": b.html_url,
                "log_summary": b.log_summary,
                "raw_logs": b.raw_logs[:8000],
            }
        )
        return json.dumps(data, indent=2)
    finally:
        db.close()


@mcp.tool()
def get_failure_analysis(build_id: int) -> str:
    """Retrieve the AI-generated root cause, plain-English explanation, and code fix for a failed build."""
    db = SessionLocal()
    try:
        b = (
            db.query(Build)
            .options(joinedload(Build.repository), joinedload(Build.analysis))
            .filter(Build.id == build_id)
            .first()
        )
        if not b:
            return json.dumps({"error": f"Build #{build_id} not found."})
        if not b.analysis:
            return json.dumps(
                {
                    "build_id": build_id,
                    "status": b.status,
                    "message": "No failure analysis exists for this build.",
                }
            )
        fa: FailureAnalysis = b.analysis
        return json.dumps(
            {
                "build_id": b.id,
                "repository": b.repository.full_name if b.repository else "unknown",
                "workflow_name": b.workflow_name,
                "branch": b.branch,
                "error_category": fa.error_category,
                "severity": fa.severity,
                "root_cause": fa.root_cause,
                "plain_english_explanation": fa.plain_english_explanation,
                "suggested_fix": fa.suggested_fix,
                "code_snippet": fa.code_snippet,
                "affected_file": fa.affected_file,
                "confidence_score": fa.confidence_score,
                "llm_provider": fa.llm_provider,
                "model_name": fa.model_name,
            },
            indent=2,
        )
    finally:
        db.close()


@mcp.tool()
def get_repository_stats(repository: Optional[str] = None) -> str:
    """Retrieve aggregated CI/CD statistics (total builds, successes, failures, success rate) per repository."""
    db = SessionLocal()
    try:
        q = db.query(Repository).options(joinedload(Repository.builds))
        if repository:
            q = q.filter(Repository.full_name.ilike(f"%{repository}%"))
        repos = q.all()
        stats = []
        for r in repos:
            total = len(r.builds)
            success = sum(1 for b in r.builds if b.status == "success")
            failed = sum(1 for b in r.builds if b.status == "failure")
            rate = round((success / total) * 100, 1) if total > 0 else 0.0
            stats.append(
                {
                    "repository_id": r.id,
                    "full_name": r.full_name,
                    "default_branch": r.default_branch,
                    "total_builds": total,
                    "successful_builds": success,
                    "failed_builds": failed,
                    "success_rate_percent": rate,
                }
            )
        return json.dumps(stats, indent=2)
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run(transport="stdio")
