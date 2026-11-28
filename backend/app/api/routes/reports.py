from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from backend.app.api.dependencies import get_db
from backend.app.schemas.report import ReportResponse
from backend.app.services.report_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/{evaluation_id}", response_model=ReportResponse)
def generate_report(evaluation_id: str, format: str = Query("json", pattern="^(json|pdf|csv)$"), db: Session = Depends(get_db)):
    """Generates and downloads evaluation report in JSON, PDF (HTML), or CSV format."""
    try:
        return ReportService.generate_report(db, evaluation_id, format)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Report generation failed: {str(e)}")
