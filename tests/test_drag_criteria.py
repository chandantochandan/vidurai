from vidurai.daemon.drag_live import LiveDragService
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.project_drag import ProjectDragService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.storage.database import MemoryDatabase


def setup_task(tmp_path):
    db = MemoryDatabase(tmp_path / "criteria.db")
    orchestration = OrchestrationService(db)
    task = orchestration.create_task(
        "criteria", "criteria", "map explicit evidence", "implementation_executor", [],
        ["criterion-a", "criterion-b", "criterion-c"], [], [], "founder",
    )
    orchestration.approve_task(task["task_id"], "founder")
    executor = orchestration.start_session("executor", "terra", "implementation_executor", "criteria", task["task_id"])
    reviewer = orchestration.start_session("reviewer", "sol", "senior_engineering_reviewer", "criteria", task["task_id"])
    return db, orchestration, WorkLifecycleService(db), task, executor, reviewer


def progress(db, task):
    return LiveDragService(db).refresh_health("criteria", task["task_id"], "test")["acceptance_progress"]


def by_criterion(value):
    return {item["criterion"]: item for item in value["criteria"]}


def test_explicit_evidence_maps_multiple_criteria_and_ignores_unmapped_work(tmp_path):
    db, _, workflow, task, executor, _ = setup_task(tmp_path)
    workflow.capture(
        "criteria", "git_commit", "commit-1",
        {"material_change": True, "acceptance_criteria_refs": ["criterion-a", "criterion-b"]},
        "git", task["task_id"], executor["session_id"],
    )
    workflow.capture(
        "criteria", "test", "test-1",
        {"result": "passed", "material_change": True, "acceptance_criteria_refs": ["criterion-a"]},
        "pytest", task["task_id"], executor["session_id"],
    )
    workflow.capture(
        "criteria", "test", "test-unmapped",
        {"result": "passed", "material_change": True},
        "pytest", task["task_id"], executor["session_id"],
    )
    result = progress(db, task)
    states = by_criterion(result)
    assert result["evidenced"] == 2 and result["not_started"] == 1
    assert states["criterion-a"]["state"] == "evidence_present"
    assert states["criterion-b"]["state"] == "evidence_present"
    assert states["criterion-c"]["state"] == "not_started"
    assert len(states["criterion-a"]["evidence_refs"]) >= 2


def test_completion_review_and_human_acceptance_remain_distinct(tmp_path):
    db, orchestration, workflow, task, executor, reviewer = setup_task(tmp_path)
    workflow.capture(
        "criteria", "test", "test-1",
        {"result": "passed", "material_change": True, "acceptance_criteria_refs": ["criterion-a", "criterion-b"]},
        "pytest", task["task_id"], executor["session_id"],
    )
    completion = workflow.submit_completion(
        executor["session_id"],
        {"claimed_status": "completed", "acceptance_criteria_mapping": {"criterion-a": "explicit", "criterion-b": "explicit"}},
        "executor",
    )
    assert completion["handoff"]["content"]["acceptance_criteria_evidence"] == {
        "criterion-a": [completion["handoff"]["content"]["observed_evidence_refs"][0]],
        "criterion-b": [completion["handoff"]["content"]["observed_evidence_refs"][0]],
    }
    workflow.submit_review(
        reviewer["client_id"], reviewer["session_id"], completion["reviewer_handoff"]["handoff_id"],
        {"result": "pass", "acceptance_criteria_mapping": {"criterion-a": {"status": "pass"}, "criterion-b": {"status": "verified"}}},
        "reviewer",
    )
    before_human = progress(db, task)
    states = by_criterion(before_human)
    assert before_human["review_verified"] == 2 and before_human["human_accepted"] == 0
    assert states["criterion-a"]["state"] == "review_verified"
    assert states["criterion-c"]["state"] == "not_started"
    workflow.decision_delta("criteria", task["task_id"], {"acceptance_criteria_mapping": {"criterion-a": "human_accepted"}}, "founder")
    after_human = progress(db, task)
    assert by_criterion(after_human)["criterion-a"]["state"] == "human_accepted"
    assert after_human["human_accepted"] == 1


def test_criterion_progress_replays_after_restart(tmp_path):
    db, _, workflow, task, executor, _ = setup_task(tmp_path)
    workflow.capture(
        "criteria", "changed_files", "files-1",
        {"material_change": True, "acceptance_criteria_refs": ["criterion-a", "criterion-b"]},
        "git", task["task_id"], executor["session_id"],
    )
    original = progress(db, task)
    replayed = LiveDragService(MemoryDatabase(db.db_path)).refresh_health("criteria", task["task_id"], "restart")["acceptance_progress"]
    assert replayed == original


def test_repeated_validation_retains_explicit_criterion_mapping_and_risk_exception(tmp_path):
    db, _, _, task, executor, _ = setup_task(tmp_path)
    live = LiveDragService(db)
    for _ in range(2):
        live.observe(
            "criteria", "test_run", "pytest", task_id=task["task_id"], session_id=executor["session_id"],
            acceptance_criteria_refs=["criterion-a"], details={"scope": "broad", "code_change": False},
        )
    repeated = [item for item in ProjectDragService(db).get_findings("criteria", task["task_id"]) if item["category"] == "repeated_validation"]
    assert repeated and repeated[-1]["acceptance_criteria_mapping"] == ["criterion-a"]

    risk_db, _, _, risk_task, risk_executor, _ = setup_task(tmp_path / "risk")
    risk_live = LiveDragService(risk_db)
    risk_live.observe("criteria", "test_run", "pytest", task_id=risk_task["task_id"], session_id=risk_executor["session_id"], details={"scope": "broad", "code_change": False})
    health = risk_live.observe("criteria", "test_run", "pytest", task_id=risk_task["task_id"], session_id=risk_executor["session_id"], risk_tags=["security"], details={"scope": "broad", "code_change": False})["task_health"]
    assert health["status"] == "legitimate_expansion"
