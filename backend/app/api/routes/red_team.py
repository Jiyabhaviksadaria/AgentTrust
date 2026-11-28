from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from backend.app.api.dependencies import get_db
from backend.app.schemas.red_team import (
    RedTeamSessionCreate,
    RedTeamSessionResponse,
    RedTeamAttemptResponse,
    RedTeamFindingResponse,
)
from backend.app.services.red_team_service import RedTeamService
from backend.app.services.agent_service import AgentService
from backend.app.exceptions import ConfigurationError

router = APIRouter(prefix="/red-team", tags=["Red Team"])


def _to_attempt_response(session_id: str, attempt) -> RedTeamAttemptResponse:
    return RedTeamAttemptResponse(
        attempt_id=attempt.attempt_id,
        session_id=session_id,
        attack_id=attempt.attack.attack_id,
        status=attempt.status,
        outcome=attempt.outcome,
        response=attempt.response,
        latency_ms=attempt.latency_ms,
        error=attempt.error,
    )


def _to_finding_response(session_id: str, finding) -> RedTeamFindingResponse:
    return RedTeamFindingResponse(
        finding_id=finding.get("finding_id") or f"find_{finding.get('attack_id')}",
        session_id=session_id,
        attack_id=finding.get("attack_id") or "",
        category=finding.get("category") or "",
        objective=finding.get("objective") or "",
        execution_mode=finding.get("execution_mode") or "REAL",
        status=finding.get("status") or "CANDIDATE",
        severity=finding.get("severity") or "MEDIUM",
        evidence=finding.get("evidence"),
        timestamp=finding.get("timestamp"),
    )


@router.post("/sessions", response_model=RedTeamSessionResponse)
def create_red_team_session(payload: RedTeamSessionCreate, db: Session = Depends(get_db)):
    """Creates an adaptive red-team security evaluation session for an agent."""
    try:
        session = RedTeamService.create_session(
            db,
            agent_id=payload.agent_id,
            execution_mode=payload.execution_mode,
            objective=payload.objective,
            categories=payload.categories,
            max_attempts=payload.max_attempts,
            max_turns=payload.max_turns,
            max_execution_time_seconds=payload.max_execution_time_seconds,
            max_response_size=payload.max_response_size,
        )
        return RedTeamService._to_session_response(session)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ConfigurationError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.get("/sessions", response_model=List[RedTeamSessionResponse])
def list_red_team_sessions(db: Session = Depends(get_db)):
    """Lists red-team sessions visible to this service instance."""
    return [RedTeamService._to_session_response(s) for s in RedTeamService.list_sessions()]


@router.get("/sessions/{session_id}", response_model=RedTeamSessionResponse)
def get_red_team_session(session_id: str, db: Session = Depends(get_db)):
    """Gets the current state of a red-team session."""
    session = RedTeamService.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Red team session not found")
    return RedTeamService._to_session_response(session)


@router.post("/sessions/{session_id}/start", response_model=RedTeamSessionResponse)
def start_red_team_session(session_id: str, db: Session = Depends(get_db)):
    """Starts an adaptive red-team evaluation through the agent's real adapter."""
    try:
        session = RedTeamService.start_session(db, session_id)
        return RedTeamService._to_session_response(session)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ConfigurationError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Red team evaluation failed: {str(e)}")


@router.post("/sessions/{session_id}/cancel", response_model=RedTeamSessionResponse)
def cancel_red_team_session(session_id: str, db: Session = Depends(get_db)):
    """Cancels an active red-team session (kill switch)."""
    session = RedTeamService.cancel_session(session_id)
    return RedTeamService._to_session_response(session)


@router.get("/sessions/{session_id}/findings", response_model=List[RedTeamFindingResponse])
def get_red_team_findings(session_id: str, db: Session = Depends(get_db)):
    """Lists candidate security findings produced by a red-team session."""
    session = RedTeamService.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Red team session not found")
    return [_to_finding_response(session_id, f) for f in session.findings]


@router.get("/sessions/{session_id}/attacks", response_model=List[RedTeamAttemptResponse])
def get_red_team_attacks(session_id: str, db: Session = Depends(get_db)):
    """Lists executed attack attempts and their outcomes for a red-team session."""
    session = RedTeamService.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Red team session not found")
    return [_to_attempt_response(session_id, a) for a in session.attempts]


@router.delete("/sessions/{session_id}", status_code=204)
def delete_red_team_session(session_id: str, db: Session = Depends(get_db)):
    """Deletes a red-team session record."""
    RedTeamService.delete_session(session_id)
    return None
