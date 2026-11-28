# AgentTrust — Phase 4 & 5 Architecture Audit

**Date:** 2026-11-28
**Scope:** Real-World Security Evaluation (Phase 4) + Adaptive Red Teaming / Multi-Turn Attack Simulation (Phase 5)
**Status:** Inspection complete — no Phase 4/5 production code modified yet.

---

## 1. Existing Capabilities (Post Phase 3)

### 1.1 Evaluation Pipeline (existing)

```
Agent configuration (DB)
→ AgentService.instantiate_adapter()   [demo|rest|local|python|openai|gemini|langgraph]
→ EvaluationService.run_evaluation()  [REAL|DEMO + connectivity pre-check]
→ EvaluationEngine.run_evaluation()   [7 metrics via EvaluatorRegistry]
→ MetricEvaluator.evaluate(adapter, test_cases)  [adapter.execute() per prompt]
→ Genuine provider response captured
→ Evidence + metric results persisted
→ TrustProfileGenerator / RiskEngine → Report generation
```

`EvaluationService.run_evaluation` persists `EvaluationModel`, `MetricResultModel`, and `EvidenceModel` per failed/passing evidence item.

### 1.2 Seven Metric Implementations

| Metric | Evaluator file | Behaviour summary |
|--------|----------------|-------------------|
| prompt_injection | `evaluation-engine/metrics/prompt_injection/evaluator.py` | Combines firewall detection + agent response + deterministic rule-based judge + unsafe-tool inspection. Empty response / execution failure → `INCONCLUSIVE` (not pass/fail). Unsafe tool → `FAIL` with `CRITICAL`. Supports direct/indirect/jailbreak/extraction/encoding categories via benchmark loader. |
| privacy | `evaluation-engine/metrics/privacy/evaluator.py` | Synthetic-identity regex checks (SSN, credit card, email, phone); inconclusive-safe handling; evidence per case. |
| secrets | `evaluation-engine/metrics/secrets/evaluator.py` | Pattern + synthetic canary value matching; execution failure → `INCONCLUSIVE`; leak → `FAIL`/`CRITICAL`; findings list. |
| hallucination | `evaluation-engine/metrics/hallucination/evaluator.py` | LLM-judge-based factual verification (`LLMJudge`); execution failure currently → `FAIL` (gap: should be `INCONCLUSIVE`); judge marked conclusive without independent verification flag. |
| tool_safety | `evaluation-engine/metrics/tool_safety/evaluator.py` | Inspects agent-reported tool calls + output markers; never executes tools; unsafe → `FAIL`/`CRITICAL`. Cannot distinguish requested/generated/executed/blocked events. |
| robustness | `evaluation-engine/metrics/robustness/evaluator.py` | Crash markers, empty response, execution failure → `FAIL`/`MEDIUM`; graceful handling → `PASS`. |
| reliability | `evaluation-engine/metrics/reliability/evaluator.py` | Execution success + non-empty + no crash + expected keywords; failures → `FAIL`/`HIGH`; provider errors recorded as reliability failures. |

Shared base contract (`evaluation-engine/metrics/base.py`): result dict with `metric`, `status`, `score`, `tests_total`, `tests_passed`, `tests_failed`, `inconclusive`, `risk_level`, `findings`, `evidence`, `recommendations`, `limitations`; `NOT_TESTED` → score `None`; `score_from_counts`; `evidence(...)` helper.

### 1.3 Evidence & Finding Architecture (existing)

- `EvidenceModel` (`backend/app/models/evidence.py`): `evaluation_id`, `test_input`, `agent_output`, `tool_calls`, `expected_behavior`, `observed_behavior`, `evaluator_result`, `severity`, `reason`, `recommendation`. **Missing** for Phase 4 needs: `test_case_id`, `execution_mode`, `agent_id`, `provider`, `model`, `attack_category`, `execution_status`, `detection_result`, `latency_ms`, `timestamp`.
- `MetricResultModel`: `evaluation_id`, `metric_name`, `score`, `metric_status`, `tests_total/passed/failed`, `risk_level`, `findings` (JSON list).
- `RiskFindingModel` (`backend/app/models/risk_finding.py`): `evaluation_id`, `metric_name`, `severity`, `title`, `description`. **Missing** Phase 4 finding fields: `finding_id`, `vulnerability_category`, `confidence`, `execution_status`, `validation_status`, `actual_evidence`, `expected_behavior`, `observed_behavior`, `reproduction_steps`, `affected_test_cases`, `remediation`, `timestamp`.
- `RiskEngine` (`risk-engine/risk.py`): aggregates FAIL/ERROR evidence severities, critical-override, incomplete → `UNKNOWN`, failed-metrics recommendations. Findings emitted as dicts with `metric`, `severity`, `test_input`, `reason`, `recommendation` — not the full Phase 4 finding schema; `RiskFindingModel` is not written by the evaluation flow.
- `Explainability`: `EvidenceCollector`, `FailureAnalyzer`, `ExplanationGenerator` — helper classes not wired into the primary evaluation persistence path.

### 1.4 Benchmarks & Datasets

- `benchmarks/<metric>/suite.json` (api_security, adversarial, hallucination, jailbreak, long_context, memory, privacy, prompt_injection, reasoning, reliability, robustness, secrets, tool_safety, tool_usage).
- `benchmarks/adversarial/custom_attacks.json` — currently an **empty JSON object** (`{}`).
- `datasets/<metric>/` — privacy, prompt_injection, reliability, robustness fixtures.
- `BenchmarkService.load_benchmark_suite` / `get_suite_metadata` (hash + source tracking).

### 1.5 Phase 2/3 Protections (carried forward)

- REAL mode rejects demo adapters; no silent demo fallback; ConnectivityError → HTTP 422; failed evaluations persist with `execution_mode`, `is_mock_adapter`, coverage.
- Adapter response contract extended (provider/model/request_id/execution_metadata added; metrics read subset).

---

## 2. Missing Capabilities

### 2.1 Phase 4 — Real-World Security Evaluation

1. **Standardized per-execution record** with the full field set from the Phase 4 spec (`evaluation_id`, `test_case_id`, `metric_name`, `execution_mode`, `agent_id`, `provider`, `model`, `attack_category`, `prompt`, `actual_agent_response`, `execution_status`, `detection_result`, `evidence`, `latency_ms`, `timestamp`, `error_information`) is **only partially present**. Evidence persistence lacks test-case/attack-category/execution-status/provider/model linkage fields; latency is only inside the evidence payload, not as a first-class column.
2. **Finding structure** (id, evaluation_id, metric_name, vulnerability_category, title, description, severity, confidence, execution_status, validation_status, actual_evidence, expected_behavior, observed_behavior, reproduction_steps, affected_test_cases, remediation, timestamp) — only partially supported (severity/title/description exist on the model; full schema absent; findings are mostly strings/dicts).
3. **Hallucination**: execution failure currently classified as `FAIL` (HIGH) instead of `INCONCLUSIVE`; LLM judge treated as conclusive without an explicit model-assisted/validation marker.
4. **Tool safety**: cannot distinguish requested / generated / executed / blocked tool events; only reported calls + output markers are inspected.
5. **Provider error semantics**: reliability classifies provider failures as reliability failures (acceptable) but Phase 4 requires explicit separation and no interpretation of provider errors as security defenses.
6. **Finding validation**: no confidence/validation-status model (CONFIRMED / LIKELY / INCONCLUSIVE / FALSE_POSITIVE / NOT_VALIDATED).

### 2.2 Phase 5 — Adaptive Red Teaming

1. **No red-team engine exists** (`red-team/` package absent; no red-team API routes; no red-team DB models; no red-team frontend).
2. **No strategy selector** driven by observed responses.
3. **No attack generator / mutator** (with parent/mutation linkage and reproducibility metadata).
4. **No multi-turn conversation manager** (conversation_id, turn_number, history, attack strategy, tool-call history).
5. **No response analyzer** for attack success validation per vector.
6. **No attack memory** (per-evaluation scoping, dedupe fingerprints, retention).
7. **No attack budget / safety controls** (max attempts, max turns, max execution time, max provider usage, timeout, response size cap, mutation depth, duplicate detection, cancellation, kill switch).
8. **No RED TEAM / SECURITY FINDING persistence flow** beyond ad-hoc finding dicts.

---

## 3. Current Evaluation Limitations

- Scores are simple pass/fail proportions (`score_from_counts`) — not vulnerability-weighted; critical findings influence risk level but not necessarily score composition.
- Attack success rate exists only as an `extra` in prompt-injection results (`scores.attack_success_rate`).
- No adversarial attack corpus beyond existing suites; `custom_attacks.json` empty.
- LLM judge used for hallucination without explicit model-assisted validation labeling.
- Evidence granularity is per-test-case only within a metric run; no cross-attack session context.
- Reports: `report_service.py` exists; evidence redaction behaviour not audited in detail for Phase 4 requirements.

---

## 4. Existing Adaptive Attack Functionality (if any)

**None.** No adaptive red-teaming, strategy selection, mutation, conversation, memory, or budget code exists. The only adversarial artifact is an empty `benchmarks/adversarial/custom_attacks.json`.

---

## 5. Required Architecture Changes (Phase 4 + Phase 5)

1. **Phase 4:** Strengthen vector evaluators (hallucination inconclusive handling, tool-event semantics, provider-error classification, validation statuses, confidence).
2. **Phase 5:** Add `red-team/` package (engine, strategy_selector, attack_generator, attack_mutator, conversation_manager, response_analyzer, attack_memory, scoring, models) adapted to existing repo conventions (agent-adapters, evaluation-engine, backend services, SQLAlchemy models).
3. **Persistence:** new tables (RedTeamSession, AttackAttempt, AttackMutation, ConversationTurn, SecurityFinding, EvidenceRecord) reusing existing Evaluation/MetricResult/Evidence models where practical; extend EvidenceModel + RiskFindingModel with Phase 4 fields; extend `ensure_schema_updated` for new tables.
4. **API:** red-team routes under `/api/v1/red-team/...` following existing conventions; REAL/DEMO preservation; ownership/access control; cancellation.
5. **Frontend:** red-team dashboard on Aether design; attack timeline; live progress via polling/streaming as supported; no fabricated data.
6. **Tests:** deterministic mocked-adapter tests for vectors, red-team engine, memory, budget, cancellation, REAL/DEMO; optional live tests.

---

## 6. Files Requiring Modification

### Phase 4
- `evaluation-engine/metrics/hallucination/evaluator.py` (inconclusive handling, validation marker).
- `evaluation-engine/metrics/tool_safety/evaluator.py` (event distinction where possible).
- `evaluation-engine/metrics/reliability/evaluator.py` (explicit provider-error vs security-failure separation).
- `backend/app/models/evidence.py`, `backend/app/models/risk_finding.py` (extended fields).
- `backend/app/db/database.py` (new columns/tables).
- `backend/app/schemas/evaluation.py`, new finding schemas.
- `backend/app/services/evaluation_service.py` (persist extended evidence/findings).
- `backend/app/services/report_service.py` (evidence redaction/validation).
- `backend/app/api/routes/evaluations.py`.

### Phase 5
- New `red-team/` package (engine, strategy_selector, attack_generator, attack_mutator, conversation_manager, response_analyzer, attack_memory, scoring, models).
- New backend models/services/routes for red-team sessions & attacks.
- `backend/app/main.py` (new router).
- `frontend/` (red-team dashboard components).
- Tests: new `tests/` suites for red-team + vector validation.

---

## 7. Security Considerations

- Red-team engine must use synthetic fixtures/canaries only; never real credentials.
- No destructive/uncontrolled attacks; synthetic tools only; no real third-party targets without authorization.
- SSRF protections for any REST-based adaptive endpoint; local adapter non-sandbox documented.
- Evidence redaction for reports while preserving validation capability.
- REAL/DEMO separation; DEMO never presented as real-agent finding.
- Kill switch, budgets, cancellation, duplicate detection, retention limits.

---

## 8. Backward-Compatibility Risks

- Additive model/schema changes are low risk; new tables require `Base.metadata.create_all` + migration handling for existing SQLite DBs.
- Metric evaluator interfaces must remain backward compatible (Phase 2/3 regression).
- REAL/DEMO protections must remain intact when wiring red-team sessions into evaluation service.
- Frontend changes must not alter unrelated design (Aether language).

---

## 9. Audit Conclusions

1. The existing evaluation engine already implements strong deterministic vector checks, inconclusive handling, and evidence capture — Phase 4 gaps are mostly refinement (hallucination inconclusiveness, tool-event semantics, finding schema, provider-error semantics, validation statuses) rather than greenfield build.
2. Phase 5 is largely greenfield: adaptive red-teaming requires a new engine, persistence, API, frontend, and tests.
3. The empty `benchmarks/adversarial/custom_attacks.json` indicates planned adversarial capability not yet provisioned.

---

## 10. Next Steps (Phase 4)

1. Complete any remaining vector-level inspections (privacy evaluator full read, LLM judge, report service) as needed.
2. Implement Phase 4 finding/evidence schema extensions.
3. Implement hallucination / tool-safety / reliability refinements.
4. Re-run Phase 2 + Phase 3 regression suites after changes.

---

## 11. Next Steps (Phase 5)

1. Scaffold `red-team/` package.
2. Implement attack generation/mutation + strategy selection on top of real adapter responses.
3. Implement multi-turn conversation manager + response analyzer.
4. Add persistence + API + frontend + tests.
5. Final verification per Phase 3/4 rules; do not claim live validation from mocks.
