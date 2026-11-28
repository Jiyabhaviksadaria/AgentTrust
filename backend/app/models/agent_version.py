import datetime
from sqlalchemy import Column, String, Integer, DateTime, ForeignKey, Text
from backend.app.db.database import Base


class AgentVersionModel(Base):
    __tablename__ = "agent_versions"

    id = Column(String, primary_key=True, index=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False)
    version = Column(String, nullable=False)
    notes = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
