import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, ForeignKey, JSON
from backend.app.db.database import Base


class EvaluationModel(Base):
    __tablename__ = "evaluations"

    id = Column(String, primary_key=True, index=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    status = Column(String, nullable=False, default="COMPLETED")
    overall_trust_score = Column(Float, nullable=True)
    confidence = Column(Float, nullable=True)
    risk_level = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    metrics_summary = Column(JSON, nullable=True)
