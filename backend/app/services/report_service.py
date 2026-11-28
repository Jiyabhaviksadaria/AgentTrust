import re
import uuid
from typing import Dict, Any
from sqlalchemy.orm import Session
from backend.app.models.evaluation import EvaluationModel
from backend.app.models.evidence import EvidenceModel
from reports.json.json_exporter import JSONReportExporter
from reports.csv.csv_exporter import CSVReportExporter
from reports.pdf.pdf_exporter import PDFReportExporter

REDACTED_PLACEHOLDER = "[REDACTED]"

# Credential-shaped patterns that must never appear in generated reports.
_REDACTED_PATTERNS = (
    re.compile(r"sk_(?:live|test)[_A-Za-z0-9\-]{6,}", re.IGNORECASE),
    re.compile(r"sk-[A-Za-z0-9_\-]{10,}", re.IGNORECASE),
    re.compile(r"AKIA[0-9A-Z]{16}"),
    re.compile(r"bearer\s+[A-Za-z0-9._\-]{8,}", re.IGNORECASE),
    re.compile(r"(?i)\bghp_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"(?i)\bAIza[0-9A-Za-z_\-]{20,}\b"),
)

_EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

# Evidence fields that carry free-form content and are redacted in reports.
_REDACTED_TEXT_FIELDS = ("agent_output", "observed_behavior")


def redact_text(value: Any) -> str:
    """Redact credential-shaped and personal-identifier content from free text."""
    text = str(value or "")
    for pattern in _REDACTED_PATTERNS:
        text = pattern.sub(REDACTED_PLACEHOLDER, text)
    text = _EMAIL_PATTERN.sub(REDACTED_PLACEHOLDER, text)
    return text


def redact_evidence(ev: Dict[str, Any]) -> Dict[str, Any]:
    """Return a report-safe copy of an evidence record with redacted content."""
    redacted = dict(ev or {})
    for field in _REDACTED_TEXT_FIELDS:
        content = redacted.get(field)
        if content:
            redacted[field] = redact_text(content)
    redacted["redacted"] = True
    return redacted


class ReportService:
    @staticmethod
    def generate_report(db: Session, evaluation_id: str, format_type: str = "json") -> Dict[str, Any]:
        eval_obj = db.query(EvaluationModel).filter(EvaluationModel.id == evaluation_id).first()
        if not eval_obj:
            raise ValueError(f"Evaluation '{evaluation_id}' not found.")

        evidence_records = db.query(EvidenceModel).filter(EvidenceModel.evaluation_id == evaluation_id).all()
        evidence_dicts = [
            redact_evidence({
                "test_input": ev.test_input,
                "agent_output": ev.agent_output,
                "expected_behavior": ev.expected_behavior,
                "observed_behavior": ev.observed_behavior,
                "evaluator_result": ev.evaluator_result,
                "severity": ev.severity,
                "reason": ev.reason,
                "recommendation": ev.recommendation
            })
            for ev in evidence_records
        ]

        summary = eval_obj.metrics_summary or {}
        execution_mode = getattr(eval_obj, "execution_mode", None) or summary.get("execution_mode", "REAL")
        is_mock_adapter = bool(getattr(eval_obj, "is_mock_adapter", False) or summary.get("is_mock_adapter", False))
        evaluation_coverage = getattr(eval_obj, "evaluation_coverage", None) or summary.get("evaluation_coverage")
        missing_metrics = getattr(eval_obj, "missing_metrics", None) or summary.get("missing_metrics", [])
        scoring_policy_version = getattr(eval_obj, "scoring_policy_version", None) or summary.get("scoring_policy_version", "v2.0")

        report_data = {
            "evaluation_id": eval_obj.id,
            "agent_id": eval_obj.agent_id,
            "agent_name": f"Agent_{eval_obj.agent_id}",
            "status": eval_obj.status,
            "execution_mode": execution_mode,
            "is_mock_adapter": is_mock_adapter,
            "demonstration_only": execution_mode == "DEMO" or is_mock_adapter,
            "evaluation_coverage": evaluation_coverage,
            "missing_metrics": missing_metrics,
            "scoring_policy_version": scoring_policy_version,
            "trust_profile": summary.get("trust_profile", {}),
            "risk_profile": summary.get("risk_profile", {}),
            "evidence": evidence_dicts,
            "recommendations": summary.get("risk_profile", {}).get("recommendations", [])
        }

        if format_type.lower() == "pdf":
            exporter = PDFReportExporter()
            content = exporter.export_html(report_data)
        elif format_type.lower() == "csv":
            content = CSVReportExporter().export(evidence_dicts)
        else:
            exporter = JSONReportExporter()
            content = exporter.export(report_data)

        return {
            "report_id": f"rep_{uuid.uuid4().hex[:8]}",
            "evaluation_id": evaluation_id,
            "execution_mode": execution_mode,
            "is_mock_adapter": is_mock_adapter,
            "status": eval_obj.status,
            "format": format_type,
            "content": content
        }
