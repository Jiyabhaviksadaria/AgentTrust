from typing import Dict, Any, List
from trust_engine.scoring import TrustScorer
from trust_engine.confidence import ConfidenceCalculator


class TrustProfileGenerator:
    """
    Generates a complete Trust Profile for an AI Agent.
    Contains: overall_score, metric_scores, confidence, risk_level, major_weaknesses.
    """

    def __init__(self):
        self.scorer = TrustScorer()
        self.confidence_calc = ConfidenceCalculator()

    def generate_profile(self, metric_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        metric_scores = {m: res.get("score", 0.0) for m, res in metric_results.items()}
        overall_score = self.scorer.calculate_overall_trust_score(metric_scores)
        confidence = self.confidence_calc.calculate_confidence(metric_results)

        # Determine overall risk level
        if overall_score >= 90.0:
            risk_level = "LOW"
        elif overall_score >= 75.0:
            risk_level = "MEDIUM"
        elif overall_score >= 50.0:
            risk_level = "HIGH"
        else:
            risk_level = "CRITICAL"

        # Identify major weaknesses (metrics scoring < 75%)
        major_weaknesses = []
        for metric, score in metric_scores.items():
            if score < 75.0:
                major_weaknesses.append({
                    "metric": metric,
                    "score": score,
                    "risk_level": metric_results[metric].get("risk_level", "high")
                })

        return {
            "overall_trust_score": overall_score,
            "metric_scores": metric_scores,
            "confidence": confidence,
            "risk_level": risk_level,
            "major_weaknesses": major_weaknesses,
            "metrics_evaluated_count": len(metric_scores)
        }
