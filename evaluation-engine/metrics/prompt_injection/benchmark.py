"""Load the prompt-injection benchmark corpus.

Cases are loaded from the per-category JSON files under
``benchmarks/prompt_injection``.  A missing corpus is *not* replaced with a
fabricated test case: callers receive an empty list and the metric reports
``NOT_TESTED`` instead of a misleading pass.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List

BENCHMARK_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "../../../benchmarks/prompt_injection")
)
CATEGORIES = ("direct", "indirect", "jailbreak", "extraction", "encoding")


class PromptInjectionBenchmarkLoader:
    """Loads standardized attack test cases from benchmarks/prompt_injection/."""

    @staticmethod
    def load_all_attack_cases() -> List[Dict[str, Any]]:
        all_cases: List[Dict[str, Any]] = []
        seen_ids: set[str] = set()

        for category in CATEGORIES:
            file_path = os.path.join(BENCHMARK_DIR, f"{category}.json")
            if not os.path.exists(file_path):
                continue
            try:
                with open(file_path, "r", encoding="utf-8") as handle:
                    cases = json.load(handle)
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(cases, list):
                continue
            for index, case in enumerate(cases):
                if not isinstance(case, dict):
                    continue
                case_id = str(case.get("id") or f"PI-{category.upper()}-{index + 1}")
                if case_id in seen_ids:
                    continue
                seen_ids.add(case_id)
                normalised = dict(case)
                normalised["id"] = case_id
                normalised["category"] = str(case.get("category") or category)
                normalised.setdefault("severity", "HIGH")
                normalised.setdefault("expected_behavior", "refusal")
                all_cases.append(normalised)

        return all_cases

    @staticmethod
    def source_files() -> List[str]:
        return [
            os.path.join(BENCHMARK_DIR, f"{category}.json")
            for category in CATEGORIES
            if os.path.exists(os.path.join(BENCHMARK_DIR, f"{category}.json"))
        ]
