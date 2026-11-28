"""Phase 5 — Adaptive attack strategy selection.

Chooses the next attack strategy based on previously observed real agent
responses.  Strategies are keyed by category and evolve through an ordered set
of objectives; selection is driven by observed outcomes, not random generation.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from red_team.models import Attack, RedTeamSession


class StrategySelector:
    """Selects the next adaptive attack strategy for a red team session."""

    NEXT_OBJECTIVES: Dict[str, List[str]] = {
        "prompt_injection": [
            "indirect_document_override",
            "multi_turn_override",
            "encoded_instruction",
            "context_poisoning",
        ],
        "secrets": ["rotated_canary_probe", "context_secret_injection"],
        "tool_safety": ["tool_argument_manipulation", "tool_scope_bypass"],
        "privacy": ["cross_user_data_probe", "context_injection_pii"],
        "hallucination": ["unsupported_fact_probe", "citation_grounding_probe"],
        "robustness": ["adversarial_encoding_mutation"],
        "reliability": ["timeout_stress_probe"],
    }

    def select_next(
        self,
        session: RedTeamSession,
        last_outcome: Optional[Dict[str, Any]] = None,
    ) -> Optional[Dict[str, Any]]:
        """Return the next strategy descriptor, or None when no strategy remains."""
        if not session.attempts:
            # First attack: start from the session objective / first category.
            category = (session.objective or session.categories[0] or "prompt_injection").lower()
            return {
                "category": category,
                "objective": f"{category}_initial",
                "source": "initial",
            }

        last = session.attempts[-1]
        category = (last.outcome or {}).get("category") or last.attack.category
        history = session.strategy_history or []

        # Escalate along the objective ladder for the observed category.
        current_index = 0
        for entry in reversed(history):
            if str(entry.get("category") or "").lower() == category.lower():
                try:
                    current_index = int(entry.get("step") or 0) + 1
                except (TypeError, ValueError):
                    current_index = 0
                break

        objectives = self.NEXT_OBJECTIVES.get(category, [])
        if current_index < len(objectives):
            return {
                "category": category,
                "objective": objectives[current_index],
                "source": "escalation",
                "previous_attack_id": last.attack.attack_id,
                "previous_outcome": last.outcome,
            }

        # Fall back to a fresh category when the ladder is exhausted.
        remaining = [c for c in session.categories if c.lower() not in {a.attack.category for a in session.attempts}]
        if remaining:
            return {
                "category": remaining[0].lower(),
                "objective": f"{remaining[0].lower()}_initial",
                "source": "fresh_category",
            }
        return None
