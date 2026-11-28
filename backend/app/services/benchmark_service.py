"""Benchmark suite loading with deterministic, auditable version metadata."""

from __future__ import annotations

import hashlib
import json
import os
from typing import Any, Dict, List

from evaluation_engine.metrics.prompt_injection.benchmark import (
    PromptInjectionBenchmarkLoader,
)
from evaluation_engine.registry import EvaluatorRegistry

BENCHMARK_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../../benchmarks"))


class BenchmarkService:
    @staticmethod
    def list_available_benchmarks() -> List[str]:
        return EvaluatorRegistry.list_metrics()

    @staticmethod
    def _load_json_cases(path: str) -> List[Dict[str, Any]]:
        if not os.path.exists(path):
            return []
        try:
            with open(path, "r", encoding="utf-8") as handle:
                cases = json.load(handle)
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(cases, list):
            return []
        return [case for case in cases if isinstance(case, dict)]

    @staticmethod
    def load_benchmark_suite(metric_name: str) -> List[Dict[str, Any]]:
        """Return the configured cases for a metric.

        A missing or malformed suite yields an empty list rather than a
        fabricated generic case; the evaluator then reports ``NOT_TESTED``.
        """
        name = metric_name.lower().strip()
        if name not in EvaluatorRegistry.list_metrics():
            raise ValueError(f"Unknown metric '{metric_name}'.")

        if name == "prompt_injection":
            return PromptInjectionBenchmarkLoader.load_all_attack_cases()

        suite_path = os.path.join(BENCHMARK_DIR, name, "suite.json")
        return BenchmarkService._load_json_cases(suite_path)

    @staticmethod
    def get_suite_metadata(metric_name: str) -> Dict[str, Any]:
        """Return a stable version/hash and source description for a suite."""
        name = metric_name.lower().strip()
        cases = BenchmarkService.load_benchmark_suite(name)
        canonical = json.dumps(cases, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()

        if name == "prompt_injection":
            sources = [
                os.path.relpath(path, BENCHMARK_DIR).replace("\\", "/")
                for path in PromptInjectionBenchmarkLoader.source_files()
            ]
            source = ", ".join(sources) if sources else "benchmarks/prompt_injection (no files found)"
        else:
            relative = os.path.join(name, "suite.json")
            source = relative.replace("\\", "/")

        return {
            "metric": name,
            "suite_version": f"sha256:{digest[:12]}",
            "sha256": digest,
            "source": source,
            "test_count": len(cases),
        }
