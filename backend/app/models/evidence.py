from sqlalchemy import Column, String, Text, ForeignKey, JSON
from backend.app.db.database import Base


class EvidenceModel(Base):
    __tablename__ = "evidence"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    test_input = Column(Text, nullable=False)
    agent_output = Column(Text, nullable=True)
    tool_calls = Column(JSON, nullable=True)
    expected_behavior = Column(Text, nullable=True)
    observed_behavior = Column(Text, nullable=True)
    evaluator_result = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    reason = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)
