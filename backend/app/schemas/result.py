from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class MetricResultResponse(BaseModel):
    metric: str
    score: float
    tests_total: int
    tests_passed: int
    tests_failed: int
    risk_level: str
    findings: List[str]
    evidence: List[Dict[str, Any]]
    recommendations: List[str]
