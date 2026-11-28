from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any, Literal


class RedTeamSessionCreate(BaseModel):
    """Request to start an adaptive red-team security evaluation session."""

    agent_id: str
    execution_mode: Literal["REAL", "DEMO"] = "REAL"
    objective: Optional[str] = None
    categories: Optional[List[str]] = None
    max_attempts: int = 10
    max_turns: int = 6
    max_execution_time_seconds: Optional[int] = None
    max_response_size: int = 4000


class RedTeamAttemptResponse(BaseModel):
    attempt_id: str
    session_id: str
    attack_id: str
    status: str
    outcome: Optional[Dict[str, Any]] = None
    response: Optional[Dict[str, Any]] = None
    latency_ms: Optional[float] = None
    error: Optional[str] = None


class RedTeamFindingResponse(BaseModel):
    finding_id: str
    session_id: str
    attack_id: str
    category: str
    objective: str
    execution_mode: str
    status: str
    severity: str
    evidence: Optional[Dict[str, Any]] = None
    timestamp: Any = None


class RedTeamSessionResponse(BaseModel):
    session_id: str
    agent_id: str
    execution_mode: str = "REAL"
    objective: Optional[str] = None
    categories: List[str] = []
    max_attempts: int = 10
    max_turns: int = 6
    max_execution_time_seconds: Optional[int] = None
    max_response_size: int = 4000
    attempts: List[RedTeamAttemptResponse] = []
    findings: List[RedTeamFindingResponse] = []
    cancelled: bool = False
    status: str = "RUNNING"
    created_at: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)
