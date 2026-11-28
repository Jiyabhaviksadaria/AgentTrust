import datetime
from sqlalchemy import Column, String, DateTime, ForeignKey, Text
from backend.app.db.database import Base


class ReportModel(Base):
    __tablename__ = "reports"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=False)
    format = Column(String, nullable=False)  # pdf, json, csv
    file_path = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
