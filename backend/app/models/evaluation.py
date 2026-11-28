import datetime
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, ForeignKey, JSON
from backend.app.db.database import Base


class EvaluationModel(Base):
    __tablename__ = "evaluations"

    id = Column(String, primary_key=True, index=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    status = Column(String, nullable=False, default="COMPLETED")
    overall_trust_score = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)
    risk_level = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    execution_mode = Column(String, nullable=False, default="REAL")  # REAL or DEMO
    is_mock_adapter = Column(Boolean, nullable=False, default=False)
    evaluation_coverage = Column(JSON, nullable=True)  # e.g., {"executed": 5, "total": 7, ...}
    missing_metrics = Column(JSON, nullable=True)    # list of metric names not run
    scoring_policy_version = Column(String, nullable=False, default="v2.0")
    metrics_summary = Column(JSON, nullable=True)
