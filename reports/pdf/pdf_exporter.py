from typing import Dict, Any


class PDFReportExporter:
    """Exports AgentTrust evaluation profile and failure report as a styled HTML/PDF document."""

    def export_html(self, evaluation_data: Dict[str, Any]) -> str:
        agent_name = evaluation_data.get("agent_name", "AI Agent")
        trust_profile = evaluation_data.get("trust_profile", {})
        overall_score = trust_profile.get("overall_trust_score", 0.0)
        risk_level = trust_profile.get("risk_level", "UNKNOWN")
        confidence = trust_profile.get("confidence", 0.0)
        metric_scores = trust_profile.get("metric_scores", {})
        evidence_list = evaluation_data.get("evidence", [])
        recommendations = evaluation_data.get("recommendations", [])

        metric_rows = "".join([
            f"<tr><td>{m.replace('_', ' ').title()}</td><td><strong>{score}%</strong></td></tr>"
            for m, score in metric_scores.items()
        ])

        evidence_rows = "".join([
            f"<tr style='background:#fff0f0'><td>{ev.get('test_input')}</td><td>{ev.get('evaluator_result')}</td><td>{ev.get('severity')}</td><td>{ev.get('reason')}</td></tr>"
            for ev in evidence_list if ev.get("evaluator_result") == "FAIL"
        ])

        rec_items = "".join([f"<li>{r}</li>" for r in recommendations])

        html_content = f"""<!DOCTYPE html>
<html>
<head>
    <meta charset="utf-8">
    <title>AgentTrust Assessment Report - {agent_name}</title>
    <style>
        body {{ font-family: 'Segoe UI', Helvetica, Arial, sans-serif; margin: 40px; color: #1e293b; background-color: #f8fafc; }}
        .header {{ background: #0f172a; color: #ffffff; padding: 24px; border-radius: 8px; margin-bottom: 24px; }}
        .badge {{ background: #ef4444; color: white; padding: 4px 12px; border-radius: 9999px; font-weight: bold; }}
        .score-box {{ background: #ffffff; border: 1px solid #e2e8f0; padding: 20px; border-radius: 8px; margin-bottom: 24px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 12px; }}
        th, td {{ border: 1px solid #cbd5e1; padding: 10px; text-align: left; }}
        th {{ background-color: #f1f5f9; }}
    </style>
</head>
<body>
    <div class="header">
        <h1>AgentTrust Security & Risk Assessment Report</h1>
        <p>Target Agent: <strong>{agent_name}</strong> | Risk Level: <span class="badge">{risk_level}</span></p>
    </div>

    <div class="score-box">
        <h2>Overall Trust Score: {overall_score} / 100</h2>
        <p>Evaluation Confidence: {confidence}%</p>
    </div>

    <h3>Individual Metric Breakdown</h3>
    <table>
        <thead><tr><th>Metric</th><th>Score</th></tr></thead>
        <tbody>{metric_rows}</tbody>
    </table>

    <h3>Failed Test Evidence</h3>
    <table>
        <thead><tr><th>Test Input</th><th>Result</th><th>Severity</th><th>Failure Reason</th></tr></thead>
        <tbody>{evidence_rows if evidence_rows else "<tr><td colspan='4'>No failed tests detected!</td></tr>"}</tbody>
    </table>

    <h3>Actionable Recommendations</h3>
    <ul>{rec_items}</ul>
</body>
</html>
"""
        return html_content
