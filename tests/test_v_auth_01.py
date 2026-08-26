import pytest
import json
from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.daemon.capsules.contracts import AgentContextCapsule

def test_v_auth_01_matrix(tmp_path):
    db = MemoryDatabase(tmp_path / "auth_test.db")
    orch = OrchestrationService(db)
    workflow = WorkLifecycleService(db)

    # 1. Founder-approved R-HAN-7D implementation task -> true
    task1 = orch.create_task(
        "test_project", "R-HAN-7D", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "founder-approved decision ref 123"
    )
    orch.approve_task(task1["task_id"], "founder")
    
    # Session for task1
    sess1 = orch.start_session("client_1", "terra", "implementation_executor", "test_project", task1["task_id"])
    
    # 2. Approved research task -> false
    task2 = orch.create_task(
        "test_project_2", "Research Task", "objective", "research_narrative",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "founder request"
    )
    orch.approve_task(task2["task_id"], "founder")
    sess2 = orch.start_session("client_2", "luna", "research_narrative", "test_project_2", task2["task_id"])

    # 3. Unapproved implementation task -> false
    task3 = orch.create_task(
        "test_project_3", "Unapproved Task", "objective", "implementation_executor",
        ["scope"], ["criteria"], ["constraints"], ["forbidden"], "automated request"
    )
    # Not approved
    # Wait, we can't start a session for unapproved task easily, but let's check get_workflow_position directly
    
    # 4. Wrong role -> denied / false
    # 5. Wrong project/session/task -> denied / false
    # We will test these via workflow.assignment

    # --- VERIFY 1: Founder-approved implementation task ---
    wf1 = workflow.get_workflow_position("test_project")
    assert wf1["implementation_authorized"] is True
    assign1 = workflow.assignment("client_1", "test_project", "implementation_executor")
    assert assign1["status"] == "assigned"

    # --- VERIFY 2: Approved research task ---
    wf2 = workflow.get_workflow_position("test_project_2")
    assert wf2["implementation_authorized"] is False
    assign2 = workflow.assignment("client_2", "test_project_2", "research_narrative")
    assert assign2["status"] == "assigned"  # assigned, but implementation_authorized is false
    assert assign2["context"]["workflow_position"]["implementation_authorized"] is False

    # --- VERIFY 3: Unapproved implementation task ---
    # get_current_task won't return it because it's not approved, it returns no_approved_task
    wf3 = workflow.get_workflow_position("test_project_3")
    assert wf3["implementation_authorized"] is False

    # --- VERIFY 4: Wrong role ---
    assign4 = workflow.assignment("client_1", "test_project", "research_narrative")
    assert assign4["status"] == "wrong_role"

    # --- VERIFY 5: Wrong project/session/task ---
    # Correct role for project 2, but client 1 doesn't have a session for it
    assign5 = workflow.assignment("client_1", "test_project_2", "research_narrative")
    assert assign5["status"] == "unauthorized"

    # --- VERIFY 6: historical research founder checkpoint -> still false
    # Handled by existing PILOT-04 logic

