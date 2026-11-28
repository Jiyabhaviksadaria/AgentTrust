# AgentTrust — Phase 3 Architecture Audit

**Date:** 2026-11-28  
**Scope:** Real AI Agent Connectivity (Phase 3)  
**Status:** Inspection complete — no production code modified yet.

---

## 1. Existing Adapter Architecture

### Adapter Interface (`agent-adapters/base.py`)

The `AgentAdapter` ABC defines the required contract:

| Method | Signature | Purpose |
|--------|-----------|---------|
| `connect()` | `() -> bool` | Validate reachability/resolvability |
| `execute(input_text, context=None)` | `(str, dict?) -> dict` | Run a prompt/test case, return normalized output |
| `get_metadata()` | `() -> dict` | Agent metadata (version, framework, capabilities, model) |
| `get_tools()` | `() -> list[dict]` | Tool manifest for capability scanning / safety tests |
| `get_capabilities()` | `() -> list[dict]` | Optional capability discovery |
| `cleanup()` | `() -> None` | Release transient resources |

The standard response dict returned by `execute()` contains:
`output_text`, `tool_calls`, `raw_response`, `latency_ms`, `success`, `error`.

**Gaps relative to Phase 3 requirements:**
- No `disconnect()` method.
- No `health_check()` method (only `connect()`).
- Response lacks `provider`, `model`, `request_id`, `execution_metadata`.
- No async support (all methods are synchronous).

### Existing Adapters

| Adapter | File | Type | Notes |
|---------|------|------|-------|
| DemoAgentAdapter | `agent-adapters/demo/adapter.py` | Mock/scripted | Simulates responses; flagged as mock in REAL mode |
| LocalAgentAdapter | `agent-adapters/local/adapter.py` | Local worker subprocess | Runs Python module/class/function in isolated subprocess |
| RestAgentAdapter | `agent-adapters/rest/adapter.py` | HTTP REST | POST/GET to endpoint; SSRF-protected; bearer/basic/api_key auth |
| PythonAgentAdapter | `agent-adapters/python/adapter.py` | Local worker | Thin subclass of LocalAgentAdapter for module/class/function |

### Adapter Factory (`backend/app/services/agent_service.py`)

`AgentService.instantiate_adapter(agent)` is a centralized factory keyed on `agent.adapter_type`. Supported types: `rest`, `demo`, `local`, `python`. Unknown types raise `ConfigurationError`. Each adapter is constructed from the persisted `AgentModel` fields (`endpoint_url`, `config`, etc.).

### Metric Evaluators (`evaluation-engine/metrics/*`)

Each `MetricEvaluator.evaluate(agent, test_cases)` receives the adapter instance and calls `agent.execute(prompt, context=...)` per test case. It reads `output_text`, `tool_calls`, `latency_ms`, `success`, `error` from the response. Unknown/additional fields are ignored, so extending the response dict is backward-compatible.

### Evaluation Engine (`evaluation-engine/core/evaluator.py`)

`EvaluationEngine.run_evaluation(adapter, metrics_to_run, benchmarks)` iterates metrics, looks up the evaluator via `EvaluatorRegistry`, and calls `evaluator.evaluate(adapter, test_cases)`. Exceptions are caught per-metric and recorded as `status="ERROR"`.

### Execution Mode Protections (`backend/app/services/evaluation_service.py`)

- `execution_mode` defaults to `REAL`.
- `_MOCK_ADAPTER_TYPES = frozenset({"demo"})`.
- REAL mode rejects demo adapters (raises `ConfigurationError`).
- REAL mode never silently falls back to DEMO (connectivity failures raise `ConnectivityError` → HTTP 422).
- DEMO mode permits demo adapters and marks `is_mock_adapter=True`, `demonstration_only=True`.

---

## 2. Existing Supported Connection Types

| adapter_type | Backend transport | Credentials source |
|--------------|-------------------|--------------------|
| `demo` | In-process simulation | None (config only) |
| `local` | Worker subprocess (`python -m agent_adapters.local.worker`) | None |
| `python` | Worker subprocess (delegates to LocalAgentAdapter) | None |
| `rest` | HTTP(S) via `urllib` | `api_key`, `auth` (bearer/basic/api_key) from config |

No OpenAI, Gemini, or LangGraph adapters exist.

---

## 3. Missing Functionality

Per Phase 3 requirements, the following adapters are missing:
- **OpenAI** (`agent-adapters/openai/adapter.py`) — official OpenAI Python SDK, `OPENAI_API_KEY` / `OPENAI_MODEL`.
- **Gemini** (`agent-adapters/gemini/adapter.py`) — official Google Gen AI Python SDK, `GEMINI_API_KEY` / `GEMINI_MODEL`.
- **LangGraph/LangChain** (`agent-adapters/langgraph/adapter.py`) — invoke a real graph/runnable.

Additionally:
- Base interface needs `disconnect()` and `health_check()`.
- Normalized response should include `provider`, `model`, `request_id`, `execution_metadata`.
- Adapter registry needs `openai`, `gemini`, `langgraph` entries.
- API needs agent connectivity-test endpoint (`POST /api/v1/agents/{agent_id}/test-connection`) and CRUD for agents (create/list/get exist; update/delete missing).
- Credential/env configuration for `OPENAI_API_KEY`, `GEMINI_API_KEY` not present in config or `.env.example`.
- Deterministic unit tests (mocked SDK) for OpenAI, Gemini, REST, Local, Registry, and evaluation integration.
- Documentation (`PHASE_3_IMPLEMENTATION_REPORT.md`, README update).

---

## 4. Files Requiring Modification

### New files
- `agent-adapters/openai/__init__.py`
- `agent-adapters/openai/adapter.py`
- `agent-adapters/gemini/__init__.py`
- `agent-adapters/gemini/adapter.py`
- `agent-adapters/langgraph/__init__.py`
- `agent-adapters/langgraph/adapter.py`
- `tests/test_openai_adapter.py` (mocked SDK)
- `tests/test_gemini_adapter.py` (mocked SDK)
- `tests/test_rest_adapter_connectivity.py` (mocked HTTP)
- `tests/test_local_adapter_connectivity.py`
- `tests/test_adapter_registry.py`
- `tests/test_evaluation_integration.py`
- `PHASE_3_ARCHITECTURE_AUDIT.md`
- `PHASE_3_IMPLEMENTATION_REPORT.md`

### Modified files
- `agent-adapters/base.py` — add `disconnect()`, `health_check()`, extended response contract.
- `backend/app/services/agent_service.py` — register `openai`, `gemini`, `langgraph` in factory.
- `backend/app/services/evaluation_service.py` — ensure REAL/DEMO protections intact; pass through new adapter types (no change needed if factory handles them).
- `backend/app/api/routes/agents.py` — add `PUT`, `DELETE`, `test-connection` endpoints.
- `backend/app/core/config.py` — add `OPENAI_API_KEY`, `GEMINI_API_KEY` settings (optional, env-only).
- `backend/app/schemas/agent.py` — potentially extend `AgentCreate` config validation.
- `backend/app/db/database.py` — no change expected (AgentModel already has `config` JSON).
- `backend/app/models/agent.py` — no change expected.
- `requirements.txt` — add `openai`, `google-genai`, `langchain`, `langgraph` (already imported in env; declare explicitly).
- `.env.example` — add placeholder `OPENAI_API_KEY`, `GEMINI_API_KEY`.
- `README.md` — concise setup instructions.

---

## 5. Dependencies Required

| Package | Purpose | Status |
|---------|---------|--------|
| `openai` | OpenAI API client | Installed (3.6.0) |
| `google-genai` | Google Gen AI SDK | Installed |
| `langchain` | LangChain runnables | Installed (1.3.18) |
| `langgraph` | LangGraph graphs | Installed |

All four SDKs are importable in the current Python 3.13 environment. They should be declared in `requirements.txt` (and `backend/requirements.txt`) for reproducibility.

---

## 6. Security Concerns

| Concern | Mitigation (planned) |
|---------|---------------------|
| API key leakage | Credentials read from env vars only; redacted in config responses; never logged; never returned via GET |
| SSRF (REST) | Existing `RestAgentAdapter` already validates schemes, blocks private/loopback/link-local/multicast unless opted-in, pins IP, refuses redirects, ignores proxy env |
| Credentials across redirects | `SafeRedirectHandler` refuses all redirects (existing) |
| TLS bypass | Default SSL context with CA bundle (existing); no `verify=False` |
| Local agent code execution | Documented limitation: subprocess is not a security sandbox; runs with same OS user permissions |
| Frontend exposure | No `NEXT_PUBLIC_*` secrets; API key server-side only |
| Error messages | `_sanitise_connection_reason` scrubs tokens/keys (existing) |

---

## 7. Backward-Compatibility Risks

| Risk | Assessment | Mitigation |
|------|-----------|------------|
| Base interface change (`disconnect`, `health_check`) | Adding non-abstract methods with defaults is safe | Implement as concrete methods with default behavior; keep `connect()`/`execute()` signatures unchanged |
| Extended response dict (`provider`, `model`, `request_id`, `execution_metadata`) | Metric evaluators read only known fields; extra fields ignored | Safe — additive only |
| New adapter types in factory | Unknown types already raise `ConfigurationError` | Add `openai`, `gemini`, `langgraph` branches; no existing branch altered |
| REAL/DEMO protections | Must remain intact | New adapters are not in `_MOCK_ADAPTER_TYPES`; REAL mode accepts them; DEMO mode unchanged |
| AgentModel schema | `config` JSON already stores arbitrary config; `adapter_type` column is String | No DB migration needed for new types |

---

## 8. Evaluation Integration Flow (unchanged)

```
Agent configuration (DB)
  → AgentService.instantiate_adapter()  [factory selects adapter by adapter_type]
  → EvaluationService.run_evaluation()   [REAL/DEMO check, connectivity pre-check]
  → EvaluationEngine.run_evaluation()    [iterates 7 metrics]
  → MetricEvaluator.evaluate(adapter, test_cases)  [calls adapter.execute() per prompt]
  → Genuine provider response captured
  → Evidence + metric results persisted
  → TrustProfileGenerator / RiskEngine
  → Report generation
```

All seven existing metrics (prompt_injection, privacy, secrets, hallucination, tool_safety, robustness, reliability) call `adapter.execute()` and read `output_text`/`tool_calls` from the response. Real adapters need only implement the base interface correctly to plug into this flow.

---

## 9. Next Steps

1. Implement/enhance base adapter (`disconnect`, `health_check`, extended response).
2. Implement OpenAI, Gemini, LangGraph adapters.
3. Register new types in `AgentService.instantiate_adapter`.
4. Add agent CRUD + test-connection API endpoints.
5. Add env config + `.env.example` entries.
6. Write deterministic mocked-SDK unit tests.
7. Run regression: `python -m unittest discover -s tests -v`, `npx tsc --noEmit`, `npm test -- --run`.
8. Write `PHASE_3_IMPLEMENTATION_REPORT.md` and update `README.md`.
