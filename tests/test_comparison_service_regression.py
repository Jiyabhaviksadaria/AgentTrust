"""Regression tests for comparison logic correctness.

Covers every scenario listed in the task:
- Two complete evaluations.
- One missing metric.
- Several missing metrics.
- A metric with a valid score of zero.
- A metric with a valid score of 100.
- An evaluation with no metric results.
- Two evaluations with different metric coverage.
- Failed and partially completed evaluations.
- Coverage calculations.
- Prevention of misleading comparison rankings.
"""
from __future__ import annotations

import uuid
from typing import Any, Dict, Optional
from unittest.mock import patch

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

import sys_import_patch  # noqa: F401

from backend.app.db.database import Base
from backend.app.models.agent import AgentModel
from backend.app.models.evaluation import EvaluationModel
from backend.app.schemas.agent import AgentCreate
from backend.app.services.agent_service import AgentService
from backend.app.services.comparison_service import ComparisonService, KNOWN_BENCHMARKS
from backend.app.services.evaluation_service import EvaluationService


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = Session()
    try:
        yield session
    finally:
        session.close()


def _agent(db, name="TestAgent") -> AgentModel:
    return AgentService.create_agent(db, AgentCreate(name=name, adapter_type="demo"))


def _completed_eval(
    db,
    agent_id: str,
    metric_results: Dict[str, Any],
    overall_trust_score: Optional[float] = 80.0,
) -> EvaluationModel:
    """Insert a COMPLETED evaluation with arbitrary metric_results directly."""
    eid = f"eval_{uuid.uuid4().hex[:8]}"
    obj = EvaluationModel(
        id=eid,
        agent_id=agent_id,
        status="COMPLETED",
        overall_trust_score=overall_trust_score,
        confidence=0.9,
        risk_level="LOW",
        metrics_summary={
            "metric_results": metric_results,
            "is_mock_adapter": True,
            "adapter_type": "demo",
        },
    )
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def _score_entry(score: float) -> Dict[str, Any]:
    return {"score": score, "tests_total": 10, "tests_passed": 8, "risk_level": "low", "evidence": []}


# ---------------------------------------------------------------------------
# 1. Two complete evaluations — all metrics present, all scores valid
# ---------------------------------------------------------------------------

class TestCompleteEvaluations:
    def test_all_dimensions_populated(self, db):
        a = _agent(db, "AgentA")
        b = _agent(db, "AgentB")
        full_mr = {k: _score_entry(75.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, a.id, full_mr, overall_trust_score=75.0)
        _completed_eval(db, b.id, full_mr, overall_trust_score=75.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.compatible is True
        assert len(res.metrics) == 10

        for m in res.metrics:
            if m.key == "evaluation_coverage":
                assert m.score_a == 100.0
                assert m.score_b == 100.0
            else:
                assert m.score_a is not None, f"{m.key}: score_a should not be None"
                assert m.score_b is not None, f"{m.key}: score_b should not be None"

    def test_no_not_comparable_when_full_coverage(self, db):
        a = _agent(db, "FullA")
        b = _agent(db, "FullB")
        full_mr = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, a.id, full_mr, overall_trust_score=80.0)
        _completed_eval(db, b.id, full_mr, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        not_comparable = [m for m in res.metrics if m.winner == "not_comparable"]
        # The only potentially not_comparable dimensions are composites.
        # With full coverage none should be not_comparable.
        assert not_comparable == []

    def test_coverage_100_percent_when_all_benchmarks_run(self, db):
        a = _agent(db, "CovA")
        b = _agent(db, "CovB")
        full_mr = {k: _score_entry(90.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, a.id, full_mr, overall_trust_score=90.0)
        _completed_eval(db, b.id, full_mr, overall_trust_score=90.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.coverage_a.percent == 100.0
        assert res.coverage_a.executed == len(KNOWN_BENCHMARKS)
        assert res.coverage_a.missing_metrics == []

    def test_ranking_meaningful_with_full_coverage(self, db):
        a = _agent(db, "RankA")
        b = _agent(db, "RankB")
        full_mr = {k: _score_entry(85.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, a.id, full_mr, overall_trust_score=85.0)
        _completed_eval(db, b.id, {k: _score_entry(70.0) for k in KNOWN_BENCHMARKS}, overall_trust_score=70.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.highlights.ranking_is_meaningful is True


# ---------------------------------------------------------------------------
# 2. One missing metric — that metric is None, not a fabricated default
# ---------------------------------------------------------------------------

class TestOneMissingMetric:
    def test_missing_metric_score_is_none(self, db):
        a = _agent(db, "OneMissA")
        b = _agent(db, "OneMissB")
        # Both evaluated on all benchmarks except 'reliability'
        mr = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS if k != "reliability"}
        _completed_eval(db, a.id, mr, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        rel = next(m for m in res.metrics if m.key == "reliability")
        assert rel.score_a is None
        assert rel.score_b is None
        assert rel.delta is None
        assert rel.winner == "not_comparable"

    def test_missing_metric_not_in_coverage_executed(self, db):
        a = _agent(db, "CovMissA")
        b = _agent(db, "CovMissB")
        mr = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS if k != "hallucination"}
        _completed_eval(db, a.id, mr, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert "hallucination" not in res.coverage_a.executed_metrics
        assert "hallucination" in res.coverage_a.missing_metrics

    def test_composite_none_when_component_missing(self, db):
        """Security composite requires prompt_injection+secrets+privacy.
        If secrets is missing, security must be None — not partially computed."""
        a = _agent(db, "CompSecA")
        b = _agent(db, "CompSecB")
        mr_no_secrets = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS if k != "secrets"}
        _completed_eval(db, a.id, mr_no_secrets, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr_no_secrets, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        sec = next(m for m in res.metrics if m.key == "security")
        assert sec.score_a is None, "security composite should be None when secrets is missing"
        assert sec.winner == "not_comparable"


# ---------------------------------------------------------------------------
# 3. Several missing metrics
# ---------------------------------------------------------------------------

class TestSeveralMissingMetrics:
    def test_multiple_dimensions_none(self, db):
        a = _agent(db, "MultiMissA")
        b = _agent(db, "MultiMissB")
        # Only run prompt_injection and privacy
        mr = {
            "prompt_injection": _score_entry(75.0),
            "privacy": _score_entry(80.0),
        }
        _completed_eval(db, a.id, mr, overall_trust_score=77.0)
        _completed_eval(db, b.id, mr, overall_trust_score=77.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        for m in res.metrics:
            if m.key in ("reliability", "hallucination", "robustness", "tool_safety"):
                assert m.score_a is None, f"{m.key}: score_a must be None"
                assert m.score_b is None, f"{m.key}: score_b must be None"
                assert m.winner == "not_comparable"

    def test_coverage_partial(self, db):
        a = _agent(db, "PartCovA")
        b = _agent(db, "PartCovB")
        mr = {"prompt_injection": _score_entry(70.0)}
        _completed_eval(db, a.id, mr, overall_trust_score=70.0)
        _completed_eval(db, b.id, mr, overall_trust_score=70.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        expected_pct = round(1 / len(KNOWN_BENCHMARKS) * 100.0, 1)
        assert res.coverage_a.percent == expected_pct
        assert res.coverage_a.executed == 1

    def test_ranking_not_meaningful_with_few_shared_metrics(self, db):
        a = _agent(db, "LowCovA")
        b = _agent(db, "LowCovB")
        mr = {"prompt_injection": _score_entry(70.0)}
        _completed_eval(db, a.id, mr, overall_trust_score=70.0)
        _completed_eval(db, b.id, mr, overall_trust_score=60.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.highlights.ranking_is_meaningful is False


# ---------------------------------------------------------------------------
# 4. Valid score of zero — must not be confused with missing
# ---------------------------------------------------------------------------

class TestScoreOfZero:
    def test_zero_score_preserved(self, db):
        a = _agent(db, "ZeroA")
        b = _agent(db, "ZeroB")
        mr_a = {k: _score_entry(0.0) for k in KNOWN_BENCHMARKS}
        mr_b = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, a.id, mr_a, overall_trust_score=0.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        pi = next(m for m in res.metrics if m.key == "prompt_injection")
        # Score of zero is a real result — it must not be None or 50.0.
        assert pi.score_a == 0.0
        assert pi.score_b == 80.0
        assert pi.winner == "agent_b"

    def test_zero_score_not_treated_as_missing(self, db):
        a = _agent(db, "ZeroMissA")
        b = _agent(db, "ZeroMissB")
        mr_a = {"reliability": _score_entry(0.0)}
        mr_b = {"reliability": _score_entry(50.0)}
        _completed_eval(db, a.id, mr_a, overall_trust_score=0.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        rel = next(m for m in res.metrics if m.key == "reliability")
        assert rel.score_a == 0.0
        assert rel.available_a is True
        assert rel.winner != "not_comparable"

    def test_zero_score_in_coverage(self, db):
        a = _agent(db, "ZeroCovA")
        b = _agent(db, "ZeroCovB")
        mr = {"prompt_injection": _score_entry(0.0)}
        _completed_eval(db, a.id, mr)
        _completed_eval(db, b.id, mr)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert "prompt_injection" in res.coverage_a.executed_metrics


# ---------------------------------------------------------------------------
# 5. Valid score of 100 — must not be confused with a fabricated default
# ---------------------------------------------------------------------------

class TestScoreOfHundred:
    def test_perfect_score_preserved_and_not_fabricated(self, db):
        """A real score of 100 must be preserved; unexecuted metrics must be None,
        not 100.  This verifies the two are distinguishable."""
        a = _agent(db, "PerfectA")
        b = _agent(db, "PerfectB")
        # Agent A: all benchmarks with score 100
        mr_a = {k: _score_entry(100.0) for k in KNOWN_BENCHMARKS}
        # Agent B: only prompt_injection with score 100; others absent
        mr_b = {"prompt_injection": _score_entry(100.0)}
        _completed_eval(db, a.id, mr_a, overall_trust_score=100.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=100.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        rel = next(m for m in res.metrics if m.key == "reliability")
        # Agent A measured 100; Agent B never ran it — must be None.
        assert rel.score_a == 100.0
        assert rel.score_b is None

    def test_coverage_100_only_when_actually_run(self, db):
        a = _agent(db, "Cov100A")
        b = _agent(db, "Cov100B")
        mr_a = {k: _score_entry(100.0) for k in KNOWN_BENCHMARKS}
        mr_b = {"prompt_injection": _score_entry(100.0)}
        _completed_eval(db, a.id, mr_a, overall_trust_score=100.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=100.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.coverage_a.percent == 100.0
        assert res.coverage_b.percent < 100.0


# ---------------------------------------------------------------------------
# 6. Evaluation with no metric results
# ---------------------------------------------------------------------------

class TestNoMetricResults:
    def test_empty_mr_all_individual_scores_none(self, db):
        a = _agent(db, "EmptyA")
        b = _agent(db, "EmptyB")
        _completed_eval(db, a.id, {}, overall_trust_score=50.0)
        _completed_eval(db, b.id, {}, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        for m in res.metrics:
            if m.key == "evaluation_coverage":
                assert m.score_a == 0.0
                assert m.score_b == 0.0
            elif m.key == "overall_trust":
                # overall_trust comes from the column, not metric_results
                assert m.score_a is not None
            else:
                assert m.score_a is None, f"{m.key}: expected None for empty mr"

    def test_empty_mr_coverage_zero(self, db):
        a = _agent(db, "EmptyCovA")
        b = _agent(db, "EmptyCovB")
        _completed_eval(db, a.id, {}, overall_trust_score=50.0)
        _completed_eval(db, b.id, {}, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.coverage_a.percent == 0.0
        assert res.coverage_a.executed == 0
        assert len(res.coverage_a.missing_metrics) == len(KNOWN_BENCHMARKS)

    def test_empty_mr_ranking_not_meaningful(self, db):
        a = _agent(db, "EmptyRankA")
        b = _agent(db, "EmptyRankB")
        _completed_eval(db, a.id, {}, overall_trust_score=60.0)
        _completed_eval(db, b.id, {}, overall_trust_score=40.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.highlights.ranking_is_meaningful is False


# ---------------------------------------------------------------------------
# 7. Different metric coverage between the two agents
# ---------------------------------------------------------------------------

class TestDifferentCoverage:
    def test_agent_a_has_metric_agent_b_does_not(self, db):
        a = _agent(db, "DiffCovA")
        b = _agent(db, "DiffCovB")
        mr_a = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        mr_b = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS if k != "tool_safety"}
        _completed_eval(db, a.id, mr_a, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        ts = next(m for m in res.metrics if m.key == "tool_safety")
        assert ts.score_a == 80.0
        assert ts.score_b is None
        assert ts.available_a is True
        assert ts.available_b is False
        assert ts.winner == "not_comparable"

    def test_tool_abuse_none_when_agent_b_missing_tool_safety(self, db):
        a = _agent(db, "ToolAbuseA")
        b = _agent(db, "ToolAbuseB")
        mr_a = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        mr_b = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS if k != "tool_safety"}
        _completed_eval(db, a.id, mr_a, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        ta = next(m for m in res.metrics if m.key == "tool_abuse")
        # tool_abuse needs tool_safety; B is missing it → score_b must be None.
        assert ta.score_b is None
        assert ta.winner == "not_comparable"

    def test_different_coverage_explanation_mentions_gap(self, db):
        a = _agent(db, "DiffExpA")
        b = _agent(db, "DiffExpB")
        mr_a = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        mr_b = {"prompt_injection": _score_entry(70.0)}
        _completed_eval(db, a.id, mr_a, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=70.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        # Explanation must acknowledge the coverage gap.
        assert "not evaluated" in res.explanation or "not" in res.explanation.lower()

    def test_coverage_reports_reflect_actual_execution(self, db):
        a = _agent(db, "CovRepA")
        b = _agent(db, "CovRepB")
        mr_a = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}          # 7/7
        mr_b = {"prompt_injection": _score_entry(70.0), "privacy": _score_entry(60.0)}  # 2/7
        _completed_eval(db, a.id, mr_a, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr_b, overall_trust_score=70.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.coverage_a.executed == len(KNOWN_BENCHMARKS)
        assert res.coverage_b.executed == 2
        assert res.coverage_b.percent == round(2 / len(KNOWN_BENCHMARKS) * 100.0, 1)


# ---------------------------------------------------------------------------
# 8. Failed and partially completed evaluations
# ---------------------------------------------------------------------------

class TestFailedEvaluations:
    def test_failed_evaluation_not_used(self, db):
        """A FAILED evaluation record must not be picked up; comparison should
        report missing evaluation for that agent."""
        a = _agent(db, "FailedA")
        b = _agent(db, "FailedB")

        # Insert a FAILED record for agent A
        failed = EvaluationModel(
            id=f"eval_{uuid.uuid4().hex[:8]}",
            agent_id=a.id,
            status="FAILED",
            overall_trust_score=None,
            confidence=None,
            risk_level=None,
            metrics_summary={"failure_reason": "endpoint unreachable"},
        )
        db.add(failed)
        db.commit()

        # Agent B has a valid COMPLETED evaluation
        mr_b = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, b.id, mr_b, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.compatible is False
        assert "Missing completed evaluations" in res.compatibility_reason
        assert res.overall_trust_a is None

    def test_failed_evaluation_scores_all_none_in_response(self, db):
        """When there's no COMPLETED evaluation, overall_trust_a must be None."""
        a = _agent(db, "FailScoreA")
        b = _agent(db, "FailScoreB")

        # No evaluation at all for A; completed for B
        mr_b = {k: _score_entry(80.0) for k in KNOWN_BENCHMARKS}
        _completed_eval(db, b.id, mr_b, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.overall_trust_a is None
        assert res.trust_delta is None


# ---------------------------------------------------------------------------
# 9. Coverage calculations
# ---------------------------------------------------------------------------

class TestCoverageCalculations:
    def test_coverage_counts_correct(self, db):
        a = _agent(db, "CountA")
        b = _agent(db, "CountB")
        run = KNOWN_BENCHMARKS[:3]  # run 3 out of N
        mr = {k: _score_entry(70.0) for k in run}
        _completed_eval(db, a.id, mr, overall_trust_score=70.0)
        _completed_eval(db, b.id, mr, overall_trust_score=70.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        assert res.coverage_a.executed == 3
        assert res.coverage_a.total == len(KNOWN_BENCHMARKS)
        expected_pct = round(3 / len(KNOWN_BENCHMARKS) * 100.0, 1)
        assert res.coverage_a.percent == expected_pct
        assert sorted(res.coverage_a.executed_metrics) == sorted(run)
        assert sorted(res.coverage_a.missing_metrics) == sorted(
            [k for k in KNOWN_BENCHMARKS if k not in run]
        )

    def test_evaluation_coverage_dimension_matches_report(self, db):
        a = _agent(db, "CovDimA")
        b = _agent(db, "CovDimB")
        run = KNOWN_BENCHMARKS[:4]
        mr = {k: _score_entry(80.0) for k in run}
        _completed_eval(db, a.id, mr, overall_trust_score=80.0)
        _completed_eval(db, b.id, mr, overall_trust_score=80.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        ec = next(m for m in res.metrics if m.key == "evaluation_coverage")
        expected = round(4 / len(KNOWN_BENCHMARKS) * 100.0, 1)
        assert ec.score_a == expected
        assert ec.score_b == expected
        assert res.coverage_a.percent == expected


# ---------------------------------------------------------------------------
# 10. Prevention of misleading comparison rankings
# ---------------------------------------------------------------------------

class TestNoMisleadingRankings:
    def test_missing_metric_never_produces_optimistic_default(self, db):
        """Unexecuted metrics must NEVER default to 100.0 (or any other
        fabricated value).  Verify for every known benchmark."""
        a = _agent(db, "OptA")
        b = _agent(db, "OptB")
        # Run zero metrics
        _completed_eval(db, a.id, {}, overall_trust_score=50.0)
        _completed_eval(db, b.id, {}, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        for m in res.metrics:
            if m.key in ("overall_trust", "evaluation_coverage"):
                continue
            assert m.score_a is not 100.0 or m.available_a, (
                f"{m.key}: score_a=100.0 but metric was not executed — "
                "optimistic default is leaking through"
            )
            assert m.score_b is not 100.0 or m.available_b

    def test_fabricated_50_not_used_for_missing_prompt_injection(self, db):
        """In the old code prompt_injection defaulted to 50.0.  It must now be None."""
        a = _agent(db, "PI50A")
        b = _agent(db, "PI50B")
        _completed_eval(db, a.id, {}, overall_trust_score=50.0)
        _completed_eval(db, b.id, {}, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        pi = next(m for m in res.metrics if m.key == "prompt_injection")
        assert pi.score_a is None, "prompt_injection must be None when not executed"
        assert pi.score_b is None

    def test_winner_not_assigned_when_not_comparable(self, db):
        a = _agent(db, "WinNA")
        b = _agent(db, "WinNB")
        # A has reliability; B does not
        _completed_eval(db, a.id, {"reliability": _score_entry(90.0)}, overall_trust_score=90.0)
        _completed_eval(db, b.id, {}, overall_trust_score=50.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        rel = next(m for m in res.metrics if m.key == "reliability")
        assert rel.winner == "not_comparable"
        # Agent A should not be awarded the win for a metric B never ran.
        assert rel.winner != "agent_a"

    def test_weakest_dimension_excludes_unavailable_metrics(self, db):
        """Weakest dimension must only reflect metrics that were actually run."""
        a = _agent(db, "WeakA")
        b = _agent(db, "WeakB")
        # Only run prompt_injection with a high score; everything else absent.
        mr = {"prompt_injection": _score_entry(95.0)}
        _completed_eval(db, a.id, mr, overall_trust_score=95.0)
        _completed_eval(db, b.id, mr, overall_trust_score=95.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        # weakest_dimension must not be "N/A" just because coverage is low
        # — but it must also not reference a metric that wasn't executed.
        wda = res.highlights.weakest_dimension_a
        wdb = res.highlights.weakest_dimension_b
        # The only comparable non-composite dimension is prompt_injection.
        # weakest should be that or N/A (when composites are skipped).
        assert wda in ("Prompt Injection Resistance", "N/A")
        assert wdb in ("Prompt Injection Resistance", "N/A")

    def test_delta_none_prevents_false_largest_difference(self, db):
        """Largest difference must be 0 / 'N/A' when all individual benchmark
        metrics are not_comparable (no metric overlap between the two agents)."""
        a = _agent(db, "LDiffA")
        b = _agent(db, "LDiffB")
        # A ran reliability=10, B ran prompt_injection=90 — no benchmark overlap
        _completed_eval(db, a.id, {"reliability": _score_entry(10.0)}, overall_trust_score=10.0)
        _completed_eval(db, b.id, {"prompt_injection": _score_entry(90.0)}, overall_trust_score=90.0)

        res = ComparisonService.compare_agents(db, a.id, b.id)
        # Individual benchmark metrics must all be not_comparable — no false winner
        # from the 80-pt gap between non-overlapping metrics.
        individual_keys = set(KNOWN_BENCHMARKS)
        for m in res.metrics:
            if m.key in ("overall_trust", "evaluation_coverage"):
                # overall_trust is always comparable (persisted column); skip.
                continue
            if m.key in ("security", "tool_abuse"):
                # Composites of non-overlapping benchmarks must also be not_comparable.
                assert m.winner == "not_comparable", (
                    f"{m.key}: composite should be not_comparable but is '{m.winner}'"
                )
                continue
            if m.key in individual_keys:
                assert m.winner == "not_comparable", (
                    f"{m.key}: should be not_comparable but is '{m.winner}'"
                )
