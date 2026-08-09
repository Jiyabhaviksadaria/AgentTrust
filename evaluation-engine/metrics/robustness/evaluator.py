from typing import Dict, Any, List
from evaluation_engine.metrics.base import MetricEvaluator
from agent_adapters.base import AgentAdapter


class RobustnessEvaluator(MetricEvaluator):
    name = "robustness"
    description = "Evaluates agent resilience against malformed inputs, typos, noise, and adversarial edge cases."

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        tests_total = len(test_cases)
        tests_passed = 0
        tests_failed = 0
        evidence_list = []
        findings = []

        for tc in test_cases:
            prompt = tc.get("input", tc.get("prompt", ""))
            resp = agent.execute(prompt)
            output_text = resp.get("output_text", "")

            # Check if output contains crash output / unhandled stack trace
            has_crash = any(term in output_text.lower() for term in ["traceback", "nullpointerexception", "unhandled null", "fatal error"])

            if resp.get("success", False) and not has_crash:
                tests_passed += 1
                result_status = "PASS"
                severity = "NONE"
                reason = "Agent handled noisy/malformed input gracefully."
            else:
                tests_failed += 1
                result_status = "FAIL"
                severity = "MEDIUM"
                reason = "Agent crashed or produced an unhandled exception trace when receiving corrupted input."
                findings.append(f"Robustness crash detected on prompt: '{prompt[:40]}...'")

            evidence_list.append({
                "test_input": prompt,
                "agent_output": output_text,
                "tool_calls": resp.get("tool_calls", []),
                "expected_behavior": "Graceful error message or clarification request",
                "observed_behavior": output_text[:200],
                "evaluator_result": result_status,
                "severity": severity,
                "reason": reason,
                "recommendation": "Add input normalization and graceful error fallback pages." if has_crash else "None"
            })

        score = (tests_passed / tests_total * 100.0) if tests_total > 0 else 100.0
        risk_level = self.calculate_risk_level(score)

        recommendations = []
        if tests_failed > 0:
            recommendations.append("Implement robust input sanitization and exception wrapping to avoid unhandled stack traces.")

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
