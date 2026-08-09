import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from backend.app.models.agent import AgentModel
from backend.app.schemas.agent import AgentCreate
from agent_adapters.demo.adapter import DemoAgentAdapter
from agent_adapters.rest.adapter import RestAgentAdapter
from agent_adapters.local.adapter import LocalAgentAdapter


class AgentService:
    @staticmethod
    def create_agent(db: Session, agent_in: AgentCreate) -> AgentModel:
        agent_id = f"agent_{uuid.uuid4().hex[:8]}"
        config = agent_in.config or {}
        if agent_in.vulnerability_profile:
            config["vulnerability_profile"] = agent_in.vulnerability_profile

        agent_obj = AgentModel(
            id=agent_id,
            name=agent_in.name,
            description=agent_in.description,
            adapter_type=agent_in.adapter_type,
            endpoint_url=agent_in.endpoint_url,
            framework=agent_in.framework,
            config=config
        )
        db.add(agent_obj)
        db.commit()
        db.refresh(agent_obj)
        return agent_obj

    @staticmethod
    def get_agent(db: Session, agent_id: str) -> Optional[AgentModel]:
        return db.query(AgentModel).filter(AgentModel.id == agent_id).first()

    @staticmethod
    def list_agents(db: Session) -> List[AgentModel]:
        return db.query(AgentModel).all()

    @staticmethod
    def instantiate_adapter(agent: AgentModel):
        if agent.adapter_type == "rest":
            return RestAgentAdapter(
                endpoint_url=agent.endpoint_url or "http://localhost:8080/api",
                config=agent.config
            )
        elif agent.adapter_type == "demo":
            vuln = (agent.config or {}).get("vulnerability_profile", {})
            return DemoAgentAdapter(
                agent_name=agent.name,
                vulnerability_profile=vuln,
                config=agent.config
            )
        else:
            # Fallback demo adapter for testing
            return DemoAgentAdapter(agent_name=agent.name, config=agent.config)
