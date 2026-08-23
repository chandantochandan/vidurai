import asyncio
import json

import mcp.types as types
import pytest

from vidurai.daemon.drag_live import LiveDragService
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.storage.database import MemoryDatabase


@pytest.fixture
def setup(tmp_path):
    db = MemoryDatabase(tmp_path / "live.db"); orchestration = OrchestrationService(db)
    task = orchestration.create_task("live", "Live task", "bounded work", "implementation_executor", ["work"], ["criterion-a"], [], [], "founder")
    orchestration.approve_task(task["task_id"], "founder")
    session = orchestration.start_session("codex-local", "codex-terra", "implementation_executor", "live", task["task_id"])
    orchestration.acknowledge_session(session["session_id"], "baseline-x", "context-x")
    return db, orchestration, LiveDragService(db), task, session


def test_normalization_and_checkpoint_health(setup):
    _, _, live, task, session = setup
    result = live.observe("live", "implementation_change", "git commit", task_id=task["task_id"], session_id=session["session_id"], evidence_refs=["commit:a"], material_change=True, acceptance_criteria_refs=["criterion-a"])
    assert result["task_health"]["status"] == "on_track"
    assert result["task_health"]["acceptance_progress"]["evidenced"] == 1


def test_repeated_validation_and_security_exception(setup):
    _, _, live, task, session = setup
    for _ in range(2): live.observe("live", "test_run", "pytest", task_id=task["task_id"], session_id=session["session_id"], details={"scope": "broad", "code_change": False})
    assert live.get_task_health("live", task["task_id"])["status"] == "potential_drag"


def test_legitimate_security_validation(setup):
    _, _, live, task, session = setup
    live.observe("live", "test_run", "pytest", task_id=task["task_id"], session_id=session["session_id"], details={"scope": "broad", "code_change": False})
    health = live.observe("live", "test_run", "pytest", task_id=task["task_id"], session_id=session["session_id"], risk_tags=["security"], details={"scope": "broad", "code_change": False})["task_health"]
    assert health["status"] == "legitimate_expansion"


def test_review_handoff_context_and_approval_loops(setup):
    _, orchestration, live, task, session = setup
    for _ in range(2): live.observe("live", "review", "review", task_id=task["task_id"], session_id=session["session_id"], details={"review_key": "same", "new_evidence": False})
    for _ in range(3): orchestration.create_handoff("review", "live", "senior_engineering_reviewer", {"same": True}, "test", task["task_id"], session["session_id"])
    live.observe("live", "approval_request", "agent", task_id=task["task_id"], session_id=session["session_id"], details={"already_authorised": True})
    live.observe("live", "context_delivery", "context delivery", task_id=task["task_id"], session_id=session["session_id"], baseline_hash="baseline-x")
    live.observe("live", "context_delivery", "context delivery", task_id=task["task_id"], session_id=session["session_id"], baseline_hash="baseline-x")
    categories = {f["category"] for f in live.active_advisories("live", task["task_id"])}
    assert {"redundant_review", "excessive_handoff", "redundant_approval_request", "context_repetition"} <= categories


def test_context_refresh_and_legitimate_handoff_are_not_drag(setup):
    _, orchestration, live, task, session = setup
    orchestration.acknowledge_session(session["session_id"], "baseline-y", "context-y")
    live.observe("live", "context_delivery", "human resend", task_id=task["task_id"], session_id=session["session_id"], baseline_hash="baseline-y", details={"human_requested": True})
    handoff = orchestration.create_handoff("work_completion", "live", "senior_engineering_reviewer", {"commit": "b"}, "executor", task["task_id"], session["session_id"])
    assert handoff["handoff_id"]
    assert "context_repetition" not in {f["category"] for f in live.active_advisories("live", task["task_id"])}


def test_assigned_reviewer_activity_is_not_task_role_mismatch(setup):
    db, orchestration, live, task, _ = setup
    reviewer = orchestration.start_session(
        "reviewer-local", "codex-sol", "senior_engineering_reviewer", "live", task["task_id"]
    )
    live.observe(
        "live", "review", "native reviewer result", task_id=task["task_id"],
        session_id=reviewer["session_id"], details={"review_key": "completion-1", "new_evidence": True},
    )
    assert "task_role_mismatch" not in {
        finding["category"] for finding in live.active_advisories("live", task["task_id"])
    }


def test_eta_blocker_persistence_restart_and_report(setup):
    db, _, live, task, session = setup
    live.observe("live", "execution_update", "estimate", task_id=task["task_id"], session_id=session["session_id"], details={"eta_hours": 1})
    health = live.get_task_health("live", task["task_id"]); assert health["eta_growth"] == "unavailable"
    live.observe("live", "blocker", "failing migration", task_id=task["task_id"], session_id=session["session_id"], risk_tags=["migration"])
    restarted = LiveDragService(MemoryDatabase(db.db_path)).get_task_health("live", task["task_id"])
    assert restarted["status"] == "blocked"
    assert "Vidurai Task Health" in live.export_report("live", task["task_id"])
    assert json.loads(live.export_report("live", task["task_id"], "json"))["task_health"]["status"] == "blocked"


def test_cross_project_isolation_and_read_only_mcp(tmp_path):
    db = MemoryDatabase(tmp_path / "mcp.db"); orchestration = OrchestrationService(db); live = LiveDragService(db)
    task = orchestration.create_task("a", "a", "a", "implementation_executor", [], [], [], [], "founder"); orchestration.approve_task(task["task_id"], "founder")
    live.observe("a", "test_run", "pytest", task_id=task["task_id"], details={"scope": "broad", "code_change": False}); live.observe("a", "test_run", "pytest", task_id=task["task_id"], details={"scope": "broad", "code_change": False})
    assert live.active_advisories("b") == []
    auth = ClientAuthenticator(tmp_path); token = auth.generate_credential("codex-local"); PermissionManager(tmp_path).grant("codex-local", Permission.READ_ONLY)
    gateway = MCPGateway("codex-local", token, db_path=str(db.db_path), config_dir=tmp_path)
    for name in ("get_task_health", "get_active_drag_advisories"):
        response = asyncio.run(gateway.call_tool(None, types.CallToolRequestParams(name=name, arguments={"project_path": "a", "task_id": task["task_id"]})))
        assert not response.is_error and json.loads(response.content[0].text)
    denied = asyncio.run(gateway.call_tool(None, types.CallToolRequestParams(name="acknowledge_handoff", arguments={"project_path": "a", "handoff_id": "x", "session_id": "y"})))
    assert denied.is_error
