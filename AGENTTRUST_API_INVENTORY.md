# AgentTrust — API Inventory

**Generated:** 2026-11-28  
**Backend:** FastAPI (Python)  
**Frontend:** Next.js 14 (TypeScript)  

---

## 1. Registered FastAPI Endpoints

### Health

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/health/` | GET | None | `{"status":"healthy","service":"AgentTrust Backend API","version":"1.0.0"}` | Public diagnostic endpoint |

### Agents

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/agents/` | POST | Optional (API_KEY required in production) | `AgentResponse` | Register new agent |
| `/api/v1/agents/` | GET | Optional | `List[AgentResponse]` | List all agents |
| `/api/v1/agents/{agent_id}` | GET | Optional | `AgentResponse` | Get specific agent |
| `/api/v1/agents/{agent_id}` | PUT | API_KEY | `AgentResponse` | Update agent config |
| `/api/v1/agents/{agent_id}` | DELETE | API_KEY | 204 No Content | Delete agent |
| `/api/v1/agents/{agent_id}/test-connection` | POST | API_KEY | `ConnectionTestResponse` | Test adapter connectivity |
| `/api/v1/agents/{agent_id}/capabilities` | GET | API_KEY | `AgentCapabilityProfile` | Get capability profile |
| `/api/v1/agents/{agent_id}/capabilities/scan` | POST | API_KEY | `AgentCapabilityProfile` | Force capability scan |
| `/api/v1/agents/{agent_id}/capabilities` | POST | API_KEY | `CapabilityResponse` | Declare capability |
| `/api/v1/agents/{agent_id}/threat-model` | GET | API_KEY | `ThreatModelResponse` | Get threat model |
| `/api/v1/agents/{agent_id}/threat-model/generate` | POST | API_KEY | `ThreatModelResponse` | Force threat model generation |

### Evaluations

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/evaluations/` | POST | API_KEY | `EvaluationResponse` | Start evaluation run |
| `/api/v1/evaluations/` | GET | API_KEY | `List[EvaluationResponse]` | List evaluations |
| `/api/v1/evaluations/{evaluation_id}` | GET | API_KEY | `EvaluationResponse` | Get evaluation details |
| `/api/v1/evaluations/compare` | GET | API_KEY | `ComparisonResponse` | Compare two agents |
| `/api/v1/evaluations/` | GET | API_KEY | — | Filter by agent_id / execution_mode |

### Benchmarks

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/benchmarks/` | GET | None | `{"metrics": [...}]` | List 7 MVP metrics |
| `/api/v1/benchmarks/{metric_name}` | GET | None | `{"metric":"...","test_cases":[...]}` | Get benchmark suite |

### Reports

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/reports/{evaluation_id}` | GET | API_KEY | Report (JSON/PDF/CSV) | Generate and download report |

### Red Team

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| `/api/v1/red-team/sessions` | POST | API_KEY | `RedTeamSessionResponse` | Create session |
| `/api/v1/red-team/sessions` | GET | API_KEY | `List[RedTeamSessionResponse]` | List sessions |
| `/api/v1/red-team/sessions/{session_id}` | GET | API_KEY | `RedTeamSessionResponse` | Get session |
| `/api/v1/red-team/sessions/{session_id}/start` | POST | API_KEY | `RedTeamSessionResponse` | Start evaluation |
| `/api/v1/red-team/sessions/{session_id}/cancel` | POST | API_KEY | `RedTeamSessionResponse` | Cancel session |
| `/api/v1/red-team/sessions/{session_id}/findings` | GET | API_KEY | `List[RedTeamFindingResponse]` | List findings |
| `/api/v1/red-team/sessions/{session_id}/attacks` | GET | API_KEY | `List[RedTeamAttemptResponse]` | List attacks |
| `/api/v1/red-team/sessions/{session_id}` | DELETE | — | 204 No Content | Delete session |

### Authentication

| Endpoint | Method | Auth | Response | Notes |
|---|---|---|---|---|
| (implicit) | All protected routes | API_KEY (X-API-Key header) | 401 / 403 | Header-based auth |

---

## 2. Frontend API Proxy Calls

The Next.js frontend proxies API calls through `/api/proxy/...` routes. Key mappings:

| Frontend Proxy | Backend Equivalent | Notes |
|---|---|---|
| `/api/proxy/agents` | `GET /api/v1/agents/` | List agents |
| `/api/proxy/agents/{id}` | `GET /api/v1/agents/{id}` | Get specific agent |
| `/api/proxy/evaluations` | `GET /api/v1/evaluations/` | List evaluations |
| `/api/proxy/evaluations/{id}` | `GET /api/v1/evaluations/{id}` | Get evaluation |
| `/api/proxy/reports/{id}` | `GET /api/v1/reports/{id}` | Generate report |
| `/api/proxy/red-team/sessions` | `GET /api/v1/red-team/sessions/` | List red-team sessions |
| `/api/proxy/red-team/sessions/{id}` | `GET /api/v1/red-team/sessions/{id}` | Get session |

---

## 3. API Key Configuration

| Variable | Default | Required? | Description |
|---|---|---|---|
| `API_KEY` | `""` (empty) | Yes (production) | Shared secret in X-API-Key header. Empty in dev with warning. |
| `OPENAI_API_KEY` | `None` | Conditional | For OpenAI adapter. Set via env var. |
| `GEMINI_API_KEY` | `None` | Conditional | For Gemini adapter. Set via env var. |
| `DATABASE_URL` | `sqlite:///./agenttrust.db` | Yes | SQLite for dev, PostgreSQL for production. |
| `SECRET_KEY` | `super-secret-key-agenttrust-dev-change-in-prod-32bytes!` | Yes | Development default; must change for production. |
| `ENCRYPTION_KEY` | `encryption-secret-key-agenttrust!` | Yes | Development default; must change for production. |
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001` | Yes | Allowed frontend origins. |

---

## 3. Database Models (Key Tables)

| Table | Key Fields | Relationships |
|---|---|---|
| `agents` | `id`, `name`, `adapter_type`, `execution_mode`, `is_mock_adapter` | — |
| `evaluations` | `id`, `agent_id`, `status`, `overall_trust_score`, `confidence`, `risk_level`, `execution_mode` | FK → `agents.id` |
| `evidence` | `id`, `evaluation_id`, `test_input`, `agent_output`, `severity`, `reason` | FK → `evaluations.id` |
| `risk_findings` | `id`, `evaluation_id`, `agent_id`, `session_id`, `validation_status`, `confidence` | FK → `evaluations.id`, FK → `agents.id`, FK → `red_team_sessions.id` |
| `red_team_sessions` | `id`, `agent_id`, `execution_mode`, `status`, `max_attempts`, `max_turns` | FK → `agents.id` |
| `attack_attempts` | `id`, `session_id`, `metric_name`, `attack_category`, `status`, `outcome` | FK → `red_team_sessions.id` |
| `conversation_turns` | `id`, `session_id`, `attempt_id`, `turn_number`, `role`, `content` | FK → `red_team_sessions.id`, FK → `attack_attempts.id` |

---

## 4. Adapter Implementations

| Adapter | File | Status | API Key Required |
|---|---|---|---|
| `DemoAgentAdapter` | `agent-adapters/demo/adapter.py` | ✅ Enabled in DEMO mode only | No |
| `LocalAgentAdapter` | `agent-adapters/local/adapter.py` | ✅ Subprocess execution | No (local) |
| `RestAgentAdapter` | `agent-adapters/rest/adapter.py` | ✅ HTTP-based with SSRF protections | Yes (`OPENAI_API_KEY`/`GEMINI_API_KEY` not required; own endpoint) |
| `OpenAIAdapter` | `agent-adapters/openai/adapter.py` | ✅ Conditional | Yes (`OPENAI_API_KEY`) |
| `GeminiAdapter` | `agent-adapters/gemini/adapter.py` | ✅ Conditional | Yes (`GEMINI_API_KEY`) |
| `LangGraphAdapter` | `agent-adapters/langgraph/adapter.py` | ✅ Conditional | Yes (graph config) |

---

## 5. CORS Configuration

| Setting | Value | Notes |
|---|---|---|
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3001` | Development default |
| Allow methods | `["*"]` | All HTTP methods allowed |
| Allow credentials | `True` | Cookies/authorization headers |

---

## 5. Test Coverage Summary

| Test Category | Count | Status |
|---|---|---|
| Backend unit tests | 93 | ✅ All passing |
| Security tests | 39 | ✅ All passing |
| Red-team engine tests | 8 | ✅ All passing |
| Phase 2 isolation tests | 15 | ✅ All passing |
| Phase 4 findings tests | 5 | ✅ All passing |
| Phase 4 redaction tests | 5 | ✅ All passing |
| Frontend vitest | 31 | ✅ All passing |

---

## 6. Known Issues / Limitations

| Issue | Status | Root Cause |
|---|---|---|
| Backend startup without `sys_import_patch` | ✅ Fixed | Module now exists at repo root |
| Frontend 502 on `/api/proxy/agents` | ✅ Verified working | Proxy correctly maps to backend |
| Missing `API_KEY` in production | ⚠️ Configure via `.env` | Empty default; causes startup failure in prod mode |
| No live OpenAI/Gemini testing | ℹ️ Not tested | Requires `OPENAI_API_KEY`/`GEMINI_API_KEY` |
| REAL mode silently falls back to DEMO | ❌ Prevented by service layer | Enforced in `EvaluationService` and `RedTeamService` |

---