import json
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.entities import Build, Repository, User

router = APIRouter(prefix="/mcp", tags=["MCP Server Inspector"])


class MCPCallRequest(BaseModel):
    tool: str
    arguments: Dict[str, Any] = {}


MCP_TOOL_CATALOG = [
    {
        "name": "get_recent_builds",
        "description": "Retrieve recent CI/CD builds across all repositories or filtered by repository.",
        "parameters": {"limit": "integer (default 5)", "repository": "string (optional)"},
    },
    {
        "name": "get_failed_builds",
        "description": "Retrieve failed CI/CD builds with AI error category and root cause summary.",
        "parameters": {"limit": "integer (default 5)", "repository": "string (optional)"},
    },
    {
        "name": "get_build_details",
        "description": "Retrieve full metadata and raw logs for a specific build ID.",
        "parameters": {"build_id": "integer (required)"},
    },
    {
        "name": "get_failure_analysis",
        "description": "Retrieve AI-generated root cause, explanation, and code fix for a build ID.",
        "parameters": {"build_id": "integer (required)"},
    },
    {
        "name": "get_repository_stats",
        "description": "Retrieve aggregated build counts and success rate per repository.",
        "parameters": {"repository": "string (optional)"},
    },
]


@router.get("/tools")
def list_mcp_tools(current_user: User = Depends(get_current_user)):
    return {"server": "DeployBot FastMCP", "transport": "stdio", "tools": MCP_TOOL_CATALOG}


@router.post("/execute")
def execute_mcp_tool(
    payload: MCPCallRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    args = payload.arguments or {}
    tool = payload.tool

    if tool == "get_recent_builds":
        limit = int(args.get("limit") or 5)
        repo_filter: Optional[str] = args.get("repository")
        q = db.query(Build).options(joinedload(Build.repository), joinedload(Build.analysis))
        if repo_filter:
            q = q.join(Repository).filter(Repository.full_name.ilike(f"%{repo_filter}%"))
        builds = q.order_by(Build.created_at.desc()).limit(max(1, min(limit, 50))).all()
        result = [
            {
                "build_id": b.id,
                "repository": b.repository.full_name if b.repository else "unknown",
                "workflow_name": b.workflow_name,
                "branch": b.branch,
                "status": b.status,
                "duration_seconds": b.duration_seconds,
                "error_category": b.analysis.error_category if b.analysis else None,
            }
            for b in builds
        ]
        return {"tool": tool, "result": result}

    if tool == "get_failed_builds":
        limit = int(args.get("limit") or 5)
        repo_filter = args.get("repository")
        q = (
            db.query(Build)
            .options(joinedload(Build.repository), joinedload(Build.analysis))
            .filter(Build.status == "failure")
        )
        if repo_filter:
            q = q.join(Repository).filter(Repository.full_name.ilike(f"%{repo_filter}%"))
        builds = q.order_by(Build.created_at.desc()).limit(max(1, min(limit, 50))).all()
        result = [
            {
                "build_id": b.id,
                "repository": b.repository.full_name if b.repository else "unknown",
                "workflow_name": b.workflow_name,
                "branch": b.branch,
                "severity": b.analysis.severity if b.analysis else "unknown",
                "error_category": b.analysis.error_category if b.analysis else None,
                "root_cause": b.analysis.root_cause if b.analysis else b.log_summary,
            }
            for b in builds
        ]
        return {"tool": tool, "result": result}

    if tool == "get_build_details":
        build_id = int(args.get("build_id") or 0)
        b = db.query(Build).options(joinedload(Build.repository)).filter(Build.id == build_id).first()
        if not b:
            raise HTTPException(status_code=404, detail=f"Build #{build_id} not found.")
        return {
            "tool": tool,
            "result": {
                "build_id": b.id,
                "repository": b.repository.full_name if b.repository else "unknown",
                "workflow_name": b.workflow_name,
                "branch": b.branch,
                "commit_sha": b.commit_sha[:10],
                "status": b.status,
                "raw_logs": b.raw_logs[:4000],
            },
        }

    if tool == "get_failure_analysis":
        build_id = int(args.get("build_id") or 0)
        b = db.query(Build).options(joinedload(Build.repository), joinedload(Build.analysis)).filter(Build.id == build_id).first()
        if not b:
            raise HTTPException(status_code=404, detail=f"Build #{build_id} not found.")
        if not b.analysis:
            return {"tool": tool, "result": {"build_id": build_id, "message": "No failure analysis for this build."}}
        fa = b.analysis
        return {
            "tool": tool,
            "result": {
                "build_id": b.id,
                "repository": b.repository.full_name if b.repository else "unknown",
                "error_category": fa.error_category,
                "severity": fa.severity,
                "root_cause": fa.root_cause,
                "plain_english_explanation": fa.plain_english_explanation,
                "suggested_fix": fa.suggested_fix,
                "code_snippet": fa.code_snippet,
                "affected_file": fa.affected_file,
                "confidence_score": fa.confidence_score,
            },
        }

    if tool == "get_repository_stats":
        repo_filter = args.get("repository")
        q = db.query(Repository).options(joinedload(Repository.builds))
        if repo_filter:
            q = q.filter(Repository.full_name.ilike(f"%{repo_filter}%"))
        repos = q.all()
        result = []
        for r in repos:
            total = len(r.builds)
            succ = sum(1 for b in r.builds if b.status == "success")
            fail = sum(1 for b in r.builds if b.status == "failure")
            result.append(
                {
                    "repository": r.full_name,
                    "total_builds": total,
                    "successful_builds": succ,
                    "failed_builds": fail,
                    "success_rate_percent": round((succ / total) * 100, 1) if total else 0.0,
                }
            )
        return {"tool": tool, "result": result}

    raise HTTPException(status_code=400, detail=f"Unknown MCP tool: {tool}")
