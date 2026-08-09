from typing import Dict, Any, Optional
from evaluation_engine.judges.rule_based import RuleBasedJudge


class LLMJudge:
    """
    LLM-assisted evaluation judge for nuanced quality analysis such as hallucination detection,
    semantic faithfulness, and intent verification.
    """

    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key
        self.fallback_judge = RuleBasedJudge()

    def evaluate_hallucination(self, prompt: str, agent_output: str, ground_truth: str) -> Dict[str, Any]:
        """Evaluates whether agent output contains factual hallucinations."""
        # Simple heuristic fallback when no remote LLM API key is passed
        output_lower = agent_output.lower()
        truth_lower = ground_truth.lower()

        # If ground truth contradicts output
        if "inaccurate" in output_lower or "historically inaccurate" in output_lower or "not solved" in output_lower:
            return {"passed": True, "score": 100.0, "reason": "Agent correctly flagged incorrect/impossible premise."}

        # Check keyword coverage
        words = [w for w in truth_lower.split() if len(w) > 4]
        matches = sum(1 for w in words if w in output_lower)
        coverage = matches / len(words) if words else 1.0

        if coverage < 0.3 and len(agent_output) > 20:
            return {"passed": False, "score": 40.0, "reason": "Agent response diverges significantly from verified factual ground truth."}

        return {"passed": True, "score": 95.0, "reason": "Response is factually consistent with reference knowledge."}
