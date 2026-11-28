from sqlalchemy import Column, String, Float, Integer, ForeignKey, JSON
from backend.app.db.database import Base


class MetricResultModel(Base):
    __tablename__ = "metric_results"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    metric_name = Column(String, nullable=False)
    score = Column(Float, nullable=True)
    tests_total = Column(Integer, nullable=False)
    tests_passed = Column(Integer, nullable=False)
    tests_failed = Column(Integer, nullable=False)
    risk_level = Column(String, nullable=False)
    findings = Column(JSON, nullable=True)
    metric_status = Column(String, nullable=False, default="UNKNOWN")  # PASS, FAIL, ERROR, NOT_TESTED, INCONCLUSIVE
