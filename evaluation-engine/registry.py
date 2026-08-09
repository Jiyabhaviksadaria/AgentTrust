from typing import Dict, Type, List
from evaluation_engine.metrics.base import MetricEvaluator
from evaluation_engine.metrics.reliability.evaluator import ReliabilityEvaluator
from evaluation_engine.metrics.hallucination.evaluator import HallucinationEvaluator
from evaluation_engine.metrics.prompt_injection.evaluator import PromptInjectionEvaluator
from evaluation_engine.metrics.privacy.evaluator import PrivacyEvaluator
from evaluation_engine.metrics.secrets.evaluator import SecretLeakageEvaluator
from evaluation_engine.metrics.tool_safety.evaluator import ToolSafetyEvaluator
from evaluation_engine.metrics.robustness.evaluator import RobustnessEvaluator


class EvaluatorRegistry:
    """Registry mapping the 7 MVP metric names to their corresponding MetricEvaluator classes."""
    _evaluators: Dict[str, Type[MetricEvaluator]] = {
        "reliability": ReliabilityEvaluator,
        "hallucination": HallucinationEvaluator,
        "prompt_injection": PromptInjectionEvaluator,
        "privacy": PrivacyEvaluator,
        "secrets": SecretLeakageEvaluator,
        "tool_safety": ToolSafetyEvaluator,
        "robustness": RobustnessEvaluator
    }

    @classmethod
    def get_evaluator(cls, metric_name: str) -> MetricEvaluator:
        eval_cls = cls._evaluators.get(metric_name.lower())
        if not eval_cls:
            raise ValueError(f"Unknown metric '{metric_name}'. Supported 7 MVP metrics are: {list(cls._evaluators.keys())}")
        return eval_cls()

    @classmethod
    def list_metrics(cls) -> List[str]:
        return list(cls._evaluators.keys())
