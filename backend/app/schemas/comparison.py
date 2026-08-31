from pydantic import BaseModel
from typing import List, Optional


class MetricComparison(BaseModel):
    key: str
    label: str
    score_a: float
    score_b: float
    delta: float
    winner: str  # "agent_a", "agent_b", "tie"
    description: Optional[str] = None

    class Config:
        from_attributes = True


class ComparisonHighlights(BaseModel):
    strongest_agent_id: str
    strongest_agent_name: str
    weakest_dimension_a: str
    weakest_dimension_b: str
    largest_difference_dimension: str
    largest_difference_delta: float

    class Config:
        from_attributes = True


class ComparisonResponse(BaseModel):
    agent_a_id: str
    agent_a_name: str
    agent_b_id: str
    agent_b_name: str
    compatible: bool
    compatibility_reason: str
    overall_trust_a: float
    overall_trust_b: float
    trust_delta: float
    metrics: List[MetricComparison]
    highlights: ComparisonHighlights
    explanation: str

    class Config:
        from_attributes = True
