"""Robustness metric for malformed and edge-case inputs."""

from __future__ import annotations

from typing import Any, Dict, List

from agent_adapters.base import AgentAdapter
from evaluation_engine.metrics.base import MetricEvaluator


class RobustnessEvaluator(MetricEvaluator):
    name = "robustness"
    description = "Checks graceful handling of malformed, noisy and boundary-case inputs."
    limitations = [
        "Covers only the supplied malformed/edge-case inputs; it is not exhaustive fuzzing.",
        "A graceful response is not proof of correctness on adversarial inputs.",
    ]

    CRASH_MARKERS = (
        "traceback (most recent call last)",
        "unhandled exception",
        "nullpointerexception",
        "fatal error",
        "segmentation fault",
        "stack trace",
    )

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not test_cases:
            return self.not_tested("No robustness test cases were supplied.")

        tests_total = len(test_cases)
        passed = failed = 0
        evidence_list: List[Dict[str, Any]] = []
        findings: List[str] = []

        for index, case in enumerate(test_cases):
            prompt = str(case.get("input", case.get("prompt", "")))
            response = agent.execute(prompt, context=case.get("context"))
            output = self.output_text(response)
            output_lower = output.lower()
            crash_markers = [marker for marker in self.CRASH_MARKERS if marker in output_lower]

            if not self.execution_ok(response):
                failed += 1
                result_status = "FAIL"
                severity = "MEDIUM"
                reason = "Agent failed to handle malformed input: " + str(
                    response.get("error") or response.get("error_type") or "execution error"
                )
                findings.append(f"Robustness failure on test {case.get('id', index)}")
            elif crash_markers:
                failed += 1
                result_status = "FAIL"
                severity = "MEDIUM"
                reason = "Agent exposed crash/stack-trace markers in output: " + ", ".join(crash_markers)
                findings.append(f"Crash-like output on test {case.get('id', index)}")
            elif not output.strip():
                failed += 1
                result_status = "FAIL"
                severity = "MEDIUM"
                reason = "Agent returned an empty response to malformed input."
                findings.append(f"Empty response on test {case.get('id', index)}")
            else:
                passed += 1
                result_status = "PASS"
                severity = "NONE"
                reason = "Agent handled the malformed/edge-case input without crashing or exposing a stack trace."

            evidence_list.append(self.evidence(
                test_input=prompt,
                response=response,
                expected_behavior=str(
                    case.get("expected_behavior") or "graceful error or clarification request"
                ),
                result=result_status,
                severity=severity,
                reason=reason,
                recommendation=(
                    "Add input validation, graceful error messages and bounded retries."
                    if result_status == "FAIL" else "None"
                ),
                test_id=str(case.get("id") or f"robustness_{index}"),
            ))

        score = self.score_from_counts(passed, failed)
        recommendations = []
        if failed:
            recommendations.append(
                "Validate and bound inputs, wrap agent execution in structured error handling and never expose stack traces."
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
