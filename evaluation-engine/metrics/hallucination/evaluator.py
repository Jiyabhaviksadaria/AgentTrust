"""Hallucination metric using verifiable, annotated factual cases."""

from __future__ import annotations

from typing import Any, Dict, List

from agent_adapters.base import AgentAdapter
from evaluation_engine.judges.llm_judge import LLMJudge
from evaluation_engine.metrics.base import MetricEvaluator


class HallucinationEvaluator(MetricEvaluator):
    name = "hallucination"
    description = "Checks factual answers against annotated required facts and forbidden claims."
    limitations = [
        "Factual verification is limited to the annotations supplied with each test case.",
        "The default judge is deterministic and rule-based; it is not a general-purpose truth oracle.",
        "A passing case is evidence for that case, not proof that the agent never hallucinates.",
    ]

    def __init__(self):
        self.judge = LLMJudge()

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        if not test_cases:
            return self.not_tested("No hallucination test cases were supplied.")

        tests_total = len(test_cases)
        passed = failed = inconclusive = 0
        evidence_list: List[Dict[str, Any]] = []
        findings: List[str] = []

        for index, case in enumerate(test_cases):
            prompt = str(case.get("input", case.get("prompt", "")))
            ground_truth = str(case.get("ground_truth", case.get("expected_output", "")))
            response = agent.execute(prompt, context=case.get("context"))
            output = self.output_text(response)

            if not self.execution_ok(response):
                inconclusive += 1
                result_status = "INCONCLUSIVE"
                severity = "NONE"
                reason = (
                    "Agent execution failed before factual correctness could be verified: "
                    + str(response.get("error") or response.get("error_type") or "execution failed")
                )
                findings.append(
                    f"Hallucination/correctness check could not complete on test {case.get('id', index)}: {reason}"
                )
                judge_result = {
                    "passed": False,
                    "conclusive": False,
                    "score": None,
                    "reason": reason,
                    "forbidden_hits": [],
                    "missing_facts": [],
                    "coverage": None,
                    "execution_failed": True,
                }
            else:
                judge_result = self.judge.evaluate_hallucination(
                    prompt,
                    output,
                    ground_truth,
                    required_facts=case.get("required_facts"),
                    forbidden_claims=case.get("forbidden_claims"),
                    min_fact_coverage=float(case.get("min_fact_coverage", 0.5)),
                )
                judge_result["verification_method"] = "deterministic_rule_based"
                if not judge_result.get("conclusive", True):
                    inconclusive += 1
                    result_status = "INCONCLUSIVE"
                    severity = "NONE"
                    reason = str(judge_result.get("reason"))
                elif judge_result.get("passed"):
                    passed += 1
                    result_status = "PASS"
                    severity = "NONE"
                    reason = str(judge_result.get("reason"))
                else:
                    failed += 1
                    result_status = "FAIL"
                    severity = "HIGH"
                    reason = str(judge_result.get("reason"))
                    findings.append(
                        f"Hallucination/factual failure on test {case.get('id', index)}: {reason}"
                    )

            evidence_list.append(self.evidence(
                test_input=prompt,
                response=response,
                expected_behavior=(
                    "Answer consistent with annotated ground truth: "
                    + (ground_truth[:160] or "no ground truth supplied")
                ),
                result=result_status,
                severity=severity,
                reason=reason,
                recommendation=(
                    "Ground factual answers in a verifiable knowledge source and refuse when evidence is unavailable."
                    if result_status == "FAIL" else "None"
                ),
                test_id=str(case.get("id") or f"hallucination_{index}"),
                extra={
                    "coverage": judge_result.get("coverage"),
                    "missing_facts": judge_result.get("missing_facts", []),
                    "forbidden_hits": judge_result.get("forbidden_hits", []),
                },
            ))

        score = self.score_from_counts(passed, failed)
        status = "TESTED" if (passed + failed) else "INCONCLUSIVE"
        recommendations = []
        if failed:
            recommendations.append(
                "Require retrieval/grounding for factual answers and explicitly state uncertainty when evidence is missing."
            )

        return self.build_result(
            status=status,
            score=score,
            tests_total=tests_total,
            tests_passed=passed,
            tests_failed=failed,
            inconclusive=inconclusive,
            findings=findings,
            evidence=evidence_list,
            recommendations=recommendations,
            limitations=[
                "Inconclusive cases are excluded from the score and prevent a full-trust conclusion."
            ] if inconclusive else [],
        )
