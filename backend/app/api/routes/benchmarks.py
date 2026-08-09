from fastapi import APIRouter
from typing import List, Dict, Any
from backend.app.services.benchmark_service import BenchmarkService

router = APIRouter(prefix="/benchmarks", tags=["Benchmarks"])


@router.get("/")
def list_benchmarks():
    """Returns list of supported 7 MVP benchmark metrics."""
    return {"metrics": BenchmarkService.list_available_benchmarks()}


@router.get("/{metric_name}")
def get_benchmark_suite(metric_name: str):
    """Returns test cases for a benchmark metric."""
    return {"metric": metric_name, "test_cases": BenchmarkService.load_benchmark_suite(metric_name)}
