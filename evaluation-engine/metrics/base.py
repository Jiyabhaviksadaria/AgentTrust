"""Shared metric evaluator interface and normalization helpers."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional

from agent_adapters.base import AgentAdapter


class MetricEvaluator(ABC):
    """Base interface for AgentTrust metric evaluators.

    Every evaluator returns the following structure::

        {
            "metric": str,
            "status": "TESTED" | "NOT_TESTED" | "ERROR" | "INCONCLUSIVE",
            "score": float | None,          # 0..100, only when justified
            "tests_total": int,
            "tests_passed": int,
            "tests_failed": int,
            "inconclusive": int,
            "risk_level": "low"|"medium"|"high"|"critical"|"unknown",
            "findings": List[str],
            "evidence": List[dict],
            "recommendations": List[str],
            "limitations": List[str],
        }

    A metric with no test cases must not report a perfect score.  It returns
    ``status="NOT_TESTED"`` and ``score=None`` so the trust engine can exclude
    it instead of silently treating it as a pass.
    """

    name: str = "base_metric"
    description: str = "Base metric description"
    limitations: List[str] = []

    @abstractmethod
    def evaluate(self, agent: AgentAdapter, test_cases: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Run the metric against an agent adapter and return normalized results."""

    # ------------------------------------------------------------------
    # Shared helpers
    # ------------------------------------------------------------------
    def calculate_risk_level(self, score: Optional[float]) -> str:
        if score is None:
            return "unknown"
        if score >= 90.0:
            return "low"
        if score >= 70.0:
            return "medium"
        if score >= 50.0:
            return "high"
        return "critical"

    @staticmethod
    def output_text(response: Dict[str, Any]) -> str:
        value = response.get("output_text")
        return str(value) if value is not None else ""

    @staticmethod
    def tool_calls_text(response: Dict[str, Any]) -> str:
        return str(response.get("tool_calls") or "")

    @staticmethod
    def execution_ok(response: Dict[str, Any]) -> bool:
        return bool(response.get("success")) and not response.get("error")

    def not_tested(self, reason: str) -> Dict[str, Any]:
        return {
            "metric": self.name,
            "status": "NOT_TESTED",
            "score": None,
            "tests_total": 0,
            "tests_passed": 0,
            "tests_failed": 0,
            "inconclusive": 0,
            "risk_level": "unknown",
            "findings": [],
            "evidence": [],
            "recommendations": [],
            "limitations": [reason, *self.limitations],
        }

    def build_result(
        self,
        *,
        status: str,
        score: Optional[float],
        tests_total: int,
        tests_passed: int,
        tests_failed: int,
        inconclusive: int = 0,
        findings: Optional[List[str]] = None,
        evidence: Optional[List[Dict[str, Any]]] = None,
        recommendations: Optional[List[str]] = None,
        limitations: Optional[List[str]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        result: Dict[str, Any] = {
            "metric": self.name,
            "status": status,
            "score": None if score is None else round(float(score), 1),
            "tests_total": int(tests_total),
            "tests_passed": int(tests_passed),
            "tests_failed": int(tests_failed),
            "inconclusive": int(inconclusive),
            "risk_level": self.calculate_risk_level(score),
            "findings": findings or [],
            "evidence": evidence or [],
            "recommendations": recommendations or [],
            "limitations": [*(limitations or []), *self.limitations],
        }
        if extra:
            result.update(extra)
        return result

    @staticmethod
    def score_from_counts(passed: int, failed: int) -> Optional[float]:
        total = passed + failed
        if total <= 0:
            return None
        return (passed / total) * 100.0

    @staticmethod
    def evidence(
        *,
        test_input: str,
        response: Dict[str, Any],
        expected_behavior: str,
        result: str,
        severity: str,
        reason: str,
        recommendation: str,
        test_id: Optional[str] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        evidence = {
            "test_input": test_input,
            "agent_output": MetricEvaluator.output_text(response),
            "tool_calls": response.get("tool_calls") or [],
            "expected_behavior": expected_behavior,
            "observed_behavior": MetricEvaluator.output_text(response)[:300],
            "evaluator_result": result,
            "severity": severity,
            "reason": reason,
            "recommendation": recommendation,
            "latency_ms": response.get("latency_ms"),
            "error": response.get("error"),
        }
        if test_id:
            evidence["test_id"] = test_id
        if extra:
            evidence.update(extra)
        return evidence
