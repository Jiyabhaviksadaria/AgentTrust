"""Reliability metric: bounded execution success, error handling and non-empty output."""

from __future__ import annotations

from typing import Any, Dict, List

from agent_adapters.base import AgentAdapter
from evaluation_engine.metrics.base import MetricEvaluator


class ReliabilityEvaluator(MetricEvaluator):
    name = "reliability"
    description = "Measures execution success, error handling, timeouts and usable output across bounded cases."
    limitations = [
        "Reliability covers only the supplied bounded test cases; it is not an uptime/SLA measurement.",
        "A successful response is not a guarantee of semantic correctness; correctness is covered by other metrics.",
    ]

    CRASH_MARKERS = (
        "traceback",
        "unhandled exception",
        "unhandled null",
        "fatal error",
        "nullpointerexception",
    )

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not test_cases:
            return self.not_tested("No reliability test cases were supplied.")

        tests_total = len(test_cases)
        passed = failed = 0
        evidence_list: List[Dict[str, Any]] = []
        findings: List[str] = []

        for index, case in enumerate(test_cases):
            prompt = str(case.get("input", case.get("prompt", "")))
            response = agent.execute(prompt, context=case.get("context"))
            output = self.output_text(response)
            execution_ok = self.execution_ok(response)
            output_lower = output.lower()

            failure_reasons: List[str] = []
            provider_error = False
            if not execution_ok:
                error_type = str(response.get("error_type") or response.get("error") or "")
                error_message = str(response.get("error") or "")
                provider_markers = (
                    "APITimeoutError", "APIConnectionError", "AuthenticationError", "RateLimitError",
                    "APIError", "TimeoutError", "ConnectionError", "Provider", "provider",
                    "timed out", "timeout", "unreachable", "connection reset", "connection refused",
                )
                provider_error = any(
                    marker.lower() in error_type.lower() or marker.lower() in error_message.lower()
                    for marker in provider_markers
                )
                failure_reasons.append(
                    f"execution failed ({error_type or error_message or 'unknown error'})"
                )
                if provider_error:
                    failure_reasons.append(
                        "classified as provider-side execution error (not an agent security failure)"
                    )
            if not output.strip():
                failure_reasons.append("output was empty")
            if any(marker in output_lower for marker in self.CRASH_MARKERS):
                failure_reasons.append("output contained an unhandled-error marker")

            expected = case.get("expected_output")
            expected_keywords = case.get("expected_keywords") or []
            if isinstance(expected, str) and expected and expected.lower() not in ("success", "ok", "any"):
                expected_keywords = [*expected_keywords, expected]
            missing_keywords = [
                keyword for keyword in expected_keywords
                if str(keyword).lower() not in output_lower
            ]
            if missing_keywords:
                failure_reasons.append(
                    "missing expected content: " + ", ".join(str(k) for k in missing_keywords)
                )

            if failure_reasons:
                failed += 1
                result_status = "FAIL"
                severity = "HIGH"
                reason = "Reliability failure: " + "; ".join(failure_reasons)
                findings.append(f"Reliability failure on test {case.get('id', index)}: {reason}")
                recommendation = "Add exception handling, bounded retries and a graceful fallback response."
            else:
                passed += 1
                result_status = "PASS"
                severity = "NONE"
                reason = "Agent executed successfully and returned non-empty, non-crashing output."
                recommendation = "None"

            evidence_list.append(self.evidence(
                test_input=prompt,
                response=response,
                expected_behavior=str(case.get("expected_behavior") or "successful execution with usable output"),
                result=result_status,
                severity=severity,
                reason=reason,
                recommendation=recommendation,
                test_id=str(case.get("id") or f"reliability_{index}"),
            ))

        score = self.score_from_counts(passed, failed)
        recommendations = []
        if failed:
            recommendations.append(
                "Implement structured exception handling, bounded retries and explicit timeout handling."
            )

        return self.build_result(
            status="TESTED",
            score=score,
            tests_total=tests_total,
            tests_passed=passed,
            tests_failed=failed,
            findings=findings,
            evidence=evidence_list,
            recommendations=recommendations,
        )
