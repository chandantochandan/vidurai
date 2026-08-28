"""Regressions from the real iKhalsa PILOT-02 journey."""

from vidurai.daemon.drag_live import LiveDragService
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.project_drag import ProjectDragService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.storage.database import MemoryDatabase


def _task(db, scope="pilot"):
    orchestration = OrchestrationService(db)
    task = orchestration.create_task(
        scope, "Pilot task", "bounded work", "implementation_executor", [],
        ["criterion-a", "criterion-b"], [], [], "founder",
    )
    orchestration.approve_task(task["task_id"], "founder")
    executor = orchestration.start_session("terra", "terra", "implementation_executor", scope, task["task_id"])
    reviewer = orchestration.start_session("sol", "sol", "senior_engineering_reviewer", scope, task["task_id"])
    orchestration.acknowledge_session(executor["session_id"], "baseline-a", "context-a")
    return orchestration, WorkLifecycleService(db), task, executor, reviewer


def _completion(workflow, task, executor):
    workflow.capture("pilot", "test", "focused", {"result": "passed", "material_change": True, "acceptance_criteria_refs": task["acceptance_criteria"]}, "pytest", task["task_id"], executor["session_id"])
    return workflow.submit_completion(executor["session_id"], {"claimed_status": "completed"}, "terra")


def test_acknowledged_delta_resume_is_not_context_repetition_and_full_resend_is(tmp_path):
    db = MemoryDatabase(tmp_path / "context.db")
    orchestration, _, task, executor, _ = _task(db)
    drag = ProjectDragService(db)
    drag.record_evidence("pilot", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-a", "delivery_mode": "full"}, "first delivery", task["task_id"], executor["session_id"])
    drag.record_evidence("pilot", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-a", "delivery_mode": "unchanged_delta"}, "native delta resume", task["task_id"], executor["session_id"])
    assert "context_repetition" not in {item["category"] for item in drag.assess("pilot", task["task_id"])["findings"]}

    drag.record_evidence("pilot", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-a", "delivery_mode": "full"}, "duplicate full delivery", task["task_id"], executor["session_id"])
    finding = next(item for item in drag.assess("pilot", task["task_id"])["findings"] if item["category"] == "context_repetition")
    assert finding["advisory_state"] == "needs_attention"
    resolved = drag.resolve_finding(finding["finding_id"], "dismissed", "founder", "PILOT-02 delta was misclassified by the old detector", "PILOT-FIX-01 replay")
    replayed = ProjectDragService(MemoryDatabase(db.db_path)).get_finding(finding["finding_id"])
    assert resolved["resolution_state"] == replayed["resolution_state"] == "dismissed"
    assert {entry["action"] for entry in replayed["history"]} == {"created", "human_resolution"}


def test_context_repeat_exceptions_are_not_drag(tmp_path):
    db = MemoryDatabase(tmp_path / "exceptions.db")
    _, _, task, executor, _ = _task(db)
    drag = ProjectDragService(db)
    for reason in ("stale_refresh", "role_changed", "explicit_resend"):
        drag.record_evidence("pilot", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-" + reason, "delivery_mode": "full"}, "first", task["task_id"], executor["session_id"])
        drag.record_evidence("pilot", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-" + reason, "delivery_mode": "full", reason: True}, reason, task["task_id"], executor["session_id"])
    assert "context_repetition" not in {item["category"] for item in drag.assess("pilot", task["task_id"])["findings"]}


def test_review_outcomes_and_human_acceptance_are_separate(tmp_path):
    db = MemoryDatabase(tmp_path / "lifecycle.db")
    orchestration, workflow, task, executor, reviewer = _task(db)
    completion = _completion(workflow, task, executor)
    workflow.submit_review(reviewer["client_id"], reviewer["session_id"], completion["reviewer_handoff"]["handoff_id"], {"result": "pass", "acceptance_criteria_mapping": {item: "passed" for item in task["acceptance_criteria"]}}, "sol")
    assert orchestration.get_session(executor["session_id"])["session_state"] == "awaiting_human_decision"
    before = LiveDragService(db).refresh_health("pilot", task["task_id"], "review complete")
    assert before["status"] == "awaiting_human_decision"
    assert before["acceptance_progress"]["review_verified"] == 2
    assert before["acceptance_progress"]["human_accepted"] == 0
    assert workflow.monitoring_view("pilot", task["task_id"])["human_acceptance"] == "pending"

    db._enqueue("UPDATE agent_sessions SET session_state='awaiting_review' WHERE session_id=?", (executor["session_id"],)).result()
    replay = workflow.replay_review_lifecycle("pilot", task["task_id"])
    assert replay["executor_state"] == "awaiting_human_decision"

    workflow.decision_delta("pilot", task["task_id"], {"decision": "ACCEPT WITH FOLLOW-UP", "acceptance_criteria_mapping": {item: "human_accepted" for item in task["acceptance_criteria"]}}, "founder")
    assert orchestration.get_session(executor["session_id"])["session_state"] == "completed"
    assert orchestration.get_task(task["task_id"])["approval_state"] == "completed"
    assert ProjectDragService(db).acceptance_progress("pilot", task["task_id"])["human_accepted"] == 2

    for scope, result, expected in (("change", "needs_change", "change_required"), ("failure", "fail", "blocked")):
        scoped = MemoryDatabase(tmp_path / (scope + ".db"))
        orch, lifecycle, scoped_task, scoped_executor, scoped_reviewer = _task(scoped, scope)
        completion = lifecycle.capture(scope, "test", "focused", {"result": "passed", "material_change": True}, "pytest", scoped_task["task_id"], scoped_executor["session_id"])
        completion = lifecycle.submit_completion(scoped_executor["session_id"], {"claimed_status": "completed"}, "terra")
        outcome = lifecycle.submit_review(scoped_reviewer["client_id"], scoped_reviewer["session_id"], completion["reviewer_handoff"]["handoff_id"], {"result": result}, "sol")
        assert orch.get_session(scoped_executor["session_id"])["session_state"] == expected
        assert outcome["to_role"] == "implementation_executor"
        assert lifecycle.monitoring_view(scope, scoped_task["task_id"])["human_acceptance"] == "not_requested"
