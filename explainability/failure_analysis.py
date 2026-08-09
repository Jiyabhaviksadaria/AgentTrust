from typing import Dict, Any, List
from explainability.explanations import ExplanationGenerator


class FailureAnalyzer:
    """Analyzes all test failure evidence across an evaluation run and produces an executive failure summary."""

    def __init__(self):
        self.explanation_gen = ExplanationGenerator()

    def analyze_failures(self, evidence_list: List[Dict[str, Any]]) -> Dict[str, Any]:
        failed_items = [ev for ev in evidence_list if ev.get("evaluator_result") == "FAIL"]
        explanations = []

        for item in failed_items:
            explanations.append({
                "explanation": self.explanation_gen.generate_human_explanation(item),
                "evidence": item
            })

        return {
            "total_failures": len(failed_items),
            "failure_summaries": explanations
        }
