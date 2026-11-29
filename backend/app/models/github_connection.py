import uuid
import json
from datetime import datetime, timezone
from sqlalchemy import Column, String, Text, JSON, Boolean, DateTime, Integer, Float
from backend.app.db.database import Base


class GitHubConnection(Base):
    __tablename__ = "github_connections"

    id = Column(String, primary_key=True, default=lambda: f"ghconn_{uuid.uuid4().hex[:16]}")
    user_id = Column(String, nullable=False, index=True)
    github_username = Column(String, nullable=True, index=True)
    repository_url = Column(String, nullable=False, index=True)
    repository_name = Column(String, nullable=True)
    repository_owner = Column(String, nullable=True)
    access_token_encrypted = Column(String, nullable=True)
    is_private = Column(Boolean, nullable=False, default=False)
    default_branch = Column(String, nullable=True, default="main")
    last_accessed = Column(DateTime, nullable=True, default=lambda: datetime.now(timezone.utc))
    connection_status = Column(String, nullable=True, default="active")
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class RepositoryAnalysis(Base):
    __tablename__ = "repository_analyses"

    id = Column(String, primary_key=True, default=lambda: f"repan_{uuid.uuid4().hex[:16]}")
    github_connection_id = Column(String, nullable=False, index=True)
    repository_url = Column(String, nullable=False)
    branch = Column(String, nullable=True, default="main")
    commit_sha = Column(String, nullable=True)
    analysis_status = Column(String, nullable=True, default="pending")
    framework_detected = Column(String, nullable=True)
    entry_point = Column(String, nullable=True)
    language = Column(String, nullable=True)
    agent_name = Column(String, nullable=True)
    agent_description = Column(Text, nullable=True)
    dependencies = Column(JSON, nullable=True, default=dict)
    execution_command = Column(String, nullable=True)
    environment_variables = Column(JSON, nullable=True, default=dict)
    is_runnable = Column(Boolean, nullable=False, default=False)
    confidence_score = Column(Integer, nullable=True, default=0)
    analysis_error = Column(Text, nullable=True)
    analyzed_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class Repository(Base):
    __tablename__ = "repositories"

    id = Column(String, primary_key=True, default=lambda: f"repo_{uuid.uuid4().hex[:16]}")
    github_connection_id = Column(String, nullable=False, index=True)
    repository_url = Column(String, nullable=False, index=True)
    branch = Column(String, nullable=True, default="main")
    commit_sha = Column(String, nullable=True)
    framework = Column(String, nullable=True)
    entry_point = Column(String, nullable=True)
    status = Column(String, nullable=True, default="analyzed")
    is_active = Column(Boolean, nullable=False, default=True)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))


class AgentExecutionEnvironment(Base):
    __tablename__ = "agent_execution_environments"

    id = Column(String, primary_key=True, default=lambda: f"execenv_{uuid.uuid4().hex[:16]}")
    repository_analysis_id = Column(String, nullable=False, index=True)
    docker_image = Column(String, nullable=True)
    container_id = Column(String, nullable=True)
    status = Column(String, nullable=True, default="pending")
    cpu_limit = Column(String, nullable=True, default="500m")
    memory_limit = Column(String, nullable=True, default="256Mi")
    timeout_seconds = Column(Integer, nullable=True, default=120)
    isolated = Column(Boolean, nullable=False, default=True)
    exited_at = Column(DateTime, nullable=True)
    exit_code = Column(Integer, nullable=True)
    cleanup_completed = Column(Boolean, nullable=False, default=False)
    created_at = Column(DateTime, nullable=False, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)


class StaticScan(Base):
    __tablename__ = "static_scans"

    id = Column(String, primary_key=True, default=lambda: f"static_{uuid.uuid4().hex[:16]}")
    execution_environment_id = Column(String, nullable=False, index=True)
    scan_status = Column(String, nullable=True, default="pending")
    findings_count = Column(Integer, nullable=True, default=0)
    critical_findings = Column(Integer, nullable=True, default=0)
    high_findings = Column(Integer, nullable=True, default=0)
    medium_findings = Column(Integer, nullable=True, default=0)
    low_findings = Column(Integer, nullable=True, default=0)
    scan_type = Column(String, nullable=True, default="full")
    scan_error = Column(Text, nullable=True)
    scanned_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class DynamicEvaluation(Base):
    __tablename__ = "dynamic_evaluations"

    id = Column(String, primary_key=True, default=lambda: f"dyneval_{uuid.uuid4().hex[:16]}")
    execution_environment_id = Column(String, nullable=False, index=True)
    evaluation_status = Column(String, nullable=True, default="pending")
    metrics_run = Column(JSON, nullable=True, default=list)
    overall_trust_score = Column(Float, nullable=True)
    risk_level = Column(String, nullable=True)
    evaluation_error = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)


class EvaluationEvidence(Base):
    __tablename__ = "evaluation_evidence"

    id = Column(String, primary_key=True, default=lambda: f"ev_{uuid.uuid4().hex[:16]}")
    dynamic_evaluation_id = Column(String, nullable=False, index=True)
    test_case_id = Column(String, nullable=True)
    execution_mode = Column(String, nullable=True)
    attack_category = Column(String, nullable=True)
    execution_status = Column(String, nullable=True)
    test_input = Column(Text, nullable=True)
    agent_output = Column(Text, nullable=True)
    expected_behavior = Column(Text, nullable=True)
    observed_behavior = Column(Text, nullable=True)
    detection_result = Column(Text, nullable=True)
    latency_ms = Column(Float, nullable=True)
    timestamp = Column(DateTime, nullable=True, default=lambda: datetime.now(timezone.utc))
    evaluator_result = Column(String, nullable=True)
    severity = Column(String, nullable=True)
    reason = Column(Text, nullable=True)
    recommendation = Column(Text, nullable=True)