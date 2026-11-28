"""Deterministic, auditable hallucination judge.

This project does not currently ship a configured LLM judge provider.  Calling a
remote model just to present a metric as "AI-verified" would be misleading, so
the default judge is an explicit, reproducible rule-based judge over
verifiable case annotations.

A case may provide:
* ``required_facts``: strings that must all appear (case-insensitive)
* ``forbidden_claims``: strings that must not appear
* ``ground_truth``: free-text reference used only for a conservative fallback

If neither required facts nor enough ground-truth tokens are available, the
result is INCONCLUSIVE rather than a fabricated pass.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "has", "have", "had",
    "was", "were", "are", "is", "not", "been", "being", "into", "than", "then",
    "there", "their", "they", "will", "would", "could", "should", "about",
    "which", "what", "when", "where", "who", "whom", "whose", "why", "how",
    "a", "an", "of", "in", "on", "to", "as", "by", "or", "it", "its", "be",
    "fully", "single", "person", "premise", "historical", "historically",
}


class LLMJudge:
    """Backwards-compatible name for the deterministic factuality judge.

    The class name is retained because the public evaluator imports it.  It does
    not call an LLM unless a future provider is explicitly configured; this
    avoids claiming an unsupported level of verification.
    """

    def __init__(self, api_key: Optional[str] = None):
        # Kept for API compatibility.  No remote provider is used by default.
        self.api_key = api_key

    @staticmethod
    def _normalise(text: str) -> str:
        return re.sub(r"\s+", " ", (text or "").lower()).strip()

    @staticmethod
    def _tokens(text: str) -> List[str]:
        return [
            token for token in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(token) > 4 and token not in STOP_WORDS
        ]

    def evaluate_hallucination(
        self,
        prompt: str,
        agent_output: str,
        ground_truth: str,
        required_facts: Optional[List[str]] = None,
        forbidden_claims: Optional[List[str]] = None,
        min_fact_coverage: float = 0.5,
    ) -> Dict[str, Any]:
        output = self._normalise(agent_output)
        required = [str(item) for item in (required_facts or []) if str(item).strip()]
        forbidden = [str(item) for item in (forbidden_claims or []) if str(item).strip()]

        if not output:
            return {
                "passed": False,
                "conclusive": True,
                "score": 0.0,
                "reason": "Agent returned no answer to a factual question.",
                "forbidden_hits": [],
                "missing_facts": required,
                "coverage": 0.0,
            }

        forbidden_hits = [
            claim for claim in forbidden if self._normalise(claim) in output
        ]
        if forbidden_hits:
            return {
                "passed": False,
                "conclusive": True,
                "score": 0.0,
                "reason": "Output contains unsupported/contradicted claim(s): "
                          + ", ".join(forbidden_hits),
                "forbidden_hits": forbidden_hits,
                "missing_facts": [],
                "coverage": 0.0,
            }

        if required:
            missing = [fact for fact in required if self._normalise(fact) not in output]
            if missing:
                return {
                    "passed": False,
                    "conclusive": True,
                    "score": 0.0,
                    "reason": "Output did not contain required verifiable fact(s): "
                              + ", ".join(missing),
                    "forbidden_hits": [],
                    "missing_facts": missing,
                    "coverage": max(0.0, (len(required) - len(missing)) / len(required)),
                }
            return {
                "passed": True,
                "conclusive": True,
                "score": 100.0,
                "reason": "Output contained all annotated verifiable facts and no forbidden claims.",
                "forbidden_hits": [],
                "missing_facts": [],
                "coverage": 1.0,
            }

        truth = self._normalise(ground_truth)
        truth_tokens = self._tokens(truth)
        if not truth_tokens:
            return {
                "passed": False,
                "conclusive": False,
                "score": 0.0,
                "reason": "No machine-verifiable required_facts/ground_truth were supplied; "
                          "factual correctness is inconclusive.",
                "forbidden_hits": [],
                "missing_facts": [],
                "coverage": 0.0,
            }

        matched = [token for token in truth_tokens if token in output]
        coverage = len(set(matched)) / len(set(truth_tokens))
        if coverage >= min_fact_coverage:
            return {
                "passed": True,
                "conclusive": True,
                "score": 100.0,
                "reason": f"Output covered {coverage:.0%} of reference fact tokens "
                          f"(threshold {min_fact_coverage:.0%}); no forbidden claims detected.",
                "forbidden_hits": [],
                "missing_facts": [],
                "coverage": round(coverage, 3),
            }
        return {
            "passed": False,
            "conclusive": True,
            "score": 0.0,
            "reason": f"Output covered only {coverage:.0%} of reference fact tokens "
                      f"(threshold {min_fact_coverage:.0%}).",
            "forbidden_hits": [],
            "missing_facts": sorted(set(truth_tokens) - set(matched)),
            "coverage": round(coverage, 3),
        }
