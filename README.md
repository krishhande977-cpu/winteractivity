# DeployBot — AI-Powered CI/CD Failure Explainer and Fix Assistant

DeployBot is a full-stack DevOps observability and incident-response platform that listens to **GitHub Actions** pipeline events via webhooks, collects workflow logs, diagnoses build failures with **AI/LLM analysis**, alerts teams via **n8n, Slack, and Telegram**, and exposes CI/CD build telemetry to AI coding agents through an **MCP (Model Context Protocol) Server**.

---

## Architecture & Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| **Frontend** | Next.js 15, TypeScript, Tailwind CSS | Modern dark-theme DevOps SaaS dashboard, interactive charts, log inspector, MCP tester |
| **Backend API** | Python FastAPI, SQLAlchemy 2.0, Alembic | REST APIs, JWT auth, HMAC-SHA256 webhook verification, log ingestion, AI analysis |
| **Database** | PostgreSQL 16 (with local SQLite fallback) | Persistent storage for users, repositories, builds, failure analyses, notification logs |
| **AI Engine** | OpenAI / Google Gemini + Smart Heuristic Fallback | Root-cause classification, plain-English explanation, and copyable code fix snippets |
| **Automation** | n8n + Slack Incoming Webhooks + Telegram Bot API | Automated failure alert routing (`n8n/deploybot-failure-workflow.json`) |
| **MCP Server** | Python `mcp` (`FastMCP`) | Stdio MCP server exposing 5 tools for AI agents (`mcp_server/server.py`) |

---

## Project Structure

```text
JDCAP/
├── backend/
│   ├── alembic/                  # Database migrations (PostgreSQL & SQLite)
│   ├── app/
│   │   ├── api/routes/           # auth, dashboard, repositories, builds, webhooks, notifications, mcp_bridge
│   │   ├── core/                 # config & JWT / HMAC security
│   │   ├── db/                   # SQLAlchemy engine & session (PostgreSQL + auto SQLite fallback)
│   │   ├── models/               # ORM models (User, Repository, Build, FailureAnalysis, NotificationLog)
│   │   ├── schemas/              # Pydantic request/response models
│   │   ├── services/             # AI analyzer, GitHub Actions log fetcher, Slack/Telegram/n8n notifier, demo seed
│   │   └── main.py               # FastAPI entrypoint
│   ├── tests/                    # Pytest API & webhook signature test suite
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── src/app/                  # Next.js App Router pages (/, /builds, /builds/[id], /analyzer, /repositories, /automations, /settings, /login, /register)
│   ├── src/components/           # SidebarShell, BuildTrendChart, FailureCategoryChart, AuthContext, StatusBadge
│   ├── src/lib/                  # Typed API client & TypeScript types
│   ├── Dockerfile
│   └── package.json
├── mcp_server/
│   ├── server.py                 # FastMCP server with 5 build/failure tools
│   ├── mcp_config.example.json   # Client config for Claude Desktop / Cursor / Antigravity
│   └── test_mcp.py               # Smoke test for MCP tools
├── n8n/
│   └── deploybot-failure-workflow.json  # Ready-to-import n8n Slack + Telegram workflow
├── docker-compose.yml            # PostgreSQL + n8n + FastAPI + Next.js stack
└── .env.example
```

---

## Quick Start (Local Development)

### 1. Configure Environment Variables

Copy `.env.example` to `.env` (optional for demo mode — DeployBot works out-of-the-box with realistic seeded data and smart heuristic analysis, and automatically falls back to local SQLite if PostgreSQL is not running):

```bash
cp .env.example .env
```

Key environment variables:
- `DATABASE_URL`: PostgreSQL connection string (`postgresql+psycopg://deploybot:deploybot@localhost:5432/deploybot`).
- `AUTO_SQLITE_FALLBACK=true`: Falls back cleanly to `./deploybot_local.db` when PostgreSQL isn't reachable locally.
- `GITHUB_TOKEN`: Personal Access Token (`repo`, `actions:read`) to download real GitHub Actions ZIP logs.
- `GITHUB_WEBHOOK_SECRET`: Secret used to verify `X-Hub-Signature-256` headers from GitHub Webhooks.
- `OPENAI_API_KEY` or `GEMINI_API_KEY`: Enables live LLM analysis (`LLM_PROVIDER=auto`). Without keys, DeployBot uses its built-in log-grounded heuristic analyzer.
- `N8N_WEBHOOK_URL`, `SLACK_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`: Real alert destinations (simulated/logged cleanly if left blank).

### 2. Run Backend (FastAPI + Alembic)

```bash
cd backend
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

API docs will be available at `http://localhost:8000/docs`.

### 3. Run Frontend (Next.js)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:3000`.

**Demo Login Credentials** (pre-filled on `/login`):
- **Email:** `demo@deploybot.dev`
- **Password:** `DeployBot123!`

---

## Running with Docker Compose (PostgreSQL + n8n + Backend + Frontend)

```bash
docker compose up --build
```

- **Frontend:** `http://localhost:3000`
- **Backend API:** `http://localhost:8000`
- **n8n UI:** `http://localhost:5678`
- **PostgreSQL:** `localhost:5432`

---

## GitHub Webhook & Actions Setup

1. Expose your backend (e.g., via `ngrok http 8000` or deployed domain).
2. In your GitHub repository, open **Settings -> Webhooks -> Add webhook**:
   - **Payload URL:** `https://<your-host>/api/v1/webhooks/github`
   - **Content type:** `application/json`
   - **Secret:** Same value as `GITHUB_WEBHOOK_SECRET`
   - **Events:** Select **Workflow runs** (`workflow_run`).
3. To test locally without GitHub, use the **Simulate Failure** button on the Dashboard or Repositories page.

---

## n8n Automation Setup

1. Open n8n (`http://localhost:5678`).
2. Click **Import from File** and select `n8n/deploybot-failure-workflow.json`.
3. Set `SLACK_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, and `TELEGRAM_CHAT_ID` in n8n environment variables, activate the workflow, and paste the n8n Production Webhook URL into DeployBot's **n8n & MCP** page.

---

## MCP Server (Model Context Protocol)

`mcp_server/server.py` exposes 5 tools for AI assistants:
1. `get_recent_builds(limit, repository)`
2. `get_failed_builds(limit, repository)`
3. `get_build_details(build_id)`
4. `get_failure_analysis(build_id)`
5. `get_repository_stats(repository)`

Test locally:
```bash
backend/.venv/Scripts/python.exe mcp_server/test_mcp.py
```

Add `mcp_server/mcp_config.example.json` to your MCP client (Claude Desktop, Cursor, or Antigravity) to query build history directly from chat.

---

## Deploy to Production (Backend on Vercel + Frontend on Netlify)

### 1. Deploy Backend (FastAPI) to Vercel
1. Go to [vercel.com/new](https://vercel.com/new) and import `krishhande977-cpu/winteractivity`.
2. Set **Root Directory** to `backend` (Vercel uses `backend/vercel.json` and `backend/api/index.py`).
3. Add **Environment Variables** in Vercel Project Settings:
   - `SECRET_KEY`: Random 32+ char JWT secret
   - `DATABASE_URL`: PostgreSQL URL (e.g. Neon, Supabase, or Vercel Postgres: `postgresql+psycopg://user:pass@host/db?sslmode=require`)
   - `AUTO_SQLITE_FALLBACK`: `true` (uses `/tmp/deploybot_local.db` if testing without Postgres)
   - `DEMO_MODE`: `true`
   - `GITHUB_WEBHOOK_SECRET`: Your GitHub webhook secret
   - `CORS_ORIGINS`: `https://<your-site>.netlify.app,http://localhost:3000`
   - Optional: `OPENAI_API_KEY`, `GEMINI_API_KEY`, `GITHUB_TOKEN`, `N8N_WEBHOOK_URL`, `SLACK_WEBHOOK_URL`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
4. Click **Deploy** and verify `https://<your-backend>.vercel.app/health` returns `{"status": "ok"}`.

### 2. Deploy Frontend (Next.js) to Netlify
1. Go to [app.netlify.com](https://app.netlify.com) -> **Add new site** -> **Import an existing project** -> select `krishhande977-cpu/winteractivity`.
2. Root `netlify.toml` sets **Base directory** = `frontend`, **Build command** = `npm run build`, **Publish directory** = `.next`.
3. Add **Environment Variable** in Netlify Site Settings:
   - `NEXT_PUBLIC_API_URL`: `https://<your-backend>.vercel.app` (no trailing slash)
4. Click **Deploy site** and open `https://<your-site>.netlify.app`.

---

## Running Tests

```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
```
