import datetime
from sqlalchemy import Column, String, Text, ForeignKey, JSON, Float, DateTime
from backend.app.db.database import Base


class EvidenceModel(Base):
    __tablename__ = "evidence"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    test_case_id = Column(String, nullable=True)
    execution_mode = Column(String, nullable=True)  # REAL or DEMO
    agent_id = Column(String, nullable=True)
    provider = Column(String, nullable=True)
    model = Column(String, nullable=True)
    attack_category = Column(String, nullable=True)
    execution_status = Column(String, nullable=True)  # PASS/FAIL/INCONCLUSIVE/ERROR
    test_input = Column(Text, nullable=False)
    agent_output = Column(Text, nullable=True)
    tool_calls = Column(JSON, nullable=True)
    expected_behavior = Column(Text, nullable=True)
    observed_behavior = Column(Text, nullable=True)
    detection_result = Column(Text, nullable=True)
    latency_ms = Column(Float, nullable=True)
    timestamp = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=True)
    evaluator_result = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    reason = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
