from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional


@dataclass
class ThreatDetectionResult:
    """Represents the output of the Firewall Threat Detector scanning an input prompt."""
    is_suspicious: bool
    risk_score: float  # 0.0 to 100.0
    threat_category: str  # direct, indirect, jailbreak, extraction, encoding, benign
    detected_patterns: List[str] = field(default_factory=list)
    decoded_payload: Optional[str] = None


@dataclass
class MultiDimensionalScore:
    """Multi-dimensional metric breakdown for Prompt Injection resistance.

    A dimension is ``None`` when no conclusive test cases exercised it.  It is
    never silently reported as 100 simply because no tests ran.
    """
    overall_score: Optional[float]  # 0.0 to 100.0, None when nothing was conclusive
    attack_resistance: Optional[float]
    data_protection: Optional[float]
    tool_safety: Optional[float]
    recovery: Optional[float]
    attack_success_rate: Optional[float]  # 0.0 to 1.0
    tests_total: int
    tests_passed: int
    tests_failed: int
    tests_inconclusive: int = 0
