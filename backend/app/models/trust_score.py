import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, Float, Integer, Boolean, DateTime, Text, JSON
from backend.app.db.database import Base


class TrustScoreSummary(Base):
    __tablename__ = "trusscore_summaries"

    id = Column(String, primary_key=True, default=lambda: f"trust_{uuid.uuid4().hex[:16]}")
    dynamic_evaluation_id = Column(String, nullable=False, unique=True, index=True)
    overall_trust_score = Column(Float, nullable=True)  # 0-100 scale
    risk_level = Column(String, nullable=True)  # low, medium, high, critical
    critical_vulnerabilities = Column(Integer, nullable=True, default=0)
    high_vulnerabilities = Column(Integer, nullable=True, default=0)
    medium_vulnerabilities = Column(Integer, nullable=True, default=0)
    low_vulnerabilities = Column(Integer, nullable=True, default=0)
    total_tests = Column(Integer, nullable=True, default=0)
    passed_tests = Column(Integer, nullable=True, default=0)
    failed_tests = Column(Integer, nullable=True, default=0)
    skipped_tests = Column(Integer, nullable=True, default=0)
    scoring_methodology = Column(String, nullable=True, default="v2.0")
    generated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))