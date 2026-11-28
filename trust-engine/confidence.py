from typing import Dict, Any


class ConfidenceCalculator:
    """Calculates statistical confidence score (0-100%) based on valid tested sample size and metric coverage."""

    def calculate_confidence(self, metric_results: Dict[str, Dict[str, Any]]) -> float:
        valid_metrics = [
            r for r in metric_results.values()
            if isinstance(r, dict)
            and r.get("score") is not None
            and not r.get("error")
            and str(r.get("status", "")).upper() not in ("NOT_TESTED", "ERROR")
        ]
        total_tests = sum(r.get("tests_total", 0) or 0 for r in valid_metrics)
        metrics_tested = len(valid_metrics)

        if total_tests == 0 or metrics_tested == 0:
            return 0.0

        sample_factor = min(1.0, total_tests / 50.0)
        coverage_factor = min(1.0, metrics_tested / 7.0)

        confidence = (0.6 * sample_factor + 0.4 * coverage_factor) * 100.0
        return round(confidence, 1)
