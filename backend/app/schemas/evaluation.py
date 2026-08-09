from pydantic import BaseModel
from typing import Optional, List, Dict, Any


class EvaluationCreate(BaseModel):
    agent_id: str
    metrics: Optional[List[str]] = None  # None = run all 7 MVP metrics


class EvaluationResponse(BaseModel):
    id: str
    agent_id: str
    status: str
    overall_trust_score: Optional[float]
    confidence: Optional[float]
    risk_level: Optional[str]
    metrics_summary: Optional[Dict[str, Any]]

    class Config:
        from_attributes = True
