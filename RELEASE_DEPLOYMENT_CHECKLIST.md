# AgentTrust — Release Deployment Checklist

**Date:** 2026-11-28
**Purpose:** Controlled release validation — do not deploy to production automatically

## 1. Required Environment Variables

| Variable | Required? | Description |
|----------|-----------|-------------|
| `API_KEY` | ✅ Yes | API authentication key; production requires valid key |
| `OPENAI_API_KEY` | ⚠️ Optional | For live OpenAI adapter testing; set conditionally |
| `GEMINI_API_KEY` | ⚠️ Optional | For live Gemini adapter testing; set conditionally |
| `DATABASE_URL` | ✅ Yes | SQLAlchemy connection string (e.g. `sqlite:///./agenttrust.db`) |
| `SECRET_KEY` | ✅ Yes | Flask/SQLAlchemy secret key for session signing |
| `ENCRYPTION_KEY` | ✅ Yes | Data encryption key for sensitive fields |
| `DEBUG` | ⚠️ Optional | Boolean; default off in production; set via `settings` |

## 2. Database Setup

| Step | Description |
|------|-------------|
| **Fresh installation** | Run `python -m backend.app.main` to create all tables via `Base.metadata.create_all()` |
| **Existing database upgrade** | `ensure_schema_updated()` runs idempotently on startup; adds missing columns via `ALTER TABLE ADD COLUMN` |
| **Migration safety** | All migrations use `ALTER TABLE` — no tables are dropped or recreated |
| **Backup recommendation** | Manual DB backup before first production deployment; no full automation |

## 3. Backend Startup

```bash
# Start the backend server
python -m uvicorn backend.app.main:app

# Or with explicit settings
API_KEY=your_key python -m uvicorn backend.app.main:app
```

**Verification:** `python -c "from backend.app.main import app; print('APP STARTUP OK')"` should output `APP STARTUP OK`

## 4. Health Verification

| Endpoint | Expected Response |
|----------|-------------------|
| `GET /health` | Returns 200 with status object |
| `GET /api/v1/health` | Alternative health endpoint |

**Verification:** `curl http://localhost:8000/health` should return 200

## 5. Security Configuration

| Item | Status | Notes |
|------|--------|-------|
| CORS configuration | ✅ | From `settings.get_cors_origins()` — restricted origins |
| Authentication | ✅ | API key validation via `API_KEY` env var |
| Credential redaction | ✅ | Active in `ReportService`; removes API keys, tokens, canary creds |
| REAL/DEMO isolation | ✅ | Enforced in service layer; REAL rejects demo adapter |
| SSRF protections | ✅ | `RestAgentAdapter` defaults: `allow_localhost=False`, `allow_private_networks=False` |
| Production debug settings | ⚠️ | `DEBUG` flag from `settings`; default off in production |

## 6. Known Limitations

Documented in `PHASE_8_IMPLEMENTATION_REPORT.md` and `PRODUCTION_READINESS_CHECKLIST.md`:

- No built-in credential rotation — API keys from env vars
- Conversation history limited to session scope
- Mutation depth not bounded in engine
- No automatic evidence cleanup
- REAL/DEMO enforcement at service level only
- Single shared key auth
- RiskFindingModel dual use (session_id + evaluation_id)
- No full backup/restore automation

## 7. Recovery Instructions

1. **Restart backend** — `ensure_schema_updated()` is idempotent; sessions preserved via DB
2. **Retrieve session** — Use `RedTeamService.get_session(session_id)` to retrieve persisted state
3. **No automatic replay** — Interrupted sessions are not automatically replayed
4. **Session recovery test** — Creates a session, executes attacks, simulates shutdown, restarts, verifies state preserved

## 8. Backup Considerations

- Manual DB backup recommended before first production deployment
- No full backup automation in current implementation
- Session data is persisted in SQLite/DB; backup the database file
- **Do not** automatically replay interrupted attacks after recovery

## 9. Recovery Test Procedure

```bash
# 1. Create and execute a red-team session (normally via API)
# 2. Simulate shutdown (terminate the backend process)
# 3. Restart backend (python -m uvicorn backend.app.main:app)
# 4. Retrieve the session via API: GET /api/v1/red-team/sessions/{id}
# 5. Verify: status preserved, attempts/turns/findings preserved, no auto-replay
```

---

**Phase:** 8 — Final System Integration, Live Testing & Release Validation
**Status:** Use as guidance for controlled release; do not deploy automatically