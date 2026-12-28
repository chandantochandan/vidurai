"""
V-AI-01 Tests: Provider-Neutral Local Intelligence Runtime

Uses a real ephemeral HTTP server bound to 127.0.0.1 (zero external network calls).
Verifies:
1. /v1/models health check & 'auto' model discovery
2. generate() & structured_completion() telemetry, fenced JSON, and schema validation
3. Outbound prompt sanitization (zero raw secrets reach even localhost)
4. Local-only routing enforcement & zero cloud fallback on unreachable server
5. psutil RAM/swap circuit breaker -> ResourcePressureError & deterministic fallback
6. Concurrency=1, timeout handling, and QUEUE_FULL enforcement
7. IntelligenceRuntime brief/candidate extraction, citation grounding, fallback, epistemic wall
8. CLI `vidurai ai-status` smoke test when server is offline
"""

import json
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Callable, Dict, List, Optional

import pytest
from click.testing import CliRunner

from vidurai.cli import cli
from vidurai.core.intelligence.runtime import IntelligenceRuntime
from vidurai.core.providers.base import (
    CloudRoutingBlockedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    ResourcePressureError,
    StructuredOutputError,
)
from vidurai.core.providers.config import LocalInferenceConfig
from vidurai.core.providers.openai_compatible import OpenAICompatibleLocalProvider
from vidurai.core.providers.scheduler import InferenceScheduler
from vidurai.storage.database import EpistemicViolationError, MemoryDatabase, SalienceLevel
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION

_SECRET_OPENAI = "sk-" + "LocalMockSecret1234567890abcdefgh"
_SECRET_AWS = "AKIA" + "MOCKLOCALEXAMPLE"
_SECRET_PEM = "-----BEGIN RSA PRIVATE KEY-----\nMIIEowIBAAKCAQEA0Z3VS5JJcds3xfn\n-----END RSA PRIVATE KEY-----"


class _MockLocalLLMServer:
    """Thread-safe ephemeral OpenAI-compatible HTTP server bound to 127.0.0.1."""

    def __init__(self, models: Optional[List[str]] = None):
        self.models = models if models is not None else ["mock-local-qwen-7b"]
        self.received_payloads: List[Dict[str, Any]] = []
        self.response_handler: Optional[Callable[[Dict[str, Any]], Dict[str, Any]]] = None
        self.delay_seconds: float = 0.0
        self._lock = threading.Lock()
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                if self.path.endswith("/models"):
                    body = json.dumps({"data": [{"id": m, "object": "model"} for m in parent.models]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                if not self.path.endswith("/chat/completions"):
                    self.send_response(404)
                    self.end_headers()
                    return
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length).decode("utf-8")
                payload = json.loads(raw)
                with parent._lock:
                    parent.received_payloads.append(payload)
                if parent.delay_seconds > 0:
                    time.sleep(parent.delay_seconds)
                if parent.response_handler:
                    resp_obj = parent.response_handler(payload)
                else:
                    resp_obj = {
                        "id": "cmpl-mock",
                        "model": payload.get("model", "mock"),
                        "choices": [
                            {
                                "index": 0,
                                "message": {"role": "assistant", "content": "hello local world"},
                                "finish_reason": "stop",
                            }
                        ],
                        "usage": {"prompt_tokens": 12, "completion_tokens": 5, "total_tokens": 17},
                    }
                body = json.dumps(resp_obj).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.port = self._server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}/v1"
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *args):
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(timeout=2)


def _setup_db_project(tmp_path):
    db = MemoryDatabase(tmp_path / "ai_test.db")
    proj = str(tmp_path / "proj_ai")
    puuid = str(uuid.uuid4())
    db.get_or_create_project(proj, identity={"project_uuid": puuid})
    return db, proj, puuid


def _store(db, proj, gist, *, salience=SalienceLevel.HIGH, tags=None, category="decision", status="confirmed", pinned=False):
    mid = db.store_memory(proj, gist, gist, salience, "note", tags=tags, created_at=datetime.now(timezone.utc))
    db._enqueue(
        "UPDATE memories SET category=?, confirmation_status=?, pinned=? WHERE id=?",
        (category, status, 1 if pinned else 0, mid),
    ).result()
    return mid


# 1. Health check & 'auto' model discovery
def test_01_health_and_auto_model_discovery():
    with _MockLocalLLMServer(models=["qwen2.5-coder-7b-local"]) as srv:
        cfg = LocalInferenceConfig(base_url=srv.base_url, model="auto")
        provider = OpenAICompatibleLocalProvider(cfg)
        hs = provider.health_check()
        assert hs.available is True
        assert hs.latency_ms >= 0.0
        assert hs.models == ["qwen2.5-coder-7b-local"]
        assert provider.resolve_model() == "qwen2.5-coder-7b-local"


# 2. generate() & structured_completion() telemetry, fenced JSON, and schema validation
def test_02_generate_structured_fenced_and_schema_error():
    with _MockLocalLLMServer() as srv:
        cfg = LocalInferenceConfig(base_url=srv.base_url, model="auto")
        provider = OpenAICompatibleLocalProvider(cfg)

        # Plain generation with usage telemetry
        gen = provider.generate_response("ping")
        assert gen.content == "hello local world"
        assert gen.is_local is True
        assert gen.usage.prompt_tokens == 12
        assert gen.usage.completion_tokens == 5
        assert gen.usage.total_tokens == 17
        assert gen.usage.latency_ms >= 0.0

        # Fenced JSON structured completion
        schema = {"type": "object", "properties": {"summary": {"type": "string"}}, "required": ["summary"]}
        srv.response_handler = lambda p: {
            "model": p["model"],
            "choices": [{"message": {"content": "```json\n{\"summary\": \"ok\"}\n```"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 20, "completion_tokens": 6, "total_tokens": 26},
        }
        sresp = provider.structured_completion_response([{"role": "user", "content": "hi"}], schema)
        assert sresp.parsed == {"summary": "ok"}
        assert sresp.usage.total_tokens == 26

        # Schema violation raises StructuredOutputError
        srv.response_handler = lambda p: {
            "model": p["model"],
            "choices": [{"message": {"content": "{\"wrong\": 123}"}, "finish_reason": "stop"}],
        }
        with pytest.raises(StructuredOutputError, match="missing required fields"):
            provider.structured_completion([{"role": "user", "content": "hi"}], schema)


# 3. Outbound prompt sanitization (zero raw secrets transmitted even to localhost)
def test_03_outbound_prompt_sanitization():
    with _MockLocalLLMServer() as srv:
        cfg = LocalInferenceConfig(base_url=srv.base_url, model="auto")
        provider = OpenAICompatibleLocalProvider(cfg)
        provider.generate(f"debug {_SECRET_OPENAI} {_SECRET_AWS} {_SECRET_PEM}")
        sent_dump = json.dumps(srv.received_payloads)
        assert _SECRET_OPENAI not in sent_dump
        assert _SECRET_AWS not in sent_dump
        assert "MIIEowIBAAKCAQEA0Z3VS5JJcds3xfn" not in sent_dump


# 4. Local-only routing enforcement & unreachable local server
def test_04_local_only_routing_and_unreachable_fallback(tmp_path):
    for bad in ("https://api.openai.com/v1", "http://127.0.0.1.evil.test/v1", "https://api.anthropic.com/v1"):
        with pytest.raises(CloudRoutingBlockedError):
            OpenAICompatibleLocalProvider(LocalInferenceConfig(base_url=bad, allow_cloud_fallback=False))

    # Pick a closed loopback port
    closed_cfg = LocalInferenceConfig(base_url="http://127.0.0.1:1/v1", timeout_seconds=1.0, allow_cloud_fallback=False)
    provider = OpenAICompatibleLocalProvider(closed_cfg)
    assert provider.health() is False
    with pytest.raises(ProviderUnavailableError):
        provider.generate("hello")

    # Scheduler rejects non-local callable
    scheduler = InferenceScheduler(closed_cfg, resource_sampler=lambda: (20.0, 5.0))
    with pytest.raises(CloudRoutingBlockedError):
        scheduler.submit(lambda: "cloud", is_local=False)

    # Runtime falls back cleanly to deterministic brief when local server is offline
    db, proj, _ = _setup_db_project(tmp_path)
    _store(db, proj, "Confirmed decision: local-only mode", tags=["decision"], category="decision", status="confirmed", pinned=True)
    rt = IntelligenceRuntime(db, config=closed_cfg, provider=provider, scheduler=scheduler)
    brief = rt.summarize_project_state(proj, query="local-only")
    assert brief.mode == "deterministic_fallback"
    assert brief.fallback_reason == "provider_unavailable"
    assert len(brief.confirmed_decisions) == 1
    db.close()


# 5. psutil RAM/swap circuit breaker
def test_05_resource_pressure_circuit_breaker(tmp_path):
    cfg = LocalInferenceConfig(max_memory_percent=85.0, max_swap_percent=75.0)
    high_ram = InferenceScheduler(cfg, resource_sampler=lambda: (92.0, 10.0))
    with pytest.raises(ResourcePressureError, match="MEMORY_PRESSURE"):
        high_ram.submit(lambda: "nope")

    high_swap = InferenceScheduler(cfg, resource_sampler=lambda: (40.0, 85.0))
    with pytest.raises(ResourcePressureError, match="MEMORY_PRESSURE"):
        high_swap.submit(lambda: "nope")

    db, proj, _ = _setup_db_project(tmp_path)
    _store(db, proj, "Confirmed rule: protect host RAM", tags=["decision"], category="decision", status="confirmed", pinned=True)
    rt = IntelligenceRuntime(db, config=cfg, scheduler=high_ram)
    brief = rt.summarize_project_state(proj, query="RAM")
    assert brief.mode == "deterministic_fallback"
    assert brief.fallback_reason == "memory_pressure"
    assert high_ram.telemetry.jobs_skipped_pressure >= 1
    db.close()


# 6. Concurrency = 1 + timeout handling + QUEUE_FULL enforcement
def test_06_concurrency_timeout_and_queue_full():
    with _MockLocalLLMServer() as srv:
        srv.delay_seconds = 0.4
        timeout_cfg = LocalInferenceConfig(base_url=srv.base_url, model="mock", timeout_seconds=0.1)
        provider = OpenAICompatibleLocalProvider(timeout_cfg)
        with pytest.raises(ProviderTimeoutError):
            provider.generate("slow call")

    # QUEUE_FULL enforcement when max_concurrency=1, max_queue_size=1
    q_cfg = LocalInferenceConfig(max_concurrency=1, max_queue_size=1)
    sched = InferenceScheduler(q_cfg, resource_sampler=lambda: (20.0, 5.0))
    started = threading.Event()
    release = threading.Event()

    def blocker():
        started.set()
        release.wait(timeout=2.0)
        return "done"

    t = threading.Thread(target=lambda: sched.submit(blocker))
    t.start()
    assert started.wait(timeout=1.0)
    with pytest.raises(ResourcePressureError, match="QUEUE_FULL"):
        sched.submit(lambda: "overflow")
    release.set()
    t.join(timeout=2.0)
    assert sched.telemetry.jobs_completed == 1
    assert sched.telemetry.jobs_skipped_pressure == 1


# 7. IntelligenceRuntime grounding, citation stripping, fallback, & epistemic invariant
def test_07_runtime_grounding_and_epistemic_invariant(tmp_path):
    db, proj, _ = _setup_db_project(tmp_path)
    dec_id = _store(db, proj, "Confirmed decision: use SQLite WAL mode", tags=["decision"], category="decision", status="confirmed", pinned=True)
    iss_id = _store(db, proj, "Open issue: benchmark cold-start latency", tags=["unresolved"], category="unresolved", status="observed")

    with _MockLocalLLMServer() as srv:
        def handler(payload):
            name = payload.get("response_format", {}).get("json_schema", {}).get("name", "")
            if name == "candidate_decisions":
                content = json.dumps({
                    "candidates": [
                        {
                            "statement": "Switch to WAL-only readers",
                            "rationale": "Avoid lock contention",
                            "alternatives_rejected": ["DELETE journal mode"],
                            "source_ids": [str(dec_id), "999999"],
                        }
                    ]
                })
            else:
                content = json.dumps({
                    "summary": "Project uses SQLite WAL with one open latency issue.",
                    "confirmed_decisions": [{"statement": "Use SQLite WAL mode", "source_ids": [str(dec_id), "hallucinated-42"]}],
                    "unresolved_issues": [{"issue": "Benchmark cold-start", "source_ids": [str(iss_id)]}],
                    "contradictions": [],
                    "advisory_next_steps": [{"action": "Run benchmark", "rationale": "Measure baseline", "source_ids": [str(iss_id)]}],
                })
            return {
                "model": payload["model"],
                "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 50, "completion_tokens": 30, "total_tokens": 80},
            }

        srv.response_handler = handler
        cfg = LocalInferenceConfig(base_url=srv.base_url, model="auto")
        sched = InferenceScheduler(cfg, resource_sampler=lambda: (20.0, 5.0))
        rt = IntelligenceRuntime(db, config=cfg, scheduler=sched)

        brief = rt.summarize_project_state(proj, query="SQLite latency")
        assert brief.mode == "local_llm"
        assert brief.confirmed_decisions[0]["source_ids"] == [str(dec_id)]
        assert "hallucinated-42" in brief.ungrounded_citations_stripped
        assert brief.model == "mock-local-qwen-7b"

        cand_res = rt.extract_candidate_decisions(proj, query="SQLite")
        assert cand_res.mode == "local_llm"
        assert len(cand_res.candidates) == 1
        c0 = cand_res.candidates[0]
        assert c0.source_ids == [str(dec_id)]
        assert "999999" in cand_res.ungrounded_citations_stripped
        assert c0.epistemic_status == "ai_inferred"
        assert c0.confirmation_status == "unconfirmed"
        assert c0.requires_human_confirmation is True

        # Ensure DB was NOT auto-mutated with unconfirmed candidate and firewall still blocks supersede
        with db.get_connection_for_reading() as conn:
            total_mems = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
        assert total_mems == 2
        inferred_id = _store(db, proj, c0.statement, tags=["interpretation"], category="interpretation", status="ai_inferred")
        with pytest.raises(EpistemicViolationError):
            db.supersede_memory(dec_id, inferred_id)

    assert TARGET_SCHEMA_VERSION == 15
    db.close()


# 8. CLI `vidurai ai-status` smoke test when local server is offline
def test_08_cli_ai_status_offline(monkeypatch):
    monkeypatch.setenv("VIDURAI_LLM_BASE_URL", "http://127.0.0.1:1/v1")
    monkeypatch.setenv("VIDURAI_LLM_MODEL", "auto")
    monkeypatch.setenv("VIDURAI_LLM_ENABLED", "true")
    runner = CliRunner()
    res = runner.invoke(cli, ["ai-status"])
    assert res.exit_code == 0
    assert "Routing policy:    LOCAL_ONLY" in res.output
    assert "Reachability:      unavailable" in res.output
    assert "Circuit breaker:" in res.output
