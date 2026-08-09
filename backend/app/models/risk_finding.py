from sqlalchemy import Column, String, Text, ForeignKey
from backend.app.db.database import Base


class RiskFindingModel(Base):
    __tablename__ = "risk_findings"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    metric_name = Column(String, nullable=False)
    severity = Column(String, nullable=False)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
