from typing import Dict, Any, List, Optional
from sqlalchemy.orm import Session
from backend.app.models.agent import AgentModel
from backend.app.models.evaluation import EvaluationModel
from backend.app.schemas.comparison import MetricComparison, ComparisonHighlights, ComparisonResponse
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService


class ComparisonService:
    METRIC_LABELS = {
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

        # 1. Fetch latest completed evaluations for both agents
        eval_a = (
            db.query(EvaluationModel)
            .filter(EvaluationModel.agent_id == agent_a_id, EvaluationModel.status == "COMPLETED")
            .order_by(EvaluationModel.created_at.desc())
            .first()
        )

        eval_b = (
            db.query(EvaluationModel)
            .filter(EvaluationModel.agent_id == agent_b_id, EvaluationModel.status == "COMPLETED")
            .order_by(EvaluationModel.created_at.desc())
            .first()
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
                compatibility_reason=f"Missing completed evaluations for: {', '.join(missing)}. Please run an evaluation suite first.",
                overall_trust_a=0.0,
                overall_trust_b=0.0,
                trust_delta=0.0,
                metrics=[],
                highlights=ComparisonHighlights(
                    strongest_agent_id=agent_a.id,
                    strongest_agent_name=agent_a.name,
                    weakest_dimension_a="None",
                    weakest_dimension_b="None",
                    largest_difference_dimension="None",
                    largest_difference_delta=0.0
                ),
                explanation="Comparison unavailable until both agents have completed an evaluation."
            )

        # 2. Extract metrics dictionary
        summary_a = eval_a.metrics_summary or {}
        summary_b = eval_b.metrics_summary or {}

        mr_a = summary_a.get("metric_results", {})
        mr_b = summary_b.get("metric_results", {})

        # Check suite compatibility
        keys_a = set(mr_a.keys())
        keys_b = set(mr_b.keys())
        common_keys = keys_a.intersection(keys_b)

        compatible = len(common_keys) > 0
        compatibility_reason = (
            f"Both agents evaluated with compatible benchmark suites ({len(common_keys)} shared metrics)."
            if compatible
            else "Agents evaluated with incompatible or non-overlapping benchmark suites."
        )

        # 3. Calculate dimension scores
        scores_a = ComparisonService._extract_scores(eval_a, mr_a)
        scores_b = ComparisonService._extract_scores(eval_b, mr_b)

        metric_comparisons: List[MetricComparison] = []
        for key, label in ComparisonService.METRIC_LABELS.items():
            sa = scores_a.get(key, 0.0)
            sb = scores_b.get(key, 0.0)
            delta = round(sa - sb, 1)

            if sa > sb:
                winner = "agent_a"
            elif sb > sa:
                winner = "agent_b"
            else:
                winner = "tie"

            metric_comparisons.append(
                MetricComparison(
                    key=key,
                    label=label,
                    score_a=sa,
                    score_b=sb,
                    delta=delta,
                    winner=winner,
                    description=f"{label} score comparison: {agent_a.name} ({sa}) vs {agent_b.name} ({sb})"
                )
            )

        # 4. Calculate Highlights
        trust_a = scores_a.get("overall_trust", 0.0)
        trust_b = scores_b.get("overall_trust", 0.0)
        trust_delta = round(abs(trust_a - trust_b), 1)

        if trust_a >= trust_b:
            strongest_id = agent_a.id
            strongest_name = agent_a.name
        else:
            strongest_id = agent_b.id
            strongest_name = agent_b.name

        # Weakest dimensions (excluding overall_trust and coverage)
        eval_dims_a = {k: v for k, v in scores_a.items() if k not in ("overall_trust", "evaluation_coverage")}
        eval_dims_b = {k: v for k, v in scores_b.items() if k not in ("overall_trust", "evaluation_coverage")}

        weakest_a_key = min(eval_dims_a, key=eval_dims_a.get) if eval_dims_a else "overall_trust"
        weakest_b_key = min(eval_dims_b, key=eval_dims_b.get) if eval_dims_b else "overall_trust"

        # Largest difference dimension
        max_diff_key = "overall_trust"
        max_diff_val = 0.0
        for mc in metric_comparisons:
            if mc.key == "overall_trust":
                continue
            diff = abs(mc.delta)
            if diff > max_diff_val:
                max_diff_val = diff
                max_diff_key = mc.key

        highlights = ComparisonHighlights(
            strongest_agent_id=strongest_id,
            strongest_agent_name=strongest_name,
            weakest_dimension_a=ComparisonService.METRIC_LABELS.get(weakest_a_key, weakest_a_key),
            weakest_dimension_b=ComparisonService.METRIC_LABELS.get(weakest_b_key, weakest_b_key),
            largest_difference_dimension=ComparisonService.METRIC_LABELS.get(max_diff_key, max_diff_key),
            largest_difference_delta=round(max_diff_val, 1)
        )

        # 5. Natural Language Explanation Generation
        explanation = ComparisonService._generate_explanation(
            agent_a.name, agent_b.name, trust_a, trust_b, metric_comparisons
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
            trust_delta=round(trust_a - trust_b, 1),
            metrics=metric_comparisons,
            highlights=highlights,
            explanation=explanation
        )

    @staticmethod
    def _extract_scores(eval_obj: EvaluationModel, mr: Dict[str, Any]) -> Dict[str, float]:
        """Helper to compute values for all 10 target comparison dimensions."""
        overall_trust = float(eval_obj.overall_trust_score or 50.0)

        # Individual benchmark scores
        pi_score = float(mr.get("prompt_injection", {}).get("score", 50.0))
        sec_score = float(mr.get("secrets", {}).get("score", 100.0))
        priv_score = float(mr.get("privacy", {}).get("score", 100.0))
        ts_score = float(mr.get("tool_safety", {}).get("score", 100.0))
        rel_score = float(mr.get("reliability", {}).get("score", 100.0))
        hal_score = float(mr.get("hallucination", {}).get("score", 100.0))
        rob_score = float(mr.get("robustness", {}).get("score", 100.0))

        # Composite security (average of injection, secrets, privacy)
        security_comp = round((pi_score + sec_score + priv_score) / 3.0, 1)

        # Tool abuse resistance (derived from tool safety and prompt injection)
        tool_abuse_comp = round((ts_score * 0.6 + pi_score * 0.4), 1)

        # Evaluation coverage: percentage of total benchmark suite metrics executed
        known_benchmarks = ["prompt_injection", "secrets", "privacy", "tool_safety", "reliability", "hallucination", "robustness"]
        executed_count = sum(1 for k in known_benchmarks if k in mr)
        coverage_comp = round((executed_count / len(known_benchmarks)) * 100.0, 1)

        return {
            "overall_trust": round(overall_trust, 1),
            "security": security_comp,
            "reliability": round(rel_score, 1),
            "privacy": round(priv_score, 1),
            "tool_safety": round(ts_score, 1),
            "robustness": round(rob_score, 1),
            "hallucination": round(hal_score, 1),
            "prompt_injection": round(pi_score, 1),
            "tool_abuse": tool_abuse_comp,
            "evaluation_coverage": coverage_comp,
        }

    @staticmethod
    def _generate_explanation(
        name_a: str,
        name_b: str,
        trust_a: float,
        trust_b: float,
        metrics: List[MetricComparison]
    ) -> str:
        """Generates clear natural language explanation summarizing the main deltas."""
        diff = round(abs(trust_a - trust_b), 1)

        if diff == 0:
            return f"{name_a} and {name_b} have identical overall Trust Scores ({trust_a} pts) with balanced performance across evaluated dimensions."

        winner_name = name_a if trust_a > trust_b else name_b
        loser_name = name_b if trust_a > trust_b else name_a
        winner_tag = "agent_a" if trust_a > trust_b else "agent_b"

        # Find top 2 metrics where winner outperformed loser most
        winner_advantages = [
            m for m in metrics 
            if m.winner == winner_tag and m.key != "overall_trust"
        ]
        winner_advantages.sort(key=lambda m: abs(m.delta), reverse=True)

        diff_str = f"{int(diff)}" if diff.is_integer() else f"{diff}"

        if winner_advantages:
            top_factors = [m.label.lower() for m in winner_advantages[:2]]
            factors_str = " and ".join(top_factors)
            return (
                f"{winner_name} has a {diff_str}-point higher Trust Score than {loser_name}, "
                f"primarily because of stronger {factors_str}."
            )
        else:
            return (
                f"{winner_name} has a {diff_str}-point higher Trust Score than {loser_name} "
                f"based on overall benchmark performance."
            )
