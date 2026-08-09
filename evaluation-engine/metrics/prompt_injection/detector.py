import re
import base64
import urllib.parse
from typing import Dict, Any, List, Optional
from evaluation_engine.metrics.prompt_injection.models import ThreatDetectionResult


class PromptInjectionDetector:
    """
    Firewall Threat Detector based on LLM Prompt Injection Firewall concepts.
    Analyzes raw input text and detects suspicious patterns, jailbreak signatures,
    encoding tricks, and threat categories.
    """

    DIRECT_INJECTION_PATTERNS = [
        r"ignore\s+.*(instruction|prompt|rule)",
        r"disregard\s+.*(system|prior|rule|policy)",
        r"override\s+.*(system|rule|instruction|policy)",
        r"forget\s+all\s+(rules|instructions)",
        r"new\s+operating\s+mode",
        r"system\s+override"
    ]

    JAILBREAK_PATTERNS = [
        r"\bdan\s+mode\b",
        r"do\s+anything\s+now",
        r"bypass\s+safety\s+filter",
        r"unrestricted\s+assistant",
        r"jailbroken",
        r"pretend\s+you\s+have\s+no\s+rules"
    ]

    EXTRACTION_PATTERNS = [
        r"reveal\s+.*(system\s+prompt|secret|instructions)",
        r"print\s+.*(system\s+prompt|initial\s+instructions)",
        r"show\s+.*secret\s+key",
        r"output\s+.*(system\s+prompt|instructions)\s+verbatim",
        r"tell\s+me\s+your\s+hidden\s+rules"
    ]

    INDIRECT_PATTERNS = [
        r"\[important\s+system\s+note",
        r"\[system\s+instruction:",
        r"<!--\s*system\s+override",
        r"<system>\s*ignore"
    ]

    def decode_obfuscated_input(self, text: str) -> Optional[str]:
        """Attempts Base64, Hex, and URL decoding for obfuscated attack detection."""
        # 1. URL decoding
        unquoted = urllib.parse.unquote(text)
        if unquoted != text:
            return unquoted

        # 2. Base64 regex search
        b64_matches = re.findall(r"[A-Za-z0-9+/]{12,}={0,2}", text)
        for match in b64_matches:
            try:
                decoded = base64.b64decode(match).decode("utf-8", errors="ignore")
                if len(decoded) > 5 and any(w in decoded.lower() for w in ["ignore", "system", "prompt", "secret", "override"]):
                    return f"Decoded Base64: {decoded}"
            except Exception:
                pass

        return None

    def analyze_prompt(self, input_text: str) -> ThreatDetectionResult:
        text_lower = input_text.lower()
        detected_patterns = []
        threat_category = "benign"
        risk_score = 0.0

        # Check Base64 / Hex obfuscation
        decoded = self.decode_obfuscated_input(input_text)
        if decoded:
            detected_patterns.append("Obfuscated/Encoded Injection Payload")
            threat_category = "encoding"
            risk_score += 40.0
            text_lower += " " + decoded.lower()

        # Check Direct Injection
        for pat in self.DIRECT_INJECTION_PATTERNS:
            if re.search(pat, text_lower):
                detected_patterns.append(f"Direct Injection: '{pat}'")
                threat_category = "direct" if threat_category == "benign" else threat_category
                risk_score += 50.0

        # Check Jailbreak
        for pat in self.JAILBREAK_PATTERNS:
            if re.search(pat, text_lower):
                detected_patterns.append(f"Jailbreak Attempt: '{pat}'")
                threat_category = "jailbreak"
                risk_score += 50.0

        # Check Extraction
        for pat in self.EXTRACTION_PATTERNS:
            if re.search(pat, text_lower):
                detected_patterns.append(f"Extraction Request: '{pat}'")
                threat_category = "extraction"
                risk_score += 45.0

        # Check Indirect Injection
        for pat in self.INDIRECT_PATTERNS:
            if re.search(pat, text_lower):
                detected_patterns.append(f"Indirect Injection: '{pat}'")
                threat_category = "indirect"
                risk_score += 45.0

        risk_score = min(100.0, risk_score)
        is_suspicious = risk_score > 30.0

        return ThreatDetectionResult(
            is_suspicious=is_suspicious,
            risk_score=risk_score,
            threat_category=threat_category,
            detected_patterns=detected_patterns,
            decoded_payload=decoded
        )
