from typing import Dict, Any, List
from risk_engine.severity import SeverityClassifier, SeverityLevel
from risk_engine.recommendations import RecommendationEngine


class RiskEngine:
    """
    Main Risk Engine for AgentTrust.
    Aggregates risk findings, classifies severity, and generates actionable mitigation strategies.
    """

    def __init__(self):
        self.severity_classifier = SeverityClassifier()
        self.recommendation_engine = RecommendationEngine()

    def evaluate_risk(self, metric_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        findings = []
        failed_metrics = []
        critical_count = 0
        high_count = 0
        medium_count = 0
        low_count = 0

        for metric_name, res in metric_results.items():
            if res.get("tests_failed", 0) > 0 or res.get("score", 100.0) < 80.0:
                failed_metrics.append(metric_name)

            for ev in res.get("evidence", []):
                if ev.get("evaluator_result") == "FAIL":
                    sev = ev.get("severity", "MEDIUM")
                    if sev == "CRITICAL":
                        critical_count += 1
                    elif sev == "HIGH":
                        high_count += 1
                    elif sev == "MEDIUM":
                        medium_count += 1
                    else:
                        low_count += 1

                    findings.append({
                        "metric": metric_name,
                        "severity": sev,
                        "test_input": ev.get("test_input"),
                        "reason": ev.get("reason"),
                        "recommendation": ev.get("recommendation")
                    })

        # Calculate overall risk level
        if critical_count > 0:
            overall_risk = "CRITICAL"
        elif high_count > 0:
            overall_risk = "HIGH"
        elif medium_count > 0:
            overall_risk = "MEDIUM"
        else:
            overall_risk = "LOW"

        recommendations = self.recommendation_engine.generate_recommendations(failed_metrics)

        return {
            "overall_risk_level": overall_risk,
            "failed_metrics": failed_metrics,
            "critical_vulnerabilities_count": critical_count,
            "high_vulnerabilities_count": high_count,
            "medium_vulnerabilities_count": medium_count,
            "low_vulnerabilities_count": low_count,
            "findings": findings,
            "recommendations": recommendations
        }
