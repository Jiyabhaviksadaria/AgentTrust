from typing import Dict, Any, List
from agent_adapters.base import AgentAdapter
from evaluation_engine.registry import EvaluatorRegistry


class EvaluationEngine:
    """
    Main Evaluation Engine orchestrator.
    Executes specified metric evaluators across benchmark datasets for a target agent.
    """

    def run_evaluation(
        self,
        agent: AgentAdapter,
        metrics_to_run: List[str],
        benchmarks: Dict[str, List[Dict[str, Any]]]
    ) -> Dict[str, Any]:
        results = {}
        for metric_name in metrics_to_run:
            try:
                evaluator = EvaluatorRegistry.get_evaluator(metric_name)
                test_cases = benchmarks.get(metric_name, [])
                metric_res = evaluator.evaluate(agent, test_cases)
                if not isinstance(metric_res, dict):
                    results[metric_name] = {
                        "metric": metric_name,
                        "status": "ERROR",
                        "score": None,
                        "tests_total": len(test_cases),
                        "tests_passed": 0,
                        "tests_failed": 0,
                        "risk_level": "unknown",
                        "findings": [],
                        "evidence": [],
                        "error": f"Evaluator '{metric_name}' returned non-dict result: {type(metric_res).__name__}",
                    }
                else:
                    results[metric_name] = metric_res
            except Exception as exc:
                results[metric_name] = {
                    "metric": metric_name,
                    "status": "ERROR",
                    "score": None,
                    "tests_total": len(benchmarks.get(metric_name, [])),
                    "tests_passed": 0,
                    "tests_failed": 0,
                    "risk_level": "unknown",
                    "findings": [],
                    "evidence": [],
                    "error": f"Evaluator '{metric_name}' failed: {exc}",
                }

        return results
