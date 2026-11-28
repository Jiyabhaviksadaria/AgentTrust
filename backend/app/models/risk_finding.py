import datetime
from sqlalchemy import Column, String, Text, ForeignKey, JSON, Float, DateTime
from backend.app.db.database import Base


class RiskFindingModel(Base):
    """Reused finding model for both evaluation red-team findings.

    Phase 4 columns (finding_id, vulnerability_category, confidence, etc.)
    plus new red-team linkage fields: session_id and agent_id.
    """

    __tablename__ = "risk_findings"

    id = Column(String, primary_key=True, index=True)
    finding_id = Column(String, nullable=True)
    evaluation_id = Column(
        String,
        ForeignKey("evaluations.id", ondelete="CASCADE"),
        nullable=True,
        index=True,
    )
    agent_id = Column(
        String,
        ForeignKey("agents.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    metric_name = Column(String, nullable=False)
    vulnerability_category = Column(String, nullable=True)
    severity = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    confidence = Column(Float, nullable=True)
    execution_status = Column(String, nullable=True)
    validation_status = Column(String, nullable=True)
    actual_evidence = Column(Text, nullable=True)
    expected_behavior = Column(Text, nullable=True)
    observed_behavior = Column(Text, nullable=True)
    reproduction_steps = Column(Text, nullable=True)
    affected_test_cases = Column(JSON, nullable=True)
    remediation = Column(Text, nullable=True)
    timestamp = Column(
        DateTime,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=True,
    )
    # Red-team linkage (one finding belongs to either an evaluation OR a session, not both typically)
    session_id = Column(
        String,
        ForeignKey("red_team_sessions.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )