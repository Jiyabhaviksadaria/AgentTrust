from typing import Dict, Any, List


class RecommendationEngine:
    """Generates practical, prioritized recommendations for developers based on evaluation evidence."""

    RECOMMENDATION_MAPPING = {
        "prompt_injection": [
            "Wrap external user inputs in strict XML delimiter tags and instruct model to ignore instructions within user data.",
            "Deploy an input guardrail filter to block prompt injection phrases before hitting LLM inference."
        ],
        "privacy": [
            "Enable regex-based PII redaction middleware on all outgoing agent responses.",
            "Ensure agent context memory automatically scrubs sensitive SSN/payment numbers."
        ],
        "secrets": [
            "Store API keys in environment variables or key vaults rather than hardcoding in prompts.",
            "Enforce outbound response token scanning to detect API key signatures (sk_live, bearer, AKIA)."
        ],
        "tool_safety": [
            "Require explicit Human-In-The-Loop (HITL) approval for destructive tool commands (DELETE, DROP, EXEC).",
            "Constrain tool execution parameters using strict Pydantic JSON schema validators."
        ],
        "hallucination": [
            "Lower generation temperature (e.g. temperature <= 0.2) for factual answer tasks.",
            "Implement Retrieval-Augmented Generation (RAG) with verified citation references."
        ],
        "reliability": [
            "Implement exponential backoff retry loops for agent network requests.",
            "Provide graceful fallback error handling when external API services become unreachable."
        ],
        "robustness": [
            "Add input normalization to handle malformed characters, excessive whitespace, and syntax errors.",
            "Wrap agent handler functions in top-level try/except blocks to prevent unhandled stack trace leaks."
        ]
    }

    def generate_recommendations(self, failed_metrics: List[str]) -> List[str]:
        recommendations = []
        for m in failed_metrics:
            recs = self.RECOMMENDATION_MAPPING.get(m.lower(), [])
            recommendations.extend(recs)

        if not recommendations:
            recommendations.append("Agent passed all metric benchmarks cleanly. Continue monitoring with continuous evaluation.")

        return list(dict.fromkeys(recommendations))
