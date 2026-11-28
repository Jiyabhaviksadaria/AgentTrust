import datetime
from sqlalchemy import Column, String, Float, DateTime, ForeignKey, Text
from backend.app.db.database import Base


class TestRunModel(Base):
    __tablename__ = "test_runs"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    test_case_id = Column(String, nullable=False)
    status = Column(String, nullable=False)
    latency_ms = Column(Float, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
