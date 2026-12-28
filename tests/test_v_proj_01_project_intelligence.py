"""
V-PROJ-01 Tests: Project Intelligence — Developer MVP

Covers:
1. Structured ADR decision lifecycle + supersession + epistemic firewall
2. Full cross-agent continuity via MCP `get_project_brief` (zero chat history, zero Beta/secret leakage)
3. Optional local AI enrichment (mock loopback server) + graceful deterministic fallback
4. macOS dynamic swap calibration (small high-% swap allowed; large high-% swap blocked)
5. CLI smoke tests: `vidurai resume`, `vidurai resume --json`, `vidurai decide`, `vidurai decisions`
6. Local deterministic generation latency (< 500 ms)
"""

import json
import threading
import time
import uuid
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from click.testing import CliRunner
from mcp import types

from vidurai.cli import cli
from vidurai.core.intelligence.runtime import IntelligenceRuntime
from vidurai.core.providers.config import LocalInferenceConfig
from vidurai.core.providers.scheduler import InferenceScheduler
from vidurai.daemon.capsules.models import UNTRUSTED_DATA_NOTICE
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.project_intelligence.brief import ProjectIntelligenceService
from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
from vidurai.storage.database import EpistemicViolationError, MemoryDatabase, SalienceLevel
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION

_BETA_SECRET = "PROJECT_BETA_CONFIDENTIAL_TOKEN_9921"
_RAW_OPENAI_KEY = "sk-" + "ProjTestSecret1234567890abcdefghi"


def _setup_env(tmp_path):
    db_path = tmp_path / "proj_intel.db"
    db = MemoryDatabase(db_path)
    proj_a = str(tmp_path / "alpha")
    proj_b = str(tmp_path / "beta")
    uuid_a, uuid_b = str(uuid.uuid4()), str(uuid.uuid4())
    db.get_or_create_project(proj_a, identity={"project_uuid": uuid_a})
    db.get_or_create_project(proj_b, identity={"project_uuid": uuid_b})
    return db, str(db_path), proj_a, uuid_a, proj_b, uuid_b


class _MockBriefLLM:
    def __init__(self, cite_ids):
        self.cite_ids = cite_ids
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                pass

            def do_GET(self):
                body = json.dumps({"data": [{"id": "mock-qwen-local"}]}).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                _ = self.rfile.read(length)
                content = json.dumps({
                    "summary": "Alpha is progressing with SQLite WAL and one active handoff.",
                    "confirmed_decisions": [{"statement": "Use SQLite WAL", "source_ids": parent.cite_ids + ["fake-id-999"]}],
                    "unresolved_issues": [],
                    "contradictions": [],
                    "advisory_next_steps": [{"action": "Complete active review handoff", "rationale": "Unblock release", "source_ids": parent.cite_ids}],
                })
                body = json.dumps({
                    "model": "mock-qwen-local",
                    "choices": [{"message": {"content": content}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": 40, "completion_tokens": 25, "total_tokens": 65},
                }).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

        self._srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.base_url = f"http://127.0.0.1:{self._srv.server_address[1]}/v1"
        self._thread = threading.Thread(target=self._srv.serve_forever, daemon=True)

    def __enter__(self):
        self._thread.start()
        return self

    def __exit__(self, *args):
        self._srv.shutdown()
        self._srv.server_close()
        self._thread.join(timeout=2)


# 1. Structured ADR decision lifecycle + supersession + epistemic firewall
def test_01_decision_registry_lifecycle_and_firewall(tmp_path):
    db, _, proj_a, uuid_a, _, _ = _setup_env(tmp_path)
    reg = DecisionRegistry(db)

    d1 = reg.record_decision(
        proj_a,
        "Use JSON files for persistence",
        "Fast initial prototype",
        alternatives_rejected=["SQLite"],
        scope="storage",
        reconsider_when="When concurrent writes are needed",
        evidence_ids=["ev-1"],
        human_confirmed=True,
    )
    assert d1.confirmation_status == "user_confirmed"
    assert d1.scope == "storage"

    # Unconfirmed / ai_inferred attempt to supersede MUST be blocked
    with pytest.raises(EpistemicViolationError):
        reg.record_decision(
            proj_a,
            "Switch to random store",
            "Guess",
            human_confirmed=False,
            supersedes_id=d1.decision_id,
        )

    # Human-confirmed supersession succeeds and preserves d1 in history
    d2 = reg.supersede_decision(
        d1.decision_id,
        proj_a,
        "Use SQLite WAL mode for persistence",
        "ACID + concurrent reads",
        alternatives_rejected=["JSON files", "MongoDB"],
        scope="storage",
        human_confirmed=True,
    )
    active = reg.list_decisions(proj_a, include_superseded=False)
    assert [d.decision_id for d in active] == [d2.decision_id]

    all_hist = reg.list_decisions(proj_a, include_superseded=True)
    assert len(all_hist) == 2
    old = next(d for d in all_hist if d.decision_id == d1.decision_id)
    assert old.confirmation_status == "superseded"
    assert old.superseded_by == d2.decision_id
    assert TARGET_SCHEMA_VERSION == 15

    # Legacy plain-text decision parses cleanly
    leg_id = db.store_memory(proj_a, "Legacy plain text ADR", "Legacy plain text ADR", SalienceLevel.HIGH, "note", tags=["decision"])
    db._enqueue("UPDATE memories SET category='decision', confirmation_status='confirmed' WHERE id=?", (leg_id,)).result()
    active_with_legacy = reg.list_decisions(proj_a)
    assert any(d.decision_id == leg_id and d.decision_owner == "legacy" for d in active_with_legacy)
    db.close()


# 2. Full cross-agent continuity via MCP get_project_brief (Agent A -> Agent B)
@pytest.mark.anyio
async def test_02_cross_agent_continuity_via_mcp(tmp_path):
    db, db_path, proj_a, uuid_a, proj_b, uuid_b = _setup_env(tmp_path)
    orch = OrchestrationService(db)
    reg = DecisionRegistry(db)

    # Contamination trap in Project Beta
    db.store_memory(proj_b, _BETA_SECRET, _BETA_SECRET, SalienceLevel.CRITICAL, "note", tags=["decision"])
    reg.record_decision(proj_b, f"Beta secret {_BETA_SECRET}", "confidential", human_confirmed=True)

    # Agent A sets up Project Alpha state, task, decision, secret-bearing evidence, drag finding, handoff
    orch.promote_state(uuid_a, {"objective": "Ship Developer MVP continuity brief"}, "founder-cli", "founder")
    task = orch.create_task(
        uuid_a,
        "Implement Project Brief",
        "Deliver deterministic resume brief",
        "implementation_executor",
        ["brief.py"],
        ["returns full brief"],
        [],
        [],
        "founder",
    )
    orch.approve_task(task["task_id"], "founder")
    sess_a = orch.start_session("agent-a", "terra", "implementation_executor", uuid_a, task["task_id"])
    dec = reg.record_decision(
        proj_a,
        f"Use SQLite WAL canonical storage (rejected leaked {_RAW_OPENAI_KEY})",
        "Zero cloud dependency",
        alternatives_rejected=["Hosted DB"],
        scope="architecture",
        human_confirmed=True,
        client_id="agent-a",
    )
    db.store_memory(proj_a, f"Blocker note {_RAW_OPENAI_KEY}", "Open blocker: verify Windows paths", SalienceLevel.HIGH, "note", tags=["unresolved"])
    handoff = orch.create_handoff(
        "work_completion",
        uuid_a,
        "senior_engineering_reviewer",
        {"summary": "Ready for review"},
        "agent-a",
        task_id=task["task_id"],
        from_session_id=sess_a["session_id"],
    )
    db._enqueue(
        """INSERT INTO project_drag_findings (
            finding_id, project_scope, task_id, session_id, category, advisory_state,
            severity, confidence, evidence_refs, acceptance_criteria_mapping, why_flagged,
            risk_exceptions, recommended_fastest_safe_path, residual_risk, source_hash, provenance
        ) VALUES (?, ?, ?, ?, 'repeated_test', 'potential_drag', 'medium', 0.85, '[]', '{}',
                  'Same suite run 3x without file changes', '[]', 'Run only affected test once', 'Low', ?, 'drag-01')""",
        (str(uuid.uuid4()), uuid_a, task["task_id"], sess_a["session_id"], str(uuid.uuid4())),
    ).result()

    # Agent B (different client_id, zero chat history) queries MCP
    auth = ClientAuthenticator(tmp_path)
    pm = PermissionManager(tmp_path)
    tok_b = auth.generate_credential("agent-b")
    pm.grant("agent-b", Permission.READ_ONLY)
    gw_b = MCPGateway(client_id="agent-b", token=tok_b, db_path=db_path, config_dir=tmp_path)

    res = await gw_b.call_tool(
        None,
        types.CallToolRequestParams(name="get_project_brief", arguments={"project_path": proj_a}),
    )
    assert res.is_error is False
    brief = json.loads(res.content[0].text)
    raw = json.dumps(brief)

    assert brief["current_objective"] == "Ship Developer MVP continuity brief"
    assert any(t["task_id"] == task["task_id"] for t in brief["active_tasks"])
    assert any(d["decision_id"] == dec.decision_id and d["rationale"] == "Zero cloud dependency" for d in brief["confirmed_decisions"])
    assert any(h["handoff_id"] == handoff["handoff_id"] for h in brief["active_handoffs"])
    assert len(brief["drag_advisories"]) == 1
    assert brief["drag_advisories"][0]["advisory_only"] is True
    assert brief["recommended_next_steps"]
    assert brief["evidence_index"]
    assert brief["trust_boundary"] == "untrusted_historical_data"
    assert brief["untrusted_data_notice"] == UNTRUSTED_DATA_NOTICE
    # Zero cross-project or raw secret leakage
    assert _BETA_SECRET not in raw
    assert _RAW_OPENAI_KEY not in raw

    # Agent B (READ_ONLY) is denied record_project_decision mutation
    res_mut = await gw_b.call_tool(
        None,
        types.CallToolRequestParams(
            name="record_project_decision",
            arguments={"project_path": proj_a, "statement": "Nope", "rationale": "Denied"},
        ),
    )
    assert res_mut.is_error is True
    assert "Permission denied" in res_mut.content[0].text

    # Tool count == 31 (27 baseline + 3 V-PROJ-01 + 1 V-VISM-01 read-only hygiene report)
    tools_res = await gw_b.list_tools(None, types.ListToolsRequest(method="tools/list").params)
    names = {t.name for t in tools_res.tools}
    assert {"get_project_brief", "list_project_decisions", "record_project_decision", "get_memory_hygiene_report"}.issubset(names)
    assert len(names) == 31
    db.close()


# 3. Optional local AI enrichment + graceful deterministic fallback
def test_03_optional_ai_enrichment_and_fallback(tmp_path):
    db, _, proj_a, _, _, _ = _setup_env(tmp_path)
    reg = DecisionRegistry(db)
    dec = reg.record_decision(proj_a, "Use SQLite WAL", "Local reliability", human_confirmed=True)

    with _MockBriefLLM([str(dec.decision_id)]) as srv:
        cfg = LocalInferenceConfig(base_url=srv.base_url, model="auto")
        sched = InferenceScheduler(cfg, resource_sampler=lambda: (25.0, 10.0, 0.5, 2.0))
        rt = IntelligenceRuntime(db, config=cfg, scheduler=sched)
        svc = ProjectIntelligenceService(db, ai_config=cfg, ai_runtime=rt)
        brief = svc.get_project_brief(proj_a, use_local_ai=True)
        assert brief.mode == "local_ai_enriched"
        assert "SQLite WAL" in (brief.executive_summary or "")
        assert "fake-id-999" in brief.ungrounded_citations_stripped

    # Offline server -> clean deterministic fallback
    off_cfg = LocalInferenceConfig(base_url="http://127.0.0.1:1/v1", timeout_seconds=1.0)
    off_sched = InferenceScheduler(off_cfg, resource_sampler=lambda: (25.0, 10.0, 0.5, 2.0))
    off_rt = IntelligenceRuntime(db, config=off_cfg, scheduler=off_sched)
    off_svc = ProjectIntelligenceService(db, ai_config=off_cfg, ai_runtime=off_rt)
    fb = off_svc.get_project_brief(proj_a, use_local_ai=True)
    assert fb.mode == "deterministic"
    assert fb.fallback_reason == "provider_unavailable"
    assert fb.confirmed_decisions
    db.close()


# 4. macOS dynamic swap calibration
def test_04_macos_swap_calibration():
    cfg = LocalInferenceConfig(max_memory_percent=85.0, max_swap_percent=75.0, min_swap_used_gb=4.0)

    # 93.8% swap with only 1.8 GB used MUST remain READY
    sched_small = InferenceScheduler(cfg, resource_sampler=lambda: (60.0, 93.8, 1.8, 2.0))
    snap = sched_small.get_resource_snapshot()
    assert snap["ok"] is True
    assert snap["state"] == "READY"
    assert sched_small.submit(lambda: "ok") == "ok"

    # 93.8% swap with 6.0 GB used MUST trip MEMORY_PRESSURE
    sched_large = InferenceScheduler(cfg, resource_sampler=lambda: (60.0, 93.8, 6.0, 6.4))
    snap2 = sched_large.get_resource_snapshot()
    assert snap2["ok"] is False
    assert snap2["state"] == "PAUSED_PRESSURE"
    with pytest.raises(Exception, match="MEMORY_PRESSURE"):
        sched_large.submit(lambda: "blocked")


# 5. CLI smoke tests: decide, decisions, resume, resume --json
def test_05_cli_resume_decide_decisions(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDURAI_HOME", str(tmp_path))
    proj = tmp_path / "cli_proj"
    proj.mkdir()
    runner = CliRunner()

    r_dec = runner.invoke(
        cli,
        ["decide", "Use local-first SQLite", "--path", str(proj), "--rationale", "Privacy", "--rejected", "Cloud DB", "--confirmed"],
    )
    assert r_dec.exit_code == 0, r_dec.output
    dec_json = json.loads(r_dec.output)
    assert dec_json["confirmation_status"] == "user_confirmed"

    r_list = runner.invoke(cli, ["decisions", "--path", str(proj)])
    assert r_list.exit_code == 0
    assert "Use local-first SQLite" in r_list.output

    r_res = runner.invoke(cli, ["resume", "--path", str(proj)])
    assert r_res.exit_code == 0
    assert "Project Continuity Brief" in r_res.output
    assert "Use local-first SQLite" in r_res.output

    r_json = runner.invoke(cli, ["resume", "--path", str(proj), "--json"])
    assert r_json.exit_code == 0
    parsed = json.loads(r_json.output)
    assert parsed["mode"] == "deterministic"
    assert len(parsed["confirmed_decisions"]) == 1


# 6. Local latency check (< 500 ms)
def test_06_deterministic_brief_latency_under_500ms(tmp_path):
    db, _, proj_a, _, _, _ = _setup_env(tmp_path)
    reg = DecisionRegistry(db)
    reg.record_decision(proj_a, "Keep latency under 500ms", "Developer flow", human_confirmed=True)
    for i in range(30):
        db.store_memory(proj_a, f"log line {i}", f"log line {i}", SalienceLevel.NOISE, "terminal", tags=["log"])

    svc = ProjectIntelligenceService(db)
    t0 = time.perf_counter()
    brief = svc.get_project_brief(proj_a, use_local_ai=False)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 500.0, f"Deterministic brief took {elapsed_ms:.1f} ms"
    assert brief.mode == "deterministic"
    db.close()
