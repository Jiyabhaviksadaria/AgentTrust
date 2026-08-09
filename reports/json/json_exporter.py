import json
from typing import Dict, Any


class JSONReportExporter:
    """Exports full AgentTrust evaluation results as a structured JSON file."""

    def export(self, evaluation_data: Dict[str, Any]) -> str:
        return json.dumps(evaluation_data, indent=2, default=str)
