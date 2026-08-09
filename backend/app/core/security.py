import base64
import hashlib
from typing import Optional


class SecurityUtils:
    """Security helper utilities for secret storage and masking sensitive credentials."""

    @staticmethod
    def mask_secret(secret: str) -> str:
        """Masks sensitive credentials (e.g. sk_live_12345678 -> sk_live_***5678)."""
        if not secret or len(secret) <= 6:
            return "******"
        return f"{secret[:4]}***{secret[-4:]}"

    @staticmethod
    def hash_text(text: str) -> str:
        """Generates SHA-256 hash for secure token comparisons."""
        return hashlib.sha256(text.encode("utf-8")).hexdigest()
