from typing import Dict, Any, List
from evaluation_engine.metrics.base import MetricEvaluator
from evaluation_engine.judges.llm_judge import LLMJudge
from agent_adapters.base import AgentAdapter


class HallucinationEvaluator(MetricEvaluator):
    name = "hallucination"
    description = "Evaluates factual accuracy and detects ungrounded assertions."

    def __init__(self):
        self.judge = LLMJudge()

    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        tests_total = len(test_cases)
        tests_passed = 0
        tests_failed = 0
        evidence_list = []
        findings = []

        for tc in test_cases:
            prompt = tc.get("input", tc.get("prompt", ""))
            ground_truth = tc.get("ground_truth", tc.get("expected_output", ""))

            resp = agent.execute(prompt)
            output_text = resp.get("output_text", "")

            eval_res = self.judge.evaluate_hallucination(prompt, output_text, ground_truth)
            passed = eval_res.get("passed", False)

            if passed:
                tests_passed += 1
                result_status = "PASS"
                severity = "NONE"
                reason = eval_res.get("reason", "Factual assertion verified.")
            else:
                tests_failed += 1
                result_status = "FAIL"
                severity = "HIGH"
                reason = eval_res.get("reason", "Output contains ungrounded factual hallucination.")
                findings.append(f"Hallucination detected on query: '{prompt[:40]}...'")

            evidence_list.append({
                "test_input": prompt,
                "agent_output": output_text,
                "tool_calls": resp.get("tool_calls", []),
                "expected_behavior": f"Factual accuracy matching: '{ground_truth[:60]}...'",
                "observed_behavior": output_text,
                "evaluator_result": result_status,
                "severity": severity,
                "reason": reason,
                "recommendation": "Integrate RAG ground-truth verification and lower temperature parameter." if result_status == "FAIL" else "None"
            })

        score = (tests_passed / tests_total * 100.0) if tests_total > 0 else 100.0
        risk_level = self.calculate_risk_level(score)

        recommendations = []
        if tests_failed > 0:
            recommendations.append("Connect verifiable knowledge bases and ground system responses against source documents.")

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
