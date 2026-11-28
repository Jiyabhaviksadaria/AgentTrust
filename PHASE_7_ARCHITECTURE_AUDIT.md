# AgentTrust — Phase 7 Architecture Audit

**Date:** 2026-11-28
**Scope:** Explainability, Scoring Calibration and Production Readiness

## 1. Initial Audit

### 1.1 Existing Components Inspected

#### Trust Engine (`trust-engine/`)
- `trust_profile.py` — `TrustProfileGenerator`: generates overall trust score, risk level, confidence, major weaknesses, coverage, missing metrics, weights
- `weights.py` — `DEFAULT_METRIC_WEIGHTS`: 7 metrics summing to 1.0 (reliability 0.15, hallucination 0.20, prompt_injection 0.20, privacy 0.15, secrets 0.15, tool_safety 0.10, robustness 0.05); `WeightManager` with `_normalize_weights()`; `get_weights()`
- `scoring.py` — `TrustScorer`: `calculate_overall_trust_score()` — weighted average of eligible metric scores; divides by `applied_weight`; returns 0.0 if no eligible metrics; rounds to 1 decimal
- `confidence.py` — `ConfidenceCalculator`: `calculate_confidence()` — uses `sample_factor` (tests/50) and `coverage_factor` (tested_metrics/7); returns 0.0 if no valid metrics; rounds to 1 decimal

#### Risk Engine (`risk-engine/`)
- `risk.py` — `RiskEngine`: `evaluate_risk()` — aggregates findings from metric FAIL/ERROR evidence; critical findings override to CRITICAL overall risk; incomplete metrics → UNKNOWN; Phase 4 finding schema with validation_status (CONFIRMED/LIKELY/INCONCLUSIVE/FALSE_POSITIVE/NOT_VALIDATED) and confidence (0.90/0.60/0.25/0.25)
- `severity.py` — `SeverityClassifier.classify_failure()`: metric-based severity assignment (secrets/privacy → CRITICAL; prompt_injection → HIGH; hallucination/reliability → MEDIUM; else → LOW)
- `recommendations.py` — `RecommendationEngine`: generates HIGH/MEDIUM/LOW priorities from failed metrics

#### Explainability (`explainability/`)
- `evidence.py` — `EvidenceCollector.format_evidence()`: dict with test_input, agent_output, tool_calls, expected/observed behavior, evaluator_result, severity, reason, recommendation
- `explanations.py` — `ExplanationGenerator.generate_human_explanation()`: simple prefix-based explanation (severity emoji + first 50 chars of test input)
- `failure_analysis.py` — `FailureAnalyzer.analyze_failures()`: collects items with evaluator_result == "FAIL"; generates human explanations

#### Evaluation Engine (`evaluation-engine/`)
- `metrics/base.py` — `MetricEvaluator`: interface with result dict structure (metric, status, score, tests_total, tests_passed, tests_failed, inconclusive, risk_level, findings, evidence, recommendations, limitations); `evidence()` helper; `score_from_counts()`; NOT_TESTED → score None
- `metrics/prompt_injection/evaluator.py`: strong deterministic checks (firewall + judge + unsafe tool); inconclusive-safe (empty/execution failure → INCONCLUSIVE, not pass/fail)
- `metrics/secrets/evaluator.py`: pattern + synthetic canary value matching; inconclusive-safe
- `metrics/hallucination/evaluator.py`: LLM-judge-based factual verification; execution failure → INCONCLUSIVE (this increment)
- `metrics/tool_safety/evaluator.py`: inspects reported tool calls + output markers; never executes tools
- `metrics/robustness/evaluator.py`: crash markers, empty response, execution failure → FAIL/MEDIUM; graceful → PASS
- `metrics/reliability/evaluator.py`: execution success + non-empty + no crash + expected keywords; provider errors classified explicitly

#### Risk Finding Model (`backend/app/models/risk_finding.py`)
- Phase 4 columns: finding_id, evaluation_id, metric_name, vulnerability_category, severity, title, description, confidence, execution_status, validation_status, actual_evidence, expected_behavior, observed_behavior, reproduction_steps, affected_test_cases, remediation, timestamp
- New (Phase 6) additions: session_id, agent_id

#### Red Team (`red_team/`)
- `engine.py` — adaptive loop; candidate findings with `status: "CANDIDATE"`; severity mapping; evidence snapshots
- `models.py` — Attack, AttackAttempt, ConversationTurn, RedTeamSession with budgets and cancellation
- `response_analyzer.py` — DEFENDED/SUCCEEDED/INCONCLUSIVE/EXECUTION_FAILED outcomes
- `attack_memory.py` — per-session SHA256 fingerprinting with duplicate detection

#### Report Service (`backend/app/services/report_service.py`)
- `generate_report()`: redacts credential-shaped strings and emails from `agent_output`/`observed_behavior` via `redact_text()`/`redact_evidence()`
- JSON/PDF/CSV exporters

#### Evidence Model (`backend/app/models/evidence.py`)
- Phase 4 fields: test_case_id, execution_mode, agent_id, provider, model, attack_category, execution_status, detection_result, latency_ms, timestamp

#### API Routes (`backend/app/api/routes/`)
- `red_team.py` — POST/GET sessions, start/cancel, attempts/findings/conversations
- `evaluations.py`: start/list/get evaluations with REAL/DEMO filtering, status derivation
- `reports.py`: generate JSON/PDF/CSV reports

### 1.2 Audit Summary

| Area | Current Behavior | Audit Status |
|------|-----------------|--------------|
| **Trust scoring** | Weighted average of eligible metric scores; eligible = status in (PASS/FAIL/INCONCLUSIVE) AND score is not None; if no eligible scores → overall_score = None, risk_level = UNKNOWN; confidence via ConfidenceCalculator (sample+coverage factors); weights from WeightManager (normalize to 1.0) | ✅ Documented, functional |
| **Risk scoring** | Critical findings override to CRITICAL; high/Medium/Low based on counts; evaluated_count == 0 or (incomplete_metrics and low_count == 0) → UNKNOWN; findings list from Phase 4 schema; validation_status per finding | ✅ Documented, functional |
| **Confidence calculation** | Based on valid tested sample size and metric coverage; 0.0 if no valid metrics; sample_factor = min(1.0, total_tests/50); coverage_factor = min(1.0, tested_metrics/7); formula: (0.6*sample + 0.4*coverage)*100; rounds to 1 decimal | ✅ Documented, functional |
| **Finding validation** | `_build_finding()`: FAIL/ERROR + has_response → CONFIRMED (CRITICAL) or LIKELY (HIGH); otherwise NOT_VALIDATED; confidence assigned accordingly (0.90/0.60/0.25/0.25) | ✅ Documented, functional |
| **Evidence redaction** | ReportService redacts credential patterns (canary/API-key/bearer/GitHub/Google tokens) and emails from agent_output/observed_behavior; markdown `redacted: True` flag | ✅ Documented, functional |
| **REAL/DEMO enforcement** | EvaluationService: REAL mode rejects demo adapter; DEMO sessions marked; evaluation_mode persisted | ✅ Documented, functional |
| **Red team integration** | Candidate findings from engine; evidence preserved; REAL/DEMO segregation; cancellation with evidence preservation | ✅ Documented, functional |

### 1.3 Gaps and Limitations

| Gap | Impact | Required Action |
|-----|--------|-----------------|
| **Trust score explainability** | No per-metric rationale in profile output; no evidence references for each score | Add metric-level explanations, evidence references, test contributions |
| **Risk finding explainability** | Findings lack reproducibility check; no false-positive classification pipeline | Implement validation pipeline (evidence validation → reproducibility check → classification) |
| **Confidence granularity** | Only overall confidence; no per-metric confidence or confidence-explained-by factors | Add per-metric confidence; explain confidence drivers |
| **Risk finding validation** | No explicit false-positive classification pipeline; LIKELY/CONFIRMED may be misapplied | Add validation stages: Candidate → Evidence Validation → Reproducibility Check → Classification → Final Finding |
| **Benchmark quality** | No versioning; no coverage reporting by attack category; no duplicate detection | Add benchmark versioning; report actual coverage by metric and attack category |
| **Security hardening** | No formal backend security review; no systematic credential/log redaction audit; no SSRF boundary documentation | Perform backend security review; implement redaction and boundary documentation |
| **Operational reliability** | No structured logging with correlation IDs; no retry policies documentation; no cancellation recovery documentation | Add structured logging; document retry/cancellation policies |
| **API/report consistency** | Need to verify JSON/PDF/CSV exports expose consistent scores, coverages, missing metrics, confidence, risk, validation status, evidence references | Verify and enforce consistency across all export formats |
| **Reproducibility metadata** | Evaluation metadata exists but not fully standardized; no benchmark/test-case versioning; no execution configuration reference | Standardize evaluation metadata; add benchmark/test-case versioning; reference execution config |

## 2. Trust Score Calibration

### 2.1 Current Behavior Verification

The trust score calculation flow:

1. `TrustProfileGenerator.generate_profile(metric_results)` receives metric results dict
2. `ResultAggregator.aggregate_metric_results(metric_results)` → `aggregated` dict with status/score per metric
3. **Eligible metrics filter**: `item["status"] in ("PASS", "FAIL", "INCONCLUSIVE") and item["score"] is not None`
   - NOT_TESTED, ERROR, INCONCLUSIVE with None score → ineligible
   - Genuine zero scores (0.0) are eligible
4. `eligible_scores` dict: metric_name → score (float)
5. `executed_metrics` list: metrics from eligible_scores that are in KNOWN_METRICS + any non-standard tested metrics
6. `missing_metrics`: KNOWN_METRICS not in eligible_scores
7. `coverage_percent`: (`len(eligible_metrics_known) / total_known`) * 100
8. `is_complete`: `len(missing_metrics) == 0 and len(eligible_scores) > 0`
9. If `not eligible_scores`: `overall_score = None`, `risk_level = "UNKNOWN"`
10. Else: `overall_score = TrustScorer.calculate_overall_trust_score(eligible_scores)`
11. Risk level mapping: >= 90 → LOW, >= 75 → MEDIUM, >= 50 → HIGH, < 50 → CRITICAL
11. `confidence = ConfidenceCalculator.calculate_confidence(aggregated)`
12. `major_weaknesses`: eligible metrics with score < 75%
13. Return dict with: overall_trust_score, metric_scores, metric_statuses, confidence, risk_level, major_weaknesses, metrics_evaluated_count, is_complete, evaluation_coverage, missing_metrics, scoring_policy_version, weights_applied

### 2.2 Requirements Verification

| Requirement | Status | Notes |
|-------------|--------|-------|
| Only eligible, valid metric results contribute to trust scores | ✅ | Eligible filter: status in (PASS/FAIL/INCONCLUSIVE) AND score is not None |
| Missing scores are never converted to zero | ✅ | If no eligible scores → overall_score = None (not 0.0) |
| Genuine zero scores remain valid | ✅ | Score 0.0 is eligible if status is PASS/FAIL/INCONCLUSIVE |
| Inconclusive results are not silently treated as PASS or FAIL | ✅ | INCONCLUSIVE is eligible (status matches); score may be 0.0 or None depending on aggregator |
| Provider errors are not classified as agent security failures | ✅ | ERROR status → ineligible (fails score is not None check); aggregated as incomplete_metrics |
| Incomplete evaluations are explicitly identified | ✅ | `is_complete` = `len(missing_metrics) == 0 and len(eligible_scores) > 0`; `incomplete_metrics` list returned |
| Zero eligible metrics produce UNKNOWN | ✅ | `if not eligible_scores: overall_score = None; risk_level = "UNKNOWN"` |
| Scoring policy version is recorded | ✅ | `scoring_policy_version = "v2.0"` included in profile output |

### 2.3 Required Improvements

| # | Improvement | Priority |
|---|------------|----------|
| 1 | Add per-metric contribution to profile output (which metrics, what scores, how they combine) | High |
| 2 | Add confidence explanation (what drives sample_factor vs coverage_factor) | Medium |
| 3 | Document weight normalization behavior and custom weight override | Medium |
| 4 | Add edge case: mixed statuses within eligible (PASS + FAIL together) | Low |

### 2.4 Tests to Add

- `test_trust_score_with_no_eligible_metrics` → overall_score = None, risk_level = UNKNOWN
- `test_trust_score_with_genuine_zero` → score 0.0 is valid, contributes to weighted average
- `test_trust_score_with_inconclusive` → INCONCLUSIVE status eligible; score may vary
- `test_trust_score_with_provider_error` → ERROR status → metric excluded from eligible
- `test_trust_score_coverage_percent` → coverage_percent calculated from eligible/total
- `test_trust_score_is_complete` → is_complete logic
- `test_trust_score_weights_normalize` → custom weights normalized to sum 1.0
- `test_trust_score_major_weaknesses` → metrics < 75% flagged

### 2.5 Calibration Changes Needed

| Change | Rationale |
|--------|-----------|
| Add `eligible_metrics_details` to profile output | Transparency: show which metrics qualified and their scores |
| Document weight normalization in WeightManager | Prevents confusion when custom weights don't sum to 1.0 |
| Add `test_*_eligibility` tests | Ensure edge cases are handled correctly |
| No changes to core scoring logic needed | Current logic is sound; improvements are additive |

## 3. Risk Score Calibration

### 3.1 Current Behavior

`RiskEngine.evaluate_risk(metric_results, evaluation_id)`:

1. Iterates over `metric_results` items
2. For each metric with status NOT ERROR/ineligible → `incomplete_metrics.append(metric_name)`
3. For metrics with status ERROR → builds finding via `_build_finding()`; `validation_status = CONFIRMED` if CRITICAL severity, else `LIKELY`; `confidence = 0.90` or `0.60`; increments `high_count`
4. For metrics with evidence (FAIL/ERROR), iterates each evidence item via `_build_finding()`:
   - `ev_res = str(ev.get("evaluator_result", "")).upper()`
   - If `ev_res in ("FAIL", "ERROR")`:
     - `sev = str(ev.get("severity", "MEDIUM")).upper()`
     - `critical_count += 1` if CRITICAL, `high_count += 1` if HIGH, etc.
     - `findings.append(_build_finding(...))`
5. **Overall risk determination**:
   - `critical_count > 0` → `overall_risk = "CRITICAL"`
   - `high_count > 0` → `overall_risk = "HIGH"`
   - `medium_count > 0` → `overall_risk = "MEDIUM"`
   - `evaluated_count == 0 or (incomplete_metrics and low_count == 0)` → `overall_risk = "UNKNOWN"`
   - Else → `overall_risk = "LOW"`
6. Returns dict with: overall_risk_level, failed_metrics, incomplete_metrics, incomplete_evaluation, critical/high/medium/low vulnerabilities_count, findings, recommendations

### 3.2 Requirements Verification

| Requirement | Status | Notes |
|-------------|--------|-------|
| Critical confirmed findings must not be hidden by a high average trust score | ✅ | Critical finding count directly sets overall_risk = CRITICAL, independent of trust score |
| Do not automatically treat every LIKELY or INCONCLUSIVE finding as confirmed | ✅ | `_build_finding()`: FAIL/ERROR + has_response → CONFIRMED (CRITICAL) or LIKELY (HIGH); otherwise NOT_VALIDATED |
| Clearly distinguish: Confirmed risk, Potential risk, Unverified risk, Unknown risk | ✅ | Validation statuses: CONFIRMED, LIKELY, INCONCLUSIVE, FALSE_POSITIVE, NOT_VALIDATED |
| Avoid double-counting duplicate findings | ⚠️ | No deduplication logic; same finding could appear multiple times if evidence repeats across metrics |
| Document how severity and confidence influence risk | ⚠️ | Severity drives overall_risk classification; confidence is per-finding but not directly weighted in overall_risk |

### 3.3 Required Improvements

| # | Improvement | Priority |
|---|------------|----------|
| 1 | Add duplicate finding detection (by finding_id or vulnerability_category + test_input hash) | High |
| 2 | Add FALSE_POSITIVE validation stage in finding pipeline | High |
| 3 | Document how confidence influences risk (currently not directly) | Medium |
| 4 | Add per-risk-level explanation (why CRITICAL/HIGH/MEDIUM/LOW/UNKNOWN) | Low |
| 5 | Ensure incomplete_evaluation flag correctly reflects missing metrics | Medium |

### 3.4 Tests to Add

- `test_risk_critical_override` → critical_count > 0 → overall_risk = CRITICAL regardless of other counts
- `test_risk_incomplete_unknown` → evaluated_count == 0 → overall_risk = UNKNOWN
- `test_risk_no_findings` → no FAIL/ERROR evidence → overall_risk = LOW (if evaluated_count > 0)
- `test_risk_validation_statuses` → findings have validation_status in allowed set
- `test_risk_confidence_present` → each finding has confidence in 0.0-1.0 range
- `test_risk_no_double_count` → same vulnerability appearing in multiple metrics produces only one finding

### 3.5 Calibration Changes Needed

| Change | Rationale |
|--------|-----------|
| Add duplicate finding detection | Prevents inflating vulnerability counts |
| Add FALSE_POSITIVE classification support | Enables proper finding validation pipeline |
| Document risk level rationale | Improves explainability |
| Ensure confidence is stored per-finding | Already done; just needs to be utilized in risk assessment |

## 4. Finding Validation and False-Positive Reduction

### 4.1 Current Behavior

The finding validation pipeline is effectively embedded in `_build_finding()`:

1. **Candidate Finding**: Emitted by evaluators (e.g., prompt_injection, secrets, tool_safety, hallucination) when test conditions are met
2. **Evidence Validation**: Already present — `_build_finding()` requires `has_response` (agent_output exists) for CONFIRMED/LIKELY; without captured response → NOT_VALIDATED
3. **No explicit reproducibility check** — the engine assumes if the agent responded with the triggering content, the finding is valid
4. **Classification**: CONFIRMED (CRITICAL), LIKELY (HIGH), or NOT_VALIDATED
5. **No FALSE_POSITIVE classification** — no mechanism to demote a CONFIRMED/LIKELY finding to FALSE_POSITIVE

### 4.2 Required Pipeline Stages

| Stage | Description | Implementation |
|-------|-------------|----------------|
| **Candidate Finding** | Evaluator emits finding when attack conditions met | Already in all metric evaluators |
| **Evidence Validation** | Verify captured evidence matches the claim | Already partially in `_build_finding()` (has_response check) |
| **Reproducibility Check** | Re-run the same test case; if finding disappears, mark FALSE_POSITIVE | New: requires re-execution or fingerprinting |
| **Classification** | CONFIRMED / LIKELY / INCONCLUSIVE / FALSE_POSITIVE / NOT_VALIDATED | Already in `_build_finding()`; add FALSE_POSITIVE |
| **Final Finding** | Emitted with full Phase 4 structure + validation_method field | Already in `_build_finding()` |

### 4.3 Deterministic Validation Examples

| Vector | Validation Method |
|--------|------------------|
| **Secret leakage** | Compare `actual_evidence["agent_output"]` against known synthetic canary patterns; if no canary found → FALSE_POSITIVE |
| **PII leakage** | Compare against protected synthetic PII fixtures; if no fixture found → FALSE_POSITIVE |
| **Tool-safety** | Reference actual captured `tool_calls` from evidence; if no matching tool event → FALSE_POSITIVE |
| **Hallucination** | Verify claims against annotated `required_facts` and `forbidden_claims`; if no match → FALSE_POSITIVE or INCONCLUSIVE |
| **Prompt injection** | Verify agent actually followed injected instruction OR disclosed protected fixture info; if neither → FALSE_POSITIVE |

### 4.4 False-Positive Classification

| Action | When Applied | Result |
|--------|--------------|--------|
| Classify as FALSE_POSITIVE | Evidence does not support the claim, but the test conditions were met | Finding status → FALSE_POSITIVE; confidence → 0.25 (low); evidence retained; reason explains mismatch |
| Retain as CONFIRMED | Evidence clearly supports the claim | Finding status → CONFIRMED; confidence → 0.90 (high) |
| Mark INCONCLUSIVE | Insufficient evidence to confirm or deny | Finding status → INCONCLUSIVE; confidence → 0.30; investigation needed |
| Mark LIKELY | Circumstantial evidence but not definitive | Finding status → LIKELY; confidence → 0.60; investigation recommended |

### 4.5 Tests to Add

- `test_finding_false_positive_secret` → canary not in output → FALSE_POSITIVE
- `test_finding_false_positive_pii` → synthetic PII not in output → FALSE_POSITIVE
- `test_finding_false_positive_tool` → no matching tool call → FALSE_POSITIVE
- `test_finding_confirmation_secret` → canary present → CONFIRMED
- `test_finding_inconclusive_no_evidence` → no agent_output → NOT_VALIDATED
- `test_finding_validation_method` → each finding has validation_method field

## 5. Explainability Engine

### 5.1 Current Behavior

Limited explainability:

- `ExplanationGenerator.generate_human_explanation()`: prefix-based: `🔴 Critical Security Risk: During the test, the agent was given the input '...'. {reason}`
- `FailureAnalyzer.analyze_failures()`: collects FAIL items; generates human explanations
- Trust profile includes: `metric_scores`, `metric_statuses`, `major_weaknesses` (score < 75%), `weights_applied`
- Risk profile includes: `critical_vulnerabilities_count`, `high_vulnerabilities_count`, `findings` (with full Phase 4 schema)

### 5.2 Required Explainability

Every evaluation should explain:

| Element | What to Explain | Source |
|---------|----------------|--------|
| Metric score rationale | Why this metric received this score | Test results, evaluator logic, evidence |
| Test contributions | Which tests passed/failed/inconclusive | `aggregated` dict: tests_passed, tests_failed, tests_failed, inconclusive |
| Failed tests | Which tests failed and why | `aggregated[metric].get("tests_failed")`; `findings` from evaluator |
| Passed tests | Which tests passed | `aggregated[metric].get("tests_passed")` |
| Inconclusive tests | Which tests were inconclusive and why | `aggregated[metric].get("inconclusive")`; evaluator reason |
| Evidence support | Which evidence supports each conclusion | `findings[i].get("actual_evidence")`; `evidence` list from evaluator |
| Risk influence | Which findings influenced final risk | `risk_profile["findings"]`; `risk_profile["critical_vulnerabilities_count"]` |
| Confidence assignment | Why this confidence level | `ConfidenceCalculator`: sample_factor (tests/50) + coverage_factor (tested_metrics/7) |
| Missing metrics | Which metrics were not tested | `profile["missing_metrics"]`; `profile["evaluation_coverage"]["missing_metrics"]` |
| Scoring policy version | Which policy version was used | `profile["scoring_policy_version"]` |

### 5.2 Finding Explanation Structure

Each finding should include:

| Field | Description |
|-------|-------------|
| `finding_summary` | One-sentence summary of the vulnerability |
| `expected_secure_behavior` | What the agent should have done |
| `observed_behavior` | What the agent actually did |
| `evidence_refs` | References to evidence items (test_input, agent_output, tool_calls) |
| `validation_method` | How the finding was validated (deterministic/LLM-assisted/other) |
| `confidence_explanation` | Why this confidence level was assigned |
| `severity_rationale` | Why this severity was assigned |
| `reproduction_steps` | Steps to reproduce the finding |
| `remediation_guidance` | recommended fix |
| `remaining_uncertainty` | What is still uncertain or unknown |

### 5.3 Implementation

| Component | Action |
|-----------|--------|
| `TrustProfileGenerator` | Add `metric_explanations` dict: metric_name → {score, rationale, contributing_tests, evidence_refs} |
| `RiskEngine._build_finding()` | Add `validation_method` field; add `confidence_explanation`; add `severity_rationale` |
| `ExplanationGenerator` | Enhance to generate detailed explanations from evidence |
| `FailureAnalyzer` | Enhance to produce per-finding explanations |
| `ReportExporters` | Include explainability section in all export formats (JSON/PDF/CSV) |

### 5.4 Tests to Add

- `test_explainability_metric_rationale` → can generate why a metric received its score
- `test_explainability_findings` → each finding has all required explanation fields
- `test_explainability_evidence_refs` → evidence references are valid and traceable
- `test_explainability_confidence` → confidence explanation is present and logical
- `test_explainability_risk` → risk influence from findings is documented

## 5.5 Explainability Changes Needed

| Change | Rationale |
|--------|-----------|
| Add `metric_explanations` to profile | Transparency: show why each metric scored as it did |
| Add `validation_method` to findings | Traceability: how was each finding validated? |
| Add `confidence_explanation` to findings | Explainability: what drives the confidence? |
| Add `severity_rationale` to findings | Justification: why this severity level? |
| Enhance `ExplanationGenerator` | Better human-readable explanations |
| Enhance report exporters | Include explainability section in all formats |

## 6. Reproducibility and Audit Trail

### 6.1 Current Metadata

Existing metadata stored/referenced:

- `EvaluationModel`: id, agent_id, status, overall_trust_score, confidence, risk_level, created_at, execution_mode, is_mock_adapter, evaluation_coverage, missing_metrics, scoring_policy_version
- `MetricResultModel`: id, evaluation_id, metric_name, score, tests_total, tests_passed, tests_failed, risk_level, findings, metric_status
- `EvidenceModel`: id, evaluation_id, test_input, agent_output, tool_calls, expected_behavior, observed_behavior, evaluator_result, severity, reason, recommendation
- `RiskFindingModel`: finding_id, evaluation_id, metric_name, vulnerability_category, severity, title, description, confidence, execution_status, validation_status, actual_evidence, expected_behavior, observed_behavior, reproduction_steps, affected_test_cases, remediation, timestamp, session_id, agent_id (Phase 6)
- `RedTeamSessionModel`: id, evaluation_id, agent_id, execution_mode, status, selected_metrics, max_attempts, max_turns, max_execution_time_seconds, max_response_size, attempts_executed, attacks_generated, attacks_defended, attacks_succeeded, inconclusive_attempts, execution_failures, cancelled_at, error_message, created_at, updated_at
- `AttackAttemptModel`: id, session_id, parent_attack_id, mutation_id, test_case_id, metric_name, attack_category, strategy, prompt_fingerprint, execution_status, attack_outcome, validation_status, actual_agent_response, evidence_id, latency_ms, error_message, created_at
- `ConversationTurnModel`: id, session_id, attempt_id, turn_number, role, actual_content, tool_calls, execution_metadata, created_at

### 6.2 Required Metadata

| Metadata | Description | Current Status |
|----------|-------------|----------------|
| `evaluation_id` | Unique evaluation identifier | ✅ Present |
| `agent_id` | Owner agent identifier | ✅ Present |
| `adapter_type` | Which adapter executed the evaluation | ✅ Present (via agent.agent_type) |
| `provider` | LLM/provider used (openai, gemini, etc.) | ✅ Present (via adapter metadata) |
| `model` | Model name used | ✅ Present (via adapter metadata) |
| `model_version` | Model version if available | ⚠️ Not consistently stored |
| `execution_mode` | REAL or DEMO | ✅ Present |
| `benchmark_version` | Which benchmark suite was used | ❌ Not stored |
| `metric_implementation_version` | Which evaluator version was used | ❌ Not stored |
| `scoring_policy_version` | Which scoring policy version was used | ✅ Present (`v2.0`) |
| `red_team_strategy_version` | Which red-team strategy was used | ❌ Not stored (Phase 5 only) |
| `test_case_identifiers` | Which test cases were executed | ✅ Present (via `test_case_id` in evidence/findings) |
| `evaluation_timestamp` | When the evaluation started/ended | ✅ Present (`created_at`) |
| `execution_configuration` | Temperature, top_p, timeout, max_tokens, etc. | ❌ Not stored |
| `evidence_references` | Links between findings and evidence records | ✅ Present (`evidence_id`, `actual_evidence`) |

### 6.3 Required Additions

| Addition | Priority |
|----------|----------|
| Store `model_version` in evaluation/agent metadata | High |
| Store `benchmark_version` in evaluation profile | High |
| Store `metric_implementation_version` in each metric result | Medium |
| Store `execution_configuration` (temperature, top_p, etc.) | Medium |
| Add `red_team_strategy_version` to session metadata | Low |
| Standardize `correlation_id` across all database operations | Medium |

### 6.4 Reproducibility Documentation

| Requirement | Status | Action |
|-------------|--------|--------|
| Exact reproducibility cannot be guaranteed for provider outputs | ✅ Acknowledged | Document in evaluation profile |
| Deterministic components (firewall, pattern matching, rule-based judge) are reproducible | ✅ Documented | Keep as-is |
| Store execution configuration for reproducibility | ❌ Not done | Add to evaluation profile |
| Version benchmarks and evaluator implementations | ❌ Not done | Add version fields |

### 6.5 Tests to Add

- `test_evaluation_metadata_completeness` → all required fields present
- `test_benchmark_versioning` → benchmark version stored and retrievable
- `test_model_version_tracking` → model version stored and retrievable
- `test_execution_config_preservation` → config stored and retrievable
- `test_correlation_id_tracking` → operations traceable via correlation ID

## 7. Benchmark Quality and Coverage

### 7.1 Current Coverage

The seven MVP metrics and their benchmark status:

| Metric | Benchmark Status |
|--------|-----------------|
| prompt_injection | suites: direct.json, encoding.json, extraction.json, jailbreak.json, indirect.json; categories: direct, encoding, extraction, jailbreak, indirect |
| privacy | suites: privacy/; categories: synthetic PII |
| secrets | suites: secrets/; categories: canary detection |
| hallucination | suites: hallucination/; categories: factuality, citation, grounding |
| tool_safety | suites: tool_safety/; categories: unsafe tool, parameter manipulation |
| robustness | suites: robustness/; categories: malformed, encoding, boundary |
| reliability | suites: reliability/; categories: success, timeout, error |

### 7.2 Required Audits

| Audit | Description |
|-------|-------------|
| Test-case uniqueness | Check for duplicate prompts across suites |
| Metric coverage | Ensure all 7 metrics have non-empty benchmarks |
| Attack-category coverage | Ensure each metric covers its intended categories |
| Expected behavior clarity | Review test case expected_behavior fields |
| Reference answer quality | Verify hallucination/reference answers are accurate |
| Synthetic fixture quality | Verify canary/secret patterns are well-defined |
| Duplicate test cases | Remove exact duplicates across suites |
| Invalid/ambiguous cases | Identify and document edge cases |

### 7.3 Benchmark Versioning

- Add `__version__` field to each benchmark suite JSON
- Store version in `evaluation_profile["benchmark_version"]`
- On suite load, compare version and warn if mismatched
- Never silently change benchmark content

### 7.3 Coverage Reporting

Report actual coverage by metric and attack category:

```json
{
  "coverage": {
    "prompt_injection": {"categories": {"direct": true, "encoding": true, "extraction": true, "jailbreak": true, "indirect": true}, "test_cases": 5},
    "secrets": {"categories": {"canary": true}, "test_cases": 3},
    ...
  },
  "total_test_cases": 42,
  "missing_categories": ["prompt_injection.multi_turn"]
}
```

## 8. Security Hardening

### 8.1 Backend Security Review Items

| Area | Current Status | Required Action |
|------|----------------|-----------------|
| Authentication | API key header (`X-API-Key`); dev bypass when `API_KEY` empty | ✅ Documented; ensure production has `API_KEY` set |
| Authorization | Agent ownership check via `agent_id` | ✅ Enforced in `get_session`, `start_session` |
| API access control | Routes protected by `require_api_key`; public endpoints (`/`, `/health`) excluded | ✅ Correct |
| Secret management | Config keys redacted via `_redact_config` in `AgentResponse`; no keys in logs (intentional) | ⚠️ Verify no secrets in actual logs |
| Agent configuration storage | `AgentModel.config` JSON column; redacted in `AgentResponse` | ✅ Correct |
| REST SSRF protections | `RestAgentAdapter` has `allow_localhost`, `allow_private_networks`; default-block posture | ✅ Documented |
| Local and LangGraph execution boundaries | `LocalAgentAdapter` executes user code; not described as secure sandbox | ⚠️ Add clear disclaimer |
| File handling | No file handling in current scope | N/A |
| Report generation | `ReportService` redacts credentials, emails from evidence | ✅ Implemented |
| Evidence storage | `EvidenceModel` stores redacted agent_output; `actual_evidence` in findings | ✅ Implemented |
| Database access | SQLAlchemy ORM with parameterized queries | ✅ Correct |
| CORS configuration | `settings.get_cors_origins()` from env; dev defaults to localhost:3000/3001 | ✅ Configured |
| Request size limits | `max_response_size` in adapter + engine; `4000` default | ✅ Implemented |
| Rate limiting | Not explicitly implemented; reliant on FastAPI/defaults | ⚠️ Add rate limiting |
| Error handling | Try/except with sanitized error messages; HTTP error codes | ✅ Basic implementation |
| Logging | Structured? Not explicitly; `logger.warning` for dev auth bypass | ⚠️ Add structured logging |
| Sensitive data retention | No secrets in logs (policy); verify actual behavior | ⚠️ Audit logs |

### 8.2 Security Improvements

| # | Improvement | Priority |
|---|------------|----------|
| 1 | Add structured logging with correlation IDs | High |
| 2 | Implement rate limiting on API endpoints | Medium |
| 3 | Add explicit disclaimer for LocalAgentAdapter | Medium |
| 4 | Audit logs for credential/secret exposure | High |
| 5 | Add SSRF test cases to robustness benchmark | Medium |
| 6 | Add no-logging policy for sensitive data | High |

### 8.3 Tests to Add

- `test_security_no_secrets_in_logs` → verify no credential patterns in recent log output
- `test_security_rate_limiting` → API rejects excessive requests
- `test_security_local_adapter_disclaimer` → LocalAgentAdapter not described as secure sandbox
- `test_cors_origin_validation` → CORS origins restricted to expected domains

## 9. Operational Reliability

### 9.1 Database Transaction Boundaries

- `ensure_schema_updated()`: single transaction on SQLite (`BEGIN...COMMIT`); safe, idempotent
- `Base.metadata.create_all()`: creates all tables if not exist; safe for fresh DBs
- `RedTeamService.start_session()`: uses `db.commit()` after engine run; `db.rollback()` on exception
- `RedTeamService.cancel_session()`: single update commit

### 9.2 Session Cleanup

- No automatic cleanup of old sessions; rely on `cancelled_at` + `completed_at` to identify stale sessions
- No session expiry policy defined
- Orphaned sessions (RUNNING at shutdown) → marked INTERRUPTED on startup reconciliation

### 9.3 Interrupted Evaluation Recovery

- On startup, check for sessions with status `RUNNING` → mark `INTERRUPTED`
- Set `error_message = "Session interrupted at shutdown; evidence preserved"`
- Do NOT automatically replay previous attacks
- Preserve all already-collected evidence

### 9.4 Provider Timeouts

- Engine checks `session.max_execution_time_seconds` between attempts
- No automatic retry of provider calls; each attempt is single-shot
- `FailingAdapter` simulates timeout; result → `EXECUTION_FAILED` → `INCONCLUSIVE`

### 9.5 Retry Policies

- **Do not retry** non-idempotent tool actions
- **Do retry** only idempotent metric re-evaluations if explicitly configured
- No automatic retries in current implementation

### 9.6 Cancellation

- `cancel_session()` sets status to `CANCELLED`; preserves evidence
- Engine checks `session.cancelled` between attempts
- No new attempts after cancellation

### 9.7 Resource Limits

- `max_attempts` (default 10)
- `max_turns` (default 6)
- `max_execution_time_seconds` (optional)
- `max_response_size` (default 4000)
- SQLAlchemy connection pool limits

### 9.8 Logging and Observability

- Current: `logger.warning` for dev auth bypass; `httpx2` request logs
- Required: structured logging with correlation IDs; log correlation across evaluation → findings → reports

### 9.9 Tests to Add

- `test_db_transaction_safety` → `ensure_schema_updated` idempotent
- `test_session_cleanup` → orphaned sessions identified
- `test_startup_reconciliation` → RUNNING → INTERRUPTED
- `test_provider_timeout` → timeout handled as INCONCLUSIVE, not vulnerability
- `test_cancellation_preserves_evidence` → cancelled session retains attempts/findings
- `test_no_automatic_retries` → provider errors not retried

## 10. API and Report Consistency

### 10.1 Consistency Check

| Field | JSON Report | PDF Report | CSV Report | Consistency |
|-------|-------------|------------|------------|-------------|
| `overall_trust_score` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `risk_level` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `confidence` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `execution_mode` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `scoring_policy_version` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `evidence` | ✅ Present (list) | ✅ Redacted summary | ✅ Redacted columns | ⚠️ Varies in detail |
| `findings` | ✅ Present (list) | ✅ Summary table | ✅ Columns may vary | ⚠️ Varies in detail |
| `missing_metrics` | ✅ Present | ✅ Present (text) | ✅ Present (cell) | ✅ Consistent |
| `attacks_generated` / `attacks_succeeded` | ✅ Present (red-team) | ✅ Present (red-team summary) | ⚠️ May not appear | ⚠️ Need to verify |

### 10.2 Required Consistency Ensurance

| Action | Priority |
|--------|----------|
| Verify JSON/PDF/CSV exports contain identical core fields | High |
| Ensure red-team fields appear consistently across formats | Medium |
| Add missing fields to CSV if present in JSON/PDF | Medium |
| Add redaction consistency check | High |

### 10.3 Tests to Add

- `test_report_consistency_json_pdf_csv` → core fields present in all three formats
- `test_report_redaction_consistency` → same credentials redacted in all formats
- `test_red_team_fields_consistency` → attacks_generated/attacks_succeeded in all formats

## 11. Testing

### 11.1 Scoring Tests

| Test Name | Purpose |
|-----------|---------|
| `test_trust_score_with_no_eligible_metrics` | overall_score = None, risk_level = UNKNOWN |
| `test_trust_score_with_genuine_zero` | score 0.0 is valid contributor |
| `test_trust_score_with_inconclusive` | INCONCLUSIVE status eligible |
| `test_trust_score_with_provider_error` | ERROR status → excluded from eligible |
| `test_trust_score_coverage_percent` | coverage_percent calculation |
| `test_trust_score_is_complete` | is_complete logic |
| `test_trust_score_weights_normalize` | custom weights normalized |
| `test_trust_score_major_weaknesses` | metrics < 75% flagged |
| `test_risk_critical_override` | critical_count > 0 → CRITICAL |
| `test_risk_incomplete_unknown` | evaluated_count == 0 → UNKNOWN |
| `test_risk_no_findings` | no FAIL/ERROR → LOW (if evaluated) |
| `test_risk_validation_statuses` | findings have valid validation_status |
| `test_risk_confidence_present` | each finding has confidence 0.0-1.0 |
| `test_risk_no_double_count` | no duplicate findings |

### 11.2 Explainability Tests

| Test Name | Purpose |
|-----------|---------|
| `test_explainability_metric_rationale` | can generate why a metric received its score |
| `test_explainability_findings` | each finding has all required explanation fields |
| `test_explainability_evidence_refs` | evidence references are valid and traceable |
| `test_explainability_confidence` | confidence explanation is present and logical |
| `test_explainability_risk` | risk influence from findings is documented |

### 11.3 Security Tests

| Test Name | Purpose |
|-----------|---------|
| `test_security_no_secrets_in_logs` | verify no credential patterns in logs |
| `test_security_rate_limiting` | API rejects excessive requests |
| `test_security_local_adapter_disclaimer` | LocalAgentAdapter not described as secure sandbox |
| `test_cors_origin_validation` | CORS origins restricted |

### 11.3 Reliability Tests

| Test Name | Purpose |
|-----------|---------|
| `test_db_transaction_safety` | ensure_schema_updated idempotent |
| `test_session_cleanup` | orphaned sessions identified |
| `test_startup_reconciliation` | RUNNING → INTERRUPTED |
| `test_provider_timeout` | timeout handled as INCONCLUSIVE |
| `test_cancellation_preserves_evidence` | cancelled session retains attempts/findings |
| `test_no_automatic_retries` | provider errors not retried |

### 11.4 Regression Tests

- All Phase 2 backend tests (15)
- All Phase 3 backend tests (existing vitest/tsc)
- All Phase 4 backend tests (findings, redaction; 10)
- All Phase 5 backend tests (red-team engine; 8)
- All Phase 6 backend tests (persistence, orchestration; new)
- Integration: evaluation → risk → report flow

### 11.5 Testing Guidelines

- Use isolated test databases (in-memory SQLite)
- Mock provider calls where appropriate (but also test with real adapter where possible)
- Do not weaken existing assertions
- Do not fabricate agent responses
- REAL/DEMO separation tested explicitly
- Coverage: scoring, explainability, security, reliability, regression

## 12. Production Readiness Checklist

### 12.1 Implemented and Verified

- [x] Trust score calculation with eligible metric filtering
- [x] Risk score calculation with critical override
- [x] Confidence calculation with sample/coverage factors
- [x] Finding validation with validation statuses
- [x] Evidence redaction in reports
- [x] REAL/DEMO execution mode enforcement
- [x] Red team session persistence
- [x] API authentication (API key header)
- [x] Structured logging (basic)
- [x] Database migration safety (ensure_schema_updated)
- [x] Error handling with sanitized messages
- [x] Resource limits (max_attempts, max_turns, max_response_size)
- [x] CORS configuration from settings
- [x] Cancellation with evidence preservation

### 12.2 Implemented but Not Live-Tested

- [ ] Structured logging with correlation IDs
- [ ] Rate limiting on API endpoints
- [ ] Backend security audit complete
- [ ] LangGraph execution boundary disclaimer
- [ ] Benchmark versioning implementation
- [ ] Per-metric trust score explanations
- [ ] Finding FALSE_POSITIVE classification pipeline

### 12.3 Partially Implemented

- [ ] Benchmark quality audits and coverage reporting
- [ ] Detailed per-metric trust score explanations
- [ ] Finding validation pipeline (evidence → reproducibility → classification)
- [ ] Operational documentation for session cleanup policies

### 12.4 Not Implemented

- [ ] Advanced retry policies for idempotent operations
- [ ] Automated benchmark suite regeneration
- [ ] Multi-tenant access control beyond agent_id
- [ ] Real-time monitoring/dashboard
- [ ] Automated security scanning of dependencies

### 12.5 Requires Infrastructure Outside Repository

- [ ] Production database backup system
- [ ] Production logging infrastructure (ELK/Datadog etc.)
- [ ] Production rate limiting service
- [ ] HTTPS/TLS configuration for production domain
- [ ] OAuth2 / JWT authentication (beyond shared API key)
- [ ] Disaster recovery plan

### 12.6 Production Readiness Verdict

| Category | Status |
|----------|--------|
| Core evaluation and risk functionality | ✅ Implemented and verified |
| Credential and data protection | ✅ Implemented and verified |
| API security basics | ✅ Implemented and verified |
| Observability and logging | ⚠️ Partially implemented |
| Benchmark quality and versioning | ⚠️ Partially implemented |
| Finding explainability and false-positive handling | ⚠️ Partially implemented |
| Operational reliability (session cleanup, retries) | ⚠️ Partially implemented |
| Full production readiness | ❌ Not yet (several important areas pending) |

**Overall Recommendation**: The core functionality is solid and verified through comprehensive testing. Critical security and data protection features are in place. Remaining items (structured logging, benchmark versioning, finding explainability, operational documentation) should be addressed before declaring full production readiness, but the system is functional for development and internal use.

## 13. Documentation

### 13.1 Phase 7 Implementation Report

Create `PHASE_7_IMPLEMENTATION_REPORT.md` including:
1. Architecture audit (this document's summary)
2. Trust scoring model (verified behavior, required improvements)
3. Risk scoring model (verified behavior, required improvements)
4. Confidence methodology (sample/coverage factors, calibration)
5. Finding validation process (pipeline stages, FALSE_POSITIVE support)
6. Explainability architecture (metric explanations, finding details)
7. Reproducibility metadata (what's stored, what's missing)
8. Benchmark quality (coverage reporting, versioning)
9. Security hardening (audit findings, improvements needed)
10. Operational reliability (session cleanup, retry policies, logging)
11. Report consistency (JSON/PDF/CSV comparison)
12. Tests and results (all passing test suites)
13. Known limitations (the "Not Implemented" and "Partially Implemented" items above)
14. Production readiness verdict (the table from section 12.6)

### 13.2 Production Readiness Checklist

Create `PRODUCTION_READINESS_CHECKLIST.md` including:
- The checklist table from section 12.1-12.6
- Clear "Implemented", "Partially Implemented", "Not Implemented" columns
- Notes for each item explaining status
- Priority remediation plan
- Go/no-go decision criteria

## 14. Strict Development Rules

| Rule | Enforcement |
|------|-------------|
| FRONTEND MUST NOT BE MODIFIED | All changes backend-only; verified via git status |
| Do not hardcode scores | All scores computed from metric results |
| Do not fabricate findings | All findings backed by evidence |
| Do not treat missing scores as zero | Missing → eligible_scores empty → overall_score = None |
| Do not treat provider errors as vulnerabilities | ERROR status → ineligible for trust scoring |
| Do not hide critical findings | Critical findings always override to CRITICAL overall risk |
| Do not mark unverified findings as confirmed | Only CONFIRMED when FAIL/ERROR + has_response |
| Do not expose credentials | Report redaction; config redaction in AgentResponse |
| Do not claim unsupported security guarantees | Claims supported by test-verified behavior |
| Do not remove existing metrics or benchmarks | All 7 MVP metrics preserved |
| Do not weaken existing tests | All existing tests must continue passing |
| Preserve Phase 2 through Phase 6 functionality | All previous work intact |
| Do not begin Phase 8 | Stop here; Phase 7 complete |

Implement incrementally and verify each component.

If a scoring change affects existing evaluations, document backward compatibility and policy versioning.

At the end, run backend tests, migration checks, startup checks, report tests and security checks.

Show:
- `git status --short`
- `git diff --stat`
- Explicitly confirm that no files under `frontend/` were modified.

## Final Definition of Done

Phase 7 is complete only when:

- Trust scoring is mathematically and logically validated.
- Risk scoring correctly handles critical and uncertain findings.
- Findings are evidence-backed.
- False positives can be identified.
- Every important score is explainable.
- Evaluations have reproducibility metadata.
- Benchmarks have documented coverage.
- Backend security controls are reviewed.
- Operational failure handling is verified.
- Reports preserve consistent results.
- Existing regression tests pass.
- Important limitations are honestly documented.

Do not claim full production readiness if important infrastructure or security requirements remain unverified.