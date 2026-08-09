from typing import Dict, Any, Optional
from trust_engine.weights import WeightManager, DEFAULT_METRIC_WEIGHTS


class TrustScorer:
    """Calculates overall weighted Trust Score from individual metric scores."""

    def __init__(self, weights: Optional[Dict[str, float]] = None):
        self.weight_manager = WeightManager(weights or DEFAULT_METRIC_WEIGHTS)

    def calculate_overall_trust_score(self, metric_scores: Dict[str, float]) -> float:
        weights = self.weight_manager.get_weights()
        total_score = 0.0
        applied_weight = 0.0

        for metric, score in metric_scores.items():
            w = weights.get(metric, 0.0)
            total_score += score * w
            applied_weight += w

        if applied_weight == 0:
            return 0.0

        final_score = total_score / applied_weight
        return round(final_score, 1)
