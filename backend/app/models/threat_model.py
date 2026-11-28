import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, Text, JSON, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from backend.app.db.database import Base


class ThreatModelRecord(Base):
    __tablename__ = "threat_models"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    agent_id = Column(String, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    threat_id = Column(String, nullable=False)
    threat_name = Column(String, nullable=False)
    category = Column(String, nullable=False)
    likelihood = Column(Integer, nullable=False, default=1)
    impact = Column(Integer, nullable=False, default=1)
    risk_score = Column(Integer, nullable=False, default=1)
    severity = Column(String, nullable=False, default="LOW")
    affected_capabilities = Column(JSON, nullable=False, default=list)
    reasoning = Column(Text, nullable=False)
    recommended_tests = Column(JSON, nullable=False, default=list)
    test_count = Column(Integer, nullable=False, default=1)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))

    # Relationship
    agent = relationship("AgentModel", backref="threat_models")
