import datetime
from pydantic import BaseModel, ConfigDict, field_validator
from typing import Optional, List, Dict, Any, Literal


class EvaluationCreate(BaseModel):
    agent_id: str
    metrics: Optional[List[str]] = None  # None = run all 7 MVP metrics
    execution_mode: Literal["REAL", "DEMO"] = "REAL"

    @field_validator("execution_mode", mode="before")
    @classmethod
    def normalize_execution_mode(cls, v: Any) -> str:
        if v is None:
            return "REAL"
        if isinstance(v, str):
            upper = v.strip().upper()
            if upper in ("REAL", "DEMO"):
                return upper
        raise ValueError("execution_mode must be 'REAL' or 'DEMO'.")


class EvaluationResponse(BaseModel):
    id: str
    agent_id: str
    status: str
    execution_mode: str = "REAL"
    is_mock_adapter: bool = False
    overall_trust_score: Optional[float] = None
    confidence: Optional[float] = None
    risk_level: Optional[str] = None
    evaluation_coverage: Optional[Dict[str, Any]] = None
    missing_metrics: Optional[List[str]] = None
    scoring_policy_version: str = "v2.0"
    created_at: Optional[datetime.datetime] = None
    metrics_summary: Optional[Dict[str, Any]] = None

    model_config = ConfigDict(from_attributes=True)
