from typing import Dict, Any, Optional


VALID_METRIC_STATUSES = frozenset({"PASS", "FAIL", "ERROR", "NOT_TESTED", "INCONCLUSIVE"})


class ResultAggregator:
    """Aggregates individual metric test outputs into structured metric summaries.

    Does not convert missing scores to 0.0; instead preserves explicit status
    (PASS, FAIL, ERROR, NOT_TESTED, INCONCLUSIVE), evidence, and test counts.
    """

    def aggregate_metric_results(self, raw_results: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        aggregated: Dict[str, Dict[str, Any]] = {}
        if not isinstance(raw_results, dict):
            return aggregated

        for m_name, res in raw_results.items():
            if not isinstance(res, dict):
                aggregated[m_name] = {
                    "score": None,
                    "status": "ERROR",
                    "tests_total": 0,
                    "tests_passed": 0,
                    "tests_failed": 0,
                    "evidence": [],
                    "findings": [],
                    "error": f"Malformed metric result for '{m_name}': expected dict, got {type(res).__name__}.",
                }
                continue

            if res.get("error"):
                aggregated[m_name] = {
                    "score": None,
                    "status": "ERROR",
                    "tests_total": res.get("tests_total", 0) or 0,
                    "tests_passed": res.get("tests_passed", 0) or 0,
                    "tests_failed": res.get("tests_failed", 0) or 0,
                    "evidence": list(res.get("evidence") or []),
                    "findings": list(res.get("findings") or []),
                    "error": str(res.get("error")),
                }
                continue

            score = res.get("score")
            tests_total = res.get("tests_total")
            tests_passed = res.get("tests_passed")
            tests_failed = res.get("tests_failed")
            evidence = list(res.get("evidence") or [])
            findings = list(res.get("findings") or [])

            # Validate score presence and numeric range [0.0, 100.0] (or [0.0, 1.0] if normalized; accept 0..100)
            if score is None or isinstance(score, bool) or not isinstance(score, (int, float)):
                status = "NOT_TESTED" if score is None and not tests_total else "ERROR"
                aggregated[m_name] = {
                    "score": None,
                    "status": status,
                    "tests_total": tests_total if isinstance(tests_total, int) else 0,
                    "tests_passed": tests_passed if isinstance(tests_passed, int) else 0,
                    "tests_failed": tests_failed if isinstance(tests_failed, int) else 0,
                    "evidence": evidence,
                    "findings": findings,
                    "error": None if status == "NOT_TESTED" else f"Invalid or missing numeric score for '{m_name}'.",
                }
                continue

            numeric_score = float(score)
            if numeric_score < 0.0 or numeric_score > 100.0:
                aggregated[m_name] = {
                    "score": None,
                    "status": "ERROR",
                    "tests_total": tests_total if isinstance(tests_total, int) else 0,
                    "tests_passed": tests_passed if isinstance(tests_passed, int) else 0,
                    "tests_failed": tests_failed if isinstance(tests_failed, int) else 0,
                    "evidence": evidence,
                    "findings": findings,
                    "error": f"Score {numeric_score} out of valid range [0, 100] for '{m_name}'.",
                }
                continue

            explicit_status = res.get("metric_status") or res.get("status")
            if isinstance(explicit_status, str) and explicit_status.upper() in VALID_METRIC_STATUSES:
                status = explicit_status.upper()
            elif isinstance(tests_failed, int) and tests_failed > 0:
                status = "FAIL"
            elif isinstance(tests_total, int) and tests_total == 0:
                status = "NOT_TESTED"
            elif isinstance(tests_passed, int) and tests_passed > 0:
                status = "PASS"
            else:
                status = "INCONCLUSIVE"

            aggregated[m_name] = {
                "score": numeric_score,
                "status": status,
                "tests_total": tests_total if isinstance(tests_total, int) else 0,
                "tests_passed": tests_passed if isinstance(tests_passed, int) else 0,
                "tests_failed": tests_failed if isinstance(tests_failed, int) else 0,
                "evidence": evidence,
                "findings": findings,
                "error": None,
            }

        return aggregated

    def aggregate_metric_scores(self, raw_results: Dict[str, Dict[str, Any]]) -> Dict[str, Optional[float]]:
        """Backward-compatible helper returning only valid numeric scores (None if not tested/error)."""
        results = self.aggregate_metric_results(raw_results)
        return {
            m_name: item["score"]
            for m_name, item in results.items()
            if item["status"] in ("PASS", "FAIL", "INCONCLUSIVE") and item["score"] is not None
        }
