"""
Generic OpenAI-Compatible Local Provider (V-AI-01)

Works with any loopback OpenAI-compatible server (LM Studio, Ollama, llama.cpp,
vLLM, etc.) using Python stdlib urllib.request only — zero [ai] extras required.

Security guarantees:
- Re-validates loopback-only URL invariant before every HTTP request.
- Passes outbound prompt messages through PIISanitizer before transmission.
- Never silently falls back to cloud endpoints.
"""

from __future__ import annotations

import json
import re
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Tuple, Type

from pydantic import BaseModel, ValidationError

from vidurai.core.ingestion.sanitizer import sanitize_text
from vidurai.core.providers.base import (
    CloudRoutingBlockedError,
    HealthStatus,
    ModelProvider,
    ProviderResponse,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ProviderUsage,
    StructuredOutputError,
)
from vidurai.core.providers.config import LocalInferenceConfig

_FENCED_JSON_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)\s*```", re.IGNORECASE)


def _strip_json_fences(raw: str) -> str:
    text = (raw or "").strip()
    m = _FENCED_JSON_RE.search(text)
    if m:
        return m.group(1).strip()
    return text


def _extract_json_object(raw: str) -> Dict[str, Any]:
    cleaned = _strip_json_fences(raw)
    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        # Attempt narrow outermost-brace recovery for local models that prepend/append prose
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            try:
                parsed = json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError as e:
                raise StructuredOutputError(f"Provider returned malformed JSON: {e}") from e
        else:
            raise StructuredOutputError("Provider returned malformed JSON: no JSON object found")
    if not isinstance(parsed, dict):
        raise StructuredOutputError("Provider returned malformed JSON: expected top-level object")
    return parsed


def _validate_required_schema_fields(parsed: Dict[str, Any], json_schema: Dict[str, Any]) -> None:
    required = json_schema.get("required") or []
    missing = [field for field in required if field not in parsed]
    if missing:
        raise StructuredOutputError(
            f"Structured output missing required fields: {', '.join(missing)}"
        )


def _sanitize_messages(messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
    """Defense-in-depth: never transmit raw secrets even over loopback."""
    sanitized: List[Dict[str, str]] = []
    for msg in messages:
        clean_msg = dict(msg)
        if "content" in clean_msg and isinstance(clean_msg["content"], str):
            clean_msg["content"] = sanitize_text(clean_msg["content"])
        sanitized.append(clean_msg)
    return sanitized


class OpenAICompatibleLocalProvider(ModelProvider):
    """
    Provider-neutral adapter for any OpenAI-compatible local inference server.
    """

    is_local: bool = True

    def __init__(self, config: Optional[LocalInferenceConfig] = None):
        self.config = config or LocalInferenceConfig()
        self.provider_name = self.config.provider_type or "openai_compatible_local"
        self.last_response: Optional[ProviderResponse] = None
        self._assert_local_binding()

    def _assert_local_binding(self) -> None:
        if not self.config.validate_local_binding():
            if not self.config.allow_cloud_fallback:
                raise CloudRoutingBlockedError(
                    "Provider must be bound to localhost/127.0.0.1 (cloud fallback is disabled)"
                )
            raise CloudRoutingBlockedError(
                "OpenAICompatibleLocalProvider must be bound to localhost/127.0.0.1"
            )

    def _base_url(self) -> str:
        return self.config.base_url.rstrip("/")

    def _http_json(
        self,
        method: str,
        path: str,
        payload: Optional[Dict[str, Any]] = None,
        timeout: Optional[float] = None,
        error_prefix: str = "Request failed",
    ) -> Tuple[Dict[str, Any], float]:
        # Re-validate loopback invariant before EVERY outbound HTTP call
        self._assert_local_binding()

        url = f"{self._base_url()}{path}"
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"Content-Type": "application/json"} if payload is not None else {}
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        eff_timeout = timeout if timeout is not None else self.config.timeout_seconds

        t0 = time.perf_counter()
        try:
            with urllib.request.urlopen(req, timeout=eff_timeout) as response:
                raw = response.read().decode("utf-8")
                latency_ms = (time.perf_counter() - t0) * 1000.0
                return json.loads(raw), latency_ms
        except socket.timeout as e:
            raise ProviderTimeoutError(f"{error_prefix}: timed out after {eff_timeout}s") from e
        except urllib.error.URLError as e:
            if isinstance(getattr(e, "reason", None), socket.timeout):
                raise ProviderTimeoutError(f"{error_prefix}: timed out after {eff_timeout}s") from e
            raise ProviderUnavailableError(f"{error_prefix}: {e}") from e
        except TimeoutError as e:
            raise ProviderTimeoutError(f"{error_prefix}: timed out after {eff_timeout}s") from e
        except json.JSONDecodeError as e:
            raise StructuredOutputError(f"Provider returned malformed JSON: {e}") from e

    def health_check(self, timeout: float = 3.0) -> HealthStatus:
        """Detailed read-only health check against /v1/models (timeout <= 3s)."""
        eff_timeout = min(max(timeout, 0.1), 3.0)
        if not self.config.validate_local_binding():
            return HealthStatus(
                available=False,
                error="Local-only binding rejected non-loopback base_url",
            )
        t0 = time.perf_counter()
        try:
            req = urllib.request.Request(f"{self._base_url()}/models", method="GET")
            with urllib.request.urlopen(req, timeout=eff_timeout) as response:
                latency_ms = (time.perf_counter() - t0) * 1000.0
                if getattr(response, "status", 200) != 200:
                    return HealthStatus(available=False, latency_ms=latency_ms, error=f"HTTP {response.status}")
                models: List[str] = []
                # Guard against MagicMock responses in legacy unit tests
                try:
                    raw = response.read()
                    if isinstance(raw, (bytes, bytearray)):
                        raw_str = raw.decode("utf-8")
                    elif isinstance(raw, str):
                        raw_str = raw
                    else:
                        raw_str = ""
                    if raw_str.strip():
                        data = json.loads(raw_str)
                        for m in data.get("data", []):
                            if isinstance(m, dict) and m.get("id"):
                                models.append(str(m["id"]))
                except Exception:
                    models = []
                return HealthStatus(available=True, latency_ms=latency_ms, models=models)
        except Exception as e:
            latency_ms = (time.perf_counter() - t0) * 1000.0
            return HealthStatus(available=False, latency_ms=latency_ms, error=str(e))

    def health(self) -> bool:
        return self.health_check(timeout=3.0).available

    def list_models(self) -> List[Dict[str, Any]]:
        data, _ = self._http_json(
            "GET",
            "/models",
            payload=None,
            timeout=3.0,
            error_prefix="Failed to list models",
        )
        return data.get("data", [])

    def resolve_model(self) -> str:
        """
        Return configured explicit model name, or auto-discover the first model
        returned by /v1/models when model=='auto'.
        """
        preferred = self.config.resolved_model_preference()
        if preferred != "auto":
            return preferred
        models = self.list_models()
        for entry in models:
            if isinstance(entry, dict) and entry.get("id"):
                return str(entry["id"])
        raise ProviderUnavailableError("No models available from local inference server /models endpoint")

    def get_capabilities(self) -> Dict[str, bool]:
        return {
            "structured_completion": True,
            "system_prompts": True,
            "local_only": True,
            "auto_model_discovery": True,
        }

    def _build_usage(self, data: Dict[str, Any], latency_ms: float) -> ProviderUsage:
        raw_usage = data.get("usage") or {}
        pt = int(raw_usage.get("prompt_tokens") or 0)
        ct = int(raw_usage.get("completion_tokens") or 0)
        tt = int(raw_usage.get("total_tokens") or (pt + ct))
        return ProviderUsage(
            prompt_tokens=pt,
            completion_tokens=ct,
            total_tokens=tt,
            latency_ms=latency_ms,
        )

    def generate_response(self, prompt: str, **kwargs) -> ProviderResponse:
        model = kwargs.get("model") or self.resolve_model()
        messages = _sanitize_messages([{"role": "user", "content": prompt}])
        payload = {
            "model": model,
            "messages": messages,
            "temperature": kwargs.get("temperature", 0.1),
            "max_tokens": min(int(kwargs.get("max_tokens", self.config.max_output_tokens)), self.config.max_output_tokens),
        }
        data, latency_ms = self._http_json(
            "POST",
            "/chat/completions",
            payload=payload,
            error_prefix="Generation failed",
        )
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError) as e:
            raise StructuredOutputError(f"Malformed completion envelope: {e}") from e

        resp = ProviderResponse(
            content=content,
            model=str(data.get("model") or model),
            provider_name=self.provider_name,
            is_local=True,
            usage=self._build_usage(data, latency_ms),
            finish_reason=finish_reason,
            truncated=(finish_reason == "length"),
        )
        self.last_response = resp
        return resp

    def generate(self, prompt: str, **kwargs) -> str:
        return self.generate_response(prompt, **kwargs).content

    def structured_completion_response(
        self,
        messages: List[Dict[str, str]],
        json_schema: Dict[str, Any],
        *,
        response_model: Optional[Type[BaseModel]] = None,
        **kwargs,
    ) -> ProviderResponse:
        model = kwargs.get("model") or self.resolve_model()
        safe_messages = _sanitize_messages(messages)
        payload = {
            "model": model,
            "messages": safe_messages,
            "temperature": kwargs.get("temperature", 0.1),
            "max_tokens": min(int(kwargs.get("max_tokens", self.config.max_output_tokens)), self.config.max_output_tokens),
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": kwargs.get("schema_name", "intelligence_response"),
                    "strict": True,
                    "schema": json_schema,
                },
            },
        }
        data, latency_ms = self._http_json(
            "POST",
            "/chat/completions",
            payload=payload,
            error_prefix="Structured completion failed",
        )
        try:
            choice = data["choices"][0]
            content = choice["message"]["content"]
            finish_reason = choice.get("finish_reason")
        except (KeyError, IndexError, TypeError) as e:
            raise StructuredOutputError(f"Malformed completion envelope: {e}") from e

        parsed = _extract_json_object(content)
        _validate_required_schema_fields(parsed, json_schema)
        if response_model is not None:
            try:
                response_model.model_validate(parsed)
            except ValidationError as e:
                raise StructuredOutputError(f"Structured output failed schema validation: {e}") from e

        resp = ProviderResponse(
            content=content,
            parsed=parsed,
            model=str(data.get("model") or model),
            provider_name=self.provider_name,
            is_local=True,
            usage=self._build_usage(data, latency_ms),
            finish_reason=finish_reason,
            truncated=(finish_reason == "length"),
        )
        self.last_response = resp
        return resp

    def structured_completion(
        self,
        messages: List[Dict[str, str]],
        json_schema: Dict[str, Any],
        **kwargs,
    ) -> Dict[str, Any]:
        return self.structured_completion_response(messages, json_schema, **kwargs).parsed or {}
