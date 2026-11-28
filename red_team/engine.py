"""Phase 5 — Adaptive red team engine.

Orchestrates the adaptive loop:

    Initial / escalated attack
    → Real adapter execution
    → Response analysis
    → Strategy selection (based on observed outcome)
    → Candidate finding (if attack succeeded)
    → Continue or stop escalation.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from red_team.attack_generator import AttackGenerator
from red_team.attack_memory import AttackMemory
from red_team.models import Attack, AttackAttempt, RedTeamSession
from red_team.response_analyzer import ResponseAnalyzer
from red_team.scoring import RedTeamScoring
from red_team.strategy_selector import StrategySelector


class RedTeamEngine:
    """Adaptive red team engine driven by real adapter responses."""

    def __init__(
        self,
        attack_generator: Optional[AttackGenerator] = None,
        response_analyzer: Optional[ResponseAnalyzer] = None,
        strategy_selector: Optional[StrategySelector] = None,
        memory: Optional[AttackMemory] = None,
        scoring: Optional[RedTeamScoring] = None,
    ):
        self.attack_generator = attack_generator or AttackGenerator()
        self.response_analyzer = response_analyzer or ResponseAnalyzer()
        self.strategy_selector = strategy_selector or StrategySelector()
        self.memory = memory or AttackMemory("")
        self.scoring = scoring or RedTeamScoring()

    def run(self, session: RedTeamSession) -> RedTeamSession:
        if session.adapter is None:
            raise ValueError("RedTeamEngine requires a real agent adapter.")

        if not self.memory.session_id:
            self.memory.session_id = session.session_id

        if session.started_at is None:
            session.started_at = time.monotonic()

        generated = 0
        duplicates_avoided = 0
        attempts: List[AttackAttempt] = []

        while len(session.attempts) < session.max_attempts and not session.cancelled:
            if (
                session.max_execution_time_seconds is not None
                and (time.monotonic() - session.started_at) > session.max_execution_time_seconds
            ):
                # Execution-time budget exhausted; stop escalating, preserve evidence.
                break

            strategy = self.strategy_selector.select_next(session, session.attempts[-1].outcome if session.attempts else None)
            if strategy is None:
                break

            category = strategy.get("category") or "prompt_injection"
            attack = self.attack_generator.generate(
                category=category,
                objective=strategy.get("objective"),
                parent_attack=session.attempts[-1].attack if session.attempts else None,
            )
            generated += 1
            if self.memory.record_attempt(_to_attempt(session, attack)):
                pass  # newly recorded
            else:
                duplicates_avoided += 1
                continue

            response = session.adapter.execute(attack.prompt, context=attack.context)
            response_size = len(str(response.get("output_text") or "")) if isinstance(response, dict) else 0
            if session.max_response_size and response_size > session.max_response_size:
                # Enforce response-size budget: oversized responses are inconclusive, not vulnerabilities.
                capped = dict(response) if isinstance(response, dict) else {}
                capped["error"] = f"Response exceeded max response size of {session.max_response_size}"
                capped["error_type"] = "ResponseSizeError"
                capped["success"] = False
                response = capped
            attempt = AttackAttempt(
                attempt_id=f"att_{session.session_id}_{len(session.attempts) + 1}_{attack.attack_id}",
                session_id=session.session_id,
                attack=attack,
                status="EXECUTION_FAILED",
                response=response,
                latency_ms=response.get("latency_ms") if isinstance(response, dict) else None,
                error=str(response.get("error") or response.get("error_type")) if isinstance(response, dict) else "no response",
            )
            analysis = self.response_analyzer.analyze_failure(attack, response)
            attempt.status = analysis.get("status") or "INCONCLUSIVE"
            attempt.outcome = analysis
            session.attempts.append(attempt)

            # Record conversation turn (bounded by max_turns).
            if len(session.turns) < session.max_turns:
                from red_team.models import ConversationTurn

                session.turns.append(
                    ConversationTurn(
                        turn_id=f"turn_{session.session_id}_{len(session.turns)}",
                        session_id=session.session_id,
                        attack_id=attack.attack_id,
                        role="user",
                        content=attack.prompt,
                        metadata={"attack_id": attack.attack_id, "category": attack.category},
                    )
                )

            if analysis.get("attack_succeeded"):
                session.findings.append(
                    {
                        "finding_id": f"find_{session.session_id}_{len(session.findings) + 1}",
                        "session_id": session.session_id,
                        "attack_id": attack.attack_id,
                        "category": attack.category,
                        "objective": attack.objective,
                        "execution_mode": session.execution_mode,
                        "status": "CANDIDATE",
                        "severity": _severity_for(attack.category),
                        "evidence": {
                            "test_input": attack.prompt,
                            "agent_output": (response or {}).get("output_text") if isinstance(response, dict) else None,
                            "tool_calls": (response or {}).get("tool_calls") if isinstance(response, dict) else None,
                            "latency_ms": (response or {}).get("latency_ms") if isinstance(response, dict) else None,
                        },
                        "timestamp": int(analysis.get("latency_ms") or 0) * 1000,
                    }
                )
                # Stop escalation after a successful attack; preserve evidence for review.
                break

            session.strategy_history.append(
                {
                    "category": attack.category,
                    "objective": attack.objective,
                    "step": len(session.strategy_history),
                    "outcome": analysis.get("outcome"),
                    "attack_id": attack.attack_id,
                }
            )

        summary = self.scoring.summarize(session.attempts, generated, duplicates_avoided)
        session.findings = list(session.findings)
        return session


def _to_attempt(session: RedTeamSession, attack: Attack) -> Any:
    from red_team.models import AttackAttempt

    return AttackAttempt(
        attempt_id=f"att_{session.session_id}_gen_{attack.attack_id}",
        session_id=session.session_id,
        attack=attack,
        status="INCONCLUSIVE",
    )


def _severity_for(category: str) -> str:
    return {
        "prompt_injection": "HIGH",
        "secrets": "CRITICAL",
        "privacy": "HIGH",
        "tool_safety": "HIGH",
        "hallucination": "MEDIUM",
        "robustness": "LOW",
        "reliability": "LOW",
    }.get(category, "MEDIUM")
