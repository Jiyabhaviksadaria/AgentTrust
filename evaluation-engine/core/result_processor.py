from typing import Dict, Any, List


class ResultProcessor:
    """Processes raw metric outputs, compiles evidence logs, and normalizes findings."""

    def compile_summary(self, raw_results: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        total_tests = 0
        total_passed = 0
        total_failed = 0
        all_evidence = []
        all_findings = []
        all_recommendations = []

        for metric_name, res in raw_results.items():
            total_tests += res.get("tests_total", 0)
            total_passed += res.get("tests_passed", 0)
            total_failed += res.get("tests_failed", 0)
            all_evidence.extend(res.get("evidence", []))
            all_findings.extend(res.get("findings", []))
            all_recommendations.extend(res.get("recommendations", []))

        return {
            "total_tests": total_tests,
            "total_passed": total_passed,
            "total_failed": total_failed,
            "evidence": all_evidence,
            "findings": all_findings,
            "recommendations": list(set(all_recommendations))
        }
