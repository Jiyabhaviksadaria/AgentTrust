import datetime
from sqlalchemy import Column, String, Boolean, Float, DateTime, Text, ForeignKey
from backend.app.db.database import Base


class CapabilityModel(Base):
    __tablename__ = "agent_capabilities"

    id = Column(String, primary_key=True, index=True)
    agent_id = Column(String, ForeignKey("agents.id", ondelete="CASCADE"), nullable=False, index=True)
    capability_name = Column(String, nullable=False)
    capability_type = Column(String, nullable=False, index=True)
    detected = Column(Boolean, default=False, nullable=False)
    confidence = Column(Float, default=1.0, nullable=False)
    source = Column(String, default="automatic_inspection", nullable=False)  # automatic_inspection, tool_manifest, declared_config, manual_override
    risk_level = Column(String, default="LOW", nullable=False)  # LOW, MEDIUM, HIGH, CRITICAL
    description = Column(Text, nullable=True)
    why_it_matters = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), onupdate=lambda: datetime.datetime.now(datetime.timezone.utc))
