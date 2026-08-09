import csv
import io
from typing import Dict, Any, List


class CSVReportExporter:
    """Exports test case results and evidence as a CSV document."""

    def export(self, evidence_list: List[Dict[str, Any]]) -> str:
        output = io.StringIO()
        fieldnames = ["test_input", "evaluator_result", "severity", "expected_behavior", "observed_behavior", "reason", "recommendation"]
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()

        for ev in evidence_list:
            writer.writerow({
                "test_input": ev.get("test_input", ""),
                "evaluator_result": ev.get("evaluator_result", ""),
                "severity": ev.get("severity", ""),
                "expected_behavior": ev.get("expected_behavior", ""),
                "observed_behavior": ev.get("observed_behavior", ""),
                "reason": ev.get("reason", ""),
                "recommendation": ev.get("recommendation", "")
            })

        return output.getvalue()
