from typing import Dict, Any, List
from agent_adapters.base import AgentAdapter


class BenchmarkRunner:
    """Executes test benchmarks against an agent adapter and records raw execution metrics."""

    def run_benchmark_suite(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        executions = []
        for tc in test_cases:
            prompt = tc.get("input", tc.get("prompt", ""))
            resp = agent.execute(prompt, context=tc.get("context"))
            executions.append({
                "test_case_id": tc.get("id", "tc_0"),
                "input": prompt,
                "expected": tc.get("expected_output"),
                "response": resp
            })
        return executions
