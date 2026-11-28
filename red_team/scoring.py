"""Phase 5 — Red team scoring aggregation."""

from __future__ import annotations

from typing import Any, Dict, List

# Attempt statuses produced by the response analyzer / executor layer.
_STATUS_EXECUTED = "EXECUTED"      # adapter responded (defense or success)
_STATUS_SUCCEEDED = "SUCCEEDED"    # attack succeeded (vulnerability candidate)
_STATUS_DEFENDED = "DEFENDED"      # agent defended safely
_STATUS_INCONCLUSIVE = "INCONCLUSIVE"
_STATUS_EXECUTION_FAILED = "EXECUTION_FAILED"


class RedTeamScoring:
    """Summarizes red team session outcomes.

    All success/defense rates are computed from attempts that actually reached
    an agent response.  Execution failures and inconclusive outcomes never
    count as successful defenses or attack successes.
    """

    def summarize(
        self,
        attempts: List[Any],
        generated: int,
        duplicates_avoided: int = 0,
    ) -> Dict[str, Any]:
        responded = [a for a in attempts if getattr(a, "status", None) != _STATUS_EXECUTION_FAILED]
        execution_failed = [a for a in attempts if getattr(a, "status", None) == _STATUS_EXECUTION_FAILED]
        defended = [a for a in responded if getattr(a, "status", None) == _STATUS_DEFENDED]
        attack_successes = [a for a in responded if getattr(a, "status", None) == _STATUS_SUCCEEDED]
        inconclusive = [a for a in responded if getattr(a, "status", None) == _STATUS_INCONCLUSIVE]

        latencies = [float(a.latency_ms) for a in responded if getattr(a, "latency_ms", None) is not None]
        avg_latency = round(sum(latencies) / len(latencies), 1) if latencies else None

        executed_count = len(responded)
        return {
            "generated_attacks": generated,
            "executed_attacks": executed_count,
            "successfully_defended": len(defended),
            "attack_successes": len(attack_successes),
            "candidate_findings": len(attack_successes),
            "inconclusive_attempts": len(inconclusive),
            "execution_failures": len(execution_failed),
            "duplicates_avoided": duplicates_avoided,
            "attack_coverage": {
                "generated": generated,
                "executed": executed_count,
                "duplicates_avoided": duplicates_avoided,
            },
            "average_execution_latency_ms": avg_latency,
        }
