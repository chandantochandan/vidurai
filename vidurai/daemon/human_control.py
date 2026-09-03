"""Provider-neutral, founder-operated Personal Maintainer controls.

This module deliberately does not launch workers.  It owns the small local
control surface around the existing Maintainer projections: preview, explicit
task activation, portable handoffs, and evidence-only records of a human's
execution/provider choices.
"""
from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

from vidurai.config import VIDURAI_HOME
from vidurai.core.maintainer import EXECUTION_MODES, MaintainerService
from vidurai.storage.database import MemoryDatabase


HUMAN_EXECUTION_MODES = ("auto", "lean", "guarded", "strict", "manual")
CONTEXT_PROFILES = ("general_chat_research", "coding_implementation", "review_verification")


class HumanControlService:
    """Human-facing controls that preserve provider-neutral project truth."""

    def __init__(self, db: MemoryDatabase, preferences_path: Optional[Path] = None) -> None:
        self.db = db
        self.maintainer = MaintainerService(db)
        self.preferences_path = preferences_path or (VIDURAI_HOME / "maintainer_preferences.json")

    # Preferences are local founder convenience only; they are not project truth.
    def preferences(self) -> Dict[str, Any]:
        defaults = {
            "default_execution_mode": "auto",
            "preferred_implementation_worker": None,
            "preferred_research_worker": None,
            "preferred_reviewer": None,
        }
        try:
            saved = json.loads(self.preferences_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            saved = {}
        return {**defaults, **{key: saved.get(key) for key in defaults if key in saved}}

    def save_preferences(self, values: Dict[str, Any]) -> Dict[str, Any]:
        merged = self.preferences()
        mode = str(values.get("default_execution_mode", merged["default_execution_mode"])).lower()
        if mode not in HUMAN_EXECUTION_MODES:
            raise ValueError("Unsupported default execution mode.")
        merged["default_execution_mode"] = mode
        for key in ("preferred_implementation_worker", "preferred_research_worker", "preferred_reviewer"):
            if key in values:
                value = values[key]
                merged[key] = value.strip() if isinstance(value, str) and value.strip() else None
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        self.preferences_path.write_text(json.dumps(merged, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        return merged

    def workers(self) -> List[Dict[str, Any]]:
        """Only claim a connection when Vidurai actually has one configured.

        This build has no provider launcher.  Portable and manual choices are
        first-class, rather than pretending that a named external provider is
        connected.
        """
        return [
            {
                "id": "portable_handoff",
                "label": "Portable handoff",
                "availability": "PORTABLE HANDOFF",
                "capabilities": ["research", "implementation", "review"],
                "description": "Copy, download, or carry the canonical context to any worker.",
            },
            {
                "id": "external_manual",
                "label": "External / manual",
                "availability": "UNAVAILABLE FOR DIRECT LAUNCH",
                "capabilities": ["research", "implementation", "review"],
                "description": "The founder performs work or chooses an external worker; Vidurai does not launch it.",
            },
        ]

    @staticmethod
    def _public_repository(evidence: Dict[str, Any]) -> Dict[str, Any]:
        return {
            key: evidence.get(key)
            for key in ("repository", "branch", "head", "clean", "changed_files", "changed_file_count", "commits_since_baseline", "activity_detected", "note")
        }

    @staticmethod
    def _public_accepted_truth(state: Dict[str, Any]) -> Dict[str, Any]:
        """Strip record/provenance plumbing from founder and portable views."""
        internal = {"state_id", "project_scope", "state_version", "content_hash", "provenance", "confirmed_by", "created_at", "activated_at"}
        return {key: value for key, value in state.items() if key not in internal}

    def canonical_context(self, project: str) -> Dict[str, Any]:
        """Build one provider-neutral continuation payload from governed truth."""
        snapshot = self.maintainer.snapshot(project)
        continuation = self.maintainer.continuation(project)
        current = snapshot["current_state"]
        return {
            "project": snapshot["identity"]["name"],
            "task": continuation["task"],
            "accepted_direction": self._public_accepted_truth(continuation["accepted_direction"]),
            "current_state": {"phase": current.get("phase"), "task_status": current.get("task_status")},
            "repository_evidence": self._public_repository(snapshot["repository_evidence"]),
            "work_completed": continuation["work_completed"],
            "remaining_work": continuation["remaining_work"],
            "blockers": continuation["known_blockers"],
            "no_drift_rules": continuation.get("no_drift_rules", continuation.get("do_not_reopen", [])),
            "next_action": continuation["next_action"],
            "execution_constraints": {"available_modes": list(HUMAN_EXECUTION_MODES), "provider_neutral": True},
        }

    def dashboard(self) -> Dict[str, Any]:
        projects = []
        for snapshot in self.maintainer.projects():
            current = snapshot["current_state"]
            projects.append({
                "name": snapshot["identity"]["name"],
                "scope": snapshot["identity"]["scope"],
                "status": snapshot["health"].replace("_", " ").upper(),
                "current_task": current["task"]["title"] if current["task"] else None,
                "repository_work_exists": bool(snapshot["repository_evidence"].get("activity_detected")),
                "needs_you": [item["summary"] for item in snapshot["human_attention"]],
                "next_action": snapshot["next_action"],
            })
        return {"projects": projects, "needs_you": self.needs_you(), "workers": self.workers()}

    def project_detail(self, project: str) -> Dict[str, Any]:
        snapshot = self.maintainer.snapshot(project)
        current = snapshot["current_state"]
        task = current["task"]
        return {
            "project": snapshot["identity"]["name"],
            "where_are_we": {"accepted_truth": self._public_accepted_truth(snapshot["accepted_project_truth"]), "phase": current["phase"]},
            "current_work": {"task": task["title"] if task else None, "status": current["task_status"].replace("_", " "), "execution": self.execution_selection(snapshot["identity"]["scope"], task["task_id"] if task else None)},
            "what_changed": {"repository_evidence": self._public_repository(snapshot["repository_evidence"]), "recent_accepted_work": current["recent_accepted_work"], "untracked_work": bool(snapshot["repository_evidence"].get("activity_detected"))},
            "what_needs_me": [item["summary"] for item in snapshot["human_attention"]],
            "must_not_drift": snapshot["no_drift"],
            "next": snapshot["next_action"],
            "ai_claims": snapshot["ai_claims"],
            "warnings": snapshot["drag_signals"],
        }

    def needs_you(self) -> List[Dict[str, str]]:
        items: List[Dict[str, str]] = []
        for snapshot in self.maintainer.projects():
            for attention in snapshot["human_attention"]:
                items.append({"project": snapshot["identity"]["name"], "kind": attention["kind"], "summary": attention["summary"]})
        return items

    def task_preview(self, project: str, goal: str, mode: str = "auto") -> Dict[str, Any]:
        """Pure preview: it must not create a task, session, or worker."""
        normalized_mode = mode.lower()
        if normalized_mode not in HUMAN_EXECUTION_MODES:
            raise ValueError("Unsupported execution mode.")
        # MANUAL is a delivery choice.  Its risk/gate recommendation still
        # derives from the project contract rather than from a fictitious
        # manual-specific orchestration mode.
        intake = self.maintainer.task_intake(project, goal, "auto" if normalized_mode == "manual" else normalized_mode)
        return {
            "task_understood": intake["understood_goal"],
            "existing_direction_found": bool(intake["relevant_context"]["accepted_decisions"]),
            "research_needed": intake["research_required"],
            "review_needed": intake["independent_review_required"],
            "recommended_execution": "MANUAL" if normalized_mode == "manual" else intake["recommended_execution_mode"],
            "human_decision_required_now": intake["human_decision_required_now"],
            "disposition": intake["disposition"],
            "warnings": intake["drag_signals"],
            "can_start": not intake["human_decision_required_now"],
        }

    def start_confirmation(self, project: str, goal: str, mode: str = "auto", providers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Render confirmation data only; cancelling this result has no side effect."""
        preview = self.task_preview(project, goal, mode)
        return {"confirmation_required": True, "preview": preview, "mode": mode.upper(), "providers": providers or {}, "workers": self.workers(), "will_launch_worker": False}

    def _record_execution_selection(self, scope: str, task_id: str, mode: str, providers: Dict[str, str]) -> Dict[str, Any]:
        content = {"execution_mode": mode.upper(), "providers": providers, "provider_neutral": True}
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'execution_selection', ?, ?, 0, 'linked', 'founder human-control selection')""",
            (str(uuid.uuid4()), scope, task_id, mode.lower(), json.dumps(content, sort_keys=True)),
        ).result()
        return content

    def execution_selection(self, scope: str, task_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not task_id:
            return None
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                """SELECT metadata FROM work_evidence_links WHERE project_scope=? AND task_id=?
                   AND source_type='execution_selection' AND status='linked'
                   ORDER BY observed_at DESC, rowid DESC LIMIT 1""",
                (scope, task_id),
            ).fetchone()
        return json.loads(row["metadata"]) if row else None

    def start_work(self, project: str, goal: str, mode: str, providers: Optional[Dict[str, str]], confirmed: bool) -> Dict[str, Any]:
        """The only task-activation mutation.  It never launches a worker."""
        if not confirmed:
            return {"started": False, "cancelled": True, "worker_launched": False}
        normalized_mode = mode.lower()
        if normalized_mode not in HUMAN_EXECUTION_MODES:
            raise ValueError("Unsupported execution mode.")
        effective_mode = "lean" if normalized_mode == "manual" else normalized_mode
        snapshot = self.maintainer.snapshot(project)
        current = snapshot["current_state"]["task"]
        if current and current["objective"] == goal:
            task = current
        else:
            task = self.maintainer.start_task(project, goal, effective_mode)["task"]
        selection = self._record_execution_selection(snapshot["identity"]["scope"], task["task_id"], normalized_mode, providers or {})
        return {"started": True, "task_title": task["title"], "execution": selection, "worker_launched": False}

    def portable_handoff(self, project: str, profile: str) -> Dict[str, Any]:
        if profile not in CONTEXT_PROFILES:
            raise ValueError("Unsupported portable-context profile.")
        return {"profile": profile, "canonical_context": self.canonical_context(project), "provider_neutral": True}

    def portable_markdown(self, project: str, profile: str) -> str:
        package = self.portable_handoff(project, profile)
        context = package["canonical_context"]
        title = profile.replace("_", " ").title()
        lines = [f"# Vidurai portable {title} context", "", "This package is provider-neutral. Claims and repository evidence are not founder acceptance.", "", "## Project", context["project"]]
        if context["task"]:
            lines.extend(["", "## Task", context["task"]["goal"], "", "## Status", context["task"]["status"].replace("_", " ")])
        lines.extend(["", "## Accepted direction", json.dumps(context["accepted_direction"], ensure_ascii=False, indent=2), "", "## Repository evidence", json.dumps(context["repository_evidence"], ensure_ascii=False, indent=2), "", "## Work completed"])
        lines.extend(f"- {item['summary']}" if isinstance(item, dict) else f"- {item}" for item in context["work_completed"]) if context["work_completed"] else lines.append("- No task-specific progress is recorded.")
        lines.extend(["", "## Remaining work"])
        if context["remaining_work"]:
            lines.extend(f"- {item}" for item in context["remaining_work"])
        else:
            lines.append("- None recorded.")
        lines.extend(["", "## Do not reopen"])
        if context["no_drift_rules"]:
            lines.extend(f"- {item}" for item in context["no_drift_rules"])
        else:
            lines.append("- No project-specific rule recorded.")
        lines.extend(["", "## Next action", context["next_action"]])
        return "\n".join(lines) + "\n"

    def prepare_handoff(self, project: str, profile: str = "coding_implementation") -> Dict[str, Any]:
        """Prepare, but do not dispatch, a current provider-neutral handoff."""
        return {"prepared": True, "worker_launched": False, "package": self.portable_handoff(project, profile), "choices": self.workers()}

    def import_external_claim(self, project: str, result: str, evidence: str = "", notes: str = "") -> Dict[str, Any]:
        """Keep imported AI output as evidence/claim, never accepted project truth."""
        snapshot = self.maintainer.snapshot(project)
        task = snapshot["current_state"]["task"]
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'external_ai_claim', ?, ?, 0, 'linked', 'human imported external result')""",
            (str(uuid.uuid4()), snapshot["identity"]["scope"], task["task_id"] if task else None, str(uuid.uuid4()), json.dumps({"result": result, "evidence": evidence, "notes": notes}, sort_keys=True)),
        ).result()
        return {"imported": True, "accepted": False, "message": "Imported output is recorded as a claim/evidence reference only."}

    def control_task(self, project: str, action: str, confirmed: bool) -> Dict[str, Any]:
        """Record a founder pause/stop choice without changing accepted truth."""
        if action not in {"pause", "stop"}:
            raise ValueError("Unsupported task-control action.")
        if not confirmed:
            return {"recorded": False, "cancelled": True}
        snapshot = self.maintainer.snapshot(project)
        task = snapshot["current_state"]["task"]
        if not task:
            raise ValueError("No current governed task can be controlled.")
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'task_control', ?, ?, 0, 'linked', 'founder human-control action')""",
            (str(uuid.uuid4()), snapshot["identity"]["scope"], task["task_id"], action, json.dumps({"action": action, "provider_worker_stopped": False}, sort_keys=True)),
        ).result()
        return {"recorded": True, "action": action, "worker_stopped": False, "message": "Founder control was recorded. No provider was launched or stopped by Vidurai."}


def render_human_control_page(csrf_nonce: str = "") -> str:
    """Small dependency-free local UI; normal views contain no internal IDs."""
    return """<!doctype html><html><head><meta charset='utf-8'><meta name='founder-csrf' content='__FOUNDER_CSRF__'><title>Vidurai — Personal Maintainer</title>
<style>body{font:16px system-ui;margin:0;background:#f7f7f5;color:#18201d}.wrap{max-width:1100px;margin:auto;padding:24px}header{display:flex;justify-content:space-between;align-items:center}nav button,.actions button{margin:4px;padding:9px 12px}.card{background:#fff;border:1px solid #d9ddd8;border-radius:10px;padding:16px;margin:12px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}.muted{color:#58625c}.warn{border-left:4px solid #a66a00;padding-left:10px}.hidden{display:none}textarea,input,select{width:100%;padding:8px;margin:5px 0}button.primary{background:#145c3b;color:white;border:0;border-radius:6px}h1{margin:0}</style></head><body><main class='wrap'>
<header><div><h1>Vidurai</h1><div class='muted'>Your project continuity. Your execution choice.</div></div><div id='needs'></div></header>
<nav><button onclick='show("projects")'>Projects</button><button onclick='show("project")'>Project</button><button onclick='show("task")'>Task</button><button onclick='show("context")'>Context / Handoff</button><button onclick='show("activity")'>Activity / Warnings</button></nav>
<section id='projects' class='view'><h2>Projects</h2><div id='projectCards' class='grid'></div></section>
<section id='project' class='view hidden'><h2 id='projectTitle'>Project</h2><div id='projectDetail'></div></section>
<section id='task' class='view hidden'><h2>Task preview</h2><label>Project<select id='taskProject'></select></label><label>What would you like to do?<textarea id='goal' rows='3' placeholder='Describe the outcome.'></textarea></label><label>Execution style<select id='mode'><option value='auto'>Auto</option><option value='lean'>Lean</option><option value='guarded'>Guarded</option><option value='strict'>Strict</option><option value='manual'>Manual</option></select></label><button onclick='previewTask()'>Preview</button><div id='preview' class='card hidden'></div><div id='startBox' class='card hidden'><h3>Start Work</h3><p>This confirmation does not launch a worker. Choose a portable or manual route, or supply a worker label that you will use yourself.</p><label>Worker / provider<input id='provider' placeholder='Portable handoff or a provider you choose'></label><button onclick='cancelStart()'>Cancel</button><button class='primary' onclick='confirmStart()'>Start</button></div></section>
<section id='context' class='view hidden'><h2>Context / Handoff</h2><label>Project<select id='contextProject'></select></label><div class='actions'><button onclick='getContext("coding_implementation")'>Coding / implementation</button><button onclick='getContext("general_chat_research")'>General chat / research</button><button onclick='getContext("review_verification")'>Review / verification</button></div><textarea id='contextText' rows='16' readonly placeholder='Choose a portable context package.'></textarea><button onclick='copyContext()'>Copy context</button><button onclick='downloadContext()'>Save context package</button><button onclick='prepareHandoff()'>Prepare handoff</button></section>
<section id='activity' class='view hidden'><h2>Activity / Warnings</h2><div id='warnings'></div><div class='card'><h3>Bring back external work</h3><p class='muted'>Imported output remains an unaccepted claim until governed evidence and a human decision say otherwise.</p><textarea id='claim' rows='3' placeholder='Result or notes from external work'></textarea><button onclick='importClaim()'>Attach claim</button></div></section>
</main><script>let selected=null,lastContext='';const founderCsrf=document.querySelector('meta[name="founder-csrf"]').content;const api=(p,o)=>{let x=o||{};if(x.method&&x.method!=='GET'){x.headers={...(x.headers||{}),'X-Founder-CSRF':founderCsrf};x.credentials='same-origin'}return fetch('/api/maintainer/'+p,x).then(r=>r.json())};function esc(s){return String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]))}function show(id){document.querySelectorAll('.view').forEach(x=>x.classList.add('hidden'));document.getElementById(id).classList.remove('hidden')}function options(projects){return projects.map(p=>`<option value="${esc(p.scope)}">${esc(p.name)}</option>`).join('')}async function load(){let d=await api('projects');let cards=document.getElementById('projectCards');cards.innerHTML=d.projects.map(p=>`<button class="card" onclick="openProject('${esc(p.scope)}')"><b>${esc(p.name)} — ${esc(p.status)}</b><p>${esc(p.current_task||'No current task')}</p><p class="muted">${esc(p.next_action)}</p></button>`).join('');['taskProject','contextProject'].forEach(id=>document.getElementById(id).innerHTML=options(d.projects));document.getElementById('needs').textContent=d.needs_you.length?`${d.needs_you.length} needs you`:'Nothing needs you'}async function openProject(scope){selected=scope;let d=await api('project?project='+encodeURIComponent(scope));document.getElementById('projectTitle').textContent=d.project;document.getElementById('projectDetail').innerHTML=`<div class="card"><h3>Where are we?</h3><pre>${esc(JSON.stringify(d.where_are_we.accepted_truth,null,2))}</pre></div><div class="card"><h3>Current work</h3><p>${esc(d.current_work.task||'No approved task is active.')} — ${esc(d.current_work.status)}</p></div><div class="card"><h3>What changed?</h3><pre>${esc(JSON.stringify(d.what_changed.repository_evidence,null,2))}</pre></div><div class="card"><h3>What needs me?</h3><p>${esc(d.what_needs_me.join(' ')||'Nothing pending.')}</p></div><div class="card"><h3>What must not drift?</h3><p>${esc(d.must_not_drift.join('; '))}</p><h3>Next</h3><p>${esc(d.next)}</p></div>`;show('project');await warnings(scope)}async function previewTask(){let project=document.getElementById('taskProject').value,goal=document.getElementById('goal').value,mode=document.getElementById('mode').value;let d=await api('preview?project='+encodeURIComponent(project)+'&goal='+encodeURIComponent(goal)+'&mode='+mode);let p=document.getElementById('preview');p.innerHTML=`<b>Task understood:</b> ${esc(d.task_understood)}<br>Existing direction: ${d.existing_direction_found?'Yes':'No'}<br>Research needed: ${d.research_needed?'Yes':'No'}<br>Review needed: ${d.review_needed?'Yes':'No'}<br>Recommended execution: ${esc(d.recommended_execution)}<br>Human decision now: ${d.human_decision_required_now?'Yes':'No'}`;p.classList.remove('hidden');document.getElementById('startBox').classList.remove('hidden')}function cancelStart(){document.getElementById('startBox').classList.add('hidden');document.getElementById('preview').insertAdjacentHTML('beforeend','<p class="muted">Start cancelled. Nothing changed.</p>')}async function confirmStart(){let payload={project:document.getElementById('taskProject').value,goal:document.getElementById('goal').value,mode:document.getElementById('mode').value,providers:{implementation:document.getElementById('provider').value||'portable_handoff'},confirmed:true};let d=await api('start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});alert(d.started?'Task started. No worker launched.':'Task was not started.');load()}async function getContext(profile){let project=document.getElementById('contextProject').value;let d=await api('context?project='+encodeURIComponent(project)+'&profile='+profile);lastContext=d.markdown;document.getElementById('contextText').value=lastContext}function copyContext(){navigator.clipboard?.writeText(lastContext)}function downloadContext(){let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([lastContext],{type:'text/markdown'}));a.download='vidurai-context.md';a.click()}async function prepareHandoff(){let project=document.getElementById('contextProject').value;let d=await api('handoff?project='+encodeURIComponent(project));document.getElementById('contextText').value=d.markdown;lastContext=d.markdown}async function warnings(scope){let d=await api('project?project='+encodeURIComponent(scope||selected||document.getElementById('taskProject').value));document.getElementById('warnings').innerHTML=(d.warnings||[]).map(w=>`<div class="card warn"><b>${esc(w.code.replaceAll('_',' '))}</b><p>${esc(w.message)}</p><p>${esc(w.recommendation)}</p></div>`).join('')||'<p class="muted">No active governance warnings.</p>'}async function importClaim(){let result=document.getElementById('claim').value;let project=selected||document.getElementById('taskProject').value;let d=await api('claim',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project,result})});alert(d.message);document.getElementById('claim').value=''}load();</script></body></html>""".replace("__FOUNDER_CSRF__", csrf_nonce)
