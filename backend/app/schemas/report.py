from pydantic import BaseModel
from typing import Optional


class ReportRequest(BaseModel):
    evaluation_id: str
    format: str = "json"  # json, pdf, csv


class ReportResponse(BaseModel):
    report_id: str
    evaluation_id: str
    execution_mode: str = "REAL"
    is_mock_adapter: bool = False
    status: str = "COMPLETED"
    format: str
    content: str
