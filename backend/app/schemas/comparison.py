from pydantic import BaseModel, ConfigDict
from typing import List, Optional


class MetricComparison(BaseModel):
    key: str
    label: str
    # None means the metric was not executed / not available for that agent.
    score_a: Optional[float]
    score_b: Optional[float]
    # delta is None when either score is unavailable.
    delta: Optional[float]
    # winner values: "agent_a" | "agent_b" | "tie" | "not_comparable"
    # "not_comparable" is used when one or both scores are unavailable.
    winner: str
    available_a: bool  # True when the metric was actually executed for agent A
    available_b: bool  # True when the metric was actually executed for agent B
    description: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class CoverageReport(BaseModel):
    """How many of the known benchmark metrics were executed."""
    executed: int
    total: int
    percent: float
    executed_metrics: List[str]
    missing_metrics: List[str]

    model_config = ConfigDict(from_attributes=True)


class ComparisonHighlights(BaseModel):
    strongest_agent_id: str
    strongest_agent_name: str
    weakest_dimension_a: str   # "N/A" when no comparable dimensions exist
    weakest_dimension_b: str
    largest_difference_dimension: str
    largest_difference_delta: float
    # True when both agents share enough comparable metrics to justify a ranking.
    ranking_is_meaningful: bool

    model_config = ConfigDict(from_attributes=True)


class ComparisonResponse(BaseModel):
    agent_a_id: str
    agent_a_name: str
    agent_b_id: str
    agent_b_name: str
    compatible: bool
    compatibility_reason: str
    overall_trust_a: Optional[float]
    overall_trust_b: Optional[float]
    trust_delta: Optional[float]
    coverage_a: CoverageReport
    coverage_b: CoverageReport
    metrics: List[MetricComparison]
    highlights: ComparisonHighlights
    explanation: str

    model_config = ConfigDict(from_attributes=True)
