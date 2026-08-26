import pytest
import json
from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService

def test_v_auth_01_matrix(tmp_path):
    db = MemoryDatabase(tmp_path / "auth_test.db")
    orch = OrchestrationService(db)
    workflow = WorkLifecycleService(db)

    # 1. Genuine founder approval, NO provenance text -> true (Test B)
    task1 = orch.create_task(
        "test_project", "R-HAN-7D", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "some automated pipeline request"
    )
    orch.approve_task(task1["task_id"], "founder")
    sess1 = orch.start_session("client_1", "terra", "implementation_executor", "test_project", task1["task_id"])

    # 2. Approved research task -> false (Test C)
    task2 = orch.create_task(
        "test_project_2", "Research Task", "objective", "research_narrative",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "founder request"
    )
    orch.approve_task(task2["task_id"], "founder")
    sess2 = orch.start_session("client_2", "luna", "research_narrative", "test_project_2", task2["task_id"])

    # 3. Unapproved implementation task -> false (Test D)
    task3 = orch.create_task(
        "test_project_3", "Unapproved Task", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "automated request"
    )
    # Not approved

    # 4. Non-founder approval WITH provenance text -> false (Test A)
    task4 = orch.create_task(
        "test_project_4", "Fake Founder Task", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "founder approved this"
    )
    orch.approve_task(task4["task_id"], "some_manager")

    # 5. Implementation task lacking structured founder authority -> false (Test E)
    # E.g., no approval record at all, but state was hacked, or approved by system
    task5 = orch.create_task(
        "test_project_5", "System Task", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "internal request"
    )
    orch.approve_task(task5["task_id"], "system")

    import time
    # 6. Superseded/rejected founder authorization -> false (Test H)
    task6 = orch.create_task(
        "test_project_6", "Rejected Task", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "founder initial request"
    )
    orch.approve_task(task6["task_id"], "founder")
    # Now simulate a rejection decision delta
    time.sleep(1)
    workflow.decision_delta("test_project_6", task6["task_id"], {"decision": "task_rejected"}, "founder")

    # --- VERIFICATIONS ---

    # 1. R-HAN before work: authorized=true, active assignment=true (status='assigned')
    wf1 = workflow.get_workflow_position("test_project")
    assert wf1["implementation_authorized"] is True
    assert wf1["phase_status"] == "active"
    assign1 = workflow.assignment("client_1", "test_project", "implementation_executor")
    assert assign1["status"] == "assigned"

    # 2. R-HAN after work completion: authorized=true, active Terra assignment=false
    # Simulate work_completion by Terra to reviewer
    with db.get_connection_for_reading() as conn:
        conn.execute("INSERT INTO handoff_capsules (handoff_id, project_scope, task_id, from_session_id, to_role, handoff_type, status, content, content_hash, provenance) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  ("comp-1", "test_project", task1["task_id"], sess1["session_id"], "senior_engineering_reviewer", "work_completion", "ready", "{}", "hash", "terra"))
        conn.commit()
    
    wf1_b = workflow.get_workflow_position("test_project")
    assert wf1_b["implementation_authorized"] is True
    assert wf1_b["phase_status"] == "review_completed"
    assert wf1_b["human_decision_required"] is False
    assign1_b = workflow.assignment("client_1", "test_project", "implementation_executor")
    assert assign1_b["status"] == "wrong_role" # Active Terra assignment is false
    
    # Check that senior_engineering_reviewer CAN get it
    sess_rev = orch.start_session("client_rev", "luna", "senior_engineering_reviewer", "test_project", task1["task_id"])
    assign_rev = workflow.assignment("client_rev", "test_project", "senior_engineering_reviewer")
    assert assign_rev["status"] == "assigned"

    # 3. R-HAN after Sol PASS / founder checkpoint: authorized=true, human_decision_required=true, active Terra assignment=false
    # Simulate review by Sol to founder
    with db.get_connection_for_reading() as conn:
        conn.execute("UPDATE handoff_capsules SET status='archived' WHERE handoff_id='comp-1'")
        conn.execute("INSERT INTO handoff_capsules (handoff_id, project_scope, task_id, from_session_id, to_role, handoff_type, status, content, content_hash, provenance) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                  ("rev-1", "test_project", task1["task_id"], sess_rev["session_id"], "founder", "review", "ready", "{}", "hash2", "sol"))
        conn.commit()
    
    wf1_c = workflow.get_workflow_position("test_project")
    assert wf1_c["implementation_authorized"] is True
    assert wf1_c["phase_status"] == "awaiting_human_decision"
    assert wf1_c["human_decision_required"] is True
    assign1_c = workflow.assignment("client_1", "test_project", "implementation_executor")
    assert assign1_c["status"] == "awaiting_human_decision" # Active Terra assignment is false

    # 2. Approved research task -> false
    wf2 = workflow.get_workflow_position("test_project_2")
    assert wf2["implementation_authorized"] is False

    # 3. Unapproved implementation task -> false
    wf3 = workflow.get_workflow_position("test_project_3")
    assert wf3["implementation_authorized"] is False

    # 4. Non-founder approval WITH provenance text -> false
    wf4 = workflow.get_workflow_position("test_project_4")
    assert wf4["implementation_authorized"] is False

    # 5. Implementation task lacking structured founder authority -> false
    wf5 = workflow.get_workflow_position("test_project_5")
    assert wf5["implementation_authorized"] is False

    # 6. Superseded/rejected founder authorization -> false
    wf6 = workflow.get_workflow_position("test_project_6")
    assert wf6["implementation_authorized"] is False

    # --- Other Verifications (F, G) ---
    assign_wrong_role = workflow.assignment("client_1", "test_project", "research_narrative")
    assert assign_wrong_role["status"] == "awaiting_human_decision"

    assign_unauth = workflow.assignment("client_1", "test_project_2", "research_narrative")
    assert assign_unauth["status"] == "unauthorized"
