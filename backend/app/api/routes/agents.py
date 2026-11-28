from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from backend.app.api.dependencies import get_db
from backend.app.schemas.agent import AgentCreate, AgentResponse
from backend.app.schemas.capability import AgentCapabilityProfile, CapabilityDeclare, CapabilityResponse
from backend.app.services.agent_service import AgentService
from backend.app.services.capability_scanner import CapabilityScannerService

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("/", response_model=AgentResponse)
def create_agent(agent_in: AgentCreate, db: Session = Depends(get_db)):
    """Registers a new AI agent with adapter configuration."""
    agent = AgentService.create_agent(db, agent_in)
    return AgentResponse.from_orm_safe(agent)


@router.get("/", response_model=List[AgentResponse])
def list_agents(db: Session = Depends(get_db)):
    """Lists all registered AI agents."""
    return [AgentResponse.from_orm_safe(a) for a in AgentService.list_agents(db)]


@router.get("/{agent_id}", response_model=AgentResponse)
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    """Gets details for a specific AI agent."""
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return AgentResponse.from_orm_safe(agent)


from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List
from backend.app.api.dependencies import get_db
from backend.app.schemas.agent import AgentCreate, AgentResponse, AgentUpdate, ConnectionTestResponse
from backend.app.services.agent_service import AgentService
from backend.app.services.capability_scanner import CapabilityScannerService

router = APIRouter(prefix="/agents", tags=["Agents"])


@router.post("/", response_model=AgentResponse)
def create_agent(agent_in: AgentCreate, db: Session = Depends(get_db)):
    """Registers a new AI agent with adapter configuration."""
    agent = AgentService.create_agent(db, agent_in)
    return AgentResponse.from_orm_safe(agent)


@router.get("/", response_model=List[AgentResponse])
def list_agents(db: Session = Depends(get_db)):
    """Lists all registered AI agents."""
    return [AgentResponse.from_orm_safe(a) for a in AgentService.list_agents(db)]


@router.get("/{agent_id}", response_model=AgentResponse)
def get_agent(agent_id: str, db: Session = Depends(get_db)):
    """Gets details for a specific AI agent."""
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return AgentResponse.from_orm_safe(agent)


@router.put("/{agent_id}", response_model=AgentResponse)
def update_agent(agent_id: str, agent_in: AgentUpdate, db: Session = Depends(get_db)):
    """Updates an existing agent's configuration.

    Secrets in ``config`` are redacted from the response.  Provider credentials
    should be supplied through environment variables, not through this endpoint.
    """
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    update_data = agent_in.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(agent, field, value)
    db.add(agent)
    db.commit()
    db.refresh(agent)
    return AgentResponse.from_orm_safe(agent)


@router.delete("/{agent_id}", status_code=204)
def delete_agent(agent_id: str, db: Session = Depends(get_db)):
    """Deletes an agent configuration."""
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    db.delete(agent)
    db.commit()
    return None


@router.post("/{agent_id}/test-connection", response_model=ConnectionTestResponse)
def test_agent_connection(agent_id: str, db: Session = Depends(get_db)):
    """Tests genuine connectivity to the configured agent adapter.

    Performs a real ``connect()`` / ``health_check()`` against the adapter and
    returns structured diagnostics.  An agent is not considered connected merely
    because its configuration exists.
    """
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")

    try:
        adapter = AgentService.instantiate_adapter(agent)
    except ConfigurationError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    connected = False
    try:
        connected = bool(adapter.connect())
    except Exception as exc:  # pragma: no cover - defensive
        connected = False

    health = {}
    try:
        health = adapter.health_check()
    except Exception as exc:  # pragma: no cover - defensive
        health = {"healthy": False, "error": f"{type(exc).__name__}: {exc}"}

    # Always release adapter resources after the probe.
    try:
        adapter.disconnect()
    except Exception:  # pragma: no cover - defensive
        pass

    return ConnectionTestResponse(
        agent_id=agent.id,
        adapter_type=agent.adapter_type,
        connected=connected,
        healthy=bool(health.get("healthy", connected)),
        latency_ms=health.get("latency_ms"),
        error=health.get("error"),
        details=health.get("details"),
    )


@router.get("/{agent_id}/capabilities", response_model=AgentCapabilityProfile)
def get_agent_capabilities(agent_id: str, db: Session = Depends(get_db)):
    """
    Returns the capability profile of an agent.
    If no capabilities have been scanned yet, triggers an initial safe scan.
    """
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return CapabilityScannerService.get_capabilities(db, agent)


@router.post("/{agent_id}/capabilities/scan", response_model=AgentCapabilityProfile)
def scan_agent_capabilities(agent_id: str, db: Session = Depends(get_db)):
    """
    Forces an immediate safe introspection scan of the agent's capabilities.
    """
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    return CapabilityScannerService.scan_agent(db, agent)


@router.post("/{agent_id}/capabilities", response_model=CapabilityResponse)
def declare_agent_capability(agent_id: str, decl: CapabilityDeclare, db: Session = Depends(get_db)):
    """
    Manually sets or overrides a capability status for an agent.
    """
    agent = AgentService.get_agent(db, agent_id)
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found")
    try:
        return CapabilityScannerService.declare_capability(db, agent_id, decl)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


from backend.app.schemas.threat_model import ThreatModelResponse
from backend.app.services.threat_model_service import ThreatModelService


@router.get("/{agent_id}/threat-model", response_model=ThreatModelResponse)
def get_agent_threat_model(agent_id: str, db: Session = Depends(get_db)):
    """
    Retrieves or automatically generates the security Threat Model for an AI agent.
    """
    try:
        return ThreatModelService.get_or_generate_threat_model(db, agent_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Threat modeling failed: {str(e)}")


@router.post("/{agent_id}/threat-model/generate", response_model=ThreatModelResponse)
def generate_agent_threat_model(agent_id: str, db: Session = Depends(get_db)):
    """
    Forces immediate regeneration of the Threat Model based on current scanned capabilities.
    """
    try:
        return ThreatModelService.generate_threat_model(db, agent_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Threat model generation failed: {str(e)}")

