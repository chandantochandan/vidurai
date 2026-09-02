import json
import subprocess

from click.testing import CliRunner

from vidurai.cli import cli
from vidurai.core.maintainer import MaintainerService, render_continuation, render_snapshot
from vidurai.daemon.capsules.contract_service import ContractService
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.storage.database import MemoryDatabase


def _project_contract(service, scope, repository, **content):
    project_content = {
        "project_identity": scope,
        "display_name": scope.title(),
        "mission": f"{scope} mission",
        "frozen_decisions": [f"Keep {scope} architecture"],
        **content,
    }
    if repository is not None:
        project_content["canonical_repository"] = str(repository)
    contract = service.create_contract(
        ContractType.PROJECT,
        scope.title(),
        scope,
        project_content,
        "test",
    )
    assert service.activate_contract(contract.contract_id)


def _git_repository(path):
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.invalid"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test"], check=True)
    (path / "README.md").write_text("evidence only\n")
    subprocess.run(["git", "-C", str(path), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-qm", "initial evidence"], check=True)


def _service(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "maintainer.db")
    contracts = ContractService(db)
    alpha_repo, beta_repo = tmp_path / "alpha", tmp_path / "beta"
    _git_repository(alpha_repo)
    _git_repository(beta_repo)
    _project_contract(contracts, "alpha", alpha_repo)
    _project_contract(contracts, "beta", beta_repo)
    orchestration = OrchestrationService(db)
    orchestration.promote_state(
        "alpha",
        {"current_phase": "Accepted build", "accepted_completed_work": ["Reader baseline accepted"]},
        "founder state",
        "founder",
    )
    orchestration.promote_state(
        "beta",
        {"current_phase": "Deferred", "accepted_completed_work": ["Beta baseline accepted"]},
        "founder state",
        "founder",
    )
    return db, MaintainerService(db), orchestration


def test_snapshot_keeps_repository_evidence_distinct_from_accepted_truth(tmp_path):
    db, service, orchestration = _service(tmp_path)
    task = orchestration.create_task("alpha", "Fix reader", "Fix a bounded reader issue", "implementation_executor", [], [], [], [], "test")
    orchestration.approve_task(task["task_id"], "founder")
    db._enqueue(
        """INSERT INTO agent_work_reports(report_id, project_scope, task_id, session_id, claimed_status, content, provenance)
           VALUES (?, ?, ?, ?, ?, ?, ?)""",
        ("claim-alpha", "alpha", task["task_id"], "claim-session", "completed", json.dumps({"claim": "done"}), "test"),
    ).result()

    snapshot = service.snapshot("alpha")

    assert snapshot["identity"]["name"] == "Alpha"
    assert snapshot["accepted_project_truth"]["accepted_completed_work"] == ["Reader baseline accepted"]
    assert snapshot["repository_evidence"]["git_repository"] is True
    assert snapshot["repository_evidence"]["note"] == "Repository evidence does not establish founder acceptance."
    assert snapshot["ai_claims"][0]["kind"] == "ai_claim"
    assert "evidence and acceptance remain separate" in render_snapshot(snapshot)
    assert snapshot["current_state"]["task"]["title"] == "Fix reader"
    assert "Founder acceptance" not in render_snapshot(snapshot)
    assert db.db_path

    (tmp_path / "alpha" / "README.md").write_text("dirty repository evidence\n")
    dirty = service.snapshot("alpha")["repository_evidence"]
    assert dirty["clean"] is False
    assert dirty["changed_files"] == ["README.md"]


def test_intake_is_deterministic_and_founder_override_wins(tmp_path):
    _, service, _ = _service(tmp_path)

    simple = service.task_intake("alpha", "Fix the reader UI and restore the existing language option.")
    risky = service.task_intake("alpha", "Fix production authentication database migration.")
    override = service.task_intake("alpha", "Fix production authentication database migration.", mode="lean")

    assert simple["recommended_execution_mode"] == "LEAN"
    assert simple["research_required"] is False
    assert risky["recommended_execution_mode"] == "GUARDED"
    assert risky["independent_review_required"] is True
    assert override["recommended_execution_mode"] == "LEAN"
    assert override["why"] == "Founder-selected execution mode override."
    reopening = service.task_intake("alpha", "Reconsider the accepted architecture before this fix.")
    assert "REOPENING_ACCEPTED_DECISION" in {signal["code"] for signal in reopening["drag_signals"]}
    assert reopening["disposition"] == "CONTINUE_ACCEPTED_DIRECTION"


def test_project_policy_can_require_strict_intake(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "strict.db")
    contracts = ContractService(db)
    repository = tmp_path / "sacred"
    _git_repository(repository)
    _project_contract(
        contracts,
        "sacred",
        repository,
        mandatory_execution_mode="strict",
        content_or_domain_rules=["Content research approval is required before canonical text changes."],
    )
    service = MaintainerService(db)

    intake = service.task_intake("sacred", "Update canonical scripture source text.", mode="lean")

    assert intake["recommended_execution_mode"] == "STRICT"
    assert intake["research_required"] is True
    assert intake["human_decision_required_now"] is True


def test_continuation_is_compact_and_cross_project_isolated(tmp_path):
    db, service, orchestration = _service(tmp_path)
    alpha = orchestration.create_task("alpha", "Alpha task", "Continue alpha work", "implementation_executor", [], ["criterion"], ["alpha constraint"], [], "test")
    beta = orchestration.create_task("beta", "Beta task", "Do not leak", "implementation_executor", [], [], ["beta secret decision"], [], "test")
    orchestration.approve_task(alpha["task_id"], "founder")
    orchestration.approve_task(beta["task_id"], "founder")
    session = orchestration.start_session("alpha-client", "worker A", "implementation_executor", "alpha", alpha["task_id"])
    orchestration.acknowledge_session(session["session_id"], "baseline", "context")
    WorkLifecycleService(db).capture(
        "alpha", "file_edit", "reader.py", {"material_change": True, "acceptance_criteria_refs": ["criterion"]}, "worker A", alpha["task_id"], session["session_id"]
    )

    capsule = service.continuation("alpha")
    rendered = render_continuation(capsule)

    assert capsule["model_neutral"] is True
    assert capsule["task"]["title"] == "Alpha task"
    assert "Beta task" not in json.dumps(capsule)
    assert "beta secret decision" not in rendered
    assert "raw_terminal_log" not in rendered
    assert "reader.py" not in rendered  # Evidence is summarized, not a long implementation transcript.


def test_drag_signals_and_human_friendly_rendering(tmp_path):
    _, service, _ = _service(tmp_path)
    signals = service.drag_signals(
        "alpha",
        {
            "proposes_reopen": True,
            "research_requested": True,
            "direction_exists": True,
            "outside_scope": True,
            "repeat_review_no_new_evidence": True,
            "work_cycles_without_progress": True,
            "asks_human_to_check": True,
            "tooling_can_resolve": True,
            "unresolved_decision": True,
        },
    )
    codes = {signal["code"] for signal in signals}
    assert {
        "REOPENING_ACCEPTED_DECISION", "UNNECESSARY_RESEARCH", "SCOPE_EXPANSION",
        "REPEATED_REVIEW_LOOP", "NO_MEANINGFUL_PROGRESS",
        "HUMAN_ESCALATION_NOT_REQUIRED", "GENUINE_HUMAN_DECISION",
    } <= codes

    snapshot = service.snapshot("alpha")
    normal = render_snapshot(snapshot)
    technical = json.dumps(snapshot)
    assert "task_id" not in normal
    assert "repository_evidence" in technical


def test_current_human_attention_uses_latest_governed_resolution(tmp_path):
    db, service, orchestration = _service(tmp_path)
    task = orchestration.create_task("alpha", "Historical research", "Research a bounded direction", "research_narrative", [], [], [], [], "test")
    orchestration.approve_task(task["task_id"], "founder")
    # The old request is genuine while no decision has been recorded.
    orchestration.create_handoff(
        "decision_delta", "alpha", "founder", {"human_decision": {"status": "pending"}}, "research packet", task["task_id"]
    )
    unresolved = service.snapshot("alpha")
    assert unresolved["current_state"]["task"]["title"] == "Historical research"
    assert unresolved["human_attention"][0]["kind"] == "founder_decision"

    # A later governed acceptance resolves—not deletes—the older request.
    orchestration.create_handoff(
        "decision_delta", "alpha", "implementation_executor", {"authority": "founder", "human_decision": {"decision": "accepted"}}, "founder decision", task["task_id"]
    )
    resolved = service.snapshot("alpha")
    assert resolved["current_state"]["task"] is None
    assert not resolved["human_attention"]
    assert resolved["historical_decisions"][0]["task"] == "Historical research"
    assert resolved["historical_decisions"][0]["resolution"] == "accepted"
    alpha_next = next(item for item in service.next_actions() if item["project"] == "Alpha")
    assert alpha_next["next_action"].startswith("No approved task")
    assert service.continuation("alpha")["task"] is None


def test_completed_accepted_and_cross_project_decisions_do_not_leak(tmp_path):
    db, service, orchestration = _service(tmp_path)
    alpha = orchestration.create_task("alpha", "Alpha accepted", "Done", "implementation_executor", [], [], [], [], "test")
    beta = orchestration.create_task("beta", "Beta pending", "Needs founder", "implementation_executor", [], [], [], [], "test")
    orchestration.approve_task(alpha["task_id"], "founder")
    orchestration.approve_task(beta["task_id"], "founder")
    orchestration.create_handoff(
        "decision_delta", "alpha", "implementation_executor", {"authority": "founder", "human_decision": {"decision": "human_accepted"}}, "acceptance", alpha["task_id"]
    )
    db._enqueue("UPDATE governed_tasks SET approval_state='completed', completed_at=CURRENT_TIMESTAMP WHERE task_id=?", (alpha["task_id"],)).result()
    orchestration.create_handoff(
        "decision_delta", "beta", "founder", {"human_decision": {"status": "pending"}}, "pending", beta["task_id"]
    )

    alpha_snapshot = service.snapshot("alpha")
    beta_snapshot = service.snapshot("beta")
    assert alpha_snapshot["current_state"]["task"] is None
    assert not alpha_snapshot["human_attention"]
    assert beta_snapshot["human_attention"][0]["kind"] == "founder_decision"
    assert "Beta pending" not in json.dumps(alpha_snapshot)


def test_cli_maintainer_commands(tmp_path, monkeypatch):
    db, _, _ = _service(tmp_path)
    # CLI constructs a default DB.  Exercise command registration and friendly
    # errors without pointing it at a real founder database.
    monkeypatch.setattr("vidurai.storage.database.MemoryDatabase", lambda: db)
    runner = CliRunner()
    result = runner.invoke(cli, ["task", "intake", "alpha", "Fix the reader UI."])
    assert result.exit_code == 0, result.output
    assert "Execution mode: LEAN" in result.output
    started = runner.invoke(cli, ["task", "intake", "alpha", "Start the bounded reader repair.", "--start", "--yes"])
    assert started.exit_code == 0, started.output
    assert "Task started as current governed work" in started.output
    assert MaintainerService(db).snapshot("alpha")["current_state"]["task"]["objective"] == "Start the bounded reader repair."


def test_untracked_repository_activity_is_not_accepted_truth(tmp_path):
    _, service, _ = _service(tmp_path)
    clean = service.snapshot("alpha")
    assert clean["health"] == "idle"
    (tmp_path / "alpha" / "README.md").write_text("untracked work\n")
    dirty = service.snapshot("alpha")
    assert dirty["health"] == "untracked_work"
    assert dirty["accepted_project_truth"]["accepted_completed_work"] == ["Reader baseline accepted"]
    assert "evidence only" in render_snapshot(dirty)


def test_reconcile_preview_is_read_only_and_confirmation_records_baseline(tmp_path):
    db, service, _ = _service(tmp_path)
    (tmp_path / "alpha" / "README.md").write_text("working evidence\n")
    preview = service.reconcile("alpha")
    with db.get_connection_for_reading() as conn:
        before = conn.execute("SELECT COUNT(*) FROM work_evidence_links WHERE source_type='repository_working_baseline'").fetchone()[0]
    assert preview["status"] == "preview"
    assert preview["accepted_truth_changed"] is False
    assert before == 0
    recorded = service.reconcile("alpha", confirm=True)
    assert recorded["status"] == "recorded"
    snapshot = service.snapshot("alpha")
    assert snapshot["repository_evidence"]["working_baseline"]
    assert snapshot["accepted_project_truth"]["accepted_completed_work"] == ["Reader baseline accepted"]


def test_task_preview_then_activation_is_explicit_and_visible_everywhere(tmp_path):
    _, service, _ = _service(tmp_path)
    goal = "Complete the bounded reader repair."
    preview = service.task_intake("alpha", goal)
    assert service.snapshot("alpha")["current_state"]["task"] is None
    started = service.start_task("alpha", goal)
    assert started["agent_started"] is False
    assert started["task"]["objective"] == goal
    snapshot = service.snapshot("alpha")
    assert snapshot["health"] == "working"
    assert snapshot["current_state"]["task"]["title"] == goal
    assert any(item["project"] == "Alpha" and item["health"] == "working" for item in service.next_actions())
    assert service.continuation("alpha")["task"]["goal"] == goal
    assert preview["recommended_execution_mode"] == "LEAN"


def test_project_level_terminal_decision_makes_old_task_history_not_attention(tmp_path):
    _, service, orchestration = _service(tmp_path)
    task = orchestration.create_task("alpha", "LIVE-01 — Historical", "Old task", "implementation_executor", [], [], [], [], "test")
    orchestration.approve_task(task["task_id"], "founder")
    orchestration.create_handoff("decision_delta", "alpha", "founder", {"human_decision": {"status": "pending"}}, "old request", task["task_id"])
    orchestration.create_handoff("decision_delta", "alpha", "senior_engineering_reviewer", {"accepted": {"LIVE-01": {"implementation_commit": "evidence"}}}, "later acceptance")
    snapshot = service.snapshot("alpha")
    assert snapshot["current_state"]["task"] is None
    assert not snapshot["human_attention"]
    assert snapshot["historical_decisions"][0]["task"] == "LIVE-01 — Historical"


def test_repository_identity_resolution_uses_unique_remote_not_directory_name(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "identity.db")
    contracts = ContractService(db)
    checkout_root = tmp_path / "checkouts"
    checkout_root.mkdir()
    canonical = checkout_root / "unrelated-folder"
    _git_repository(canonical)
    subprocess.run(["git", "-C", str(canonical), "remote", "add", "origin", "git@github.com:Swarajya-Technology/Swarajya.git"], check=True)
    _project_contract(contracts, "swarajya", None)
    service = MaintainerService(db, checkout_root=checkout_root)
    assert service.resolve_repository_identity("swarajya")["status"] == "proven"
    assert service.record_repository_identity("swarajya")["status"] == "recorded"
    assert service.snapshot("swarajya")["identity"]["repository"] == str(canonical)


def test_ambiguous_repository_identity_refuses_to_guess(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "ambiguous.db")
    contracts = ContractService(db)
    checkout_root = tmp_path / "checkouts"
    checkout_root.mkdir()
    for name in ("one", "two"):
        repository = checkout_root / name
        _git_repository(repository)
        subprocess.run(["git", "-C", str(repository), "remote", "add", "origin", "https://github.com/example/swarajya.git"], check=True)
    _project_contract(contracts, "swarajya", None)
    service = MaintainerService(db, checkout_root=checkout_root)
    resolution = service.resolve_repository_identity("swarajya")
    assert resolution["status"] == "blocked"
    assert len(resolution["candidates"]) == 2
