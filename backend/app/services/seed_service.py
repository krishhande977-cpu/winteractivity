import json
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import get_password_hash
from app.models.entities import (
    Build,
    FailureAnalysis,
    NotificationLog,
    Repository,
    User,
)


def seed_demo_data(db: Session) -> None:
    """Seed realistic DevOps user, repositories, builds, failure logs, AI analyses, and notifications."""
    settings = get_settings()
    if not settings.DEMO_MODE:
        return

    existing_user = db.query(User).filter(User.email == "demo@deploybot.dev").first()
    if not existing_user:
        demo_user = User(
            email="demo@deploybot.dev",
            full_name="Alex Rivera (DevOps Lead)",
            hashed_password=get_password_hash("DeployBot123!"),
            role="admin",
            is_active=True,
        )
        db.add(demo_user)
        db.commit()
        db.refresh(demo_user)
    else:
        demo_user = existing_user

    if db.query(Repository).count() > 0:
        return

    repos_spec = [
        {
            "owner": "acme-cloud",
            "name": "payment-gateway",
            "default_branch": "main",
            "description": "FastAPI & Stripe microservice handling real-time checkout settlements",
        },
        {
            "owner": "acme-cloud",
            "name": "deploybot-web",
            "default_branch": "main",
            "description": "Next.js TypeScript customer portal & observability dashboard",
        },
        {
            "owner": "acme-cloud",
            "name": "ml-inference-worker",
            "default_branch": "main",
            "description": "Dockerized Python GPU worker for real-time fraud scoring",
        },
        {
            "owner": "acme-cloud",
            "name": "infra-terraform",
            "default_branch": "main",
            "description": "AWS EKS, RDS PostgreSQL, and VPC infrastructure-as-code modules",
        },
    ]

    repos = []
    for spec in repos_spec:
        r = Repository(
            owner=spec["owner"],
            name=spec["name"],
            full_name=f"{spec['owner']}/{spec['name']}",
            default_branch=spec["default_branch"],
            github_repo_id=100000 + len(repos) + 1,
            webhook_secret=settings.GITHUB_WEBHOOK_SECRET,
            description=spec["description"],
            is_active=True,
            user_id=demo_user.id,
        )
        db.add(r)
        repos.append(r)
    db.commit()
    for r in repos:
        db.refresh(r)

    now = datetime.now(timezone.utc)

    # Rich realistic build timeline spanning last 10 days
    build_templates = [
        # Day -9
        (0, "Backend CI & Pytest", "main", "success", 74, "chore: upgrade pydantic to 2.10", "priya-s", "push"),
        (1, "Next.js Production Build", "main", "success", 92, "feat: add dark mode theme tokens", "alex-r", "push"),
        # Day -8
        (2, "Docker Build & Push", "main", "failure", 48, "chore(docker): trim image layers", "marcus-k", "push"),
        (0, "Backend CI & Pytest", "feat/webhooks", "success", 68, "feat: add hmac signature verification", "priya-s", "pull_request"),
        # Day -7
        (1, "Next.js Production Build", "feat/charts", "failure", 55, "feat(ui): add failure trend tooltip", "alex-r", "pull_request"),
        (3, "Terraform Plan & Validate", "main", "success", 41, "infra: enable RDS automated backups", "elena-v", "push"),
        # Day -6
        (1, "Next.js Production Build", "main", "success", 88, "fix: resolve TS2345 null prop type", "alex-r", "push"),
        (0, "Backend CI & Pytest", "main", "failure", 39, "feat(db): add ledger migration 0004", "priya-s", "push"),
        # Day -5
        (0, "Backend CI & Pytest", "main", "success", 79, "fix(ci): add postgres healthcheck", "priya-s", "push"),
        (2, "Docker Build & Push", "main", "success", 118, "fix(docker): multi-stage dist copy", "marcus-k", "push"),
        # Day -4
        (1, "Web Dependency & Lint", "feat/deps", "failure", 29, "chore(deps): bump recharts & react", "alex-r", "pull_request"),
        (3, "Terraform Plan & Validate", "main", "success", 44, "infra: tune EKS node autoscaling", "elena-v", "push"),
        # Day -3
        (0, "Backend CI & Pytest", "main", "success", 72, "test: add webhook replay tests", "priya-s", "push"),
        (2, "ML Worker E2E Suite", "main", "failure", 134, "perf: load full embeddings in build", "marcus-k", "push"),
        # Day -2
        (1, "Next.js Production Build", "main", "success", 85, "feat: ship AI log inspector drawer", "alex-r", "push"),
        (3, "Terraform Apply Staging", "main", "failure", 22, "deploy: rotate staging db password", "elena-v", "workflow_dispatch"),
        # Day -1
        (0, "Backend CI & Pytest", "main", "success", 76, "refactor: extract notification service", "priya-s", "push"),
        (2, "Docker Build & Push", "main", "success", 112, "perf: set NODE_OPTIONS heap limit", "marcus-k", "push"),
        # Today
        (1, "Next.js Production Build", "main", "success", 84, "feat: live dashboard metrics polling", "alex-r", "push"),
        (0, "Backend CI & Pytest", "feat/stripe-v3", "failure", 51, "feat: support multi-currency refunds", "priya-s", "pull_request"),
    ]

    failure_payloads = {
        "Docker Build & Push": {
            "logs": (
                "2026-12-01T10:12:01Z ##[group]Run docker/build-push-action@v6\n"
                "2026-12-01T10:12:14Z #9 [stage-1 5/5] COPY dist/ ./dist/\n"
                "2026-12-01T10:12:14Z ERROR: failed to solve: COPY failed: stat /var/lib/buildkit/dist: file does not exist\n"
                "2026-12-01T10:12:14Z ##[error]Process completed with exit code 1."
            ),
            "category": "Docker & Container",
            "severity": "high",
            "root_cause": "Docker COPY instruction failed because `dist/` was not generated in the build context before copying.",
            "explanation": "The container build attempted to copy compiled output (`dist/`), which doesn't exist yet because `npm run build` wasn't run inside a builder stage.",
            "fix": "Use a multi-stage Dockerfile where Stage 1 runs `npm run build` and Stage 2 copies `--from=builder /app/dist ./dist`.",
            "snippet": "FROM node:20-alpine AS builder\nWORKDIR /app\nCOPY . .\nRUN npm ci && npm run build\n\nFROM node:20-alpine\nCOPY --from=builder /app/dist ./dist",
            "file": "Dockerfile",
            "confidence": 0.95,
        },
        "Next.js Production Build": {
            "logs": (
                "2026-12-02T14:20:05Z    ▲ Next.js 15.1.0\n"
                "2026-12-02T14:20:14Z Failed to compile.\n"
                "2026-12-02T14:20:14Z src/components/BuildChart.tsx(48,27): error TS2345: Argument of type 'string | undefined' is not assignable to parameter of type 'string'.\n"
                "2026-12-02T14:20:14Z ##[error]Process completed with exit code 1."
            ),
            "category": "Build & Compilation",
            "severity": "high",
            "root_cause": "TypeScript compiler rejected `src/components/BuildChart.tsx:48` due to `string | undefined` passed to `string`.",
            "explanation": "Strict TypeScript checking caught a possibly undefined field (`conclusion`) passed into a formatter expecting a non-null string.",
            "fix": "Provide a nullish coalescing fallback (`value ?? 'pending'`) or narrow the type before formatting.",
            "snippet": "const label = formatConclusion(build.conclusion ?? 'pending');",
            "file": "src/components/BuildChart.tsx",
            "confidence": 0.97,
        },
        "Backend CI & Pytest": {
            "logs": (
                "2026-12-03T11:05:10Z ##[group]Run Alembic & Pytest\n"
                "2026-12-03T11:05:12Z sqlalchemy.exc.OperationalError: (psycopg.OperationalError) connection to server at \"localhost\" port 5432 failed: Connection refused\n"
                "2026-12-03T11:05:12Z FAILED tests/test_ledger.py::test_settlement_atomic\n"
                "2026-12-03T11:05:12Z ##[error]Process completed with exit code 1."
            ),
            "category": "Database & Migration",
            "severity": "critical",
            "root_cause": "Pytest / Alembic could not connect to PostgreSQL on `localhost:5432` (Connection refused).",
            "explanation": "The test job started running database migrations before PostgreSQL was listening, or no PostgreSQL service container was defined in the workflow.",
            "fix": "Add a `postgres:16-alpine` service container with `--health-cmd pg_isready` in `.github/workflows/ci.yml`.",
            "snippet": "services:\n  postgres:\n    image: postgres:16-alpine\n    ports: ['5432:5432']\n    options: --health-cmd pg_isready --health-interval 10s --health-retries 5",
            "file": ".github/workflows/ci.yml",
            "confidence": 0.96,
        },
        "Web Dependency & Lint": {
            "logs": (
                "2026-12-04T09:11:00Z ##[group]Run npm ci\n"
                "2026-12-04T09:11:03Z npm ERR! code ERESOLVE\n"
                "2026-12-04T09:11:03Z npm ERR! Could not resolve dependency: peer react@\"^18.0.0\" from recharts@2.12.7\n"
                "2026-12-04T09:11:04Z ##[error]Process completed with exit code 1."
            ),
            "category": "Dependency Error",
            "severity": "medium",
            "root_cause": "`npm ci` failed with `ERESOLVE` peer dependency conflict between `react@19` and `recharts@2.12.7`.",
            "explanation": "A charting library expects React 18, while the project upgraded to React 19, causing strict npm dependency resolution to abort.",
            "fix": "Upgrade `recharts` to a React 19 compatible version or pin `react` / configure `overrides` in `package.json`.",
            "snippet": "\"overrides\": {\n  \"react-is\": \"^19.0.0\"\n}",
            "file": "package.json",
            "confidence": 0.93,
        },
        "ML Worker E2E Suite": {
            "logs": (
                "2026-12-05T16:40:00Z ##[group]Run pytest tests/e2e\n"
                "2026-12-05T16:42:11Z FATAL ERROR: Reached heap limit Allocation failed - JavaScript/Runner heap out of memory\n"
                "2026-12-05T16:42:12Z Runner killed process with exit code 137 (OOMKilled)\n"
                "2026-12-05T16:42:12Z ##[error]Process completed with exit code 137."
            ),
            "category": "Infrastructure & Timeout",
            "severity": "critical",
            "root_cause": "Process killed with exit code 137 (`OOMKilled`) after exceeding runner memory limits.",
            "explanation": "Loading the full model weights during unit tests exhausted the standard GitHub Actions 7GB RAM runner.",
            "fix": "Mock heavy embeddings in CI unit tests or raise heap allocation and shard matrix workers.",
            "snippet": "env:\n  NODE_OPTIONS: --max-old-space-size=4096\n  PYTEST_MOCK_EMBEDDINGS: \"true\"",
            "file": ".github/workflows/ml-ci.yml",
            "confidence": 0.94,
        },
        "Terraform Apply Staging": {
            "logs": (
                "2026-12-06T12:15:00Z ##[group]Run terraform apply -auto-approve\n"
                "2026-12-06T12:15:08Z Error: 403 Forbidden: AWS_SECRET_ACCESS_KEY environment variable not set or expired\n"
                "2026-12-06T12:15:09Z ##[error]Process completed with exit code 1."
            ),
            "category": "Configuration & Secrets",
            "severity": "critical",
            "root_cause": "Terraform AWS provider returned `403 Forbidden` due to missing/expired `AWS_SECRET_ACCESS_KEY`.",
            "explanation": "The staging deploy workflow lacks valid cloud credentials in GitHub Repository Secrets.",
            "fix": "Switch to OIDC (`aws-actions/configure-aws-credentials@v4`) or refresh `AWS_SECRET_ACCESS_KEY` in GitHub Secrets.",
            "snippet": "- uses: aws-actions/configure-aws-credentials@v4\n  with:\n    role-to-assume: ${{ secrets.AWS_DEPLOY_ROLE_ARN }}\n    aws-region: us-east-1",
            "file": ".github/workflows/terraform.yml",
            "confidence": 0.92,
        },
    }

    for idx, (repo_idx, wf_name, branch, status, duration, msg, actor, event) in enumerate(build_templates):
        repo = repos[repo_idx]
        days_ago = max(0, 9 - (idx // 2))
        ts = now - timedelta(days=days_ago, hours=(idx % 4) * 3)
        run_id = str(9800001000 + idx)
        sha = uuid.uuid4().hex[:40]

        if status == "success":
            raw_logs = (
                f"{ts.isoformat()} ##[group]Run actions/checkout@v4\n"
                f"{ts.isoformat()} Checking out {branch} ({sha[:8]})\n"
                f"{ts.isoformat()} ##[group]Execute {wf_name}\n"
                f"{ts.isoformat()} All checks, build steps, and test suites passed.\n"
                f"{ts.isoformat()} Pipeline completed cleanly in {duration}s."
            )
            summary = f"All checks passed in {duration}s."
        else:
            # special case for latest today's failure in payment-gateway
            if idx == len(build_templates) - 1:
                raw_logs = (
                    f"{ts.isoformat()} ##[group]Run pytest -vv\n"
                    f"{ts.isoformat()} FAILED tests/test_refunds.py::test_multi_currency_rounding - AssertionError: assert 1099 == 1100\n"
                    f"{ts.isoformat()} E       AssertionError: assert 1099 == 1100\n"
                    f"{ts.isoformat()} ##[error]Process completed with exit code 1."
                )
                summary = "FAILED tests/test_refunds.py::test_multi_currency_rounding - AssertionError: assert 1099 == 1100"
            else:
                fp = failure_payloads[wf_name]
                raw_logs = fp["logs"]
                summary = raw_logs.splitlines()[-2] if len(raw_logs.splitlines()) >= 2 else raw_logs[:200]

        b = Build(
            repository_id=repo.id,
            workflow_name=wf_name,
            run_id=run_id,
            run_number=200 + idx,
            branch=branch,
            commit_sha=sha,
            commit_message=msg,
            actor=actor,
            status=status,
            conclusion=status,
            triggered_event=event,
            html_url=f"https://github.com/{repo.full_name}/actions/runs/{run_id}",
            started_at=ts,
            completed_at=ts + timedelta(seconds=duration),
            duration_seconds=duration,
            raw_logs=raw_logs,
            log_summary=summary,
            created_at=ts,
        )
        db.add(b)
        db.commit()
        db.refresh(b)

        if status == "failure":
            if idx == len(build_templates) - 1:
                fa = FailureAnalysis(
                    build_id=b.id,
                    error_category="Test Failure",
                    severity="high",
                    root_cause="AssertionError in `tests/test_refunds.py::test_multi_currency_rounding` (expected 1100 cents, got 1099).",
                    plain_english_explanation="The multi-currency refund calculation truncated fractional cents instead of rounding half-up, causing an off-by-one cent test failure.",
                    suggested_fix="Use `Decimal.quantize(Decimal('1'), rounding=ROUND_HALF_UP)` for currency conversion instead of integer floor division.",
                    code_snippet="from decimal import Decimal, ROUND_HALF_UP\n\ndef convert_cents(amount: int, rate: Decimal) -> int:\n    return int((Decimal(amount) * rate).quantize(Decimal('1'), rounding=ROUND_HALF_UP))",
                    affected_file="tests/test_refunds.py",
                    confidence_score=0.95,
                    llm_provider="mock",
                    model_name="deploybot-heuristic-v1",
                )
            else:
                fp = failure_payloads[wf_name]
                fa = FailureAnalysis(
                    build_id=b.id,
                    error_category=fp["category"],
                    severity=fp["severity"],
                    root_cause=fp["root_cause"],
                    plain_english_explanation=fp["explanation"],
                    suggested_fix=fp["fix"],
                    code_snippet=fp["snippet"],
                    affected_file=fp["file"],
                    confidence_score=fp["confidence"],
                    llm_provider="mock",
                    model_name="deploybot-heuristic-v1",
                )
            db.add(fa)
            db.commit()
            db.refresh(fa)

            # Seed realistic notification logs for failures
            for channel, recipient in [("n8n", "n8n-webhook (demo)"), ("slack", "#devops-alerts (Slack)")]:
                nl = NotificationLog(
                    build_id=b.id,
                    channel=channel,
                    status="mocked",
                    recipient=recipient,
                    payload_preview=json.dumps({
                        "repository": repo.full_name,
                        "workflow": wf_name,
                        "branch": branch,
                        "category": fa.error_category,
                        "root_cause": fa.root_cause,
                    }, indent=2),
                    response_code=200,
                    error_message="Demo mode delivery recorded.",
                    sent_at=ts + timedelta(seconds=duration + 2),
                )
                db.add(nl)
            db.commit()
