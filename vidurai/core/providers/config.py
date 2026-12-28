"""
Local Inference Configuration (V-SEC-01 / V-AI-01)

Strictly enforces loopback-only binding when allow_cloud_fallback is False
and supports explicit environment overrides without any cloud SDK dependency.
"""

import ipaddress
import os
from typing import Optional
from urllib.parse import urlparse

from pydantic import BaseModel, Field

_LOOPBACK_HOSTNAMES = {"localhost", "127.0.0.1", "::1"}


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


class LocalInferenceConfig(BaseModel):
    """
    Explicit configuration for local OpenAI-compatible inference binding.
    Supports env overrides: VIDURAI_LLM_BASE_URL, VIDURAI_LLM_MODEL, VIDURAI_LLM_ENABLED.
    """

    provider_type: str = "openai_compatible_local"
    enabled: bool = True
    base_url: str = "http://127.0.0.1:1234/v1"
    model: str = "auto"
    model_id: Optional[str] = None  # backward-compatible alias
    max_context_tokens: int = Field(default=4096, ge=256)
    max_output_tokens: int = Field(default=768, ge=16)
    timeout_seconds: float = Field(default=30.0, gt=0.0)
    max_memory_percent: float = Field(default=85.0, gt=0.0, le=100.0)
    max_swap_percent: float = Field(default=75.0, gt=0.0, le=100.0)
    min_swap_used_gb: float = Field(default=4.0, ge=0.0)
    max_concurrency: int = Field(default=1, ge=1)
    max_queue_size: int = Field(default=8, ge=1)

    # AI-01 / V-SEC-01: never silently fall back to cloud
    allow_cloud_fallback: bool = False

    def resolved_model_preference(self) -> str:
        """Return explicit model name if configured, else 'auto'."""
        if self.model and self.model.strip() and self.model.strip().lower() != "auto":
            return self.model.strip()
        if self.model_id and self.model_id.strip() and self.model_id.strip().lower() != "auto":
            return self.model_id.strip()
        return "auto"

    def validate_local_binding(self) -> bool:
        """
        Strictly ensure base_url targets a loopback host via URL parsing.
        Rejects spoofed hostnames (e.g., http://127.0.0.1.attacker.test),
        embedded userinfo credentials, non-HTTP(S) schemes, and query/path tricks
        (e.g., https://api.openai.com/v1?ref=localhost).
        """
        if not self.base_url or not isinstance(self.base_url, str):
            return False
        try:
            parsed = urlparse(self.base_url.strip())
        except Exception:
            return False

        if parsed.scheme.lower() not in {"http", "https"}:
            return False
        if parsed.username or parsed.password:
            return False

        hostname = (parsed.hostname or "").strip().lower()
        if not hostname:
            return False
        if hostname in _LOOPBACK_HOSTNAMES:
            return True
        try:
            return ipaddress.ip_address(hostname).is_loopback
        except ValueError:
            return False

    @classmethod
    def from_env(cls, **overrides) -> "LocalInferenceConfig":
        """Build LocalInferenceConfig honoring VIDURAI_LLM_* environment overrides."""
        data = {
            "enabled": _env_bool("VIDURAI_LLM_ENABLED", True),
            "base_url": os.getenv("VIDURAI_LLM_BASE_URL", "http://127.0.0.1:1234/v1"),
            "model": os.getenv("VIDURAI_LLM_MODEL", "auto"),
        }
        for env_key, field_name in (
            ("VIDURAI_LLM_MAX_MEMORY_PERCENT", "max_memory_percent"),
            ("VIDURAI_LLM_MAX_SWAP_PERCENT", "max_swap_percent"),
            ("VIDURAI_LLM_MIN_SWAP_USED_GB", "min_swap_used_gb"),
        ):
            raw = os.getenv(env_key)
            if raw is not None and raw.strip():
                data[field_name] = float(raw.strip())
        data.update(overrides)
        return cls(**data)
