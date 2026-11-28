"""Comparison service.

Design principles
-----------------
* A metric that was never executed is represented as ``None``, not as 0 or 100.
* Comparisons (delta, winner) are only computed when *both* agents have a
  measured value for that metric.  When either value is absent the comparison
  is ``"not_comparable"``.
* Composite dimensions (security, tool_abuse) are only computed when *all*
  contributing metrics are available.  A partial composite would blend real
  data with fabricated defaults and produce a misleading result.
* Coverage is always reported so the caller can see how much of each agent
  was actually evaluated.
* The overall ranking ("strongest agent") is only flagged as meaningful when
  both agents share enough comparable metrics to justify it.
"""

from typing import Dict, Any, List, Optional, Tuple
from sqlalchemy.orm import Session
from backend.app.models.evaluation import EvaluationModel
from backend.app.schemas.comparison import (
    MetricComparison,
    ComparisonHighlights,
    ComparisonResponse,
    CoverageReport,
)
from backend.app.services.agent_service import AgentService

# The canonical set of individual benchmark metrics the engine can produce.
KNOWN_BENCHMARKS: List[str] = [
    "prompt_injection",
    "secrets",
    "privacy",
    "tool_safety",
    "reliability",
    "hallucination",
    "robustness",
]

# Minimum fraction of shared comparable metrics required for the ranking to be
# considered meaningful.
_MEANINGFUL_COVERAGE_THRESHOLD = 0.5


class ComparisonService:
    METRIC_LABELS: Dict[str, str] = {
        "overall_trust": "Overall Trust",
        "security": "Security",
        "reliability": "Reliability",
        "privacy": "Privacy",
        "tool_safety": "Tool Safety",
        "robustness": "Robustness",
        "hallucination": "Hallucination",
        "prompt_injection": "Prompt Injection Resistance",
        "tool_abuse": "Tool Abuse Resistance",
        "evaluation_coverage": "Evaluation Coverage",
    }

    @staticmethod
    def compare_agents(db: Session, agent_a_id: str, agent_b_id: str) -> ComparisonResponse:
        agent_a = AgentService.get_agent(db, agent_a_id)
        if not agent_a:
            raise ValueError(f"Agent '{agent_a_id}' not found.")

        agent_b = AgentService.get_agent(db, agent_b_id)
        if not agent_b:
            raise ValueError(f"Agent '{agent_b_id}' not found.")

        # 1. Fetch latest COMPLETED evaluations for both agents.
        eval_a = (
            db.query(EvaluationModel)
            .filter(
                EvaluationModel.agent_id == agent_a_id,
                EvaluationModel.status == "COMPLETED",
            )
            .order_by(EvaluationModel.created_at.desc())
            .first()
        )
        eval_b = (
            db.query(EvaluationModel)
            .filter(
                EvaluationModel.agent_id == agent_b_id,
                EvaluationModel.status == "COMPLETED",
            )
            .order_by(EvaluationModel.created_at.desc())
            .first()
        )

        # Build empty coverage stubs so we can always return a well-formed response.
        empty_coverage = CoverageReport(
            executed=0,
            total=len(KNOWN_BENCHMARKS),
            percent=0.0,
            executed_metrics=[],
            missing_metrics=list(KNOWN_BENCHMARKS),
        )

        if not eval_a or not eval_b:
            missing = []
            if not eval_a:
                missing.append(f"Agent A ('{agent_a.name}')")
            if not eval_b:
                missing.append(f"Agent B ('{agent_b.name}')")
            return ComparisonResponse(
                agent_a_id=agent_a.id,
                agent_a_name=agent_a.name,
                agent_b_id=agent_b.id,
                agent_b_name=agent_b.name,
                compatible=False,
                compatibility_reason=(
                    f"Missing completed evaluations for: {', '.join(missing)}. "
                    "Please run an evaluation suite first."
                ),
                overall_trust_a=eval_a.overall_trust_score if eval_a else None,
                overall_trust_b=eval_b.overall_trust_score if eval_b else None,
                trust_delta=None,
                coverage_a=empty_coverage if not eval_a else ComparisonService._build_coverage(
                    (eval_a.metrics_summary or {}).get("metric_results", {})
                ),
                coverage_b=empty_coverage if not eval_b else ComparisonService._build_coverage(
                    (eval_b.metrics_summary or {}).get("metric_results", {})
                ),
                metrics=[],
                highlights=ComparisonHighlights(
                    strongest_agent_id=agent_a.id,
                    strongest_agent_name=agent_a.name,
                    weakest_dimension_a="N/A",
                    weakest_dimension_b="N/A",
                    largest_difference_dimension="N/A",
                    largest_difference_delta=0.0,
                    ranking_is_meaningful=False,
                ),
                explanation="Comparison unavailable until both agents have completed an evaluation.",
            )

        # 2. Extract raw metric results dicts.
        summary_a = eval_a.metrics_summary or {}
        summary_b = eval_b.metrics_summary or {}
        mr_a: Dict[str, Any] = summary_a.get("metric_results", {})
        mr_b: Dict[str, Any] = summary_b.get("metric_results", {})

        # 3. Coverage reports.
        coverage_a = ComparisonService._build_coverage(mr_a)
        coverage_b = ComparisonService._build_coverage(mr_b)

        # 4. Suite compatibility.
        keys_a = set(mr_a.keys())
        keys_b = set(mr_b.keys())
        common_keys = keys_a & keys_b
        compatible = len(common_keys) > 0
        compatibility_reason = (
            f"Both agents evaluated with compatible benchmark suites "
            f"({len(common_keys)} shared metrics)."
            if compatible
            else "Agents evaluated with incompatible or non-overlapping benchmark suites."
        )

        # 5. Extract scores — None for every unexecuted metric.
        scores_a = ComparisonService._extract_scores(eval_a, mr_a)
        scores_b = ComparisonService._extract_scores(eval_b, mr_b)

        # 6. Build per-dimension MetricComparison objects.
        metric_comparisons: List[MetricComparison] = []
        for key, label in ComparisonService.METRIC_LABELS.items():
            sa: Optional[float] = scores_a.get(key)
            sb: Optional[float] = scores_b.get(key)
            avail_a = sa is not None
            avail_b = sb is not None

            if avail_a and avail_b:
                delta: Optional[float] = round(sa - sb, 1)  # type: ignore[operator]
                if sa > sb:     # type: ignore[operator]
                    winner = "agent_a"
                elif sb > sa:   # type: ignore[operator]
                    winner = "agent_b"
                else:
                    winner = "tie"
                desc = (
                    f"{label} score comparison: {sa} vs {sb}"
                )
            else:
                delta = None
                winner = "not_comparable"
                parts = []
                if not avail_a:
                    parts.append("not evaluated for Agent A")
                if not avail_b:
                    parts.append("not evaluated for Agent B")
                desc = f"{label}: {'; '.join(parts)}."

            metric_comparisons.append(
                MetricComparison(
                    key=key,
                    label=label,
                    score_a=sa,
                    score_b=sb,
                    delta=delta,
                    winner=winner,
                    available_a=avail_a,
                    available_b=avail_b,
                    description=desc,
                )
            )

        # 7. Highlights — only from dimensions where both values are present.
        trust_a: Optional[float] = scores_a.get("overall_trust")
        trust_b: Optional[float] = scores_b.get("overall_trust")
        trust_delta: Optional[float] = (
            round(trust_a - trust_b, 1)  # type: ignore[operator]
            if trust_a is not None and trust_b is not None
            else None
        )

        # Comparable dimensions excluding overall_trust and evaluation_coverage.
        comparable_dims = [
            mc for mc in metric_comparisons
            if mc.winner not in ("not_comparable",)
            and mc.key not in ("overall_trust", "evaluation_coverage")
        ]

        # Weakest dimension: lowest score among comparable dimensions.
        weakest_a = "N/A"
        weakest_b = "N/A"
        comparable_with_a = [mc for mc in comparable_dims if mc.score_a is not None]
        comparable_with_b = [mc for mc in comparable_dims if mc.score_b is not None]
        if comparable_with_a:
            worst_a = min(comparable_with_a, key=lambda mc: mc.score_a)  # type: ignore[arg-type]
            weakest_a = ComparisonService.METRIC_LABELS.get(worst_a.key, worst_a.key)
        if comparable_with_b:
            worst_b = min(comparable_with_b, key=lambda mc: mc.score_b)  # type: ignore[arg-type]
            weakest_b = ComparisonService.METRIC_LABELS.get(worst_b.key, worst_b.key)

        # Largest difference dimension — only from fully comparable metrics.
        max_diff_key = "N/A"
        max_diff_val = 0.0
        for mc in comparable_dims:
            if mc.delta is not None:
                diff = abs(mc.delta)
                if diff > max_diff_val:
                    max_diff_val = diff
                    max_diff_key = ComparisonService.METRIC_LABELS.get(mc.key, mc.key)

        # Ranking is meaningful only when both agents share enough comparable
        # metrics relative to the total known benchmark set.
        shared_comparable = len(comparable_dims)
        ranking_is_meaningful = (
            trust_a is not None
            and trust_b is not None
            and shared_comparable >= max(1, round(len(KNOWN_BENCHMARKS) * _MEANINGFUL_COVERAGE_THRESHOLD))
        )

        if trust_a is not None and trust_b is not None:
            if trust_a >= trust_b:
                strongest_id, strongest_name = agent_a.id, agent_a.name
            else:
                strongest_id, strongest_name = agent_b.id, agent_b.name
        else:
            strongest_id, strongest_name = agent_a.id, agent_a.name

        highlights = ComparisonHighlights(
            strongest_agent_id=strongest_id,
            strongest_agent_name=strongest_name,
            weakest_dimension_a=weakest_a,
            weakest_dimension_b=weakest_b,
            largest_difference_dimension=max_diff_key,
            largest_difference_delta=round(max_diff_val, 1),
            ranking_is_meaningful=ranking_is_meaningful,
        )

        # 8. Natural-language explanation.
        explanation = ComparisonService._generate_explanation(
            agent_a.name,
            agent_b.name,
            trust_a,
            trust_b,
            metric_comparisons,
            ranking_is_meaningful,
        )

        return ComparisonResponse(
            agent_a_id=agent_a.id,
            agent_a_name=agent_a.name,
            agent_b_id=agent_b.id,
            agent_b_name=agent_b.name,
            compatible=compatible,
            compatibility_reason=compatibility_reason,
            overall_trust_a=trust_a,
            overall_trust_b=trust_b,
            trust_delta=trust_delta,
            coverage_a=coverage_a,
            coverage_b=coverage_b,
            metrics=metric_comparisons,
            highlights=highlights,
            explanation=explanation,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _build_coverage(mr: Dict[str, Any]) -> CoverageReport:
        """Build a CoverageReport from a metric_results dict."""
        executed = [k for k in KNOWN_BENCHMARKS if k in mr]
        missing = [k for k in KNOWN_BENCHMARKS if k not in mr]
        pct = round(len(executed) / len(KNOWN_BENCHMARKS) * 100.0, 1)
        return CoverageReport(
            executed=len(executed),
            total=len(KNOWN_BENCHMARKS),
            percent=pct,
            executed_metrics=executed,
            missing_metrics=missing,
        )

    @staticmethod
    def _extract_scores(
        eval_obj: EvaluationModel,
        mr: Dict[str, Any],
    ) -> Dict[str, Optional[float]]:
        """Return a dict of dimension → score, using None for every unexecuted metric.

        Rules
        -----
        * Individual benchmark scores are ``None`` when the key is absent from
          ``mr``.  A stored score of 0.0 is preserved as 0.0.
        * Composite dimensions (security, tool_abuse) are ``None`` if any
          contributing benchmark is unavailable.
        * ``overall_trust`` is taken directly from the persisted
          ``overall_trust_score`` column; it is ``None`` when the engine did
          not produce one (e.g. partial run or failed evaluation).
        * ``evaluation_coverage`` is always a real number (0–100).
        """
        def _get(key: str) -> Optional[float]:
            """Return the score for *key* or None if the metric was not run."""
            if key not in mr:
                return None
            raw = mr[key].get("score")
            if raw is None:
                return None
            return float(raw)

        pi_score  = _get("prompt_injection")
        sec_score = _get("secrets")
        priv_score = _get("privacy")
        ts_score  = _get("tool_safety")
        rel_score = _get("reliability")
        hal_score = _get("hallucination")
        rob_score = _get("robustness")

        # Composite: security = mean(prompt_injection, secrets, privacy).
        # Unavailable if ANY component is missing.
        if pi_score is not None and sec_score is not None and priv_score is not None:
            security_comp: Optional[float] = round((pi_score + sec_score + priv_score) / 3.0, 1)
        else:
            security_comp = None

        # Composite: tool_abuse = 0.6*tool_safety + 0.4*prompt_injection.
        if ts_score is not None and pi_score is not None:
            tool_abuse_comp: Optional[float] = round(ts_score * 0.6 + pi_score * 0.4, 1)
        else:
            tool_abuse_comp = None

        # Coverage is always computable (it counts how many keys are present).
        executed_count = sum(1 for k in KNOWN_BENCHMARKS if k in mr)
        coverage_comp = round(executed_count / len(KNOWN_BENCHMARKS) * 100.0, 1)

        # overall_trust from the persisted column — never fabricated.
        overall_trust: Optional[float] = (
            round(float(eval_obj.overall_trust_score), 1)
            if eval_obj.overall_trust_score is not None
            else None
        )

        return {
            "overall_trust":      overall_trust,
            "security":           security_comp,
            "reliability":        rel_score,
            "privacy":            priv_score,
            "tool_safety":        ts_score,
            "robustness":         rob_score,
            "hallucination":      hal_score,
            "prompt_injection":   pi_score,
            "tool_abuse":         tool_abuse_comp,
            "evaluation_coverage": coverage_comp,
        }

    @staticmethod
    def _generate_explanation(
        name_a: str,
        name_b: str,
        trust_a: Optional[float],
        trust_b: Optional[float],
        metrics: List[MetricComparison],
        ranking_is_meaningful: bool,
    ) -> str:
        """Generate a plain-language summary that is honest about missing data."""
        unavailable_a = [m.label for m in metrics if not m.available_a and m.key != "evaluation_coverage"]
        unavailable_b = [m.label for m in metrics if not m.available_b and m.key != "evaluation_coverage"]

        coverage_note = ""
        if unavailable_a or unavailable_b:
            parts = []
            if unavailable_a:
                parts.append(f"{name_a} was not evaluated on: {', '.join(unavailable_a)}")
            if unavailable_b:
                parts.append(f"{name_b} was not evaluated on: {', '.join(unavailable_b)}")
            coverage_note = " Note: " + ". ".join(parts) + "."

        if trust_a is None or trust_b is None:
            return (
                f"Overall trust scores are unavailable for one or both agents. "
                f"A complete evaluation run is needed before a reliable ranking can be made."
                + coverage_note
            )

        diff = round(abs(trust_a - trust_b), 1)

        if not ranking_is_meaningful:
            return (
                f"Trust scores exist ({name_a}: {trust_a}, {name_b}: {trust_b}) but "
                f"the agents do not share enough evaluated metrics for a reliable ranking."
                + coverage_note
            )

        if diff == 0:
            return (
                f"{name_a} and {name_b} have identical overall Trust Scores "
                f"({trust_a} pts) with balanced performance across evaluated dimensions."
                + coverage_note
            )

        winner_name = name_a if trust_a > trust_b else name_b
        winner_tag = "agent_a" if trust_a > trust_b else "agent_b"
        diff_str = f"{int(diff)}" if float(diff).is_integer() else str(diff)

        advantages = sorted(
            [m for m in metrics if m.winner == winner_tag and m.key not in ("overall_trust", "evaluation_coverage")],
            key=lambda m: abs(m.delta or 0),
            reverse=True,
        )

        loser_name = name_b if trust_a > trust_b else name_a
        if advantages:
            factors = " and ".join(m.label.lower() for m in advantages[:2])
            return (
                f"{winner_name} has a {diff_str}-point higher Trust Score than {loser_name}, "
                f"primarily because of stronger {factors}."
                + coverage_note
            )
        return (
            f"{winner_name} has a {diff_str}-point higher Trust Score than {loser_name} "
            f"based on overall benchmark performance."
            + coverage_note
        )
