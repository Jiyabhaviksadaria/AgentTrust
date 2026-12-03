import uuid
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from backend.app.models.agent import AgentModel
from backend.app.schemas.agent import AgentCreate
from agent_adapters.demo.adapter import DemoAgentAdapter
from agent_adapters.rest.adapter import RestAgentAdapter
from agent_adapters.local.adapter import LocalAgentAdapter
from agent_adapters.python.adapter import PythonAgentAdapter
from agent_adapters.openai.adapter import OpenAIAdapter
from agent_adapters.gemini.adapter import GeminiAdapter
from agent_adapters.groq.adapter import GroqAdapter
from agent_adapters.langgraph.adapter import LangGraphAdapter
from backend.app.exceptions import ConfigurationError

# REST config keys that map 1-to-1 to explicit RestAgentAdapter constructor
# parameters.  Keys that RestAgentAdapter reads solely from ``config``
# (allow_localhost, allow_private_networks, runner, max_concurrency,
# response_format, request_content_type) must NOT be passed as kwargs —
# they are already present in the config dict that is forwarded.
_REST_CONSTRUCTOR_KWARGS = frozenset({
    "method",
    "timeout",
    "headers",
    "max_response_size",
    "retries",
    "request_template",
    "response_field",
    "allowed_hosts",
    "allowed_methods",
})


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
        """Instantiate the appropriate AgentAdapter based on the stored adapter_type.

        Supported types: ``demo``, ``rest``, ``local``, ``python``.

        Raises:
            ConfigurationError: If the adapter_type is unknown or required
                configuration is missing.
        """
        cfg = agent.config or {}

        if agent.adapter_type == "rest":
            endpoint = agent.endpoint_url or cfg.get("endpoint_url") or ""
            if not endpoint:
                raise ConfigurationError(
                    "REST adapter requires a non-empty 'endpoint_url'."
                )

            # Pull auth config without logging or returning credentials.
            auth = cfg.get("auth") or {}
            api_key = cfg.get("api_key")

            # Build explicit kwargs only for keys that map to constructor
            # parameters.  Config-only keys (allow_localhost, runner, etc.)
            # are read by RestAgentAdapter directly from the config dict.
            kwargs: Dict[str, Any] = {}
            for key in _REST_CONSTRUCTOR_KWARGS:
                if key in cfg:
                    kwargs[key] = cfg[key]

            return RestAgentAdapter(
                endpoint_url=endpoint,
                api_key=api_key,
                auth=auth,
                config=cfg,
                **kwargs,
            )

        elif agent.adapter_type == "demo":
            vuln = cfg.get("vulnerability_profile", {})
            return DemoAgentAdapter(
                agent_name=agent.name,
                vulnerability_profile=vuln,
                config=cfg,
            )

        elif agent.adapter_type == "local":
            if not cfg.get("module"):
                raise ConfigurationError(
                    "Local adapter requires a 'module' configuration key."
                )
            return LocalAgentAdapter(config=cfg)

        elif agent.adapter_type == "python":
            module = cfg.get("module")
            if not module:
                raise ConfigurationError(
                    "Python adapter requires a 'module' configuration key."
                )
            return PythonAgentAdapter(
                module=module,
                class_name=cfg.get("class_name"),
                function_name=cfg.get("function_name"),
                config=cfg,
            )

        elif agent.adapter_type == "openai":
            return OpenAIAdapter(
                model=cfg.get("model"),
                timeout=cfg.get("timeout"),
                config=cfg,
            )

        elif agent.adapter_type == "gemini":
            return GeminiAdapter(
                model=cfg.get("model"),
                timeout=cfg.get("timeout"),
                config=cfg,
            )

        elif agent.adapter_type == "groq":
            return GroqAdapter(
                model=cfg.get("model"),
                timeout=cfg.get("timeout"),
                config=cfg,
            )

        elif agent.adapter_type == "langgraph":
            return LangGraphAdapter(
                graph=cfg.get("graph"),
                runnable=cfg.get("runnable"),
                module=cfg.get("module"),
                config=cfg,
            )

        else:
            raise ConfigurationError(
                f"Unsupported adapter_type '{agent.adapter_type}'. "
                "Valid types are: demo, rest, local, python, openai, gemini, langgraph."
            )
