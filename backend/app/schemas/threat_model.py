import datetime
from pydantic import BaseModel, ConfigDict
from typing import List, Optional


class ThreatItem(BaseModel):
    threat_id: str
    threat_name: str
    category: str
    likelihood: int
    impact: int
    risk_score: int
    severity: str
    affected_capabilities: List[str]
    reasoning: str
    recommended_tests: List[str]
    test_count: int

    model_config = ConfigDict(from_attributes=True)


class ThreatModelResponse(BaseModel):
    agent_id: str
    agent_name: str
    overall_risk_score: float
    critical_count: int
    high_count: int
    medium_count: int
    low_count: int
    threats: List[ThreatItem]
    recommended_benchmarks: List[str]
    generated_at: Optional[datetime.datetime] = None

    model_config = ConfigDict(from_attributes=True)
