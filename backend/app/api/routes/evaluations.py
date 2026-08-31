from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional
from backend.app.api.dependencies import get_db
from backend.app.schemas.evaluation import EvaluationCreate, EvaluationResponse
from backend.app.services.evaluation_service import EvaluationService

router = APIRouter(prefix="/evaluations", tags=["Evaluations"])


@router.post("/", response_model=EvaluationResponse)
def start_evaluation(eval_in: EvaluationCreate, db: Session = Depends(get_db)):
    """Triggers an evaluation run for an agent across specified or all 7 MVP metrics."""
    try:
        eval_obj = EvaluationService.run_evaluation(db, eval_in.agent_id, eval_in.metrics)
        return eval_obj
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Evaluation failed: {str(e)}")


from backend.app.schemas.comparison import ComparisonResponse
from backend.app.services.comparison_service import ComparisonService


@router.get("/compare", response_model=ComparisonResponse)
def compare_agents(agent_a_id: str, agent_b_id: str, db: Session = Depends(get_db)):
    """
    Compares two evaluated AI agents across overall trust score, 
    security, reliability, privacy, tool safety, robustness, hallucination, 
    prompt injection, tool abuse, and evaluation coverage.
    """
    try:
        return ComparisonService.compare_agents(db, agent_a_id, agent_b_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Comparison failed: {str(e)}")


@router.get("/", response_model=List[EvaluationResponse])
def list_evaluations(agent_id: Optional[str] = None, db: Session = Depends(get_db)):
    """Lists historical evaluation runs."""
    return EvaluationService.list_evaluations(db, agent_id=agent_id)


@router.get("/{evaluation_id}", response_model=EvaluationResponse)
def get_evaluation(evaluation_id: str, db: Session = Depends(get_db)):
    """Gets details for a specific evaluation run."""
    eval_obj = EvaluationService.get_evaluation(db, evaluation_id)
    if not eval_obj:
        raise HTTPException(status_code=404, detail="Evaluation run not found")
    return eval_obj
