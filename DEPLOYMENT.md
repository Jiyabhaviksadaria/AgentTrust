# AgentTrust — Deployment Guide

## Architecture

```
Browser → Vercel (Next.js frontend) → /api/proxy → Render (FastAPI backend) → Neon PostgreSQL
```

The Next.js proxy injects `AGENTTRUST_API_KEY` server-side so the key never reaches the browser.

---

## 1. Backend — Render

### One-time setup

1. Go to [render.com](https://render.com) → **New** → **Web Service**
2. Connect your GitHub account and select `Jiyabhaviksadaria/AgentTrust`
3. Render will detect `render.yaml` automatically

### Required environment variables (set in Render dashboard)

| Variable | Value |
|---|---|
| `DATABASE_URL` | Your Neon PostgreSQL URL — format: `postgresql+psycopg2://user:pass@host/db?sslmode=require` |
| `API_KEY` | Strong random string ≥ 32 chars (generate with `openssl rand -hex 32`) |
| `SECRET_KEY` | Strong random string ≥ 32 chars |
| `ENCRYPTION_KEY` | Strong random string ≥ 32 chars |
| `CORS_ORIGINS` | `https://agent-trust-brown.vercel.app` |
| `ENVIRONMENT` | `production` |

### Optional (for real-mode AI evaluations)

| Variable | Value |
|---|---|
| `OPENAI_API_KEY` | Your OpenAI key |
| `GEMINI_API_KEY` | Your Google Gemini key |

### Build and start commands (auto-detected from render.yaml)

```
Build:  pip install -r requirements.txt
Start:  uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT --workers 1 --log-level info
Health: /api/v1/health
```

### Python version

Pinned to 3.13 via `.python-version`.

---

## 2. Frontend — Vercel

### Environment variables (set in Vercel dashboard → Settings → Environment Variables)

| Variable | Value | Visibility |
|---|---|---|
| `BACKEND_URL` | Your Render backend URL + `/api/v1` — e.g. `https://agenttrust-backend.onrender.com/api/v1` | **Server-only** (do NOT prefix with `NEXT_PUBLIC_`) |
| `AGENTTRUST_API_KEY` | Same value as `API_KEY` on Render | **Server-only** (do NOT prefix with `NEXT_PUBLIC_`) |

### Vercel project settings

| Setting | Value |
|---|---|
| Framework | Next.js (auto-detected) |
| Root Directory | `frontend` |
| Build Command | `npm run build` (auto-detected) |
| Production Branch | `main` |

### How the proxy works

All browser requests go to `/api/proxy/<path>` (same origin).  
The Next.js route handler at `frontend/app/api/proxy/[...path]/route.ts` reads `BACKEND_URL` and `AGENTTRUST_API_KEY` from server-side env vars and forwards the request to the backend.  
Neither the API key nor the backend URL is ever sent to the browser.

---

## 3. GitHub Actions CI/CD

Workflows run automatically on push to `main`:

| Workflow | Trigger | What it does |
|---|---|---|
| `backend-ci.yml` | Changes to `backend/`, `tests/`, adapters | Installs deps, verifies startup, runs 248 tests |
| `frontend-ci.yml` | Changes to `frontend/` | `npm ci`, `tsc --noEmit`, `next build` |
| `eval-engine-ci.yml` | Changes to evaluation engine, benchmarks | Runs evaluation-specific tests |
| `release.yml` | Push of `v*.*.*` tag | Full test + build, creates GitHub Release |

No secrets are required for the CI jobs — they run in development mode against SQLite.

---

## 4. Database — Neon PostgreSQL

The backend uses SQLite locally (`agenttrust.db`) and Neon PostgreSQL in production.

The `DATABASE_URL` on Render must use the `postgresql+psycopg2` dialect explicitly:

```
postgresql+psycopg2://neondb_owner:<password>@<host>/neondb?sslmode=require
```

Schema is created automatically on startup via `Base.metadata.create_all()` and `ensure_schema_updated()`.

---

## 5. Verifying the full stack after deployment

```bash
# 1. Backend health
curl https://<your-render-url>.onrender.com/api/v1/health

# 2. Frontend loads
open https://agent-trust-brown.vercel.app

# 3. Frontend → backend proxy (should return agents list, not 502)
curl https://agent-trust-brown.vercel.app/api/proxy/agents/
```

If step 3 returns `{"error":"Backend service is unavailable."}`, `BACKEND_URL` is not set or the Render service is sleeping (free tier cold-start — wait 30 seconds and retry).

---

## 6. Docker sandbox

Docker execution is used by the GitHub Repository adapter to run agent code in an isolated container.

**Status:** NOT available on Render's free tier (no Docker-in-Docker).

To enable Docker execution:
- Use Render's paid plan with a Docker environment, or
- Self-host the backend on a machine with Docker installed

The backend degrades gracefully — GitHub repository analysis works without Docker; only the execution step (`POST /api/v1/github/execute/{connection_id}`) requires it.
