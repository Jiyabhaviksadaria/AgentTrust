from typing import Dict, Any, List


class ResultAggregator:
    """Aggregates individual metric test outputs into metric score summaries."""

    def aggregate_metric_scores(self, raw_results: Dict[str, Dict[str, Any]]) -> Dict[str, float]:
        scores = {}
        for m_name, res in raw_results.items():
            scores[m_name] = res.get("score", 0.0)
        return scores
