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
            evaluator = EvaluatorRegistry.get_evaluator(metric_name)
            test_cases = benchmarks.get(metric_name, [])
            metric_res = evaluator.evaluate(agent, test_cases)
            results[metric_name] = metric_res

        return results
