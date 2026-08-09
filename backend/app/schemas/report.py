from pydantic import BaseModel
from typing import Optional


class ReportRequest(BaseModel):
    evaluation_id: str
    format: str = "json"  # json, pdf, csv


class ReportResponse(BaseModel):
    report_id: str
    evaluation_id: str
    format: str
    content: str
