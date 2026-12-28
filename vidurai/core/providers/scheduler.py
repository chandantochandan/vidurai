"""
Resource-Aware Inference Scheduler & Circuit Breaker (V-AI-01)

Guarantees local host stability:
- Single-slot execution (max_concurrency=1) by default
- Bounded queue depth (QUEUE_FULL rejection when saturated)
- Pre-flight RAM/swap circuit breaker via psutil (MEMORY_PRESSURE)
- Explicit LOCAL_ONLY routing gate (blocks non-local providers unless opted in)
- In-memory telemetry counters
"""

from __future__ import annotations

import threading
from dataclasses import dataclass
from typing import Callable, Dict, Optional, Tuple, TypeVar

import psutil

from vidurai.core.providers.base import (
    CloudRoutingBlockedError,
    ProviderResponse,
    ResourcePressureError,
)
from vidurai.core.providers.config import LocalInferenceConfig

T = TypeVar("T")


def default_resource_sampler() -> Tuple[float, float]:
    """Return (ram_percent, swap_percent) using psutil."""
    ram_pct = float(psutil.virtual_memory().percent)
    try:
        swap_pct = float(psutil.swap_memory().percent)
    except Exception:
        swap_pct = 0.0
    return ram_pct, swap_pct


@dataclass
class SchedulerTelemetry:
    jobs_completed: int = 0
    jobs_failed: int = 0
    jobs_skipped_pressure: int = 0
    jobs_fallback_deterministic: int = 0
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_latency_ms: float = 0.0

    @property
    def avg_latency_ms(self) -> float:
        return (self.total_latency_ms / self.jobs_completed) if self.jobs_completed else 0.0

    def to_dict(self) -> Dict[str, float | int]:
        return {
            "jobs_completed": self.jobs_completed,
            "jobs_failed": self.jobs_failed,
            "jobs_skipped_pressure": self.jobs_skipped_pressure,
            "jobs_fallback_deterministic": self.jobs_fallback_deterministic,
            "total_prompt_tokens": self.total_prompt_tokens,
            "total_completion_tokens": self.total_completion_tokens,
            "avg_latency_ms": round(self.avg_latency_ms, 2),
        }


class InferenceScheduler:
    """
    Coordinates local inference execution with strict concurrency, queue-depth,
    routing-policy, and RAM/swap pressure guards.
    """

    def __init__(
        self,
        config: Optional[LocalInferenceConfig] = None,
        resource_sampler: Optional[Callable[[], Tuple[float, float]]] = None,
    ):
        self.config = config or LocalInferenceConfig()
        self._sampler = resource_sampler or default_resource_sampler
        self._semaphore = threading.Semaphore(self.config.max_concurrency)
        self._queue_lock = threading.Lock()
        self._in_flight_or_queued = 0
        self.telemetry = SchedulerTelemetry()

    def check_resources(self) -> Tuple[bool, float, float, str]:
        """
        Inspect host RAM/swap against configured limits.
        Returns (ok, ram_pct, swap_pct, state).
        """
        ram_pct, swap_pct = self._sampler()
        if ram_pct >= self.config.max_memory_percent or swap_pct >= self.config.max_swap_percent:
            return False, ram_pct, swap_pct, "PAUSED_PRESSURE"
        return True, ram_pct, swap_pct, "READY"

    def check_routing_policy(self, is_local: bool) -> None:
        if not is_local and not self.config.allow_cloud_fallback:
            raise CloudRoutingBlockedError(
                "LOCAL_ONLY routing policy blocked non-local provider (allow_cloud_fallback=False)"
            )

    def record_fallback(self) -> None:
        with self._queue_lock:
            self.telemetry.jobs_fallback_deterministic += 1

    def submit(
        self,
        fn: Callable[[], T],
        *,
        is_local: bool = True,
    ) -> T:
        """
        Execute a provider callable under routing, pressure, queue-depth, and
        single-slot concurrency guards.
        """
        self.check_routing_policy(is_local)

        ok, ram_pct, swap_pct, _ = self.check_resources()
        if not ok:
            with self._queue_lock:
                self.telemetry.jobs_skipped_pressure += 1
            raise ResourcePressureError(
                f"MEMORY_PRESSURE: RAM={ram_pct:.1f}% (limit {self.config.max_memory_percent:.1f}%), "
                f"Swap={swap_pct:.1f}% (limit {self.config.max_swap_percent:.1f}%)"
            )

        with self._queue_lock:
            if self._in_flight_or_queued >= self.config.max_queue_size:
                self.telemetry.jobs_skipped_pressure += 1
                raise ResourcePressureError(
                    f"QUEUE_FULL: {self._in_flight_or_queued}/{self.config.max_queue_size} slots occupied"
                )
            self._in_flight_or_queued += 1

        try:
            with self._semaphore:
                result = fn()
            with self._queue_lock:
                self.telemetry.jobs_completed += 1
                if isinstance(result, ProviderResponse):
                    self.telemetry.total_prompt_tokens += result.usage.prompt_tokens
                    self.telemetry.total_completion_tokens += result.usage.completion_tokens
                    self.telemetry.total_latency_ms += result.usage.latency_ms
            return result
        except Exception:
            with self._queue_lock:
                self.telemetry.jobs_failed += 1
            raise
        finally:
            with self._queue_lock:
                self._in_flight_or_queued -= 1
