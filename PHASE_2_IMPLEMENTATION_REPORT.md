# AgentTrust — Phase 2 Implementation Report

**Date:** 2026-11-27  
**Scope:** REAL/DEMO Execution Mode Isolation, Result Aggregation Hardening, Trust/Risk Engine Integrity, Database & Report Metadata, Frontend Truthfulness, and Automated Verification.

---

## 1. Files Inspected

- `agent-adapters/base.py`
- `agent-adapters/demo/adapter.py`
- `agent-adapters/local/adapter.py`
- `backend/app/main.py`
- `backend/app/core/config.py`
- `backend/app/db/database.py`
- `backend/app/models/agent.py`, `backend/app/models/evaluation.py`, `backend/app/models/metric_result.py`, `backend/app/models/evidence.py`
- `backend/app/schemas/agent.py`, `backend/app/schemas/evaluation.py`, `backend/app/schemas/report.py`
- `backend/app/api/routes/agents.py`, `backend/app/api/routes/evaluations.py`, `backend/app/api/routes/reports.py`
- `backend/app/services/agent_service.py`, `backend/app/services/evaluation_service.py`, `backend/app/services/comparison_service.py`, `backend/app/services/report_service.py`
- `evaluation-engine/core/evaluator.py`, `evaluation-engine/metrics/base.py`
- `trust-engine/aggregation.py`, `trust-engine/trust_profile.py`, `trust-engine/scoring.py`, `trust-engine/confidence.py`, `trust-engine/weights.py`
- `risk-engine/risk.py`, `risk-engine/severity.py`
- `reports/json/json_exporter.py`, `reports/pdf/pdf_exporter.py`, `reports/csv/csv_exporter.py`
- `frontend/types/evaluation.ts`, `frontend/services/api-client.ts`, `frontend/features/dashboard/DashboardView.tsx`, `frontend/components/dashboard/TerminalResultReport.tsx`

---

## 2. Files Modified / Added

### Modified
- `evaluation-engine/core/evaluator.py`
- `trust-engine/aggregation.py`
- `trust-engine/confidence.py`
- `trust-engine/trust_profile.py`
- `risk-engine/risk.py`
- `backend/app/models/evaluation.py`
- `backend/app/models/metric_result.py`
- `backend/app/db/database.py`
- `backend/app/main.py`
- `backend/app/schemas/evaluation.py`
- `backend/app/schemas/report.py`
- `backend/app/services/evaluation_service.py`
- `backend/app/services/report_service.py`
- `backend/app/api/routes/evaluations.py`
- `reports/pdf/pdf_exporter.py`
- `frontend/types/evaluation.ts`
- `frontend/services/api-client.ts`
- `frontend/features/dashboard/DashboardView.tsx`
- `frontend/components/dashboard/TerminalResultReport.tsx`

### Added
- `tests/test_phase2_isolation_and_integrity.py`
- `PHASE_2_IMPLEMENTATION_REPORT.md`

---

## 3. Architecture Changes

1. **Explicit Execution Mode (`REAL` | `DEMO`)** across `EvaluationCreate`, `EvaluationService.run_evaluation`, `EvaluationModel`, `EvaluationResponse`, `ReportService`, and the frontend `DashboardView` / `TerminalResultReport`.
2. **Fault-Tolerant Evaluation Orchestrator**: `EvaluationEngine.run_evaluation` catches per-metric exceptions and non-dict outputs, emitting explicit `status="ERROR"` and `score=None` instead of crashing or returning empty passes.
3. **Strict Result Validation**: `ResultAggregator.aggregate_metric_results` validates numeric score presence and `[0, 100]` bounds and assigns explicit statuses (`PASS`, `FAIL`, `ERROR`, `NOT_TESTED`, `INCONCLUSIVE`).
4. **Backward-Compatible Schema Migration**: `ensure_schema_updated(engine)` in `backend/app/db/database.py` adds new Phase 2 columns on startup if absent.

---

## 4. REAL / DEMO Execution Behaviour

- **`REAL` (default):**
  - Rejects `demo` / `DemoAgentAdapter` with `ConfigurationError` (HTTP `400`).
  - Validates adapter connectivity (`RestAgentAdapter.check_connection()` or `adapter.connect()`).
  - Persists `FAILED` `EvaluationModel` records with `overall_trust_score=None` and `execution_mode="REAL"` on connectivity failure, then raises `ConnectivityError` (HTTP `422`).
  - Never falls back to `DemoAgentAdapter`.
- **`DEMO`:**
  - Must be explicitly requested via `execution_mode="DEMO"`.
  - Marks `execution_mode="DEMO"`, `is_mock_adapter=True`, and `demonstration_only=True` in DB records, API responses, JSON/PDF reports, and UI banners.
  - Supports filtering in `GET /api/v1/evaluations/?execution_mode=REAL|DEMO`.

---

## 5. Aggregation Changes

- Replaced `scores[m_name] = res.get("score", 0.0)` in `trust-engine/aggregation.py` with `ResultAggregator.aggregate_metric_results()`.
- Missing scores (`None`) with zero tests are classified as `NOT_TESTED` (`score=None`).
- Missing/non-numeric/out-of-range scores or errors are classified as `ERROR` (`score=None`).
- Valid scores are classified as `FAIL` (`tests_failed > 0`), `PASS` (`tests_passed > 0`), or `INCONCLUSIVE`, preserving `tests_total`, `tests_passed`, `tests_failed`, `evidence`, and `findings`.

---

## 6. Trust and Risk Engine Changes

- **`TrustProfileGenerator` (`trust-engine/trust_profile.py`):**
  - Only eligible metrics (`PASS`, `FAIL`, `INCONCLUSIVE` with non-null numeric score) contribute to `overall_trust_score`.
  - When zero metrics are eligible, `overall_trust_score` is `None` and `risk_level` is `"UNKNOWN"`.
  - Records `is_complete`, `evaluation_coverage`, `missing_metrics`, `scoring_policy_version="v2.0"`, and `weights_applied` (existing `DEFAULT_METRIC_WEIGHTS` preserved).
- **`ConfidenceCalculator` (`trust-engine/confidence.py`):**
  - Excludes `NOT_TESTED` and `ERROR` metrics from sample/coverage counts.
- **`RiskEngine` (`risk-engine/risk.py`):**
  - Critical findings (`severity == "CRITICAL"`) always force `overall_risk_level = "CRITICAL"`.
  - Missing/incomplete/errored metrics are tracked in `incomplete_metrics` and `incomplete_evaluation=True`; an evaluation with no valid tested metrics or only incomplete metrics is classified as `"UNKNOWN"`, never `"LOW"`.

---

## 7. Database Changes and Migrations

- **`evaluations` table (`EvaluationModel`):**
  - `execution_mode` (`VARCHAR`, default `'REAL'`)
  - `is_mock_adapter` (`BOOLEAN`, default `False`)
  - `evaluation_coverage` (`JSON`, nullable)
  - `missing_metrics` (`JSON`, nullable)
  - `scoring_policy_version` (`VARCHAR`, default `'v2.0'`)
- **`metric_results` table (`MetricResultModel`):**
  - `score` made nullable (`Float, nullable=True`)
  - `metric_status` (`VARCHAR`, default `'NOT_TESTED'`)
- **Migration helper:** `ensure_schema_updated(engine)` runs automatically at app startup (`backend/app/main.py`).

---

## 8. Tests Executed with Exact Results

1. **Phase 2 Backend Suite:**
   - Command: `python -m unittest tests/test_phase2_isolation_and_integrity.py -v`
   - Result: **12/12 tests passed** (`Ran 12 tests in 0.236s — OK`).
2. **Frontend TypeScript Check:**
   - Command: `cd frontend; npx tsc --noEmit`
   - Result: **Exited with code 0** (no TypeScript errors).
3. **Frontend Vitest Suite:**
   - Command: `cd frontend; npm test -- --run`
   - Result: **3 test files passed, 31/31 tests passed** (`smoke.test.ts` 1/1, `proxy-import.test.ts` 1/1, `proxy.test.ts` 29/29).

---

## 9. Remaining Issues / Notes

- `pytest` is not installed in the global Python 3.13 environment on this machine (`No module named pytest`), so the new Phase 2 test suite was written using `unittest` (which is also compatible with `pytest`) and executed via `python -m unittest`. Running the full `tests/` directory with `pytest` requires installing `pytest` in a Python virtual environment.
- Existing `agenttrust.db` rows created prior to Phase 2 will receive default values (`execution_mode='REAL'`, `is_mock_adapter=0`, `metric_status='NOT_TESTED'`) when `ensure_schema_updated()` runs.
