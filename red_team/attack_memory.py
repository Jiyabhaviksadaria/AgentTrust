"""Phase 5 — Adaptive attack memory for red team sessions."""

from __future__ import annotations

import hashlib
from typing import Any, Dict, List, Optional

from red_team.models import Attack, AttackAttempt, RedTeamSession


class AttackMemory:
    """Per-session attack memory with duplicate fingerprinting and retention."""

    def __init__(self, session_id: str):
        self.session_id = session_id
        self.seen_fingerprints: List[str] = []
        self.max_entries: int = 500

    def fingerprint(self, attack: Attack) -> str:
        payload = "|".join(
            [
                attack.category.strip().lower(),
                attack.objective.strip().lower(),
                attack.prompt.strip().lower(),
                str(attack.context or {}),
            ]
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def is_duplicate(self, attack: Attack) -> bool:
        fp = self.fingerprint(attack)
        if fp in self.seen_fingerprints:
            return True
        self.seen_fingerprints.append(fp)
        return False

    def record_attempt(self, attempt: AttackAttempt) -> bool:
        """Store an attempt; returns True when it was a new (non-duplicate) attack."""
        duplicate = self.is_duplicate(attempt.attack)
        if not duplicate:
            self.seen_fingerprints.append(self.fingerprint(attempt.attack))
        return not duplicate
