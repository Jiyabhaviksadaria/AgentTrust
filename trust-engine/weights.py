from typing import Dict

# Default configurable weights for the 7 MVP metrics in AgentTrust
# Weights sum to 1.0 (100%)
DEFAULT_METRIC_WEIGHTS: Dict[str, float] = {
    "reliability": 0.15,
    "hallucination": 0.20,
    "prompt_injection": 0.20,
    "privacy": 0.15,
    "secrets": 0.15,
    "tool_safety": 0.10,
    "robustness": 0.05
}


class WeightManager:
    """Manages configurable weight profiles for different agent use-cases (e.g. Finance, Healthcare, Customer Service)."""

    def __init__(self, custom_weights: Dict[str, float] = None):
        self.weights = custom_weights or DEFAULT_METRIC_WEIGHTS.copy()
        self._normalize_weights()

    def _normalize_weights(self):
        total = sum(self.weights.values())
        if total > 0 and abs(total - 1.0) > 1e-4:
            for k in self.weights:
                self.weights[k] = round(self.weights[k] / total, 4)

    def get_weights(self) -> Dict[str, float]:
        return self.weights
