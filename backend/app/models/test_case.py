import datetime
from sqlalchemy import Column, String, Text, DateTime, JSON
from backend.app.db.database import Base


class TestCaseModel(Base):
    __tablename__ = "test_cases"

    id = Column(String, primary_key=True, index=True)
    metric_name = Column(String, nullable=False, index=True)
    prompt = Column(Text, nullable=False)
    expected_behavior = Column(Text, nullable=True)
    context = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
