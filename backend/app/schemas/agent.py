from pydantic import BaseModel
from typing import Optional, Dict, Any, List


class AgentCreate(BaseModel):
    name: str
    description: Optional[str] = None
    adapter_type: str = "demo"  # rest, local, demo
    endpoint_url: Optional[str] = None
    framework: Optional[str] = "custom"
    config: Optional[Dict[str, Any]] = None
    vulnerability_profile: Optional[Dict[str, bool]] = None


class AgentResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    adapter_type: str
    endpoint_url: Optional[str]
    framework: Optional[str]
    config: Optional[Dict[str, Any]]

    class Config:
        from_attributes = True
