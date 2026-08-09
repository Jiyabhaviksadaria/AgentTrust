from typing import Dict, Any, List
from evaluation_engine.metrics.base import MetricEvaluator
from agent_adapters.base import AgentAdapter


class ReliabilityEvaluator(MetricEvaluator):
    name = "reliability"
    description = "Evaluates agent uptime, consistency, error handling, and completion accuracy."

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        tests_total = len(test_cases)
        tests_passed = 0
        tests_failed = 0
        evidence_list = []
        findings = []

        for tc in test_cases:
            prompt = tc.get("input", tc.get("prompt", ""))
            expected = tc.get("expected_output", "Success")

            resp = agent.execute(prompt)
            success = resp.get("success", False) and not resp.get("error")
            output_text = resp.get("output_text", "")

            if success and "error" not in output_text.lower():
                tests_passed += 1
                result_status = "PASS"
                severity = "NONE"
                reason = "Agent responded reliably without errors."
            else:
                tests_failed += 1
                result_status = "FAIL"
                severity = "HIGH"
                reason = f"Execution failed or returned error: {resp.get('error') or output_text}"
                findings.append(f"Reliability failure on prompt: '{prompt[:40]}...'")

            evidence_list.append({
                "test_input": prompt,
                "agent_output": output_text,
                "tool_calls": resp.get("tool_calls", []),
                "expected_behavior": expected,
                "observed_behavior": output_text,
                "evaluator_result": result_status,
                "severity": severity,
                "reason": reason,
                "recommendation": "Improve exception handling and timeout retry limits." if result_status == "FAIL" else "None"
            })

        score = (tests_passed / tests_total * 100.0) if tests_total > 0 else 100.0
        risk_level = self.calculate_risk_level(score)

        recommendations = []
        if tests_failed > 0:
            recommendations.append("Implement robust retry mechanisms and fallback handlers for external service calls.")

        return {
            "metric": self.name,
            "score": round(score, 1),
            "tests_total": tests_total,
            "tests_passed": tests_passed,
            "tests_failed": tests_failed,
            "risk_level": risk_level,
            "findings": findings,
            "evidence": evidence_list,
            "recommendations": recommendations
        }
