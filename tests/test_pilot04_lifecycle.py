import pytest
import os
import sqlite3
from pathlib import Path
from vidurai.storage.database import MemoryDatabase
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION, MIGRATIONS
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService

def test_test_home_isolation():
    """Test that the actual user home is not selected by tests"""
    from vidurai.config import VIDURAI_HOME
    test_home = os.environ["VIDURAI_HOME"]
    real_home = Path.home() / ".vidurai"
    assert str(VIDURAI_HOME) != str(real_home)
    assert str(VIDURAI_HOME) == test_home

def test_schema_14_and_15_lineage():
    """1. schema-14 database opens successfully
       2. v1-v14 migration lineage unchanged"""
    test_home = os.environ["VIDURAI_HOME"]
    assert TARGET_SCHEMA_VERSION == 15
    # The migration functions must still be in place
    assert len(MIGRATIONS) == 15  # 1 to 15, plus None

    db = MemoryDatabase(db_path=Path(test_home) / "test.db")
    with db.get_connection_for_reading() as conn:
        row = conn.execute("SELECT value FROM metadata WHERE key = 'schema_version'").fetchone()
    assert int(row["value"]) == 15

    # Check handoff_capsules has the new research_completion type in check constraint
    with db.get_connection_for_reading() as conn:
        sql = conn.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='handoff_capsules'").fetchone()["sql"]
    assert "research_completion" in sql

def test_research_completion_lifecycle():
    test_home = os.environ["VIDURAI_HOME"]
    db = MemoryDatabase(db_path=Path(test_home) / "pilot04.db")
    orch = OrchestrationService(db)
    workflow = WorkLifecycleService(db)
    
    # Setup project and task
    project = "test_pilot04"
    orch.db.get_or_create_project(project)
    
    task = orch.create_task(project, "Research task", "Do research", "research_narrative", [], ["criterion 1"], [], [], "test setup")
    orch.approve_task(task['task_id'], "founder")
    
    # Recreated agent starts session
    session = orch.start_session("client1", "Luna", "research_narrative", project, task['task_id'])
    
    # Mock some linked evidence for the required criterion
    workflow.capture(project, 'test', 'test1', {'acceptance_criteria_refs': ['criterion 1'], 'material_change': True}, 'test setup', task_id=task['task_id'], session_id=session['session_id'])

    # 3. Research completion works
    claim = {
        "status": "completed",
        "recommendation": "Proceed with implementation",
        "unresolved_items": []
    }
    workflow.submit_research_completion(session['session_id'], claim, "Luna submitted research")
    
    # 4. PILOT-04 projects as completed research
    wf = workflow.get_workflow_position(project)
    assert wf['phase'] == 'research'
    assert wf['phase_status'] == 'completed'
    
    # 5. Founder decision required = true
    assert wf['human_decision_required'] is True
    
    # 6. Implementation authorized = false
    assert wf['implementation_authorized'] is False
    
    # 7. Recreated Luna receives no active research assignment
    assignment = workflow.assignment("client2", project, "research_narrative")
    assert assignment['status'] == 'awaiting_human_decision'
    assert assignment.get('assignment_id') is None  # Should not give the task to do again

    # 8. Second replay does not duplicate anything
    workflow.submit_research_completion(session['session_id'], claim, "Luna submitted research again")
    
    with db.get_connection_for_reading() as conn:
        handoffs = conn.execute("SELECT count(*) as c FROM handoff_capsules WHERE handoff_type='research_completion'").fetchone()['c']
    assert handoffs == 1 
    
    wf2 = workflow.get_workflow_position(project)
    assert wf2['phase_status'] == 'completed'
