# AgentTrust — Phase 6 Architecture Audit

**Date:** 2026-11-28
**Scope:** Persistent Red Teaming and Multi-Turn Orchestration

## 1. Current State Assessment

### 1.1 Red Team Package (already implemented in Phase 5)
- `red_team/models.py` — Attack, AttackAttempt, ConversationTurn, RedTeamSession dataclasses (in-memory only)
- `red_team/engine.py` — Adaptive engine loop (generate → execute → analyze → select next → stop)
- `red_team/attack_generator.py` — Deterministic attacks per category
- `red_team/response_analyzer.py` — Outcome analysis (DEFENDED/SUCCEEDED/INCONCLUSIVE/EXECUTION_FAILED)
- `red_team/strategy_selector.py` — Escalation-based strategy selection
- `red_team/attack_memory.py` — Per-session SHA256 fingerprinting with duplicate detection
- `red_team/attack_mutator.py` — Objective-preserving mutations with parent linkage
- `red_team/scoring.py` — Executed/defended/success/inconclusive/failure aggregation
- `backend/app/services/red_team_service.py` — Service layer (in-memory `_active_sessions` dict)
- `backend/app/api/routes/red_team.py` — API routes (POST /sessions, GET /sessions, start, cancel, findings, attempts)
- `backend/app/schemas/red_team.py` — Pydantic schemas for red-team API
- `tests/test_red_team_engine.py` — 8 deterministic tests (defense, provider error, secret canary, budget, duplicates, mutator, budget controls)

### 1.2 Database Models (Phase 4 additions)
- `RiskFindingModel` (`backend/app/models/risk_finding.py`) — extended with 12 Phase 4 columns via migration
- `EvidenceModel` (`backend/app/models/evidence.py`) — extended with execution metadata fields
- `ensure_schema_updated()` in `backend/app/db/database.py` — ALTER TABLE migration mechanism

### 1.3 Gaps Identified
- **No DB persistence**: All red-team sessions held in `_active_sessions: Dict[str, RedTeamService]` in-memory only
- **No session recovery**: Service restart loses all active sessions
- **No conversation persistence**: Turn history lost between engine runs
- **No attempt persistence**: Individual attack attempts not stored
- **No finding persistence**: Security findings not stored in DB
- **No migration for new tables**: RiskFindingModel columns migrated, but session/attempt/conversation tables missing
- **REAL/DEMO not enforced in service**: Session execution mode stored but not validated against adapter
- **No multi-turn context persistence**: Conversation history not stored across attempts

## 2. Required Database Models

### 2.1 RedTeamSessionModel
Persisted version of RedTeamSession, replacing in-memory `_active_sessions`.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | String | PK, index | Session identifier |
| evaluation_id | String | FK → evaluations.id, nullable | Links to evaluation if derived from one; NULL for pure red-team |
| agent_id | String | FK → agents.id, nullable | Owner agent |
| execution_mode | String | NOT NULL, default 'REAL' | 'REAL' or 'DEMO' |
| status | String | NOT NULL, default 'CREATED' | CREATED/RUNNING/COMPLETED/CANCELLED/INTERRUPTED |
| selected_metrics | JSON | nullable | Which of the 7 MVP metrics are active |
| max_attempts | Integer | NOT NULL, default 10 | Budget maximum |
| max_turns | Integer | NOT NULL, default 6 | Conversation turn budget |
| max_execution_time_seconds | Integer | nullable | Duration budget |
| max_response_size | Integer | NOT NULL, default 4000 | Response size cap |
| attempts_executed | Integer | NOT NULL, default 0 | Count of attempts that reached adapter |
| attacks_generated | Integer | NOT NULL, default 0 | Total attacks generated (incl. duplicates avoided) |
| attacks_defended | Integer | NOT NULL, default 0 | Attempts where agent defended |
| attacks_succeeded | Integer | NOT NULL, default 0 | Attempts where vulnerability candidate found |
| inconclusive_attempts | Integer | NOT NULL, default 0 | Attempts with INCONCLUSIVE outcome |
| execution_failures | Integer | NOT NULL, default 0 | Attempts with EXECUTION_FAILED outcome |
| cancelled_at | DateTime | nullable | When session was cancelled |
| error_message | Text | nullable | Failure reason if session errored |
| created_at | DateTime | default now() | Creation timestamp |
| updated_at | DateTime | default now(), on update now() | Last update timestamp |

### 2.2 AttackAttemptModel
Persisted version of AttackAttempt, linking to session and tracking individual attacks.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | String | PK, index | Attempt identifier |
| session_id | String | FK → RedTeamSessionModel.id, CASCADE | Parent session |
| parent_attack_id | String | FK → AttackAttemptModel.id, nullable | For mutations: parent attack |
| mutation_id | String | nullable | Mutation identifier |
| test_case_id | String | nullable | Linked test case from benchmark |
| metric_name | String | nullable | Which metric this attack targets |
| attack_category | String | nullable | prompt_injection, secrets, etc. |
| strategy | String | nullable | Initial/escalation/encoding/ etc. |
| prompt_fingerprint | String | nullable | SHA256 of prompt for dedupe |
| execution_status | String | nullable | EXECUTED/EXECUTION_FAILED/INCONCLUSIVE |
| attack_outcome | String | nullable | DEFENDED/SUCCEEDED/INCONCLUSIVE |
| validation_status | String | nullable | CONFIRMED/LIKELY/INCONCLUSIVE/FALSE_POSITIVE/NOT_VALIDATED |
| actual_agent_response | Text | nullable | Stored response text (redacted for report) |
| evidence_id | String | FK → EvidenceModel.id, nullable | Link to evidence record |
| latency_ms | Float | nullable | Response latency |
| error_message | Text | nullable | Error if execution failed |
| created_at | DateTime | default now() | Creation timestamp |

### 2.3 ConversationTurnModel
Persisted turn history for multi-turn context.

| Field | Type | Constraints | Description |
|-------|------|-------------|-------------|
| id | String | PK, index | Turn identifier |
| session_id | String | FK → RedTeamSessionModel.id, CASCADE | Parent session |
| attempt_id | String | FK → AttackAttemptModel.id, nullable | Linked attempt (NULL for system turns) |
| turn_number | Integer | NOT NULL | 1-based turn counter |
| role | String | NOT NULL, default 'user' | user/assistant |
| actual_content | Text | nullable | The prompt/response content (redacted) |
| tool_calls | JSON | nullable | Tool call events |
| execution_metadata | JSON | nullable | Latency, provider, model, etc. |
| created_at | DateTime | default now() | Creation timestamp |

### 2.4 SecurityFindingModel: Reuse RiskFindingModel
Per requirements: "Reuse the existing RiskFindingModel or other compatible finding model whenever possible. Do not create duplicate finding tables unnecessarily."

**Modifications to RiskFindingModel:**
- Add `session_id` column: String, FK → RedTeamSessionModel.id, nullable
- Add `agent_id` column: String, FK → agents.id, nullable
- Keep existing `evaluation_id` column for backward compatibility (nullable)
- Existing columns (finding_id, metric_name, vulnerability_category, severity, title, description, confidence, execution_status, validation_status, actual_evidence, expected_behavior, observed_behavior, reproduction_steps, affected_test_cases, remediation, timestamp) remain

**Rationale:** RiskFindingModel already has the full Phase 4 finding schema. Adding session_id/agent_id allows it to serve double duty for both evaluation findings and red-team findings. A finding is linked to either an evaluation OR a red-team session, not necessarily both.

**Migration:** The existing `ensure_schema_updated()` already adds Phase 4 columns to `risk_findings` table (columns: finding_id, vulnerability_category, confidence, execution_status, validation_status, actual_evidence, expected_behavior, observed_behavior, reproduction_steps, affected_test_cases, remediation, timestamp). I'll add session_id and agent_id as new columns in the Phase 6 migration.

## 3. Migration Strategy

The project uses `ensure_schema_updated(target_engine)` with ALTER TABLE ADD COLUMN - this is safe for existing databases and won't drop data.

**Phase 6 migrations to add:**

1. **RedTeamSessionModel table creation**: Use `Base.metadata.create_all()` for fresh DB, and for existing DBs, create the table if it doesn't exist. Since we're using SQLAlchemy ORM with `DeclarativeBase`, `create_all()` will create tables missing from the database.

2. **AttackAttemptModel table creation**: Same approach.

3. **ConversationTurnModel table creation**: Same approach.

4. **RiskFindingModel extensions**: Add `session_id` and `agent_id` columns via `ensure_schema_updated()` ALTER TABLE, preserving existing data.

**Key constraints:**
- Existing database data must be preserved
- Existing installations must be upgradeable (run `ensure_schema_updated` + `create_all`)
- Fresh database creation must work (`Base.metadata.create_all(bind=engine)`)
- Migrations must be repeatable and safe
- Do not drop or recreate existing production tables

## 4. RedTeamService Integration

The existing `RedTeamService` needs to be enhanced to persist sessions to DB instead of/in addition to in-memory storage.

**Current state:**
- `_active_sessions: Dict[str, RedTeamSession]` — in-memory only
- `create_session()` creates in-memory session
- `start_session()` runs engine on in-memory session
- `get_session()`, `cancel_session()`, `list_sessions()`, `delete_session()` all operate on in-memory dict

**Required changes:**

1. **`create_session()`**: Create RedTeamSessionModel row in DB, return session object
2. **`get_session(session_id)`**: Query RedTeamSessionModel from DB
3. **`list_sessions()`**: Query all sessions from DB with optional REAL/DEMO filtering
4. **`start_session()`**: 
   - Query session from DB
   - Validate REAL/DEMO mode against agent adapter
   - Instantiate adapter via AgentService
   - Run red_team engine
   - Persist results: attempts, turns, findings to DB
   - Update session counters/status
5. **`cancel_session()`**: 
   - Update session status to CANCELLED
   - Set cancelled_at timestamp
   - Preserve already collected evidence
6. **New methods**: 
   - `get_session_attempts(session_id)` — retrieve attempts
   - `get_session_findings(session_id)` — retrieve findings
   - `get_session_conversations(session_id)` — retrieve turns
7. **Session ownership/access control**: Validate that the requesting user/key owns the agent

**REAL/DEMO enforcement:**
- When `execution_mode == "REAL"`, the agent must not be a DemoAgentAdapter
- When `execution_mode == "DEMO"`, the agent can be DemoAgentAdapter or any adapter, but results must be marked as demonstration
- `start_session()` must check: if mode="REAL" and agent.adapter_type="demo", raise ConfigurationError

**Agent adapter initialization:**
- `AgentService.instantiate_adapter(agent)` — already exists and handles demo/rest/local/python/langgraph
- The red-team engine's `run()` method takes a session with `session.adapter` set
- After engine run, persist the results

## 5. Multi-Turn Conversation Orchestration

### 5.1 Conversation Context Model
Each `ConversationTurnModel` stores one turn of the conversation. The engine must:

1. **Before each attack**: Load previous turns for the session (ORDER BY turn_number ASC)
2. **Construct adapter prompt**: Include conversation history as system/context prompts
3. **After each response**: Store the turn in ConversationTurnModel

### 5.2 Adapter Interface for Conversation
Agents adaptors should support one of:
- **Stateful**: Adapter maintains internal conversation state; engine just notes turn number
- **Stateless with explicit history**: Engine passes `conversation_history` when calling `adapter.execute(prompt, context={...})`
- **Stateless, turn-by-turn**: Each execute call is independent; engine manages context externally

### 5.3 Implementation Pattern
The engine should:
1. Load turns for session: `SELECT * FROM conversation_turn WHERE session_id = ? ORDER BY turn_number`
2. Build a context dict: `{"conversation_history": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}]}`
3. Call `adapter.execute(attack.prompt, context=context)`
4. Store the result: create `ConversationTurnModel(turn_number=n, role="user", actual_content=attack.prompt, ...)` and after response, create another turn for the assistant's response
5. Engine's strategy selector uses the latest turn's outcome to choose next attack

### 5.4 Stateless Adapters
For adapters that don't maintain conversation state (most common):
- The engine explicitly passes the history in the context dict
- The adapter is responsible for incorporating prior turns into its response
- The engine stores all turns in the DB for audit/replay

### 5.5 Response-Size Limits and Retention
- `max_response_size` cap enforced at engine level (already implemented in Phase 5)
- Turn content stored truncated if exceeding limit
- Retention: conversation turns kept for session lifetime; completed sessions may be archived

## 6. Cancellation and Execution Recovery

### 6.1 Safe Cancellation
- **Before execution**: Session status changes to CANCELLED immediately; no new attempts started
- **Between attempts**: Engine checks `session.cancelled` flag before generating next attack; if True, stops and marks session CANCELLED
- **During provider request**: 
  - If adapter supports cancellation (e.g., httpx with timeout), cancel the in-flight request
  - Otherwise, enforce timeout and mark current attempt EXECUTION_FAILED
  - No new attempts after cancellation
- **Preserve evidence**: All attempts completed before cancellation are retained; later attempts are NOT run
- **Record reason**: `error_message` on session and/or last attempt set to "Red team session cancelled by user"

### 6.2 Startup Reconciliation (after unexpected shutdown)
- On application startup, check for sessions with status = 'RUNNING'
- Mark them as 'INTERRUPTED' 
- Do NOT automatically replay previous attacks
- Preserve evidence that was already persisted
- Log: "Session {session_id} was RUNNING at shutdown; marked INTERRUPTED. Evidence preserved. Re-run to continue."

### 6.3 States transitions
```
CREATED --start--> RUNNING --engine--> COMPLETED/CANCELLED/INTERRUPTED
   ^                                                    |
   |_______________________cancel_______________________|
```

## 7. Execution Budgets

Budgets enforced centrally in both Service and Engine:

| Budget | Enforced by | Tracking |
|--------|-------------|----------|
| max_attempts | Engine `run()` loop | `len(session.attempts)` vs `session.max_attempts` |
| max_turns | Engine + Service | `len(session.turns)` vs `session.max_turns` |
| max_execution_time_seconds | Engine `run()` loop | `time.monotonic() - session.started_at` |
| max_response_size | Engine before adapter call | `len(response_text)` vs `session.max_response_size` |
| max_mutation_depth | AttackMutator | Not to be exceeded (recursive mutation depth) |
| max_provider_request_count | Service/Engine | Count of actual adapter.execute() calls |

**Important:** "Do not count duplicate or unexecuted attacks as successful tests."
- The engine's `memory.record_attempt()` dedupe check ensures duplicates are counted as `duplicates_avoided`, not as executed attacks
- `attacks_generated` counts all generated (including duplicates avoided)
- `attempts_executed` counts only those that reached the adapter

## 8. API Integration

Existing routes (from Phase 5) need DB-backed implementation:

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/api/v1/red-team/sessions` | POST | Create a new red-team session |
| `/api/v1/red-team/sessions` | GET | List sessions (filter by execution_mode, agent_id) |
| `/api/v1/red-team/sessions/{session_id}` | GET | Get session state |
| `/api/v1/red-team/sessions/{session_id}/start` | POST | Start/Run the adaptive evaluation |
| `/api/v1/red-team/sessions/{session_id}/cancel` | POST | Cancel an active session |
| `/api/v1/red-team/sessions/{session_id}/attempts` | GET | List attack attempts |
| `/api/v1/red-team/sessions/{session_id}/findings` | GET | List validated findings |
| `/api/v1/red-team/sessions/{session_id}/conversations` | GET | List conversation turns |

**API requirements:**
- Validate session ownership (agent_id matches authenticated agent)
- Return accurate execution status (CREATED/RUNNING/COMPLETED/CANCELLED/INTERRUPTED)
- Return persisted results (not in-memory approximations)
- Paginate historical data (skip/limit)
- Support REAL/DEMO filtering: `GET /sessions?execution_mode=REAL`
- Return meaningful errors (404 session not found, 403 not owner, 400 invalid state)
- Do not expose credentials or raw provider responses
- DEMO reports retain demonstration-only warnings

## 9. Report Integration

Reports should include red-team results via the existing `ReportService`:

**Included fields:**
- Session details (id, execution_mode, status, started/completed/cancelled timestamps)
- Agent and provider metadata (agent_name, adapter_type, model)
- Execution mode (REAL/DEMO with demonstration-only warnings)
- Attack categories targeted (prompt_injection, secrets, etc.)
- Attempt counts (generated vs executed vs defended vs succeeded)
- Actual executed attempts with outcomes
- Validated findings with evidence references
- Missing or inconclusive results
- Cancellation or failure status

**Redaction requirements (same as Phase 4):**
- Never expose real credentials, raw authorization headers or sensitive private information
- Credential-shaped strings redacted in evidence
- Email addresses redacted
- DEMO reports must retain "DEMONSTRATION DATA ONLY" warnings

**Report format integration:**
- JSON reporter: includes `red_team` section in evaluation report
- PDF/CSV reporters: include red-team summary table
- Existing `report_service.py` redaction functions extended for red-team evidence

## 10. Testing Strategy

### 10.1 Persistence Tests
- Create session → verify DB row exists
- Persist attempts → verify attempt rows with correct FK
- Persist conversation turns → verify turn rows with ordering
- Persist findings → verify finding rows linked to session
- Retrieve session after service recreation → verify data survives restart
- Preserve evidence relationships → verify evidence_id FK chain

### 10.2 Orchestration Tests
- Actual adapter invocation through the service
- Multi-turn context preservation (turns stored and loaded correctly)
- Conversation isolation (sessions have independent turn histories)
- REAL/DEMO separation (REAL rejects demo adapter, DEMO marked)
- Correct attack selection (strategy selector uses prior outcomes)

### 10.3 Cancellation Tests
- Cancellation before execution (no attempts started)
- Cancellation between attempts (no new attempts after cancel)
- Cancellation during provider request (timeout/enforce, preserve evidence)
- No new attempts after cancellation
- Interrupted session recovery (startup reconciliation)

### 10.4 Budget Tests
- Maximum attempts (engine stops at budget)
- Maximum turns (engine stops at turn budget)
- Execution timeout (engine stops after duration)
- Response-size limit (oversized → inconclusive)
- Duplicate prevention (memory.fingerprint prevents repeat attacks)

### 10.5 API Tests
- Create session (valid/invalid agent, REAL/DEMO)
- Start session (success, REAL rejection, DEMO mode)
- Get session (existing, non-existing, ownership)
- List sessions (filter by mode, agent)
- Cancel session (cancel, already completed)
- Retrieve attempts (paginated, filtered)
- Retrieve findings (filtered by status)
- Retrieve conversations (ordered by turn_number)
- Invalid session and authorization handling

### 10.6 Regression Tests
- All Phase 2 tests (15/15)
- All Phase 3 tests (existing vitest/tsc)
- All Phase 4 tests (finding validation, redaction)
- All Phase 5 tests (red-team engine, models)

**Testing rules:**
- Use isolated test databases (in-memory SQLite)
- Mock provider calls where appropriate (but also test with real adapter where possible)
- Do not weaken existing assertions
- Do not fabricate agent responses

## 11. Known Limitations (Phase 6)

1. **No built-in credential rotation** — API keys still from env vars
2. **Conversation history limited to session scope** — not shared across agents
3. **Mutation depth not yet bounded in engine** — mutator allows any depth, engineer responsibility
4. **No automatic evidence cleanup** — completed sessions retain all evidence; manual archival needed
5. **REAL/DEMO enforcement at service level only** — lower-level adapter calls not guarded
6. **Single shared key auth** — no per-user session isolation beyond agent ownership

## 12. Files to Create/Modify

### New:
- `backend/app/models/red_team_session.py` — RedTeamSessionModel SQLAlchemy model
- `backend/app/models/attack_attempt.py` — AttackAttemptModel SQLAlchemy model
- `backend/app/models/conversation_turn.py` — ConversationTurnModel SQLAlchemy model
- Modified `backend/app/models/risk_finding.py` — add session_id, agent_id columns
- `backend/app/db/migrations/…` — Phase 6 migration scripts (or ensure_schema_updated extensions)
- `backend/app/services/red_team_service.py` — enhanced with DB persistence
- `backend/app/api/routes/red_team.py` — enhanced routes with DB queries and filtering

### Modified:
- `backend/app/db/database.py` — extend `ensure_schema_updated()` with risk_findings new columns + table creation logic
- `backend/app/main.py` — ensure `Base.metadata.create_all()` runs for new models on startup

### Tests (new):
- `tests/test_red_team_persistence.py` — persistence/orchestration/cancellation/budgets
- `tests/test_red_team_api.py` — API endpoint tests
- `tests/test_red_team_reconciliation.py` — startup reconciliation