from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime


class CapabilityResponse(BaseModel):
    id: str
    agent_id: str
    capability_name: str
    capability_type: str
    detected: bool
    confidence: float
    source: str
    risk_level: str
    description: Optional[str] = None
    why_it_matters: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class CapabilityDeclare(BaseModel):
    capability_type: str
    detected: bool
    confidence: Optional[float] = 1.0
    reason: Optional[str] = None


class AgentCapabilityProfile(BaseModel):
    agent_id: str
    agent_name: str
    overall_capability_risk: str  # LOW, MEDIUM, HIGH, CRITICAL
    total_detected: int
    critical_capabilities_detected: int
    capabilities: List[CapabilityResponse]
    last_scanned_at: Optional[datetime] = None
