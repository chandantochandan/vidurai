import json
import pytest
from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import PermissionManager, Permission

def _setup(tmp_path):
    db = MemoryDatabase(tmp_path / "test.db")
    orch = OrchestrationService(db)
    work = WorkLifecycleService(db)
    
    pm = PermissionManager(tmp_path)
    pm.grant("operator", Permission.ORCHESTRATE)
    pm.grant("terra", Permission.REPORT_WORK)
    pm.grant("sol", Permission.REPORT_REVIEW)
    pm.grant("luna", Permission.REPORT_REVIEW)
    pm.grant("unrelated", Permission.REPORT_REVIEW)

    task = orch.create_task("project-a", "task-a", "do it", "implementation_executor", [], ["c1"], [], [], "test")
    orch.approve_task(task["task_id"], "founder")
    
    executor = orch.start_session("terra", "codex-terra", "implementation_executor", "project-a", task["task_id"])
    work.capture("project-a", "test", "focused", {"result": "passed", "material_change": True}, "pytest", task["task_id"], executor["session_id"])
    completion = work.submit_completion(executor["session_id"], {"claimed_status": "completed"}, "terra")
    
    return db, orch, work, pm, task, executor, completion

def test_ready_reviewer_handoff_automatically_creates_reviewer_session(tmp_path):
    # Case 1
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    session = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    assert session["session_id"] is not None
    assert session["client_id"] == "sol"
    assert session["role"] == "senior_engineering_reviewer"
    
def test_valid_existing_reviewer_session_is_reused(tmp_path):
    # Case 2 and 7
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    session1 = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    session2 = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    
    assert session1["session_id"] == session2["session_id"]

def test_wrong_project_session_rejected(tmp_path):
    # Case 3
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    with pytest.raises(ValueError, match="invalid reviewer handoff"):
        work.establish_reviewer_session("project-b", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")

def test_wrong_task_session_rejected(tmp_path):
    # Case 4
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    with pytest.raises(ValueError, match="invalid reviewer handoff"):
        work.establish_reviewer_session("project-a", "task-b", "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")

def test_wrong_role_rejected(tmp_path):
    # Case 5
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    with pytest.raises(ValueError, match="only senior_engineering_reviewer"):
        work.establish_reviewer_session("project-a", task["task_id"], "implementation_executor", handoff_id, "sol", "codex-sol")

def test_ambiguous_reviewer_sessions_stop_safely(tmp_path):
    # Case 6
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    orch.start_session("sol", "codex-sol", "senior_engineering_reviewer", "project-a", task["task_id"])
    orch.start_session("sol", "codex-sol", "senior_engineering_reviewer", "project-a", task["task_id"])
    
    with pytest.raises(ValueError, match="ambiguous valid reviewer sessions exist"):
        work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")

def test_operator_cannot_submit_review(tmp_path):
    # Case 8
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    
    with pytest.raises(ValueError, match="caller is not authorized for the supplied session"):
        work.submit_review("operator", sol["session_id"], handoff_id, {"result": "pass"}, "operator")

def test_terra_cannot_submit_review(tmp_path):
    # Case 9
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    
    with pytest.raises(ValueError, match="caller is not authorized for the supplied session"):
        work.submit_review("terra", sol["session_id"], handoff_id, {"result": "pass"}, "terra")
        
    with pytest.raises(ValueError, match="only a senior_engineering_reviewer session"):
        work.submit_review("terra", executor["session_id"], handoff_id, {"result": "pass"}, "terra")

def test_luna_cannot_submit_review(tmp_path):
    # Case 10
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    luna = orch.start_session("luna", "codex-luna", "research_investigator", "project-a", task["task_id"])
    with pytest.raises(ValueError, match="only a senior_engineering_reviewer session"):
        work.submit_review("luna", luna["session_id"], handoff_id, {"result": "pass"}, "luna")

def test_unrelated_reviewer_cannot_submit_review(tmp_path):
    # Case 11
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    task2 = orch.create_task("project-a", "task-b", "do it", "implementation_executor", [], ["c1"], [], [], "test")
    orch.approve_task(task2["task_id"], "founder")
    unrelated = orch.start_session("unrelated", "codex-unrelated", "senior_engineering_reviewer", "project-a", task2["task_id"])
    
    with pytest.raises(ValueError, match="handoff project and task must match reviewer session"):
        work.submit_review("unrelated", unrelated["session_id"], handoff_id, {"result": "pass"}, "unrelated")

def test_correct_sol_reviewer_session_can_submit_review(tmp_path):
    # Case 12
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    result = work.submit_review("sol", sol["session_id"], handoff_id, {"result": "pass"}, "sol")
    
    assert result["content"]["human_acceptance"] == "pending"

def test_sol_needs_change_routes_back_to_terra(tmp_path):
    # Case 13
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    result = work.submit_review("sol", sol["session_id"], handoff_id, {"result": "needs_change"}, "sol")
    
    assert result["to_role"] == "implementation_executor"
    assert result["content"]["next_state"] == "change_required"
    
    exe_state = orch.get_session(executor["session_id"])
    assert exe_state["session_state"] == "change_required"

def test_terra_correction_returns_to_valid_reviewer_cycle(tmp_path):
    # Case 14
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    work.submit_review("sol", sol["session_id"], handoff_id, {"result": "needs_change"}, "sol")
    
    # Terra corrects
    work.capture("project-a", "test", "focused", {"result": "passed", "material_change": True}, "pytest", task["task_id"], executor["session_id"])
    completion2 = work.submit_completion(executor["session_id"], {"claimed_status": "completed"}, "terra")
    
    handoff_id2 = completion2["reviewer_handoff"]["handoff_id"]
    sol2 = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id2, "sol", "codex-sol")
    
    assert sol2["session_id"] != sol["session_id"] # New session is created because old is completed
    
    result = work.submit_review("sol", sol2["session_id"], handoff_id2, {"result": "pass"}, "sol")
    assert result["content"]["human_acceptance"] == "pending"

def test_final_sol_pass_reaches_founder_checkpoint(tmp_path):
    # Case 15
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    result = work.submit_review("sol", sol["session_id"], handoff_id, {"result": "pass"}, "sol")
    
    assert result["to_role"] == "founder"
    assert result["content"]["human_acceptance"] == "pending"
    assert orch.get_session(executor["session_id"])["session_state"] == "awaiting_human_decision"

def test_orchestrator_cannot_record_founder_acceptance(tmp_path):
    # Case 16
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    sol = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol", "codex-sol")
    work.submit_review("sol", sol["session_id"], handoff_id, {"result": "pass"}, "sol")
    
    with pytest.raises(ValueError, match="human actor required"):
        work.decision_delta("project-a", task["task_id"], {"decision": "accept"}, "")

def test_cross_client_reviewer_provisioning_rejected(tmp_path):
    # Case for uniqueness bug
    db, orch, work, pm, task, executor, completion = _setup(tmp_path)
    handoff_id = completion["reviewer_handoff"]["handoff_id"]
    
    # sol-a provisions
    sol_a = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol-a", "codex-sol-a")
    assert sol_a["session_id"] is not None
    
    # sol-a provisions again -> reused
    sol_a_reuse = work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol-a", "codex-sol-a")
    assert sol_a_reuse["session_id"] == sol_a["session_id"]
    
    # sol-b tries to provision -> rejected
    with pytest.raises(ValueError, match="handoff is already bound to another active reviewer session/client \\(sol-a\\)"):
        work.establish_reviewer_session("project-a", task["task_id"], "senior_engineering_reviewer", handoff_id, "sol-b", "codex-sol-b")
    
    # Active session count remains 1
    with db.get_connection_for_reading() as conn:
        active = conn.execute("SELECT count(*) FROM agent_sessions WHERE role='senior_engineering_reviewer' AND session_state NOT IN ('closed', 'completed')").fetchone()[0]
        assert active == 1
