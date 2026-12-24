import json
import os
import re
import stat
import subprocess
from pathlib import Path

from click.testing import CliRunner
from fastapi.testclient import TestClient

from vidurai.daemon.capsules.contract_service import ContractService
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.daemon.human_control import HumanControlService, render_human_control_page
from vidurai.daemon.human_control_ui import render_human_control_page_v3
from vidurai.launcher import MARKER, install_user_launcher
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.human_control_server import FounderControlSession, create_app
from vidurai.cli import cli
from vidurai.storage.database import MemoryDatabase


def _git_repository(path):
    path.mkdir()
    subprocess.run(["git", "init", "-q", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.email", "test@example.invalid"], check=True)
    subprocess.run(["git", "-C", str(path), "config", "user.name", "Test"], check=True)
    (path / "README.md").write_text("evidence\n")
    subprocess.run(["git", "-C", str(path), "add", "README.md"], check=True)
    subprocess.run(["git", "-C", str(path), "commit", "-qm", "initial"], check=True)


def _project(contracts, scope, repository):
    contract = contracts.create_contract(
        ContractType.PROJECT, scope.title(), scope,
        {"project_identity": scope, "display_name": scope.title(), "canonical_repository": str(repository), "mission": scope + " mission", "frozen_decisions": ["Keep " + scope + " direction"]},
        "test",
    )
    assert contracts.activate_contract(contract.contract_id)


def _control(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "control.db")
    contracts = ContractService(db)
    for scope in ("alpha", "beta"):
        repository = tmp_path / scope
        _git_repository(repository)
        _project(contracts, scope, repository)
    OrchestrationService(db).promote_state("alpha", {"current_phase": "Accepted direction"}, "founder", "founder")
    return db, HumanControlService(db, preferences_path=tmp_path / "preferences.json")


def _task_count(db):
    with db.get_connection_for_reading() as conn:
        return conn.execute("SELECT COUNT(*) FROM governed_tasks").fetchone()[0]


def _vedarth_control(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "vedarth.db")
    root = tmp_path / "vedarth"
    _git_repository(root)
    contracts = ContractService(db)
    contract = contracts.create_contract(
        ContractType.PROJECT, "Vedarth", "ritavaani",
        {"project_identity": "ritavaani", "display_name": "Vedarth", "canonical_repository": str(root), "mission": "Vedarth mission", "frozen_decisions": ["Preserve accepted direction", "Canonical/source text must not be creatively rewritten", "Project Isolation: do not mix repositories", "Preserve Vedic accents and Awadhi orthography"]}, "test",
    )
    assert contracts.activate_contract(contract.contract_id)
    return db, HumanControlService(db, preferences_path=tmp_path / "preferences.json")


def test_information_and_preview_actions_cannot_start_work(tmp_path):
    db, control = _control(tmp_path)
    before = _task_count(db)
    control.dashboard()
    control.project_detail("alpha")
    preview = control.task_preview("alpha", "Fix the reader UI and restore the existing language option.")
    confirmation = control.start_confirmation("alpha", "Fix the reader UI and restore the existing language option.")
    assert preview["can_start"] is True
    assert confirmation["confirmation_required"] is True
    assert _task_count(db) == before
    assert not control.start_work("alpha", "Fix the reader UI and restore the existing language option.", "lean", {}, confirmed=False)["started"]
    assert _task_count(db) == before


def test_explicit_start_records_selection_but_never_launches_worker(tmp_path):
    _, control = _control(tmp_path)
    goal = "Repair the bounded reader screen."
    result = control.start_work("alpha", goal, "manual", {"implementation": "portable_handoff"}, confirmed=True)
    detail = control.project_detail("alpha")
    assert result["started"] is True
    assert result["worker_launched"] is False
    assert detail["current_work"]["task"] == goal
    assert detail["current_work"]["execution"]["execution_mode"] == "MANUAL"
    assert detail["where_are_we"]["accepted_truth"]["current_phase"] == "Accepted direction"


def test_no_provider_default_and_preferences_are_optional(tmp_path):
    _, control = _control(tmp_path)
    assert control.preferences()["preferred_implementation_worker"] is None
    saved = control.save_preferences({"default_execution_mode": "manual", "preferred_implementation_worker": ""})
    assert saved["default_execution_mode"] == "manual"
    assert saved["preferred_implementation_worker"] is None
    assert control.task_preview("alpha", "Prepare context only.", "manual")["recommended_execution"] == "MANUAL"


def test_portable_profiles_share_one_provider_neutral_canonical_context(tmp_path):
    db, control = _control(tmp_path)
    contexts = [control.portable_handoff("alpha", profile) for profile in ("general_chat_research", "coding_implementation", "review_verification")]
    assert all(context["provider_neutral"] for context in contexts)
    assert contexts[0]["canonical_context"] == contexts[1]["canonical_context"] == contexts[2]["canonical_context"]
    assert "provider-neutral" in control.portable_markdown("alpha", "coding_implementation")
    assert "state_id" not in json.dumps(contexts[0]["canonical_context"])
    assert "content_hash" not in json.dumps(contexts[0]["canonical_context"])


def test_handoff_and_provider_switch_do_not_change_project_truth(tmp_path):
    db, control = _control(tmp_path)
    control.start_work("alpha", "A bounded task.", "lean", {"implementation": "portable_handoff"}, confirmed=True)
    with db.get_connection_for_reading() as conn:
        before = conn.execute("SELECT content_hash FROM project_current_states WHERE project_scope='alpha'").fetchone()[0]
    handoff = control.prepare_handoff("alpha")
    switched = control.start_work("alpha", "A bounded task.", "guarded", {"implementation": "external-manual", "review": "portable_handoff"}, confirmed=True)
    with db.get_connection_for_reading() as conn:
        after = conn.execute("SELECT content_hash FROM project_current_states WHERE project_scope='alpha'").fetchone()[0]
    assert handoff["worker_launched"] is False
    assert switched["worker_launched"] is False
    assert before == after
    assert control.project_detail("alpha")["current_work"]["execution"]["execution_mode"] == "GUARDED"


def test_imported_claim_and_drag_are_human_controlled_and_isolated(tmp_path):
    _, control = _control(tmp_path)
    control.start_work("alpha", "Alpha only task.", "lean", {}, confirmed=True)
    imported = control.import_external_claim("alpha", "An external worker says it is done.", "test output")
    assert imported["accepted"] is False
    alpha = control.project_detail("alpha")
    beta = control.project_detail("beta")
    assert "Alpha only task." not in json.dumps(beta)
    assert not alpha["warnings"]  # No DRAG action is automatically taken.


def test_needs_you_only_shows_real_founder_attention(tmp_path):
    db, control = _control(tmp_path)
    orch = OrchestrationService(db)
    task = orch.create_task("alpha", "Decision needed", "Choose", "research_narrative", [], [], [], [], "test")
    orch.approve_task(task["task_id"], "founder")
    orch.create_handoff("decision_delta", "alpha", "founder", {"human_decision": {"status": "pending"}}, "test", task["task_id"])
    needs = control.needs_you()
    assert len(needs) == 1
    assert needs[0]["project"] == "Alpha"


def test_normal_page_hides_plumbing_and_loopback_app_protects_posts(tmp_path):
    db, control = _control(tmp_path)
    token_path = tmp_path / "founder-control.token"
    session = FounderControlSession(token_path)
    app = create_app(session=session, control_service=control)
    assert not app.user_middleware
    page = render_human_control_page("nonce")
    assert "Projects" in page and "Context / handoff" in page
    assert "task_id" not in page and "MCP" not in page and "session UUID" not in page
    client = TestClient(app)
    home = client.get("/")
    nonce = re.search(r"founder-csrf' content='([^']+)'", home.text).group(1)
    denied = client.post("/api/maintainer/start", json={"project": "alpha", "goal": "No start", "confirmed": True})
    assert denied.status_code == 403
    cancelled = client.post("/api/maintainer/start", headers={"X-Founder-CSRF": nonce, "Origin": "http://127.0.0.1:7788"}, json={"project": "alpha", "goal": "No start", "mode": "lean", "confirmed": False})
    assert cancelled.status_code == 200
    assert cancelled.json()["cancelled"] is True
    assert _task_count(db) == 0
    assert stat.S_IMODE(os.stat(token_path).st_mode) == 0o600
    assert "access-control-allow-origin" not in home.headers


def test_prepared_handoff_is_a_csrf_protected_explicit_action(tmp_path):
    _, control = _control(tmp_path)
    control.start_work("alpha", "A bounded task.", "lean", {}, confirmed=True)
    session = FounderControlSession(tmp_path / "founder-control.token")
    client = TestClient(create_app(session=session, control_service=control))
    home = client.get("/")
    nonce = re.search(r"founder-csrf' content='([^']+)'", home.text).group(1)
    assert client.get("/api/maintainer/handoff?project=alpha").status_code == 405
    response = client.post("/api/maintainer/handoff", headers={"X-Founder-CSRF": nonce, "Origin": "http://127.0.0.1:7788"}, json={"project": "alpha", "profile": "coding_implementation", "destination": "manual"})
    assert response.status_code == 200
    assert response.json()["worker_launched"] is False
    assert any(item["kind"] == "HANDOFF" for item in control.activity("alpha"))


def test_later_governed_task_suppresses_stale_no_task_prose_and_is_prominent(tmp_path):
    db, control = _control(tmp_path)
    OrchestrationService(db).promote_state(
        "alpha", {"current_phase": "Accepted direction", "historical_note": "No explicit founder-approved current development task exists."}, "old snapshot", "founder"
    )
    control.start_work("alpha", "Reader UI and language restoration", "lean", {}, confirmed=True)
    detail = control.project_detail("alpha")
    coding = control.portable_markdown("alpha", "coding_implementation")
    research = control.portable_markdown("alpha", "general_chat_research")
    review = control.portable_markdown("alpha", "review_verification")
    assert detail["current_work"]["task"] == "Reader UI and language restoration"
    assert "No explicit founder-approved" not in json.dumps(detail["where_are_we"])
    assert "No explicit founder-approved" not in coding + research + review
    assert "Implement only the exact approved task" in coding
    assert "Do not begin or continue implementation" in research
    assert "Nothing is ready for implementation review" in review


def test_task_specific_repository_context_marks_unrelated_dirty_work(tmp_path):
    _, control = _control(tmp_path)
    control.start_work("alpha", "Reader UI and Punjabi Hindi English language restoration", "lean", {}, confirmed=True)
    root = tmp_path / "alpha"
    (root / "ReaderScreen.kt").write_text("reader\n")
    (root / "audio_share.py").write_text("unrelated\n")
    (root / "KirtanPlayerManager.kt").write_text("unrelated player\n")
    (root / "IKHALSA_AUDIO_REPORT.md").write_text("unrelated report\n")
    (root / "mystery.txt").write_text("inspect\n")
    package = control.portable_handoff("alpha", "coding_implementation")["derived_context"]
    repository = package["repository"]
    assert "ReaderScreen.kt" in repository["task_relevant"]
    assert "audio_share.py" in repository["unrelated_existing_work"]
    assert "KirtanPlayerManager.kt" in repository["unrelated_existing_work"]
    assert "IKHALSA_AUDIO_REPORT.md" in repository["unrelated_existing_work"]
    assert "mystery.txt" in repository["unknown"]
    assert "Unrelated existing work — preserve / do not touch" in control.portable_markdown("alpha", "coding_implementation")


def test_discovery_deduplicates_worktrees_and_onboarding_stays_explicit(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "discovery.db")
    root = tmp_path / "repos"
    root.mkdir()
    primary = root / "primary"
    _git_repository(primary)
    worktree = root / "linked"
    subprocess.run(["git", "-C", str(primary), "worktree", "add", "-q", "-b", "linked", str(worktree)], check=True)
    control = HumanControlService(db, preferences_path=tmp_path / "preferences.json")
    found = control.discover_projects([str(root)])
    assert {item["classification"] for item in found["projects"]} >= {"DISCOVERED", "WORKTREE / DUPLICATE"}
    before = len(control.maintainer.projects())
    preview = control.onboarding_preview(str(primary))
    assert preview["status"] == "PROPOSED"
    assert len(control.maintainer.projects()) == before
    assert control.confirm_onboarding(str(primary), "primary", "Primary", confirmed=False)["cancelled"]
    assert len(control.maintainer.projects()) == before


def test_reconcile_preview_is_read_only_and_confirmation_is_not_acceptance(tmp_path):
    db, control = _control(tmp_path)
    (tmp_path / "alpha" / "README.md").write_text("changed\n")
    before = control.project_detail("alpha")["where_are_we"]["accepted_truth"]
    preview = control.maintainer.reconcile("alpha", confirm=False)
    assert preview["status"] == "preview"
    assert control.project_detail("alpha")["where_are_we"]["accepted_truth"] == before
    confirmed = control.maintainer.reconcile("alpha", confirm=True)
    assert confirmed["confirmed"] is True
    assert confirmed["accepted_truth_changed"] is False


def test_human_page_keeps_raw_json_in_advanced_evidence_only(tmp_path):
    page = render_human_control_page("nonce")
    assert "Advanced / Evidence / JSON" in page
    assert page.index("Advanced / Evidence / JSON") < page.index("JSON.stringify(d.advanced_evidence")
    assert "Current task" in page and "Start a different task" in page
    assert "No worker launched" in page and "Activate task" in page


def test_current_task_execution_is_dedicated_and_copy_only_ui_is_lean(tmp_path):
    _, control = _control(tmp_path)
    goal = "Fix a typo in a non-sacred UI label without changing any behavior."
    control.start_work("alpha", goal, "lean", {}, confirmed=True)
    configuration = control.execution_configuration("alpha")
    assert configuration["task"] == goal
    assert configuration["recommendation"]["recommended_execution"] == "LEAN"
    assert configuration["recommendation"]["research_needed"] is False
    assert configuration["recommendation"]["review_needed"] is False
    page = render_human_control_page_v3("nonce")
    assert "Configure execution" in page
    assert "Preview execution" in page
    assert "Prepare external handoff" in page
    assert "Launch connected worker" not in page


def test_claim_is_visible_unaccepted_and_reconciliation_is_working_evidence(tmp_path):
    _, control = _control(tmp_path)
    control.start_work("alpha", "A bounded current task.", "lean", {}, confirmed=True)
    claim = control.import_external_claim("alpha", "Worker completed a check.", source="External provider")
    assert claim["status"] == "UNACCEPTED"
    detail = control.project_detail("alpha")
    assert detail["ai_claims"][0]["status"] == "UNACCEPTED"
    before = detail["where_are_we"]["accepted_truth"]
    result = control.confirm_reconciliation("alpha", confirmed=True)
    assert result["accepted_truth_changed"] is False
    assert control.project_detail("alpha")["where_are_we"]["accepted_truth"] == before
    assert any(item["kind"] == "RECONCILIATION" for item in control.activity("alpha"))


def test_context_is_self_contained_and_excludes_environment_directories(tmp_path):
    _, control = _control(tmp_path)
    control.start_work("alpha", "Reader UI language labels.", "lean", {}, confirmed=True)
    root = tmp_path / "alpha"
    (root / ".venv").mkdir()
    (root / ".venv" / "ReaderLabel.py").write_text("excluded\n")
    (root / "ReaderLabel.py").write_text("included\n")
    markdown = control.portable_markdown("alpha", "coding_implementation")
    assert "ReaderLabel.py" in markdown
    assert ".venv/ReaderLabel.py" not in markdown
    assert "## Do not reopen" in markdown
    assert "## Do not change" in markdown
    assert "## Not authorized" in markdown


def test_launcher_install_is_idempotent_and_uses_explicit_runtime(tmp_path):
    runtime = tmp_path / ".local" / "share" / "vidurai" / "runtime" / "bin" / "vidurai"
    runtime.parent.mkdir(parents=True)
    runtime.write_text("#!/bin/zsh\n")
    first = install_user_launcher(runtime, home=tmp_path)
    second = install_user_launcher(runtime, home=tmp_path)
    launcher = Path(first["launcher"])
    assert launcher.read_text() == f'#!/bin/zsh\nexec "{runtime}" "$@"\n'
    profile = Path(second["profile"]).read_text()
    assert profile.count(MARKER) == 1


def test_runtime_identity_diagnostic_reports_the_loaded_cli_module():
    result = CliRunner().invoke(cli, ["runtime-identity"])
    assert result.exit_code == 0
    assert result.output.strip().endswith("vidurai/cli.py")


def test_display_aliases_resolve_before_task_persistence_and_no_orphan_namespace(tmp_path):
    db, control = _vedarth_control(tmp_path)
    orch = OrchestrationService(db)
    assert orch.resolve_scope("Vedarth") == "ritavaani"
    assert orch.resolve_scope("Ṛtavāṇī") == "ritavaani"
    task = control.create_draft_task("Vedarth", "VEDARTH-UX-08", "Prepare visual directions.", "research") ["task"]
    assert task["project_scope"] == "ritavaani"
    with db.get_connection_for_reading() as conn:
        assert conn.execute("SELECT COUNT(*) FROM governed_tasks WHERE project_scope='Vedarth'").fetchone()[0] == 0


def test_ui_task_flow_projects_execution_context_activity_and_claim_share_one_task(tmp_path):
    _, control = _vedarth_control(tmp_path)
    title = "VEDARTH-UX-08 — Visual Identity, Hierarchy and Engagement Correction"
    draft = control.create_draft_task("Vedarth", title, "Prepare 2–3 visual-direction proposals.", "research", ["Home"], ["Founder review"], ["No code"], ["No corpus changes"])["task"]
    assert control.approve_task("Ṛtavāṇī", draft["task_id"], confirmed=True)["approved"]
    before = control.project_detail("Vedarth")
    assert before["current_work"]["task"] == title
    activated = control.activate_task("Vedarth", draft["task_id"], "lean", {}, True, "activate-once")
    assert activated["worker_launched"] is False
    assert control.activate_task("ritavaani", draft["task_id"], "lean", {}, True, "activate-once")["already_active"]
    detail = control.project_detail("Vedarth")
    assert detail["current_work"]["task"] == title
    assert detail["current_work"]["status"] == "Active"
    execution = control.execution_configuration("Vedarth")
    assert execution["task"] == title
    assert control.default_profile("Vedarth") == "general_chat_research"
    context = control.portable_markdown("Vedarth", "general_chat_research")
    assert title in context and "Prepare 2–3 visual-direction proposals." in context
    control.import_external_claim("Vedarth", "Fixture evidence", source="Fixture", request_id="claim-once")
    control.import_external_claim("ritavaani", "Fixture evidence", source="Fixture", request_id="claim-once")
    assert len(control.external_claims("Vedarth")) == 1
    activity = control.activity("Vedarth")
    assert sum(item["summary"] == "Execution configured" for item in activity) == 1


def test_prepared_handoff_is_idempotent_per_explicit_request_id(tmp_path):
    _, control = _vedarth_control(tmp_path)
    task = control.create_draft_task("Vedarth", "Research", "Prepare directions.", "research")["task"]
    control.approve_task("Vedarth", task["task_id"], confirmed=True)
    control.prepare_handoff("Vedarth", "general_chat_research", request_id="handoff-once")
    control.prepare_handoff("ritavaani", "general_chat_research", request_id="handoff-once")
    assert sum(item["summary"] == "Portable handoff prepared" for item in control.activity("Vedarth")) == 1


def _activate_design_task(control):
    task = control.create_draft_task(
        "Vedarth",
        "VEDARTH-UX-08 — Visual Identity, Hierarchy and Engagement Correction",
        "Prepare 2–3 clearly differentiated visual-direction proposals for founder review.",
        "research",
        ["Cover Home and Granthas", "Keep Reader calm and image-free"],
        ["Present 2–3 alternatives", "Do not select the final direction"],
        ["UI/UX design-direction work only", "Do not modify sacred text"],
        ["Application code changes", "Implementation prompt creation"],
    )["task"]
    control.approve_task("Vedarth", task["task_id"], confirmed=True)
    control.activate_task("Vedarth", task["task_id"], "lean", {}, True, "design-activate")
    return task


def test_portable_context_keeps_title_and_objective_distinct_and_task_specific(tmp_path):
    _, control = _vedarth_control(tmp_path)
    task = _activate_design_task(control)
    research = control.portable_markdown("Vedarth", "general_chat_research")
    coding = control.portable_markdown("Vedarth", "coding_implementation")
    review = control.portable_markdown("Vedarth", "review_verification")
    for context in (research, coding, review):
        assert f"## Task\n{task['title']}" in context
        assert f"## Objective\n{task['objective']}" in context
        assert context.index("## Approved scope") < context.index("## Relevant accepted project facts")
        assert "Cover Home and Granthas" in context
        assert "Present 2–3 alternatives" in context
        assert "UI/UX design-direction work only" in context
        assert "Application code changes" in context
    assert "## Deliverable" in research
    assert "## Question" not in research
    assert "Clarify only an unresolved question" not in research
    assert "Canonical/source text must not be creatively rewritten" in research
    assert "Vedic accents" not in research
    exported = control.portable_handoff("Vedarth", "general_chat_research")["canonical_context"]["task"]
    assert exported["title"] == task["title"]
    assert exported["objective"] == task["objective"]
    assert exported["approved_scope"] == task["approved_scope"]


def test_question_driven_research_keeps_question_and_unresolved_sections(tmp_path):
    _, control = _vedarth_control(tmp_path)
    task = control.create_draft_task("Vedarth", "Source question", "Which authenticated source should be used for X?", "research")["task"]
    control.approve_task("Vedarth", task["task_id"], confirmed=True)
    markdown = control.portable_markdown("Vedarth", "general_chat_research")
    assert "## Question\nWhich authenticated source should be used for X?" in markdown
    assert "## Unresolved questions" in markdown
    assert "## Deliverable" not in markdown


def test_execution_mode_is_explicit_and_independent_from_handoff_destination(tmp_path):
    _, control = _vedarth_control(tmp_path)
    task = control.create_draft_task("Vedarth", "Mode test", "Prepare research", "research")["task"]
    control.approve_task("Vedarth", task["task_id"], confirmed=True)
    assert control.execution_configuration("Vedarth")["selected_execution_mode"] == "AUTO"
    control.prepare_handoff("Vedarth", "general_chat_research", destination="manual")
    assert control.execution_configuration("Vedarth")["selected_execution_mode"] == "AUTO"
    control.activate_task("Vedarth", task["task_id"], "lean", {}, True, "mode-lean")
    control.prepare_handoff("Vedarth", "general_chat_research", destination="chatgpt")
    assert control.execution_configuration("Vedarth")["selected_execution_mode"] == "LEAN"


def test_normal_status_is_human_readable_and_ui_keeps_theme_persistence(tmp_path):
    _, control = _vedarth_control(tmp_path)
    task = control.create_draft_task("Vedarth", "Status test", "Prepare a brief", "research")["task"]
    control.approve_task("Vedarth", task["task_id"], confirmed=True)
    assert control.project_detail("Vedarth")["current_work"]["status"] == "Approved — not started"
    assert control.execution_configuration("Vedarth")["status"] == "Approved — not started"
    page = render_human_control_page_v3("nonce")
    assert "approved_not_started" not in page
    assert "selected_execution_mode" in page
    assert "localStorage.setItem('vidurai-theme'" in page
    assert "body.dataset.theme" in page


def test_ui_contains_task_flow_dark_theme_and_no_hardcoded_project_fallback():
    page = render_human_control_page_v3("nonce")
    for phrase in ("Create governed task", "Create draft", "Approve", "Activate task", "dark", "system", "localStorage", "Configure execution"):
        assert phrase in page
    assert "iKhalsa" not in page


def test_orphan_alias_task_is_cancelled_but_preserved_from_canonical_task_namespace(tmp_path):
    db, control = _vedarth_control(tmp_path)
    orch = OrchestrationService(db)
    canonical = control.create_draft_task("Vedarth", "Canonical", "Research", "research")["task"]
    orch.approve_task(canonical["task_id"], "founder")
    orphan = orch.create_task("Vedarth", "Orphan", "Wrong namespace", "research", [], [], [], [], "accidental alias")
    # Simulate the historical pre-fix direct persistence that bypassed scope resolution.
    db._enqueue("UPDATE governed_tasks SET project_scope='Vedarth' WHERE task_id=?", (orphan["task_id"],)).result()
    orch.approve_task(orphan["task_id"], "founder")
    repaired = orch.cancel_orphan_task(orphan["task_id"], "ritavaani", canonical["task_id"], "founder")
    assert repaired["approval_state"] == "cancelled"
    assert "orphaned display-alias task" in repaired["source_provenance"]
    assert control.project_detail("Vedarth")["current_work"]["task"] == "Canonical"


def test_csrf_ui_api_draft_approve_activate_flow_keeps_selected_alias(tmp_path):
    _, control = _vedarth_control(tmp_path)
    session = FounderControlSession(tmp_path / "founder-control.token")
    client = TestClient(create_app(session=session, control_service=control))
    home = client.get("/")
    nonce = re.search(r"founder-csrf' content='([^']+)'", home.text).group(1)
    headers = {"X-Founder-CSRF": nonce, "Origin": "http://127.0.0.1:7788"}
    draft = client.post("/api/maintainer/tasks", headers=headers, json={"project": "Vedarth", "title": "UI-only fixture", "objective": "Research fixture", "requested_role": "research"})
    assert draft.status_code == 200
    task = draft.json()["task"]
    approved = client.post("/api/maintainer/tasks/approve", headers=headers, json={"project": "Vedarth", "task_id": task["task_id"], "confirmed": True})
    assert approved.json()["status"] == "APPROVED — NOT STARTED"
    active = client.post("/api/maintainer/tasks/activate", headers=headers, json={"project": "Vedarth", "task_id": task["task_id"], "mode": "lean", "confirmed": True, "request_id": "ui-activate"})
    assert active.status_code == 200 and active.json()["task_title"] == "UI-only fixture"
    detail = client.get("/api/maintainer/project?project=Vedarth").json()
    assert detail["project"] == "Vedarth"
    assert detail["current_work"]["task"] == "UI-only fixture"
    context = client.get("/api/maintainer/context?project=Vedarth").json()
    assert context["profile"] == "general_chat_research"


def test_onboarding_confirm_creates_only_the_fixture_project_and_preview_stays_read_only(tmp_path):
    db = MemoryDatabase(db_path=tmp_path / "onboarding.db")
    root = tmp_path / "fixture"
    _git_repository(root)
    control = HumanControlService(db, preferences_path=tmp_path / "preferences.json")
    assert not control.maintainer.projects()
    control.onboarding_preview(str(root))
    assert not control.maintainer.projects()
    result = control.confirm_onboarding(str(root), "fixture", "Fixture", confirmed=True)
    assert result["onboarded"] is True
    assert [item["identity"]["scope"] for item in control.maintainer.projects()] == ["fixture"]
