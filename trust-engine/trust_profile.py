from typing import Dict, Any, List, Optional
from trust_engine.aggregation import ResultAggregator
from trust_engine.scoring import TrustScorer
from trust_engine.confidence import ConfidenceCalculator
from trust_engine.weights import DEFAULT_METRIC_WEIGHTS

SCORING_POLICY_VERSION = "v2.0"
KNOWN_METRICS: List[str] = list(DEFAULT_METRIC_WEIGHTS.keys())


class TrustProfileGenerator:
    """
    Generates a complete Trust Profile for an AI Agent.
    Only eligible, valid metric scores contribute to overall_trust_score.
    Missing, errored, or untested metrics are explicitly tracked and never
    silently converted to 0.0 or PASS.
    """

    def __init__(self):
        self.aggregator = ResultAggregator()
        self.scorer = TrustScorer()
        self.confidence_calc = ConfidenceCalculator()

    def generate_profile(self, metric_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        aggregated = self.aggregator.aggregate_metric_results(metric_results)

        # Eligible metrics: must have a valid numeric score and a completed status
        eligible_scores: Dict[str, float] = {
            m: item["score"]
            for m, item in aggregated.items()
            if item["status"] in ("PASS", "FAIL", "INCONCLUSIVE") and item["score"] is not None
        }

        executed_metrics = [m for m in KNOWN_METRICS if m in eligible_scores]
        # Include any non-standard metrics that were tested
        for m in eligible_scores:
            if m not in executed_metrics:
                executed_metrics.append(m)

        missing_metrics = [m for m in KNOWN_METRICS if m not in eligible_scores]
        total_known = len(KNOWN_METRICS)
        coverage_percent = round((len([m for m in KNOWN_METRICS if m in eligible_scores]) / total_known) * 100.0, 1) if total_known > 0 else 0.0
        is_complete = len(missing_metrics) == 0 and len(eligible_scores) > 0

        if not eligible_scores:
            overall_score: Optional[float] = None
            risk_level = "UNKNOWN"
        else:
            overall_score = self.scorer.calculate_overall_trust_score(eligible_scores)
            if overall_score >= 90.0:
                risk_level = "LOW"
            elif overall_score >= 75.0:
                risk_level = "MEDIUM"
            elif overall_score >= 50.0:
                risk_level = "HIGH"
            else:
                risk_level = "CRITICAL"

        confidence = self.confidence_calc.calculate_confidence(aggregated)

        # Identify major weaknesses (eligible metrics scoring < 75%)
        major_weaknesses = []
        for metric, score in eligible_scores.items():
            if score < 75.0:
                raw_res = metric_results.get(metric) if isinstance(metric_results, dict) else {}
                raw_risk = raw_res.get("risk_level", "high") if isinstance(raw_res, dict) else "high"
                major_weaknesses.append({
                    "metric": metric,
                    "score": score,
                    "risk_level": raw_risk,
                })

        metric_statuses = {m: item["status"] for m, item in aggregated.items()}

        return {
            "overall_trust_score": overall_score,
            "metric_scores": eligible_scores,
            "metric_statuses": metric_statuses,
            "confidence": confidence,
            "risk_level": risk_level,
            "major_weaknesses": major_weaknesses,
            "metrics_evaluated_count": len(eligible_scores),
            "is_complete": is_complete,
            "evaluation_coverage": {
                "executed": len([m for m in KNOWN_METRICS if m in eligible_scores]),
                "total": total_known,
                "percent": coverage_percent,
                "executed_metrics": executed_metrics,
                "missing_metrics": missing_metrics,
            },
            "missing_metrics": missing_metrics,
            "scoring_policy_version": SCORING_POLICY_VERSION,
            "weights_applied": self.scorer.weight_manager.get_weights(),
        }
