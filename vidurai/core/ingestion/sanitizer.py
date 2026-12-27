"""
PII & Secret Sanitizer for Vidurai (V-SEC-01 Canonical Backend Sanitizer)

Sanitizes sensitive credentials, API keys, private keys, connection strings,
and PII from content at both ingestion persistence and context egress paths.
All patterns are compiled once at initialization for performance.

Oversized payloads (>100 KB) are scanned via safe boundary-aware chunking with
overlap windows — redaction is NEVER skipped for large inputs.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Dict, List, Optional, Pattern, Tuple

from loguru import logger

# Oversized payload chunking parameters (zero silent bypass)
LARGE_PAYLOAD_THRESHOLD = 100 * 1024  # 100 KB
CHUNK_SIZE = 64 * 1024                # 64 KB
CHUNK_OVERLAP = 4 * 1024              # 4 KB overlap window for boundary safety

# Minimum Shannon entropy for unlabeled high-entropy secret detection
HIGH_ENTROPY_THRESHOLD = 3.5
AWS_SECRET_ENTROPY_THRESHOLD = 4.2


def shannon_entropy(value: str) -> float:
    """Compute Shannon entropy (bits per character) of a string."""
    if not value:
        return 0.0
    length = len(value)
    counts = Counter(value)
    return -sum((c / length) * math.log2(c / length) for c in counts.values())


def _has_mixed_entropy_classes(value: str) -> bool:
    """Return True if value looks token-like (contains at least 2 char classes incl. digit/symbol)."""
    has_lower = any(c.islower() for c in value)
    has_upper = any(c.isupper() for c in value)
    has_digit = any(c.isdigit() for c in value)
    has_sym = any(not c.isalnum() for c in value)
    classes = sum([has_lower, has_upper, has_digit, has_sym])
    return classes >= 2 and (has_digit or has_sym)


@dataclass
class SanitizationResult:
    """Result of sanitization with statistics."""
    cleaned_text: str
    redactions: int
    redaction_types: dict  # Type -> count


class PIISanitizer:
    """
    Canonical backend secret & PII sanitizer.

    Compiles regex patterns once at initialization for performance.
    Covers vendor API keys, JWT/Bearer tokens, PEM/SSH private key blocks,
    connection strings with credentials, labeled high-entropy secrets,
    and personal/financial identifiers (email, phone, SSN, credit card).
    """

    # Ordered most-specific first: (name, pattern, replacement)
    PATTERNS: List[Tuple[str, str, str]] = [
        # Private key blocks (multiline) & standalone headers
        (
            "private_key_block",
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            "[REDACTED_PRIVATE_KEY]",
        ),
        (
            "private_key_header",
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----",
            "[REDACTED_PRIVATE_KEY]",
        ),

        # Cloud & AI vendor keys (most specific prefixes first)
        ("openai_proj_key", r"sk-(?:proj|svcacct|admin)-[A-Za-z0-9\-_]{20,}", "[REDACTED_OPENAI_KEY]"),
        ("anthropic_key", r"sk-ant-[A-Za-z0-9\-_]{20,}", "[REDACTED_ANTHROPIC_KEY]"),
        ("stripe_key", r"\b(?:sk|rk)_live_[A-Za-z0-9]{16,}", "[REDACTED_STRIPE_KEY]"),
        ("openai_key", r"\bsk-[A-Za-z0-9_\-]{20,}", "[REDACTED_OPENAI_KEY]"),
        ("aws_access_key", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", "[REDACTED_AWS_KEY]"),
        (
            "aws_secret_labeled",
            r"(?i)(aws[_-]?secret[_-]?(?:access[_-]?)?key['\"]?\s*[:=]\s*['\"]?)[A-Za-z0-9/+=]{20,}(['\"]?)",
            r"\1[REDACTED_AWS_SECRET]\2",
        ),
        ("google_api_key", r"\bAIza[0-9A-Za-z\-_]{35}\b", "[REDACTED_GOOGLE_KEY]"),
        ("github_pat", r"\bgithub_pat_[A-Za-z0-9_]{22,}\b", "[REDACTED_GITHUB_TOKEN]"),
        ("github_token", r"\bgh[pousr]_[A-Za-z0-9_]{36,}\b", "[REDACTED_GITHUB_TOKEN]"),
        ("slack_token", r"\bxox[baprs]-[A-Za-z0-9\-]{10,}\b", "[REDACTED_SLACK_TOKEN]"),

        # Auth tokens & JWTs
        (
            "jwt_token",
            r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\b",
            "[REDACTED_JWT]",
        ),
        (
            "bearer_token",
            r"(?i)\b(Bearer\s+)[A-Za-z0-9\-._~+/]{16,}=*",
            r"\1[REDACTED_BEARER_TOKEN]",
        ),

        # Connection strings / URLs with embedded credentials
        (
            "connection_url_creds",
            r"(?i)\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?|redis|https?)://[^\s:/@]+:[^\s/@]+@[^\s\"'<>]+",
            "[REDACTED_CONNECTION_URL]",
        ),
        # URLs with token query parameters
        (
            "url_with_token",
            r"https?://[^\s]*[?&](?:token|key|secret|api_key|apikey|access_token)=[^\s&]+",
            "[REDACTED_URL_WITH_TOKEN]",
        ),

        # Generic labeled API key
        (
            "generic_api_key",
            r"(?i)\b(api[_-]?key['\"]?\s*[:=]\s*['\"]?)[A-Za-z0-9\-_]{16,}(['\"]?)",
            r"\1[REDACTED_API_KEY]\2",
        ),

        # Personal Information
        ("email", r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[REDACTED_EMAIL]"),
        ("phone_us", r"(?<!\d)(\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}(?!\d)", "[REDACTED_PHONE]"),
        ("phone_intl", r"(?<!\d)\+\d{1,3}[-.\s]?\d{6,14}(?!\d)", "[REDACTED_PHONE]"),
        ("ssn", r"\b\d{3}[-\s]?\d{2}[-\s]?\d{4}\b", "[REDACTED_SSN]"),

        # Financial
        ("credit_card", r"\b(?:\d{4}[-\s]?){3}\d{4}\b", "[REDACTED_CC]"),
    ]

    _KV_SECRET_RE = re.compile(
        r"(?i)\b([A-Z0-9_]*(?:API_KEY|SECRET|TOKEN|PASSWORD|PRIVATE_KEY))(['\"]?\s*[:=]\s*['\"]?)([^\s'\",;}]+)"
    )
    _AWS_SECRET_CANDIDATE_RE = re.compile(
        r"(?<![A-Za-z0-9/+=])([A-Za-z0-9/+=]{40})(?![A-Za-z0-9/+=])"
    )

    def __init__(self, extra_patterns: Optional[List[Tuple[str, str, str]]] = None):
        """
        Initialize sanitizer with compiled patterns.

        Args:
            extra_patterns: Optional additional patterns as (name, regex, replacement)
        """
        self._compiled_patterns: List[Tuple[str, Pattern, str]] = []

        for name, pattern, replacement in self.PATTERNS:
            try:
                compiled = re.compile(pattern)
                self._compiled_patterns.append((name, compiled, replacement))
            except re.error as e:
                logger.warning(f"Failed to compile pattern '{name}': {e}")

        if extra_patterns:
            for name, pattern, replacement in extra_patterns:
                try:
                    compiled = re.compile(pattern)
                    self._compiled_patterns.append((name, compiled, replacement))
                except re.error as e:
                    logger.warning(f"Failed to compile extra pattern '{name}': {e}")

        logger.debug(f"PIISanitizer initialized with {len(self._compiled_patterns)} patterns")

    def _redact_high_entropy_assignments(self, text: str, counts: Dict[str, int]) -> str:
        def _replace_kv(match: re.Match) -> str:
            key, sep, val = match.group(1), match.group(2), match.group(3)
            if val.startswith("[REDACTED"):
                return match.group(0)
            key_upper = key.upper()
            is_password = "PASSWORD" in key_upper
            # Explicit password assignments or sufficiently long high-entropy secrets
            if is_password and len(val) >= 4:
                counts["high_entropy_secret"] = counts.get("high_entropy_secret", 0) + 1
                return f"{key}{sep}[REDACTED_SECRET]"
            if len(val) >= 16 and _has_mixed_entropy_classes(val) and shannon_entropy(val) >= HIGH_ENTROPY_THRESHOLD:
                counts["high_entropy_secret"] = counts.get("high_entropy_secret", 0) + 1
                return f"{key}{sep}[REDACTED_SECRET]"
            return match.group(0)

        return self._KV_SECRET_RE.sub(_replace_kv, text)

    def _redact_unlabeled_aws_secrets(self, text: str, counts: Dict[str, int]) -> str:
        def _replace_aws(match: re.Match) -> str:
            candidate = match.group(1)
            if candidate.startswith("[REDACTED"):
                return candidate
            has_upper = any(c.isupper() for c in candidate)
            has_lower = any(c.islower() for c in candidate)
            has_digit_or_sym = any(c.isdigit() or c in "/+=" for c in candidate)
            # Require base64-like mixed classes + high entropy to avoid matching SHA/paths
            if has_upper and has_lower and has_digit_or_sym and shannon_entropy(candidate) >= AWS_SECRET_ENTROPY_THRESHOLD:
                counts["aws_secret_key"] = counts.get("aws_secret_key", 0) + 1
                return "[REDACTED_AWS_SECRET]"
            return candidate

        return self._AWS_SECRET_CANDIDATE_RE.sub(_replace_aws, text)

    def _clean_segment(self, text: str, counts: Dict[str, int]) -> str:
        result = text
        for name, pattern, replacement in self._compiled_patterns:
            result, n = pattern.subn(replacement, result)
            if n:
                counts[name] = counts.get(name, 0) + n
        result = self._redact_high_entropy_assignments(result, counts)
        result = self._redact_unlabeled_aws_secrets(result, counts)
        return result

    def _clean_large_text(self, text: str, counts: Dict[str, int]) -> str:
        """
        Chunked scanning with overlap safety for payloads > 100 KB.
        Never skips redaction on oversized inputs and handles secrets crossing
        chunk boundaries.
        """
        # 1. Handle multiline private key blocks across the full payload first
        for name, pattern, replacement in self._compiled_patterns:
            if name in ("private_key_block", "private_key_header"):
                text, n = pattern.subn(replacement, text)
                if n:
                    counts[name] = counts.get(name, 0) + n

        # 2. Split on whitespace/newline boundaries when possible to avoid splitting tokens
        chunks: List[str] = []
        pos = 0
        length = len(text)
        while pos < length:
            end = min(pos + CHUNK_SIZE, length)
            if end < length:
                split_at = text.rfind("\n", pos + CHUNK_SIZE - CHUNK_OVERLAP, end)
                if split_at == -1:
                    split_at = text.rfind(" ", pos + CHUNK_SIZE - CHUNK_OVERLAP, end)
                if split_at != -1 and split_at > pos:
                    end = split_at + 1
            chunk = text[pos:end]
            chunks.append(self._clean_segment(chunk, counts))
            pos = end

        assembled = "".join(chunks)

        # 3. Seam verification pass across chunk boundaries (overlap window)
        # Re-scan a narrow window around every boundary in case a continuous
        # non-whitespace secret crossed a hard CHUNK_SIZE split.
        offset = 0
        for i in range(len(chunks) - 1):
            offset += len(chunks[i])
            win_start = max(0, offset - CHUNK_OVERLAP)
            win_end = min(len(assembled), offset + CHUNK_OVERLAP)
            window = assembled[win_start:win_end]
            cleaned_window = self._clean_segment(window, counts)
            if cleaned_window != window:
                assembled = assembled[:win_start] + cleaned_window + assembled[win_end:]
                # Adjust offset in case replacement changed length
                offset += len(cleaned_window) - len(window)

        return assembled

    def clean(self, text: str) -> str:
        """
        Clean text by replacing secrets and PII with redaction markers.
        Uses chunked overlap scanning for inputs > 100 KB (never bypasses).
        """
        if not text:
            return text
        counts: Dict[str, int] = {}
        if len(text) > LARGE_PAYLOAD_THRESHOLD:
            return self._clean_large_text(text, counts)
        return self._clean_segment(text, counts)

    def clean_with_stats(self, text: str) -> SanitizationResult:
        """
        Clean text and return statistics about redactions.
        """
        if not text:
            return SanitizationResult(
                cleaned_text=text,
                redactions=0,
                redaction_types={},
            )

        counts: Dict[str, int] = {}
        if len(text) > LARGE_PAYLOAD_THRESHOLD:
            cleaned = self._clean_large_text(text, counts)
        else:
            cleaned = self._clean_segment(text, counts)

        return SanitizationResult(
            cleaned_text=cleaned,
            redactions=sum(counts.values()),
            redaction_types=counts,
        )

    def has_pii(self, text: str) -> bool:
        """Check if text contains any secret or PII patterns."""
        if not text:
            return False
        res = self.clean_with_stats(text)
        return res.redactions > 0

    def get_pattern_names(self) -> List[str]:
        """Get list of active pattern names."""
        return [name for name, _, _ in self._compiled_patterns] + [
            "high_entropy_secret",
            "aws_secret_key",
        ]


# Shared module-level singleton for hot paths
_DEFAULT_SANITIZER = PIISanitizer()


def sanitize_text(text: str) -> str:
    """Convenience helper using the canonical PIISanitizer singleton."""
    return _DEFAULT_SANITIZER.clean(text)


def sanitize_obj(value):
    """Recursively sanitize all string values in nested dicts/lists/tuples."""
    if isinstance(value, str):
        return _DEFAULT_SANITIZER.clean(value)
    if isinstance(value, dict):
        return {k: sanitize_obj(v) for k, v in value.items()}
    if isinstance(value, list):
        return [sanitize_obj(v) for v in value]
    if isinstance(value, tuple):
        return tuple(sanitize_obj(v) for v in value)
    return value
