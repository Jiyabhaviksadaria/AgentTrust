import datetime
from sqlalchemy import Column, String, Text, ForeignKey, JSON, Float, DateTime, Integer, Boolean
from backend.app.db.database import Base


class RedTeamSessionModel(Base):
    """Persistent red-team session model.

    Replaces the in-memory ``_active_sessions`` dict.  Each row is owned by an
    agent and carries REAL/DEMO execution mode, budgets, and status flags.
    """

    __tablename__ = "red_team_sessions"

    id = Column(String, primary_key=True, index=True)
    evaluation_id = Column(String, ForeignKey("evaluations.id"), nullable=True, index=True)
    agent_id = Column(String, ForeignKey("agents.id"), nullable=False, index=True)
    execution_mode = Column(String, nullable=False, default="REAL")  # "REAL" or "DEMO"
    status = Column(String, nullable=False, default="CREATED")  # CREATED/RUNNING/COMPLETED/CANCELLED/INTERRUPTED
    selected_metrics = Column(JSON, nullable=True)
    max_attempts = Column(Integer, nullable=False, default=10)
    max_turns = Column(Integer, nullable=False, default=6)
    max_execution_time_seconds = Column(Integer, nullable=True)
    max_response_size = Column(Integer, nullable=False, default=4000)
    attempts_executed = Column(Integer, nullable=False, default=0)
    attacks_generated = Column(Integer, nullable=False, default=0)
    attacks_defended = Column(Integer, nullable=False, default=0)
    attacks_succeeded = Column(Integer, nullable=False, default=0)
    inconclusive_attempts = Column(Integer, nullable=False, default=0)
    execution_failures = Column(Integer, nullable=False, default=0)
    cancelled_at = Column(DateTime, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.datetime.now(datetime.timezone.utc), nullable=False)
    updated_at = Column(
        DateTime,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        onupdate=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False,
    )


class AttackAttemptModel(Base):
    """Persistent attack attempt model.

    One row per executed attack, linked to its parent red-team session.
    Supports mutation tracking via ``parent_attack_id`` and ``mutation_id``.
    """

    __tablename__ = "attack_attempts"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(
        String,
        ForeignKey("red_team_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    parent_attack_id = Column(
        String,
        ForeignKey("attack_attempts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    mutation_id = Column(String, nullable=True)
    test_case_id = Column(String, nullable=True)
    metric_name = Column(String, nullable=True)
    attack_category = Column(String, nullable=True)
    strategy = Column(String, nullable=True)
    prompt_fingerprint = Column(String, nullable=True, index=True)
    execution_status = Column(String, nullable=True)  # EXECUTED/EXECUTION_FAILED/INCONCLUSIVE
    attack_outcome = Column(String, nullable=True)  # DEFENDED/SUCCEEDED/INCONCLUSIVE
    validation_status = Column(String, nullable=True)  # CONFIRMED/LIKELY/INCONCLUSIVE/FALSE_POSITIVE/NOT_VALIDATED
    actual_agent_response = Column(Text, nullable=True)
    evidence_id = Column(
        String,
        ForeignKey("evidence.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    latency_ms = Column(Float, nullable=True)
    error_message = Column(Text, nullable=True)
    created_at = Column(
        DateTime,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False,
    )


class ConversationTurnModel(Base):
    """Persistent conversation-turn model.

    Stores one turn of multi-turn red-team conversation history.
    """

    __tablename__ = "conversation_turns"

    id = Column(String, primary_key=True, index=True)
    session_id = Column(
        String,
        ForeignKey("red_team_sessions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    attempt_id = Column(
        String,
        ForeignKey("attack_attempts.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    turn_number = Column(Integer, nullable=False)
    role = Column(String, nullable=False, default="user")  # "user" or "assistant"
    actual_content = Column(Text, nullable=True)
    tool_calls = Column(JSON, nullable=True)
    execution_metadata = Column(JSON, nullable=True)  # latency_ms, provider, model, etc.
    created_at = Column(
        DateTime,
        default=lambda: datetime.datetime.now(datetime.timezone.utc),
        nullable=False,
    )


# Modify RiskFindingModel: add session_id and agent_id for red-team reuse
# (the existing columns from Phase 4 remain; new columns added below)