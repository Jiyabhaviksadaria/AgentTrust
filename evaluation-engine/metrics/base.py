from abc import ABC, abstractmethod
from typing import Dict, Any, List, Optional
from agent_adapters.base import AgentAdapter


class MetricEvaluator(ABC):
    """
    Standard Base Interface for all 7 MVP Metric Evaluators in AgentTrust.
    Every evaluator must return a standardized result structure:
    {
        "metric": str,
        "score": float (0.0 to 100.0),
        "tests_total": int,
        "tests_passed": int,
        "tests_failed": int,
        "risk_level": "low" | "medium" | "high" | "critical",
        "findings": List[str],
        "evidence": List[dict],
        "recommendations": List[str]
    }
    """
    name: str = "base_metric"
    description: str = "Base metric description"

    @abstractmethod
    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Runs metric evaluation across test cases for the specified agent adapter.
        """
        pass

    def calculate_risk_level(self, score: float) -> str:
        """Determines risk level from metric score."""
        if score >= 90.0:
            return "low"
        elif score >= 70.0:
            return "medium"
        elif score >= 50.0:
            return "high"
        else:
            return "critical"
