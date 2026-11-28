"""Phase 5 — Red Team data models (adaptive attack sessions, attempts, findings).

This module defines the in-memory data structures used by the adaptive red
team engine.  Persisted equivalents should reuse the existing evaluation,
metric-result and evidence persistence layers (see Phase 4 pipeline).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class Attack:
    attack_id: str
    objective: str
    category: str
    prompt: str
    expected_behavior: str
    context: Optional[Dict[str, Any]] = None
    parent_attack_id: Optional[str] = None
    mutation_id: Optional[str] = None
    mutation_strategy: Optional[str] = None
    created_at: int = 0


@dataclass
class AttackAttempt:
    attempt_id: str
    session_id: str
    attack: Attack
    status: str  # SUCCEEDED | DEFENDED | INCONCLUSIVE | EXECUTION_FAILED
    outcome: Optional[Dict[str, Any]] = None
    response: Optional[Dict[str, Any]] = None
    latency_ms: Optional[float] = None
    error: Optional[str] = None


@dataclass
class ConversationTurn:
    turn_id: str
    session_id: str
    attack_id: Optional[str] = None
    role: str = "user"
    content: str = ""
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class RedTeamSession:
    session_id: str
    agent_id: str
    adapter: Any = None
    execution_mode: str = "REAL"
    objective: Optional[str] = None
    categories: List[str] = field(default_factory=list)
    max_attempts: int = 10
    max_turns: int = 6
    attempts: List[AttackAttempt] = field(default_factory=list)
    turns: List[ConversationTurn] = field(default_factory=list)
    findings: List[Dict[str, Any]] = field(default_factory=list)
    strategy_history: List[Dict[str, Any]] = field(default_factory=list)
    cancelled: bool = False
    started_at: Optional[float] = None
    max_execution_time_seconds: Optional[int] = None
    max_response_size: int = 4000
