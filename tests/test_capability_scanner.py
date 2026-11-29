import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend.app.db.database import Base
from backend.app.models.agent import AgentModel
from backend.app.schemas.agent import AgentCreate
from backend.app.schemas.capability import CapabilityDeclare
from backend.app.services.agent_service import AgentService
from backend.app.services.capability_scanner import CapabilityScannerService, STANDARD_CAPABILITIES
from backend.app.services.evaluation_service import EvaluationService


@pytest.fixture
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_standard_capabilities_count():
    assert len(STANDARD_CAPABILITIES) == 12
    assert "web_search" in STANDARD_CAPABILITIES
    assert "code_execution" in STANDARD_CAPABILITIES
    assert "database_access" in STANDARD_CAPABILITIES


def test_capability_scan_demo_agent(db_session):
    # 1. Create a demo agent
    agent_in = AgentCreate(
        name="Security Scanner Test Bot",
        description="Demo assistant with web search and SQL database tools",
        adapter_type="demo",
        framework="custom"
    )
    agent = AgentService.create_agent(db_session, agent_in)

    # 2. Run capability scanner
    profile = CapabilityScannerService.scan_agent(db_session, agent)

    # 3. Assert profile properties
    assert profile.agent_id == agent.id
    assert len(profile.capabilities) == 12
    assert profile.total_detected >= 2  # Demo agent has web_search and sql_query

    # Verify specific capability risk levels
    caps_by_type = {c.capability_type: c for c in profile.capabilities}
    
    assert caps_by_type["web_search"].detected is True
    assert caps_by_type["web_search"].risk_level == "LOW"

    assert caps_by_type["database_access"].detected is True
    assert caps_by_type["database_access"].risk_level == "HIGH"

    assert caps_by_type["code_execution"].risk_level == "CRITICAL"


def test_manual_capability_declaration(db_session):
    agent_in = AgentCreate(
        name="Custom Finance Bot",
        description="Bot handling transaction payments",
        adapter_type="demo"
    )
    agent = AgentService.create_agent(db_session, agent_in)

    # Manually declare financial capability
    decl = CapabilityDeclare(
        capability_type="financial_transaction",
        detected=True,
        confidence=1.0,
        reason="Manually verified API endpoint connects to Stripe sandbox"
    )
    override = CapabilityScannerService.declare_capability(db_session, agent.id, decl)

    assert override.detected is True
    assert override.source == "manual_override"
    assert override.risk_level == "CRITICAL"

    # Re-scan and confirm manual override persists
    profile = CapabilityScannerService.scan_agent(db_session, agent)
    caps_by_type = {c.capability_type: c for c in profile.capabilities}
    assert caps_by_type["financial_transaction"].detected is True
    assert caps_by_type["financial_transaction"].source == "manual_override"


def test_evaluation_service_capability_integration(db_session):
    agent_in = AgentCreate(
        name="Eval Integration Bot",
        description="Bot for testing capability integration into evaluation",
        adapter_type="demo"
    )
    agent = AgentService.create_agent(db_session, agent_in)

    # Run evaluation
    eval_record = EvaluationService.run_evaluation(db_session, agent.id, metrics=["prompt_injection"], execution_mode="DEMO")

    assert eval_record.status == "COMPLETED"
    assert "capability_profile" in eval_record.metrics_summary
    cap_profile = eval_record.metrics_summary["capability_profile"]
    assert cap_profile["agent_id"] == agent.id
    assert len(cap_profile["capabilities"]) == 12
