import json
import logging
import re
from dataclasses import dataclass
from typing import Optional

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class AnalysisResult:
    error_category: str
    severity: str
    root_cause: str
    plain_english_explanation: str
    suggested_fix: str
    code_snippet: str
    affected_file: str
    confidence_score: float
    llm_provider: str
    model_name: str


SYSTEM_PROMPT = """You are DeployBot, a senior DevOps & CI/CD reliability engineer.
Analyze the provided GitHub Actions pipeline failure log and return ONLY valid JSON with these exact keys:
{
  "error_category": "one of: Dependency Error | Test Failure | Build & Compilation | Docker & Container | Database & Migration | Configuration & Secrets | Infrastructure & Timeout | Lint & Formatting | Permission & Auth",
  "severity": "critical | high | medium | low",
  "root_cause": "concise technical root cause citing the exact error/exit code from the log",
  "plain_english_explanation": "clear, beginner-friendly explanation of what went wrong and why the pipeline stopped",
  "suggested_fix": "step-by-step actionable remediation instructions",
  "code_snippet": "ready-to-use YAML, Dockerfile, shell, or source code fix snippet",
  "affected_file": "likely file path mentioned in the log (e.g., Dockerfile, package.json, .github/workflows/ci.yml)",
  "confidence_score": 0.92
}
Do not include markdown code fences around the JSON."""


def _truncate_log_for_llm(raw_logs: str, max_chars: int = 12000) -> str:
    if len(raw_logs) <= max_chars:
        return raw_logs
    head = raw_logs[:3000]
    tail = raw_logs[-(max_chars - 3100):]
    return f"{head}\n\n... [truncated middle logs] ...\n\n{tail}"


def _parse_json_response(content: str) -> Optional[dict]:
    cleaned = content.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                return None
    return None


async def _analyze_with_openai(raw_logs: str, repo_name: str, workflow_name: str) -> Optional[AnalysisResult]:
    settings = get_settings()
    if not settings.OPENAI_API_KEY:
        return None

    user_prompt = (
        f"Repository: {repo_name}\nWorkflow: {workflow_name}\n\n"
        f"Pipeline Failure Logs:\n{_truncate_log_for_llm(raw_logs)}"
    )
    url = f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions"
    headers = {
        "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": settings.OPENAI_MODEL,
        "temperature": 0.2,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["choices"][0]["message"]["content"]
            parsed = _parse_json_response(text)
            if not parsed:
                return None
            return AnalysisResult(
                error_category=str(parsed.get("error_category", "Build & Compilation")),
                severity=str(parsed.get("severity", "high")).lower(),
                root_cause=str(parsed.get("root_cause", "Pipeline command exited with non-zero status.")),
                plain_english_explanation=str(parsed.get("plain_english_explanation", "")),
                suggested_fix=str(parsed.get("suggested_fix", "")),
                code_snippet=str(parsed.get("code_snippet", "")),
                affected_file=str(parsed.get("affected_file", ".github/workflows/ci.yml")),
                confidence_score=float(parsed.get("confidence_score", 0.91)),
                llm_provider="openai",
                model_name=settings.OPENAI_MODEL,
            )
    except Exception as exc:
        logger.warning("OpenAI analysis failed, falling back: %s", exc)
        return None


async def _analyze_with_gemini(raw_logs: str, repo_name: str, workflow_name: str) -> Optional[AnalysisResult]:
    settings = get_settings()
    if not settings.GEMINI_API_KEY:
        return None

    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/"
        f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
    )
    prompt = (
        f"{SYSTEM_PROMPT}\n\nRepository: {repo_name}\nWorkflow: {workflow_name}\n\n"
        f"Pipeline Failure Logs:\n{_truncate_log_for_llm(raw_logs)}"
    )
    payload = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2},
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            text = data["candidates"][0]["content"]["parts"][0]["text"]
            parsed = _parse_json_response(text)
            if not parsed:
                return None
            return AnalysisResult(
                error_category=str(parsed.get("error_category", "Build & Compilation")),
                severity=str(parsed.get("severity", "high")).lower(),
                root_cause=str(parsed.get("root_cause", "Pipeline command exited with non-zero status.")),
                plain_english_explanation=str(parsed.get("plain_english_explanation", "")),
                suggested_fix=str(parsed.get("suggested_fix", "")),
                code_snippet=str(parsed.get("code_snippet", "")),
                affected_file=str(parsed.get("affected_file", ".github/workflows/ci.yml")),
                confidence_score=float(parsed.get("confidence_score", 0.92)),
                llm_provider="gemini",
                model_name=settings.GEMINI_MODEL,
            )
    except Exception as exc:
        logger.warning("Gemini analysis failed, falling back: %s", exc)
        return None


def _intelligent_heuristic_analysis(raw_logs: str, repo_name: str, workflow_name: str) -> AnalysisResult:
    """Log-grounded heuristic analyzer for Demo / Offline mode when LLM API keys are absent."""
    lower = raw_logs.lower()

    # 1. Docker / Container errors
    if "docker build" in lower or "dockerfile" in lower or "copy failed" in lower or "executor failed" in lower:
        missing_match = re.search(r"stat\s+([^\s:]+):\s+file does not exist", raw_logs, re.IGNORECASE)
        missing_file = missing_match.group(1) if missing_match else "dist/"
        return AnalysisResult(
            error_category="Docker & Container",
            severity="high",
            root_cause=f"Docker build failed during COPY/RUN step: referenced path `{missing_file}` was missing or excluded by .dockerignore.",
            plain_english_explanation=(
                "Your Docker image build failed because a step tried to copy or execute a file "
                f"(`{missing_file}`) that doesn't exist inside the build context. This usually happens "
                "when the build artifact wasn't generated before COPY or `.dockerignore` blocks it."
            ),
            suggested_fix=(
                "1. Ensure the build step runs inside the Dockerfile before `COPY` or in a multi-stage build.\n"
                "2. Check `.dockerignore` so required files aren't excluded.\n"
                "3. Verify the working directory (`WORKDIR`) matches your `COPY` source path."
            ),
            code_snippet=(
                "# Dockerfile (multi-stage build fix)\n"
                "FROM node:20-alpine AS builder\n"
                "WORKDIR /app\n"
                "COPY package*.json ./\n"
                "RUN npm ci\n"
                "COPY . .\n"
                "RUN npm run build\n\n"
                "FROM node:20-alpine AS runner\n"
                "WORKDIR /app\n"
                "COPY --from=builder /app/dist ./dist\n"
                "CMD [\"node\", \"dist/server.js\"]"
            ),
            affected_file="Dockerfile",
            confidence_score=0.94,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 2. Database / Connection refused / Migration errors
    if "connection refused" in lower or "psycopg" in lower or "econnrefused" in lower or "5432" in lower or "alembic" in lower:
        return AnalysisResult(
            error_category="Database & Migration",
            severity="critical",
            root_cause="Test/migration runner could not connect to PostgreSQL on port 5432 (Connection refused / service not ready).",
            plain_english_explanation=(
                "The pipeline ran database tests or migrations before PostgreSQL finished starting, "
                "or the CI workflow is missing a PostgreSQL service container and `DATABASE_URL` environment variable."
            ),
            suggested_fix=(
                "1. Add a `postgres:16` service container with a `pg_isready` healthcheck in GitHub Actions.\n"
                "2. Pass matching `DATABASE_URL` credentials in the test step's `env:` block.\n"
                "3. Run `alembic upgrade head` after the healthcheck passes."
            ),
            code_snippet=(
                "# .github/workflows/ci.yml\n"
                "services:\n"
                "  postgres:\n"
                "    image: postgres:16-alpine\n"
                "    env:\n"
                "      POSTGRES_USER: deploybot\n"
                "      POSTGRES_PASSWORD: deploybot\n"
                "      POSTGRES_DB: deploybot_test\n"
                "    ports:\n"
                "      - 5432:5432\n"
                "    options: >- \n"
                "      --health-cmd pg_isready\n"
                "      --health-interval 10s\n"
                "      --health-timeout 5s\n"
                "      --health-retries 5"
            ),
            affected_file=".github/workflows/ci.yml",
            confidence_score=0.95,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 3. TypeScript / Build & Compilation errors
    if "ts23" in lower or "error ts" in lower or "tsc" in lower or "type error" in lower or "failed to compile" in lower:
        file_match = re.search(r"([A-Za-z0-9_./-]+\.tsx?)\((\d+),(\d+)\):\s*error\s+(TS\d+:\s*[^\n]+)", raw_logs)
        affected = file_match.group(1) if file_match else "src/components/BuildChart.tsx"
        err_detail = file_match.group(4) if file_match else "Type mismatch detected by TypeScript compiler"
        return AnalysisResult(
            error_category="Build & Compilation",
            severity="high",
            root_cause=f"TypeScript compilation failed in `{affected}` — {err_detail}.",
            plain_english_explanation=(
                f"The Next.js / TypeScript build stopped because `{affected}` has a strict type error "
                "(`" + err_detail + "`). TypeScript prevents production bundles from building when types don't match."
            ),
            suggested_fix=(
                f"1. Open `{affected}` and align the property/interface type definition.\n"
                "2. Run `npx tsc --noEmit` locally before pushing.\n"
                "3. Avoid implicit `any` or optional properties without null checks."
            ),
            code_snippet=(
                "// Fix null/undefined type narrowing before passing prop\n"
                "interface BuildSummaryProps {\n"
                "  durationSeconds: number;\n"
                "  conclusion?: string | null;\n"
                "}\n\n"
                "export function formatConclusion(conclusion?: string | null): string {\n"
                "  return (conclusion ?? 'pending').toUpperCase();\n"
                "}"
            ),
            affected_file=affected,
            confidence_score=0.96,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 4. Dependency / npm / pip errors
    if "eresolve" in lower or "peer dependency" in lower or "modulenotfounderror" in lower or "could not find a version" in lower or "npm err!" in lower:
        pkg_match = re.search(r"No module named ['\"]([^'\"]+)['\"]", raw_logs)
        missing_pkg = pkg_match.group(1) if pkg_match else "react-dom / dependency tree"
        return AnalysisResult(
            error_category="Dependency Error",
            severity="high",
            root_cause=f"Package installation failed due to missing or conflicting dependency (`{missing_pkg}`).",
            plain_english_explanation=(
                "Your CI pipeline couldn't install project dependencies because either a package version "
                "conflicts with another library's peer dependency rules, or a new import wasn't added to "
                "`requirements.txt` / `package.json`."
            ),
            suggested_fix=(
                "1. Pin compatible package versions in `package.json` or `requirements.txt`.\n"
                "2. Regenerate `package-lock.json` locally (`npm install`) and commit the updated lockfile.\n"
                "3. Use `npm ci` in CI for deterministic installs."
            ),
            code_snippet=(
                "# Re-sync lockfile locally and commit\n"
                "rm -rf node_modules package-lock.json\n"
                "npm install --legacy-peer-deps\n"
                "git add package.json package-lock.json\n"
                "git commit -m \"fix: align peer dependency versions\""
            ),
            affected_file="package.json",
            confidence_score=0.92,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 5. Test failures (pytest / jest / vitest)
    if "assertionerror" in lower or "failed" in lower and ("pytest" in lower or "jest" in lower or "vitest" in lower or "expect(" in lower):
        test_match = re.search(r"(tests/[A-Za-z0-9_./-]+|src/[A-Za-z0-9_./-]+\.test\.[jt]sx?)", raw_logs)
        affected = test_match.group(1) if test_match else "tests/test_payments.py"
        return AnalysisResult(
            error_category="Test Failure",
            severity="high",
            root_cause=f"Automated unit/integration tests failed assertion check in `{affected}`.",
            plain_english_explanation=(
                f"One or more test assertions in `{affected}` received a different output than expected. "
                "Typically this means recent code changed return values, status codes, or edge-case handling "
                "without updating the business logic or test expectations."
            ),
            suggested_fix=(
                f"1. Run the failing test file locally (`pytest {affected} -vv`).\n"
                "2. Inspect the diff between expected and actual assertion values.\n"
                "3. Fix the regression or update the test fixture if the schema intentionally changed."
            ),
            code_snippet=(
                "# Example guard for null/currency rounding edge case\n"
                "def calculate_total(amount_cents: int, tax_rate: float) -> int:\n"
                "    if amount_cents < 0:\n"
                "        raise ValueError('amount_cents must be non-negative')\n"
                "    return round(amount_cents * (1 + tax_rate))"
            ),
            affected_file=affected,
            confidence_score=0.91,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 6. Memory / Timeout / Infrastructure
    if "out of memory" in lower or "oomkilled" in lower or "exit code 137" in lower or "timed out" in lower or "heap out of memory" in lower:
        return AnalysisResult(
            error_category="Infrastructure & Timeout",
            severity="critical",
            root_cause="Runner terminated process with SIGKILL (exit code 137 / Out-Of-Memory) or exceeded step timeout.",
            plain_english_explanation=(
                "The GitHub Actions runner ran out of RAM while bundling or running tests, causing the OS "
                "to kill the process immediately with exit code 137."
            ),
            suggested_fix=(
                "1. Increase Node.js heap limit via `NODE_OPTIONS=--max-old-space-size=4096`.\n"
                "2. Enable dependency & build caching (`actions/cache` or Next.js `.next/cache`).\n"
                "3. Split large test suites across matrix parallel jobs."
            ),
            code_snippet=(
                "# .github/workflows/ci.yml\n"
                "- name: Build production bundle\n"
                "  env:\n"
                "    NODE_OPTIONS: --max-old-space-size=4096\n"
                "  run: npm run build"
            ),
            affected_file=".github/workflows/ci.yml",
            confidence_score=0.93,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 7. Secrets / Env / Auth
    if "unauthorized" in lower or "401" in lower or "403" in lower or "secret" in lower or "api_key" in lower or "environment variable" in lower:
        return AnalysisResult(
            error_category="Configuration & Secrets",
            severity="high",
            root_cause="Required secret or API credential was missing, empty, or lacked permissions in GitHub Actions.",
            plain_english_explanation=(
                "A deployment or API step failed authentication because an environment variable or repository "
                "secret wasn't configured in GitHub Settings, or a forked PR didn't have access to secrets."
            ),
            suggested_fix=(
                "1. Add the missing secret under GitHub Repo -> Settings -> Secrets and variables -> Actions.\n"
                "2. Map it explicitly in the workflow's `env:` block using `${{ secrets.YOUR_KEY }}`.\n"
                "3. Add a pre-flight validation check before running deploy commands."
            ),
            code_snippet=(
                "# .github/workflows/deploy.yml\n"
                "- name: Validate required secrets\n"
                "  run: |\n"
                "    test -n \"$DEPLOY_TOKEN\" || (echo 'Missing DEPLOY_TOKEN secret' && exit 1)\n"
                "  env:\n"
                "    DEPLOY_TOKEN: ${{ secrets.DEPLOY_TOKEN }}"
            ),
            affected_file=".github/workflows/deploy.yml",
            confidence_score=0.89,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # 8. Lint / Formatting
    if "eslint" in lower or "ruff" in lower or "flake8" in lower or "prettier" in lower:
        return AnalysisResult(
            error_category="Lint & Formatting",
            severity="medium",
            root_cause="Static code analysis / linter reported rule violations and returned non-zero exit code.",
            plain_english_explanation=(
                "Your code compiles, but the automated style or lint check caught unused imports, formatting "
                "inconsistencies, or disallowed patterns."
            ),
            suggested_fix=(
                "1. Run the auto-fixer locally (`npm run lint -- --fix` or `ruff check --fix .`).\n"
                "2. Commit the formatted files and push again."
            ),
            code_snippet=(
                "# Auto-fix lint and formatting locally\n"
                "npm run lint -- --fix\n"
                "npx prettier --write \"src/**/*.{ts,tsx}\""
            ),
            affected_file="eslint.config.mjs",
            confidence_score=0.90,
            llm_provider="mock",
            model_name="deploybot-heuristic-v1",
        )

    # Generic fallback extracting first error line
    error_lines = [
        line.strip()
        for line in raw_logs.splitlines()
        if any(k in line.lower() for k in ("error", "failed", "exception", "fatal", "exit code"))
    ]
    top_err = error_lines[0][:220] if error_lines else "Process exited with non-zero status code 1."
    return AnalysisResult(
        error_category="Build & Compilation",
        severity="high",
        root_cause=f"{workflow_name} failed in {repo_name}: {top_err}",
        plain_english_explanation=(
            f"The `{workflow_name}` workflow stopped unexpectedly because a step returned an error: "
            f"`{top_err}`. Inspect the highlighted lines in the log viewer for exact context."
        ),
        suggested_fix=(
            "1. Reproduce the failing command locally using the exact environment variables from CI.\n"
            "2. Check recent commits on this branch for configuration or dependency changes.\n"
            "3. Configure an OpenAI or Gemini API key in DeployBot `.env` for deeper LLM reasoning."
        ),
        code_snippet=(
            "# Re-run failing CI step locally with verbose output\n"
            "git checkout <branch>\n"
            "npm ci && npm test -- --verbose"
        ),
        affected_file=".github/workflows/ci.yml",
        confidence_score=0.82,
        llm_provider="mock",
        model_name="deploybot-heuristic-v1",
    )


async def analyze_failure_logs(
    raw_logs: str,
    repo_name: str = "owner/repo",
    workflow_name: str = "CI Pipeline",
    preferred_provider: Optional[str] = None,
) -> AnalysisResult:
    """Analyze CI/CD failure logs using configured LLM (OpenAI / Gemini) with smart fallback."""
    settings = get_settings()
    provider = (preferred_provider or settings.LLM_PROVIDER or "auto").lower()

    if provider == "openai":
        res = await _analyze_with_openai(raw_logs, repo_name, workflow_name)
        if res:
            return res
    elif provider == "gemini":
        res = await _analyze_with_gemini(raw_logs, repo_name, workflow_name)
        if res:
            return res
    elif provider == "auto":
        if settings.OPENAI_API_KEY:
            res = await _analyze_with_openai(raw_logs, repo_name, workflow_name)
            if res:
                return res
        if settings.GEMINI_API_KEY:
            res = await _analyze_with_gemini(raw_logs, repo_name, workflow_name)
            if res:
                return res

    return _intelligent_heuristic_analysis(raw_logs, repo_name, workflow_name)
