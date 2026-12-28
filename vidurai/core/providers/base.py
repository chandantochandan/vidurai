"""
Provider-Neutral Model Contract & Typed Exceptions (AI-00 / V-AI-01)

Defines the minimal boundary between Vidurai and replaceable inference providers.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


# ---------------------------------------------------------------------------
# Typed Provider Exceptions (inherit standard builtins for backwards compat)
# ---------------------------------------------------------------------------

class ProviderError(Exception):
    """Base error for all model provider failures."""


class ProviderUnavailableError(ProviderError, RuntimeError):
    """Raised when a provider endpoint cannot be reached or returns server error."""


class ProviderTimeoutError(ProviderError, RuntimeError):
    """Raised when an inference request exceeds configured timeout_seconds."""


class StructuredOutputError(ProviderError, ValueError):
    """Raised when a provider returns malformed JSON or output failing schema validation."""


class CloudRoutingBlockedError(ProviderError, ValueError):
    """Raised when routing policy forbids contacting a non-local endpoint."""


class ResourcePressureError(ProviderError, RuntimeError):
    """Raised when host RAM/swap exceeds safety thresholds or scheduler queue is full."""


# ---------------------------------------------------------------------------
# Typed Response & Telemetry Models
# ---------------------------------------------------------------------------

@dataclass
class ProviderUsage:
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    latency_ms: float = 0.0

    def to_dict(self) -> Dict[str, Any]:
        return {
            "prompt_tokens": self.prompt_tokens,
            "completion_tokens": self.completion_tokens,
            "total_tokens": self.total_tokens,
            "latency_ms": round(self.latency_ms, 2),
        }


@dataclass
class ProviderResponse:
    content: str
    parsed: Optional[Dict[str, Any]] = None
    model: str = ""
    provider_name: str = ""
    is_local: bool = True
    usage: ProviderUsage = field(default_factory=ProviderUsage)
    finish_reason: Optional[str] = None
    truncated: bool = False

    def to_dict(self) -> Dict[str, Any]:
        return {
            "content": self.content,
            "parsed": self.parsed,
            "model": self.model,
            "provider_name": self.provider_name,
            "is_local": self.is_local,
            "usage": self.usage.to_dict(),
            "finish_reason": self.finish_reason,
            "truncated": self.truncated,
        }


@dataclass
class HealthStatus:
    available: bool
    latency_ms: float = 0.0
    models: List[str] = field(default_factory=list)
    error: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "available": self.available,
            "latency_ms": round(self.latency_ms, 2),
            "models": list(self.models),
            "error": self.error,
        }


class ModelProvider(ABC):
    """
    Abstract Model Provider Contract (AI-00 / V-AI-01).
    Defines the minimum boundary between Vidurai and inference providers.
    """

    @abstractmethod
    def health(self) -> bool:
        """Check if the provider is reachable and healthy."""
        pass

    @abstractmethod
    def list_models(self) -> List[Dict[str, Any]]:
        """Enumerate available models."""
        pass

    @abstractmethod
    def get_capabilities(self) -> Dict[str, bool]:
        """Return supported operations (e.g. structured_completion)."""
        pass

    @abstractmethod
    def generate(self, prompt: str, **kwargs) -> str:
        """Raw generation."""
        pass

    @abstractmethod
    def structured_completion(
        self,
        messages: List[Dict[str, str]],
        json_schema: Dict[str, Any],
        **kwargs
    ) -> Dict[str, Any]:
        """
        Request a structured completion adhering to the provided JSON schema.
        Returns the parsed dictionary.
        """
        pass
