"""Sandboxed DRAG-01 dogfood scenarios A-H."""
import asyncio
import json

import mcp.types as types
import pytest

from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.project_drag import ProjectDragService
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.daemon.capsules.contract_service import ContractService
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.storage.database import MemoryDatabase


@pytest.fixture
def db(tmp_path):
    return MemoryDatabase(tmp_path / "drag.db")


@pytest.fixture
def governed(db):
    orchestration = OrchestrationService(db)
    task = orchestration.create_task("sandbox", "Accepted task", "Implement only accepted work", "implementation_executor", ["accepted work"], ["focused checks pass"], [], ["redesign"], "founder")
    orchestration.approve_task(task["task_id"], "founder")
    session = orchestration.start_session("sandbox-client", "executor", "implementation_executor", "sandbox", task["task_id"])
    orchestration.acknowledge_session(session["session_id"], "baseline-a", "context-a")
    return orchestration, task, session


def categories(result):
    return {finding["category"] for finding in result["findings"]}


def test_a_repeated_broad_regression_is_flagged(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    for _ in range(2): service.record_evidence("sandbox", "test_run", {"scope": "broad", "code_change": False}, "pytest", task["task_id"], session["session_id"])
    result = service.assess("sandbox", task["task_id"])
    finding = next(item for item in result["findings"] if item["category"] == "repeated_validation")
    assert finding["advisory_state"] == "potential_drag"
    assert finding["evidence_refs"] and finding["requires_human_decision"]


def test_b_security_retest_is_legitimate_expansion(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    service.record_evidence("sandbox", "test_run", {"scope": "broad", "code_change": False}, "pytest", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "test_run", {"scope": "broad", "code_change": False, "risk_tags": ["authentication"]}, "pytest", task["task_id"], session["session_id"])
    result = service.assess("sandbox", task["task_id"])
    assert categories(result) == {"risk_driven_validation"}
    assert result["findings"][0]["advisory_state"] == "legitimate_expansion"


def test_c_repeated_authorised_approval_is_flagged(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    service.record_evidence("sandbox", "approval_request", {"already_authorised": True, "decision": "accepted architecture"}, "agent request", task["task_id"], session["session_id"])
    assert "redundant_approval_request" in categories(service.assess("sandbox", task["task_id"]))


def test_d_reviewer_redesign_after_acceptance_is_flagged(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    service.record_evidence("sandbox", "review", {"acceptance_criteria_passed": True, "proposes_redesign": True, "new_evidence": False}, "review record", task["task_id"], session["session_id"])
    assert "accepted_architecture_reopened" in categories(service.assess("sandbox", task["task_id"]))


def test_e_excessive_identical_handoffs_is_flagged(db, governed):
    orchestration, task, session = governed; service = ProjectDragService(db)
    for _ in range(3): orchestration.create_handoff("review", "sandbox", "senior_engineering_reviewer", {"status": "same"}, "sandbox", task["task_id"], session["session_id"])
    assert "excessive_handoff" in categories(service.assess("sandbox", task["task_id"]))


def test_f_acknowledged_context_repetition_is_flagged(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    for _ in range(2): service.record_evidence("sandbox", "context_request", {"acknowledged_baseline": True, "baseline_hash": "baseline-a"}, "agent request", task["task_id"], session["session_id"])
    assert "context_repetition" in categories(service.assess("sandbox", task["task_id"]))


def test_g_concrete_data_integrity_defect_is_legitimate_expansion(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    service.record_evidence("sandbox", "scope_activity", {"outside_approved_scope": True, "concrete_defect": True, "risk_tags": ["data_integrity"]}, "failing invariant", task["task_id"], session["session_id"])
    result = service.assess("sandbox", task["task_id"])
    assert categories(result) == {"risk_driven_scope_expansion"}
    assert result["findings"][0]["advisory_state"] == "legitimate_expansion"


def test_h_repository_activity_is_not_founder_approval(db):
    service = ProjectDragService(db)
    service.record_evidence("no-task", "repository_activity", {"claims_founder_approval": True, "source": "TODO"}, "repository scan")
    result = service.assess("no-task")
    assert "repository_is_not_approval" in categories(result)
    assert result["findings"][0]["requires_human_decision"]


def test_other_required_rule_categories(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    for _ in range(2): service.record_evidence("sandbox", "review", {"review_key": "same", "new_evidence": False}, "review", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "scope_activity", {"outside_approved_scope": True, "speculative": True}, "agent", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "execution_update", {"eta_hours": 1}, "agent", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "execution_update", {"eta_hours": 3}, "agent", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "capability_activity", {"outside_capability_contract": True}, "contract check", task["task_id"], session["session_id"])
    service.record_evidence("sandbox", "contradiction_claim", {"unresolved_contradiction": True, "promoted_to_truth": True}, "claim", task["task_id"], session["session_id"])
    result = service.assess("sandbox", task["task_id"])
    assert {"redundant_review", "scope_expansion", "speculative_edge_case_expansion", "unexplained_execution_growth", "capability_contract_drift", "unresolved_contradiction_promoted"} <= categories(result)


def test_capability_activity_is_compared_to_active_contract(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    contracts = ContractService(db)
    contract = contracts.create_contract(ContractType.AGENT_CAPABILITY, "executor", "implementation_executor", {"capabilities": ["implement"], "must_not": ["release"]}, "founder")
    assert contracts.activate_contract(contract.contract_id)
    service.record_evidence("sandbox", "capability_activity", {"activity": "release"}, "observed activity", task["task_id"], session["session_id"])
    assert "capability_contract_drift" in categories(service.assess("sandbox", task["task_id"]))


def test_resolution_and_restart_persist_history(db, governed):
    _, task, session = governed; service = ProjectDragService(db)
    for _ in range(2): service.record_evidence("sandbox", "test_run", {"scope": "broad", "code_change": False}, "pytest", task["task_id"], session["session_id"])
    finding = service.assess("sandbox", task["task_id"])["findings"][0]
    resolved = service.resolve_finding(finding["finding_id"], "dismissed", "founder", "environment reset justified rerun", "founder decision")
    restarted = ProjectDragService(MemoryDatabase(db.db_path)).get_finding(finding["finding_id"])
    assert resolved["resolution_state"] == restarted["resolution_state"] == "dismissed"
    assert len(restarted["history"]) == 2


def test_mcp_read_only_exposure_is_non_mutating(tmp_path):
    db = MemoryDatabase(tmp_path / "mcp.db"); service = ProjectDragService(db)
    service.record_evidence("sandbox", "repository_activity", {"claims_founder_approval": True}, "test")
    auth = ClientAuthenticator(tmp_path); token = auth.generate_credential("reader")
    PermissionManager(tmp_path).grant("reader", Permission.READ_ONLY)
    gateway = MCPGateway("reader", token, db_path=str(db.db_path), config_dir=tmp_path)
    assessment = types.CallToolRequestParams(name="get_task_drag_assessment", arguments={"project_path": "sandbox"})
    output = asyncio.run(gateway.call_tool(None, assessment))
    assert not output.is_error and json.loads(output.content[0].text)["findings"]
    assert service.get_findings("sandbox") == []
    persisted = service.assess("sandbox")
    findings = types.CallToolRequestParams(name="get_project_drag_findings", arguments={"project_path": "sandbox"})
    output = asyncio.run(gateway.call_tool(None, findings))
    assert not output.is_error and len(json.loads(output.content[0].text)["findings"]) == len(persisted["findings"])
