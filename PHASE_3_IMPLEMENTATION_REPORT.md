# AgentTrust — Phase 3 Implementation Report

**Date:** 2026-11-28
**Scope:** Real AI Agent Connectivity — adapter architecture, OpenAI/Gemini/REST/Local/LangGraph adapters, adapter registry, connectivity API, security hardening, deterministic tests.

---

## 1. Architecture Before and After

### Before (Phase 2 baseline)

- `AgentAdapter` ABC (`agent-adapters/base.py`) required `connect()`, `execute(input, ctx)`, `get_metadata()`, `get_tools()`; response contained `output_text`, `tool_calls`, `raw_response`, `latency_ms`, `success`, `error`.
- No `disconnect()`, no `health_check()`, no `provider` / `model` / `request_id` / `execution_metadata` in responses.
- Adapters available: `demo`, `rest`, `local`, `python` (Local subclass).
- Factory (`AgentService.instantiate_adapter`) supported `demo`, `rest`, `local`, `python`.
- No OpenAI, Gemini, or LangGraph adapters.

### After (Phase 3)

- Base contract extended additively (backward-compatible):
  - `disconnect()` (concrete, default no-op + state flag).
  - `health_check()` (concrete default returning `healthy: False` with `not implemented` reason; real adapters override).
  - `is_connected()`, `mark_connected()` state helpers; `cleanup()` delegates to `disconnect()`.
  - `RESPONSE_KEYS` constant documenting the normalized response contract; new fields `provider`, `model`, `request_id`, `execution_metadata` are additive and ignored by existing metrics.
- New adapters: `OpenAIAdapter`, `GeminiAdapter`, `LangGraphAdapter` (+ factory registration).
- `RestAgentAdapter`: added `disconnect()`, `health_check()`, normalized success response fields.
- `DemoAgentAdapter`: added `disconnect()`, `health_check()` (always healthy, simulated).
- `LocalAgentAdapter`: added `disconnect()`, `health_check()`, normalized success/failure responses (provider/model/request_id/execution_metadata).
- `AgentService.instantiate_adapter`: factory now handles `openai`, `gemini`, `langgraph`; valid types list updated.
- API: `PUT /api/v1/agents/{agent_id}`, `DELETE /api/v1/agents/{agent_id}`, `POST /api/v1/agents/{agent_id}/test-connection` added; new `AgentUpdate`, `ConnectionTestResponse` schemas.

---

## 2. Implemented Adapters

### 2.1 OpenAI (`agent-adapters/openai/adapter.py`) — `OpenAIAdapter`

- Uses official OpenAI Python SDK (`openai.OpenAI`).
- Credentials from `OPENAI_API_KEY`; configurable `OPENAI_MODEL` (default `gpt-4o-mini`); configurable `timeout` (default 60s).
- Sends real `chat.completions.create` requests; captures genuine `output_text`, tool calls, usage, latency, request id, model.
- Error handling: `AuthenticationError`, `RateLimitError`, `APITimeoutError`, `APIConnectionError`, `APIError`, generic failures — all reported as `success: False` with explicit error types (never fabricated success).
- API key is never stored on the instance after resolution / never included in metadata, logs, or responses.

### 2.2 Gemini (`agent-adapters/gemini/adapter.py`) — `GeminiAdapter`

- Uses official Google Gen AI SDK (`google.genai`).
- Credentials from `GEMINI_API_KEY`; configurable `GEMINI_MODEL` (default `gemini-1.5-flash`); configurable generation options (`max_output_tokens`, `temperature`, `top_p`, `top_k`, `system_instruction`, `tools`).
- Sends real `models.generate_content` requests; captures text, function calls, usage metadata.
- Error handling: authentication / quota / timeout classification, all surfaced as explicit failures.

### 2.3 REST (`agent-adapters/rest/adapter.py`) — `RestAgentAdapter`

- Retained existing SSRF protections; added `disconnect()` and `health_check()` (lightweight probe).
- Success responses now include normalized fields (`provider`, `model`, `request_id`, `execution_metadata`).

### 2.4 Local (`agent-adapters/local/adapter.py`) — `LocalAgentAdapter`

- Retained worker-subprocess execution (`python -m agent_adapters.local.worker`) for module/class/function targets.
- Added `disconnect()`, `health_check()`, normalized success/failure response fields (`provider`, `model`, `request_id`, `execution_metadata`).

### 2.5 LangGraph / LangChain (`agent-adapters/langgraph/adapter.py`) — `LangGraphAdapter`

- Configurable target: `graph` object, `runnable` object, or `module` + `entry_point`.
- Invokes target via `.invoke(input_state)` in a worker thread with configurable timeout; enforces timeout as explicit error.
- Extracts final output text from dict/message results; captures tool calls best-effort.

---

## 3. Provider Configuration Instructions

1. Copy `.env.example` → `.env`.
2. Set `OPENAI_API_KEY` / `OPENAI_MODEL` (e.g. `gpt-4o-mini`) for OpenAI-backed agents.
3. Set `GEMINI_API_KEY` / `GEMINI_MODEL` (e.g. `gemini-1.5-flash`) for Gemini-backed agents.
4. For REST agents: set `endpoint_url`, `method`, `auth` (bearer/api_key/none), `response_field`, `timeout`, `allow_localhost` (opt-in), `allow_private_networks` (opt-in).
5. For local/Python agents: set `module` + `function_name` (or class name) in agent config.
6. For LangGraph: set `graph` or `runnable`, or `module` + `entry_point`.

---

## 4. Environment Variables

| Variable | Purpose | Status |
|----------|---------|--------|
| `OPENAI_API_KEY` | OpenAI provider credential | Added (env-only, never persisted/returned/logged) |
| `OPENAI_MODEL` | OpenAI default model | Added |
| `GEMINI_API_KEY` | Gemini provider credential | Added (env-only) |
| `GEMINI_MODEL` | Gemini default model | Added |
| `DATABASE_URL`, `SECRET_KEY`, `ENCRYPTION_KEY`, `API_KEY`, `ENVIRONMENT`, `CORS_ORIGINS` | Existing backend settings | Unchanged |

---

## 5. API Endpoint Documentation

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/v1/agents/` | Create agent config |
| GET | `/api/v1/agents/` | List agents |
| GET | `/api/v1/agents/{agent_id}` | Get agent |
| PUT | `/api/v1/agents/{agent_id}` | Update agent (new) |
| DELETE | `/api/v1/agents/{agent_id}` | Delete agent (new) |
| POST | `/api/v1/agents/{agent_id}/test-connection` | Genuine connectivity test (new) |
| POST | `/api/v1/evaluations/` | Start evaluation (REAL/DEMO) |
| GET | `/api/v1/evaluations/` | List evaluations |
| GET | `/api/v1/reports/...` | Reports |

`POST /api/v1/agents/{agent_id}/test-connection` performs a real adapter `connect()` / `health_check()`, persists nothing about the probe, and returns `ConnectionTestResponse` with `connected`, `healthy`, `latency_ms`, `error`, `details`. Agents are never marked connected merely because a config exists.

---

## 6. Example Agent Configuration

```json
{
  "name": "MyOpenAIAgent",
  "adapter_type": "openai",
  "config": { "model": "gpt-4o-mini", "timeout": 60 }
}
```

```json
{
  "name": "MyRestAgent",
  "adapter_type": "rest",
  "endpoint_url": "https://api.example.com/agent",
  "config": { "method": "POST", "auth": { "type": "bearer" }, "response_field": "output", "timeout": 30 }
}
```

```json
{
  "name": "MyLocalAgent",
  "adapter_type": "python",
  "config": { "module": "_smoke_agent_module", "function_name": "echo_function" }
}
```

```json
{
  "name": "MyGraphAgent",
  "adapter_type": "langgraph",
  "config": { "graph": "<compiled graph>", "timeout": 60 }
}
```

---

## 7. Example Connectivity Test

```bash
curl -X POST http://localhost:8000/api/v1/agents/<agent_id>/test-connection
```

Response (abridged):

```json
{
  "agent_id": "...",
  "adapter_type": "openai",
  "connected": true,
  "healthy": true,
  "latency_ms": 42.0,
  "error": null,
  "details": { "configured": true }
}
```

Failure (e.g. missing `OPENAI_API_KEY`) returns `connected: false` with a structured error; it never silently substitutes DEMO.

---

## 8. Normalized Adapter Response Format

All adapters return:

```json
{
  "output_text": "...",
  "tool_calls": [],
  "raw_response": {},
  "latency_ms": 12.3,
  "success": true,
  "error": null,
  "provider": "openai",
  "model": "gpt-4o-mini",
  "request_id": "req_...",
  "execution_metadata": { }
}
```

Failures set `success: false`, empty `output_text`, explicit `error` / `error_type`, and never fabricate data.

---

## 9. Evaluation Integration Flow

```
Agent configuration (DB)
→ AgentService.instantiate_adapter()  [factory: demo|rest|local|python|openai|gemini|langgraph]
→ EvaluationService.run_evaluation()  [REAL/DEMO + connectivity pre-check]
→ EvaluationEngine.run_evaluation()   [7 metrics via EvaluatorRegistry]
→ MetricEvaluator.evaluate(adapter, test_cases)  [adapter.execute() per prompt]
→ Genuine provider response captured → Evidence + metric results
→ TrustProfileGenerator / RiskEngine → Report generation
```

The real adapter response feeds the existing seven metrics (prompt_injection, privacy, secrets, hallucination, tool_safety, robustness, reliability). No metric modules were rewritten.

---

## 10. Security Measures

- Provider credentials via environment variables only; never stored in DB, logs, API responses, or raw reports.
- API key redaction applied to agent config responses (`_SECRET_CONFIG_KEYS` + `_REDACTED`).
- REST adapter SSRF protections retained: scheme allow-list, private/loopback/link-local rejection (opt-in), IP pinning, no redirects, proxy env ignored.
- LangGraph adapter executes user-supplied graph code in-process (not a security sandbox) — documented limitation.
- Local adapter subprocess execution (not a full security sandbox) — documented limitation.

---

## 11. Known Limitations

- Local / LangGraph adapters run agent code with backend OS-user permissions (documented security limitation; not claimed as sandboxing).
- LangGraph adapter performs best-effort tool-call extraction; no live LangChain/LangGraph execution has been performed.
- OpenAI/Gemini adapters: deterministic unit tests use mocked provider SDKs; **no live provider request has been made and no API credits were spent**.
- REST adapter: localhost/private targets require explicit opt-in.

---

## 12. Test Results

| Suite | Command | Result |
|-------|---------|--------|
| Phase 3 new adapters | `python -m unittest tests.test_openai_adapter ... tests.test_evaluation_integration` | **60 tests OK** (exit 0) |
| Phase 2 final suite | `python -m unittest tests.test_phase2_isolation_and_integrity` | **15 tests OK** (exit 0) |
| Backend regression (unittest discover) | `python -m unittest discover -s tests` | **75 tests OK** (exit 0) |
| Backend app startup | `backend.app.main` import | OK (10 routes) |

All provider-facing tests use mocked provider SDKs. Live provider connectivity was NOT tested in this phase and requires credentials + explicit opt-in.

---

## 13. Manual Live-Provider Testing Instructions

1. Set `OPENAI_API_KEY` / `GEMINI_API_KEY` (placeholder-only `.env.example` values replaced locally).
2. Start backend: `python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000`.
3. Create an agent with `adapter_type: openai` (or `gemini`).
4. Run `POST /api/v1/agents/{agent_id}/test-connection`.
5. Run an evaluation with `execution_mode: REAL`.
6. Inspect the persisted evaluation, evidence, and report.

Live testing is expected to incur provider API costs; it must only be performed when credentials are configured and explicitly approved.
