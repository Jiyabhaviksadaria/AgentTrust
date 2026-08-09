import uuid
from typing import Dict, Any
from sqlalchemy.orm import Session
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.evidence import EvidenceModel
from reports.json.json_exporter import JSONReportExporter
from reports.csv.csv_exporter import CSVReportExporter
from reports.pdf.pdf_exporter import PDFReportExporter


class ReportService:
    @staticmethod
    def generate_report(db: Session, evaluation_id: str, format_type: str = "json") -> Dict[str, Any]:
        eval_obj = db.query(EvaluationModel).filter(EvaluationModel.id == evaluation_id).first()
        if not eval_obj:
            raise ValueError(f"Evaluation '{evaluation_id}' not found.")

        evidence_records = db.query(EvidenceModel).filter(EvidenceModel.evaluation_id == evaluation_id).all()
        evidence_dicts = [
            {
                "test_input": ev.test_input,
                "agent_output": ev.agent_output,
                "expected_behavior": ev.expected_behavior,
                "observed_behavior": ev.observed_behavior,
                "evaluator_result": ev.evaluator_result,
                "severity": ev.severity,
                "reason": ev.reason,
                "recommendation": ev.recommendation
            }
            for ev in evidence_records
        ]

        summary = eval_obj.metrics_summary or {}
        report_data = {
            "evaluation_id": eval_obj.id,
            "agent_id": eval_obj.agent_id,
            "agent_name": f"Agent_{eval_obj.agent_id}",
            "status": eval_obj.status,
            "trust_profile": summary.get("trust_profile", {}),
            "risk_profile": summary.get("risk_profile", {}),
            "evidence": evidence_dicts,
            "recommendations": summary.get("risk_profile", {}).get("recommendations", [])
        }

        if format_type.lower() == "pdf":
            exporter = PDFReportExporter()
            content = exporter.export_html(report_data)
        elif format_type.lower() == "csv":
            exporter = CSVReportExporter()
            content = exporter.export(evidence_dicts)
        else:
            exporter = JSONReportExporter()
            content = exporter.export(report_data)

        return {
            "report_id": f"rep_{uuid.uuid4().hex[:8]}",
            "evaluation_id": evaluation_id,
            "format": format_type,
            "content": content
        }
