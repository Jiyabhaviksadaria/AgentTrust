import datetime
from sqlalchemy import Column, String, Integer, DateTime, Text, JSON
from backend.app.db.database import Base


class AgentModel(Base):
    __tablename__ = "agents"

    id = Column(String, primary_key=True, index=True)
    name = Column(String, nullable=False, index=True)
    description = Column(Text, nullable=True)
    adapter_type = Column(String, nullable=False)  # rest, local, demo
    endpoint_url = Column(String, nullable=True)
    framework = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    config = Column(JSON, nullable=True)
