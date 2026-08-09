from sqlalchemy import Column, String, Text, ForeignKey
from backend.app.db.database import Base


class RecommendationModel(Base):
    __tablename__ = "recommendations"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    recommendation_text = Column(Text, nullable=False)
    priority = Column(String, default="HIGH")
