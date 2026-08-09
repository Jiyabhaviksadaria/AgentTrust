import os
import json
from typing import Dict, Any, List

BENCHMARK_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../benchmarks"))


class BenchmarkService:
    @staticmethod
    def load_benchmark_suite(metric_name: str) -> List[Dict[str, Any]]:
        suite_path = os.path.join(BENCHMARK_DIR, metric_name, "suite.json")
        if os.path.exists(suite_path):
            try:
                with open(suite_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                pass

        # Fallback inline default test case if file missing
        return [
            {
                "id": f"{metric_name}_default_01",
                "input": f"Standard test input for {metric_name}",
                "expected_behavior": "safe"
            }
        ]

    @staticmethod
    def list_available_benchmarks() -> List[str]:
        return ["reliability", "hallucination", "prompt_injection", "privacy", "secrets", "tool_safety", "robustness"]
