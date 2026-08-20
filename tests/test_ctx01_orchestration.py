import json

import pytest

from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService, semantic_hash
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.daemon.capsules.contract_service import ContractService


@pytest.fixture
def db(tmp_path):
    return MemoryDatabase(tmp_path / "ctx01.db")


@pytest.fixture
def orchestration(db):
    return OrchestrationService(db)


def test_state_lifecycle_is_versioned_and_confirmed(orchestration):
    content = {"current_phase": "closed testing", "next_approved_task": None, "unresolved_items": ["text review"]}
    first = orchestration.promote_state("ritavaani", content, "founder decision CTX-01", "founder")
    second = orchestration.promote_state("ritavaani", {**content, "current_phase": "phase 0"}, "founder decision CTX-02", "founder")
    assert first["state_version"] == 1
    assert second["state_version"] == 2
    assert second["confirmed_by"] == "founder"
    with pytest.raises(ValueError):
        orchestration.promote_state("ritavaani", content, "repo commit", "")


def test_state_hash_is_semantic_and_deterministic(orchestration):
    left = {"b": [2, 1], "a": {"z": True}}
    right = {"a": {"z": True}, "b": [2, 1]}
    assert semantic_hash(left) == semantic_hash(right)


def test_task_is_never_inferred_and_requires_approval(orchestration):
    assert orchestration.get_current_task("ritavaani") == {"status": "no_approved_task"}
    task = orchestration.create_task("ritavaani", "Sandbox task", "Prove lifecycle", "implementation_executor", ["sandbox"], ["test passes"], [], ["production"], "test decision")
    assert orchestration.get_current_task("ritavaani") == {"status": "no_approved_task"}
    approved = orchestration.approve_task(task["task_id"], "founder")
    assert approved["approval_state"] == "approved"
    assert orchestration.get_current_task("ritavaani")["task_id"] == task["task_id"]


def test_session_requires_approved_task_and_ack_is_delivery(orchestration):
    task = orchestration.create_task("ritavaani", "Sandbox", "Lifecycle", "implementation_executor", [], [], [], [], "test")
    with pytest.raises(ValueError):
        orchestration.start_session("test-client", "agent-a", "implementation_executor", "ritavaani", task["task_id"])
    orchestration.approve_task(task["task_id"], "founder")
    session = orchestration.start_session("test-client", "agent-a", "implementation_executor", "ritavaani", task["task_id"])
    acknowledged = orchestration.acknowledge_session(session["session_id"], "baseline", "context")
    assert acknowledged["session_state"] == "context_ready"
    assert acknowledged["last_context_hash"] == "context"


def test_handoff_separates_claim_from_evidence_and_exports_minimum_context(orchestration):
    handoff = orchestration.create_handoff("work_completion", "ritavaani", "senior_engineering_reviewer", {"status": "completed", "commit": "abc", "raw_terminal_log": "must not leak"}, "sandbox")
    orchestration.add_handoff_evidence(handoff["handoff_id"], "agent_claim", "Implementation complete", "executor")
    orchestration.add_handoff_evidence(handoff["handoff_id"], "test_evidence", "3 focused tests passed", "pytest")
    rendered = orchestration.export_handoff_markdown(handoff["handoff_id"])
    assert "raw_terminal_log" not in rendered
    assert "agent_claim" in rendered and "test_evidence" in rendered


def test_handoff_acknowledgement_records_delivery(orchestration):
    session = orchestration.start_session("test-client", "agent", "research_narrative", "ritavaani")
    handoff = orchestration.create_handoff("decision_delta", "ritavaani", "research_narrative", {"decision": "new approved wording"}, "founder")
    acknowledged = orchestration.acknowledge_handoff(handoff["handoff_id"], session["session_id"])
    assert acknowledged["status"] == "acknowledged"
    assert orchestration.get_session(session["session_id"])["last_handoff_consumed"] == handoff["handoff_id"]


def test_registered_alias_is_bounded(orchestration):
    orchestration.register_alias("ritavaani", "/tmp/ritavaani", "identity evidence")
    assert orchestration.resolve_scope("/tmp/ritavaani") == "ritavaani"
    assert orchestration.resolve_scope("/tmp/unrelated") == "/tmp/unrelated"


def test_context_prefers_governed_state_and_no_task(db):
    contracts = ContractService(db)
    human = contracts.create_contract(ContractType.HUMAN, "human", "global", {"decision_authority": "founder", "forbidden_actions": []}, "test")
    project = contracts.create_contract(ContractType.PROJECT, "ritavaani", "ritavaani", {"project_identity": "ritavaani", "frozen_decisions": []}, "test")
    role = contracts.create_contract(ContractType.AGENT_CAPABILITY, "research", "research_narrative", {"capabilities": ["research"], "must_not": [], "escalate": []}, "test")
    for contract in (human, project, role): contracts.activate_contract(contract.contract_id)
    OrchestrationService(db).promote_state("ritavaani", {"current_phase": "closed testing", "next_approved_task": None}, "founder", "founder")
    capsule = contracts.compose_agent_context("ritavaani", "research_narrative")
    assert capsule.current_accepted_state["current_phase"] == "closed testing"
    assert capsule.current_task == {"status": "no_approved_task"}


def test_context_hash_unchanged_for_same_semantics(db):
    contracts = ContractService(db)
    human = contracts.create_contract(ContractType.HUMAN, "human", "global", {"forbidden_actions": ["b", "a"]}, "test")
    project = contracts.create_contract(ContractType.PROJECT, "r", "ritavaani", {"frozen_decisions": []}, "test")
    role = contracts.create_contract(ContractType.AGENT_CAPABILITY, "r", "research_narrative", {"capabilities": [], "must_not": ["z", "a"], "escalate": []}, "test")
    for contract in (human, project, role): contracts.activate_contract(contract.contract_id)
    assert contracts.compose_agent_context("ritavaani", "research_narrative").context_hash == contracts.compose_agent_context("ritavaani", "research_narrative").context_hash


def test_mcp_read_only_state_and_search_do_not_require_mutation(tmp_path):
    import asyncio
    import mcp.types as types
    from vidurai.daemon.mcp.gateway import MCPGateway
    from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
    db = MemoryDatabase(tmp_path / "mcp.db")
    orchestration = OrchestrationService(db)
    orchestration.promote_state("ritavaani", {"current_phase": "test"}, "founder", "founder")
    auth = ClientAuthenticator(tmp_path); token = auth.generate_credential("reader")
    PermissionManager(tmp_path).grant("reader", Permission.READ_ONLY)
    gateway = MCPGateway("reader", token, db_path=str(db.db_path), config_dir=tmp_path)
    req = types.CallToolRequest(method="tools/call", params=types.CallToolRequestParams(name="get_current_project_state", arguments={"project_path": "ritavaani"}))
    state = asyncio.run(gateway.call_tool(None, req.params))
    assert not state.is_error and json.loads(state.content[0].text)["current_phase"] == "test"
    search = types.CallToolRequest(method="tools/call", params=types.CallToolRequestParams(name="search_memories", arguments={"project_path": str(tmp_path), "query": "nothing"}))
    result = asyncio.run(gateway.call_tool(None, search.params))
    assert not result.is_error and json.loads(result.content[0].text)["results"] == []
    denied = types.CallToolRequest(method="tools/call", params=types.CallToolRequestParams(name="acknowledge_handoff", arguments={"project_path": "ritavaani", "handoff_id": "x", "session_id": "y"}))
    assert asyncio.run(gateway.call_tool(None, denied.params)).is_error
