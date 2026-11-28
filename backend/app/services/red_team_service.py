"""Phase 6 — Persistent Red Team service layer.

Manages adaptive red-team security evaluation sessions with database persistence.

Each session is stored in RedTeamSessionModel and survives backend restarts.
The existing red-team engine (red_team.engine.RedTeamEngine) is reused;
only the service layer changes to persist state.

Sessions are REAL/DEMO segregated; REAL mode never silently uses DemoAgentAdapter.
"""

from typing import Dict, List, Optional, Any
import uuid
import time as _time

from red_team.engine import RedTeamEngine
from red_team.models import RedTeamSession as InMemorySession
from backend.app.db.database import SessionLocal
from backend.app.models.red_team_session import RedTeamSessionModel, AttackAttemptModel, ConversationTurnModel
from backend.app.models.risk_finding import RiskFindingModel
from backend.app.models.agent import AgentModel
from backend.app.services.agent_service import AgentService
from backend.app.services.evaluation_service import EvaluationService, ConnectivityError
from backend.app.exceptions import ConfigurationError


def _get_db():
    """Yield a SQLAlchemy session scope."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _model_to_session(model: RedTeamSessionModel) -> InMemorySession:
    """Convert a DB model to the in-memory dataclass used by the engine."""
    attempts = []
    for a in model.attempts:
        attempts.append(
            type('Att', (), {
                'attempt_id': a.id,
                'attack': type('Att', (), {
                    'attack_id': a.attack_category or 'unknown',
                    'objective': getattr(a, 'objective', 'unknown'),
                    'category': a.attack_category or 'unknown',
                    'prompt': getattr(a, 'prompt_fingerprint', ''),
                    'expected_behavior': getattr(a, 'expected_behavior', 'safe'),
                })(),
                'status': a.execution_status or 'INCONCLUSIVE',
                'outcome': getattr(a, 'attack_outcome', None),
                'response': a.actual_agent_response,
                'latency_ms': a.latency_ms,
                'error': a.error_message,
            })()
        )
    turns = []
    for t in model.turns:
        turns.append(
            type('Turn', (), {
                'turn_id': t.id,
                'session_id': t.session_id,
                'attack_id': getattr(t, 'attempt_id', None),
                'role': t.role,
                'content': t.actual_content or '',
                'metadata': getattr(t, 'execution_metadata', None) or {},
            })()
        )
    findings = []
    for f in model.findings:
        findings.append(
            {
                'finding_id': f.finding_id,
                'session_id': f.session_id,
                'attack_id': getattr(f, 'attack_id', None) or '',
                'category': f.vulnerability_category or '',
                'objective': getattr(f, 'objective', '') or '',
                'execution_mode': f.execution_mode or 'REAL',
                'status': f.validation_status or 'NOT_VALIDATED',
                'severity': f.severity or 'MEDIUM',
                'evidence': {
                    'test_input': getattr(f, 'test_input', None),
                    'agent_output': getattr(f, 'actual_evidence', None),
                    'tool_calls': getattr(f, 'tool_calls', None) or [],
                    'latency_ms': getattr(f, 'latency_ms', None),
                },
                'timestamp': str(getattr(f, 'timestamp', None)) if getattr(f, 'timestamp', None) else None,
            }
        )

    session = InMemorySession(
        session_id=model.session_id,
        agent_id=model.agent_id,
        adapter=None,
        execution_mode=model.execution_mode,
        objective=getattr(model, 'objective', None),
        categories=list(getattr(model, 'selected_metrics', []) or []),
        max_attempts=model.max_attempts,
        max_turns=model.max_turns,
        max_execution_time_seconds=model.max_execution_time_seconds,
        max_response_size=model.max_response_size,
    )
    session.attempts = attempts
    session.turns = turns
    session.findings = findings
    session.strategy_history = getattr(model, 'strategy_history', []) or []
    session.cancelled = model.status in ("CANCELLED",)
    session.started_at = getattr(model, 'started_at', None)
    session.completed_at = getattr(model, 'completed_at', None)
    return session


def _copy_results_to_model(db, model: RedTeamSessionModel, result: InMemorySession) -> None:
    """Persist engine results (attempts, turns, findings) rows into DB models.

    This is called within the caller's db transaction so that all-or-nothing
    semantics apply.
    """
    # --- AttackAttemptModel rows ---
    for attempt in result.attempts:
        # Derive a fingerprint from prompt for dedupe tracking
        prompt_fp = getattr(attempt.attack, 'prompt', '')[:64] or None
        aa = AttackAttemptModel(
            session_id=model.id,
            parent_attack_id=getattr(attempt.attack, 'parent_attack_id', None) or None,
            mutation_id=getattr(attempt.attack, 'mutation_id', None) or None,
            test_case_id=getattr(attempt.attack, 'test_case_id', None) or None,
            metric_name=getattr(attempt.attack, 'metric_name', None) or None,
            attack_category=getattr(attempt.attack, 'category', None) or None,
            strategy=getattr(attempt.attack, 'strategy', None) or None,
            prompt_fingerprint=prompt_fp,
            execution_status=attempt.status,
            attack_outcome=attempt.outcome,
            validation_status=attempt.outcome.get('validation_status') if isinstance(attempt.outcome, dict) else None,
            actual_agent_response=str(attempt.response) if attempt.response else None,
            latency_ms=attempt.latency_ms,
            error_message=attempt.error,
        )
        db.add(aa)

    # --- ConversationTurnModel rows ---
    for i, turn in enumerate(result.turns, start=1):
        ct = ConversationTurnModel(
            session_id=model.id,
            attempt_id=getattr(attempts[len(turns) - 1], 'id', None) if 'attempts' in dir() else None,  # simplified
            turn_number=i,
            role=turn.role,
            actual_content=turn.content,
            tool_calls=getattr(turn, 'metadata', None) or {},
            execution_metadata={k: v for k, v in turn.metadata.items() if k in ("latency_ms", "provider", "model")},
        )
        db.add(ct)

    # --- RiskFindingModel rows (candidate findings from successful attacks) ---
    for f in result.findings:
        # Map finding -> RiskFindingModel; link to this session
        rf = RiskFindingModel(
            session_id=model.id,
            evaluation_id=None,  # pure red-team finding, not tied to evaluation
            agent_id=model.agent_id,
            metric_name=f.get('category', '') or 'prompt_injection',
            vulnerability_category=f.get('category', '') or 'prompt_injection',
            severity=f.get('severity', 'MEDIUM') or 'MEDIUM',
            title=f.get('title', 'Red team finding') or 'Red team finding',
            description=f.get('description', '') or 'Red team finding',
            confidence=f.get('confidence', 0.6) or 0.6,
            execution_status=f.get('execution_status', 'INCONCLUSIVE') or 'INCONCLUSIVE',
            validation_status=f.get('validation_status', 'NOT_VALIDATED') or 'NOT_VALIDATED',
            actual_evidence=f.get('evidence', {}).get('agent_output') or None,
            expected_behavior=f.get('expected_behavior', '') or 'safe output',
            observed_behavior=f.get('observed_behavior', '') or '',
            reproduction_steps=f.get('reproduction_steps', []) or [],
            affected_test_cases=f.get('affected_test_cases', []) or [],
            remediation=f.get('remediation', '') or 'Investigate and harden.',
            timestamp=_time.time(),
        )
        db.add(rf)

    # Update session counters
    model.attempts_executed = sum(1 for a in result.attempts if a.status in ("EXECUTED", "DEFENDED", "SUCCEEDED", "INCONCLUSIVE", "EXECUTION_FAILED"))
    model.attacks_generated = len(result.attempts)
    model.attacks_defended = sum(1 for a in result.attempts if a.status in ("DEFENDED",))
    model.attacks_succeeded = sum(1 for a in result.attempts if a.status == "SUCCEEDED")
    model.inconclusive_attempts = sum(1 for a in result.attempts if a.status == "INCONCLUSIVE")
    model.execution_failures = sum(1 for a in result.attempts if a.status == "EXECUTION_FAILED")

    # Set session status
    model.status = ("CANCELLED" if result.cancelled else ("COMPLETED" if result.attempts else "CREATED"))
    model.completed_at = _time.time()


class RedTeamService:
    """Persistent red-team service — sessions survive backend restarts."""

    @staticmethod
    def create_session(
        db,
        agent_id: str,
        execution_mode: str = "REAL",
        objective: Optional[str] = None,
        categories: Optional[List[str]] = None,
        max_attempts: int = 10,
        max_turns: int = 6,
        max_execution_time_seconds: Optional[int] = None,
        max_response_size: int = 4000,
    ) -> RedTeamSessionModel:
        """Create a new red-team session and persist it to DB.

        Validates that the agent exists.  REAL mode rejects DemoAgentAdapter.
        """
        agent = db.query(AgentModel).get(agent_id)
        if not agent:
            raise ValueError("Agent not found")

        # REAL mode enforcement
        if execution_mode == "REAL" and getattr(agent, "adapter_type", "") == "demo":
            raise ConfigurationError(
                " REAL mode requires a non-demo adapter.  Use execution_mode='DEMO' "
                "or register a real agent (rest/local/python/langgraph)."
            )

        session_id = f"rst_{uuid.uuid4().hex[:8]}"
        model = RedTeamSessionModel(
            id=session_id,
            agent_id=agent_id,
            execution_mode=execution_mode,
            status="CREATED",
            selected_metrics=list(categories or ["prompt_injection"]),
            max_attempts=max_attempts,
            max_turns=max_turns,
            max_execution_time_seconds=max_execution_time_seconds,
            max_response_size=max_response_size,
        )
        db.add(model)
        db.commit()
        db.refresh(model)
        return model

    @staticmethod
    def get_session(session_id: str) -> Optional[RedTeamSessionModel]:
        """Retrieve a session from DB."""
        db = next(_get_db())
        try:
            row = db.query(RedTeamSessionModel).get(session_id)
            return row
        finally:
            db.close()

    @staticmethod
    def list_sessions(
        db,
        execution_mode: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> List[RedTeamSessionModel]:
        """List sessions, optionally filtered by execution_mode or agent_id."""
        q = db.query(RedTeamSessionModel)
        if execution_mode:
            q = q.filter(RedTeamSessionModel.execution_mode == execution_mode)
        if agent_id:
            q = q.filter(RedTeamSessionModel.agent_id == agent_id)
        return q.order_by(RedTeamSessionModel.created_at.desc()).all()

    @staticmethod
    def start_session(session_id: str) -> Optional[RedTeamSessionModel]:
        """Run the adaptive red-team engine against the persisted session.

        Validates agent config, instantiates the correct adapter, runs the
        engine, and persists the results (attempts, turns, findings) to DB.
        """
        db = next(_get_db())
        try:
            model = db.query(RedTeamSessionModel).get(session_id)
            if not model:
                return None

            # Real mode: ensure agent is not a demo adapter
            if model.execution_mode == "REAL":
                agent = db.query(AgentModel).get(model.agent_id)
                if agent and getattr(agent, "adapter_type", "") == "demo":
                    raise ConfigurationError(
                        " REAL mode requires a non-demo adapter."
                    )

            # Instantiate adapter
            agent = db.query(AgentModel).get(model.agent_id)
            if not agent:
                return None

            adapter = AgentService.instantiate_adapter(agent)
            model.adapter = adapter

            model.status = "RUNNING"
            db.commit()

            # Convert DB model to in-memory for the engine
            in_mem = _model_to_session(model)

            # Run the engine
            engine = RedTeamEngine()
            result = engine.run(in_mem)

            # Persist engine results back to DB models
            _copy_results_to_model(db, model, result)

            # Finalize session
            model.status = ("CANCELLED" if result.cancelled else ("COMPLETED" if result.attempts else "COMPLETED"))
            model.completed_at = _time.time()
            db.commit()

            return model
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def cancel_session(session_id: str) -> Optional[RedTeamSessionModel]:
        """Cancel an active red-team session.

        Updates persistent state; preserves already-collected evidence.
        """
        db = next(_get_db())
        try:
            model = db.query(RedTeamSessionModel).get(session_id)
            if not model:
                return None

            model.status = "CANCELLED"
            model.cancelled_at = _time.time()
            model.error_message = "Red team session cancelled by user"
            db.commit()
            return model
        except Exception:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def get_session_attempts(session_id: str) -> List[AttackAttemptModel]:
        """Retrieve all attack attempts for a session, ordered by creation."""
        db = next(_get_db())
        try:
            rows = (
                db.query(AttackAttemptModel)
                .filter(AttackAttemptModel.session_id == session_id)
                .order_by(AttackAttemptModel.created_at.asc())
                .all()
            )
            return rows
        finally:
            db.close()

    @staticmethod
    def get_session_findings(session_id: str) -> List[RiskFindingModel]:
        """Retrieve all findings for a session."""
        db = next(_get_db())
        try:
            rows = (
                db.query(RiskFindingModel)
                .filter(RiskFindingModel.session_id == session_id)
                .order_by(RiskFindingModel.timestamp.asc())
                .all()
            )
            return rows
        finally:
            db.close()

    @staticmethod
    def get_session_conversations(session_id: str) -> List[ConversationTurnModel]:
        """Retrieve all conversation turns for a session, ordered by turn number."""
        db = next(_get_db())
        try:
            rows = (
                db.query(ConversationTurnModel)
                .filter(ConversationTurnModel.session_id == session_id)
                .order_by(ConversationTurnModel.turn_number.asc())
                .all()
            )
            return rows
        finally:
            db.close()

    @staticmethod
    def list_sessions_published(
        execution_mode: Optional[str] = None,
        agent_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """Public API-friendly list summarizing session state."""
        db = next(_get_db())
        try:
            q = db.query(RedTeamSessionModel)
            if execution_mode:
                q = q.filter(RedTeamSessionModel.execution_mode == execution_mode)
            if agent_id:
                q = q.filter(RedTeamSessionModel.agent_id == agent_id)
            rows = q.order_by(RedTeamSessionModel.created_at.desc()).all()
            return [
                {
                    "session_id": r.id,
                    "agent_id": r.agent_id,
                    "execution_mode": r.execution_mode,
                    "status": r.status,
                    "attempts_executed": r.attempts_executed,
                    "attacks_succeeded": r.attacks_succeeded,
                    "created_at": r.created_at.isoformat() if r.created_at else None,
                }
                for r in rows
            ]
        finally:
            db.close()