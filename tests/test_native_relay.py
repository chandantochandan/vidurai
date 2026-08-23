import asyncio
import json

import mcp.types as types

from vidurai.daemon.inspector.service import InspectorService
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.storage.database import MemoryDatabase


def call(gateway, name, **arguments):
    return asyncio.run(
        gateway.call_tool_with_safeguards(
            None, types.CallToolRequestParams(name=name, arguments=arguments)
        )
    )


def body(response):
    return json.loads(response.content[0].text)


def client(config, db, client_id, permissions):
    token = ClientAuthenticator(config).generate_credential(client_id)
    manager = PermissionManager(config)
    for permission in permissions:
        manager.grant(client_id, permission)
    return MCPGateway(client_id, token, db_path=str(db.db_path), config_dir=config), token


def setup_project(orchestration, project, title="sandbox"):
    task = orchestration.create_task(
        project, title, "perform one bounded sandbox change", "implementation_executor",
        ["sandbox only"], ["focused validation passes"], [], [], "founder",
    )
    orchestration.approve_task(task["task_id"], "founder")
    return task


def test_full_authorization_matrix(tmp_path):
    db = MemoryDatabase(tmp_path / "matrix.db")
    orchestration = OrchestrationService(db)
    workflow = WorkLifecycleService(db)
    task_a = setup_project(orchestration, "project-a", "A")
    task_b = setup_project(orchestration, "project-b", "B")
    executor_session = orchestration.start_session(
        "executor-a", "terra", "implementation_executor", "project-a", task_a["task_id"]
    )
    reviewer_session = orchestration.start_session(
        "reviewer-a", "sol", "senior_engineering_reviewer", "project-a", task_a["task_id"]
    )
    other_session = orchestration.start_session(
        "other-a", "other", "implementation_executor", "project-a", task_a["task_id"]
    )
    orchestration.start_session(
        "executor-b", "other-b", "implementation_executor", "project-b", task_b["task_id"]
    )
    executor, _ = client(tmp_path, db, "executor-a", [Permission.READ_ONLY, Permission.REPORT_WORK])
    reviewer, _ = client(tmp_path, db, "reviewer-a", [Permission.READ_ONLY, Permission.REPORT_REVIEW])
    other, _ = client(tmp_path, db, "other-a", [Permission.READ_ONLY, Permission.REPORT_WORK])

    completion_response = call(
        executor, "submit_work_report", project_path="project-a",
        session_id=executor_session["session_id"], claim={"claimed_status": "completed"},
    )
    assert not completion_response.is_error
    completion = body(completion_response)
    reviewer_handoff_id = completion["reviewer_handoff"]["handoff_id"]

    assert call(executor, "submit_review_report", project_path="project-a", session_id=executor_session["session_id"], handoff_id=reviewer_handoff_id, review={"result": "pass"}).is_error
    assert call(reviewer, "submit_work_report", project_path="project-a", session_id=reviewer_session["session_id"], claim={}).is_error
    assert call(other, "submit_work_report", project_path="project-a", session_id=executor_session["session_id"], claim={}).is_error
    assert call(executor, "get_my_assignment", project_path="project-b", role="implementation_executor").is_error
    assert call(executor, "get_handoff", project_path="project-b", handoff_id=reviewer_handoff_id).is_error
    assert call(executor, "submit_work_report", project_path="project-b", session_id=executor_session["session_id"], claim={}).is_error
    assert call(reviewer, "get_pending_handoffs", project_path="project-b", role="senior_engineering_reviewer").is_error
    assert call(executor, "get_my_assignment", project_path="project-a", role="senior_engineering_reviewer").is_error

    mismatch = orchestration.create_handoff(
        "review", "project-a", "senior_engineering_reviewer",
        {"completion_handoff_id": completion["handoff"]["handoff_id"]},
        "test", task_b["task_id"], executor_session["session_id"],
    )
    assert call(reviewer, "submit_review_report", project_path="project-a", session_id=reviewer_session["session_id"], handoff_id=mismatch["handoff_id"], review={"result": "pass"}).is_error
    assert call(reviewer, "submit_review_report", project_path="project-b", session_id=reviewer_session["session_id"], handoff_id=reviewer_handoff_id, review={"result": "pass"}).is_error

    acknowledged = call(
        reviewer, "acknowledge_handoff", project_path="project-a",
        session_id=reviewer_session["session_id"], handoff_id=reviewer_handoff_id,
    )
    assert not acknowledged.is_error
    reviewed = call(
        reviewer, "submit_review_report", project_path="project-a",
        session_id=reviewer_session["session_id"], handoff_id=reviewer_handoff_id,
        review={"result": "pass", "evidence_refs": []},
    )
    assert not reviewed.is_error and body(reviewed)["review_id"]
    assert call(reviewer, "submit_review_report", project_path="project-a", session_id=reviewer_session["session_id"], handoff_id=reviewer_handoff_id, review={"result": "pass"}).is_error

    stale = orchestration.create_handoff(
        "review", "project-a", "senior_engineering_reviewer",
        {"completion_handoff_id": completion["handoff"]["handoff_id"]},
        "test", task_a["task_id"], executor_session["session_id"],
    )
    db._enqueue("UPDATE handoff_capsules SET status='archived' WHERE handoff_id=?", (stale["handoff_id"],)).result()
    assert call(reviewer, "submit_review_report", project_path="project-a", session_id=reviewer_session["session_id"], handoff_id=stale["handoff_id"], review={"result": "pass"}).is_error

    ClientAuthenticator(tmp_path).revoke("reviewer-a")
    assert call(reviewer, "get_my_assignment", project_path="project-a", role="senior_engineering_reviewer").is_error


def test_native_routing_resume_delta_and_monitoring(tmp_path):
    db = MemoryDatabase(tmp_path / "journey.db")
    orchestration = OrchestrationService(db)
    workflow = WorkLifecycleService(db)
    task = setup_project(orchestration, "dogfood")
    executor_session = orchestration.start_session(
        "terra-executor", "codex-terra", "implementation_executor", "dogfood", task["task_id"]
    )
    reviewer_session = orchestration.start_session(
        "sol-reviewer", "codex-sol", "senior_engineering_reviewer", "dogfood", task["task_id"]
    )
    executor, executor_token = client(tmp_path, db, "terra-executor", [Permission.READ_ONLY, Permission.REPORT_WORK])
    reviewer, _ = client(tmp_path, db, "sol-reviewer", [Permission.READ_ONLY, Permission.REPORT_REVIEW])

    first = body(call(executor, "get_my_assignment", project_path="dogfood", role="implementation_executor"))
    assert first["status"] == "assigned" and first["context_delivery"] == "full"
    context = first["context"]
    ack = call(
        executor, "acknowledge_context", project_path="dogfood", agent_id="codex-terra",
        baseline_hash=context["baseline_hash"], context_hash=context["context_hash"],
    )
    assert not ack.is_error
    resumed_gateway = MCPGateway("terra-executor", executor_token, db_path=str(db.db_path), config_dir=tmp_path)
    resumed = body(call(resumed_gateway, "get_my_assignment", project_path="dogfood", role="implementation_executor"))
    assert resumed["session"]["session_id"] == executor_session["session_id"]
    assert resumed["context_delivery"] == "delta"
    assert resumed["context"]["baseline_hash"] == context["baseline_hash"]
    assert resumed["context"]["recent_delta"] == []
    assert resumed["context"]["human_operating_rules"] == {}
    assert resumed["context"]["current_accepted_state"] == []

    evidence = [
        workflow.capture("dogfood", "git_commit", "sandbox-commit", {"material_change": True}, "native", task["task_id"], executor_session["session_id"]),
        workflow.capture("dogfood", "test", "sandbox-test", {"test_type": "focused", "result": "passed", "material_change": True}, "native", task["task_id"], executor_session["session_id"]),
    ]
    completion = body(call(
        resumed_gateway, "submit_work_report", project_path="dogfood",
        session_id=executor_session["session_id"],
        claim={"claimed_status": "completed", "claimed_tests": ["sandbox-test"], "claimed_commit": "sandbox-commit"},
    ))
    assert completion["evidence_gaps"] == []
    assert completion["handoff"]["handoff_id"] != completion["reviewer_handoff"]["handoff_id"]
    pending = body(call(reviewer, "get_pending_handoffs", project_path="dogfood", role="senior_engineering_reviewer"))
    assert [item["handoff_id"] for item in pending] == [completion["reviewer_handoff"]["handoff_id"]]
    reviewer_capsule = body(call(reviewer, "get_handoff", project_path="dogfood", handoff_id=pending[0]["handoff_id"]))
    assert reviewer_capsule["content"]["completion_handoff_id"] == completion["handoff"]["handoff_id"]
    review = body(call(
        reviewer, "submit_review_report", project_path="dogfood",
        session_id=reviewer_session["session_id"], handoff_id=pending[0]["handoff_id"],
        review={"result": "pass", "evidence_refs": [item["link_id"] for item in evidence], "acceptance_criteria_mapping": {"focused validation passes": "passed"}, "residual_risks": []},
    ))
    assert review["review_id"] and review["content"]["human_acceptance"] == "pending"

    inspector = InspectorService(db, ClientAuthenticator(tmp_path), PermissionManager(tmp_path))
    monitoring = inspector.get_task_work_monitoring("dogfood", task["task_id"])
    assert monitoring["task"]["task_id"] == task["task_id"]
    assert monitoring["executor_session"]["session_id"] == executor_session["session_id"]
    assert monitoring["reviewer_session"]["session_id"] == reviewer_session["session_id"]
    assert monitoring["evidence_coverage"]["linked"] == 2
    assert monitoring["work_completion_capsule"]["handoff_id"] == completion["handoff"]["handoff_id"]
    assert monitoring["reviewer_capsule"]["handoff_id"] == pending[0]["handoff_id"]
    assert monitoring["review_state"]["review_id"] == review["review_id"]
    assert monitoring["human_acceptance"] == "pending" and monitoring["human_decision_required"]
