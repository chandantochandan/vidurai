"""Provider-neutral, founder-operated Personal Maintainer controls.

This module deliberately does not launch workers.  It owns the small local
control surface around the existing Maintainer projections: preview, explicit
task activation, portable handoffs, and evidence-only records of a human's
execution/provider choices.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from vidurai.config import VIDURAI_HOME
from vidurai.core.maintainer import EXECUTION_MODES, MaintainerService
from vidurai.storage.database import MemoryDatabase


HUMAN_EXECUTION_MODES = ("auto", "lean", "guarded", "strict", "manual")
CONTEXT_PROFILES = ("general_chat_research", "coding_implementation", "review_verification")
PORTABLE_WORKERS = (
    ("codex", "Codex"), ("claude_code", "Claude Code"),
    ("antigravity", "Antigravity"), ("chatgpt", "ChatGPT"),
    ("claude", "Claude"), ("gemini", "Gemini"),
    ("generic_coding", "Generic coding AI"),
    ("generic_research", "Generic research AI"),
    ("generic_reviewer", "Generic reviewer"),
)
_STOPWORDS = {"the", "and", "with", "for", "from", "that", "this", "task", "work", "existing", "current", "including", "restore", "fix", "consolidated", "enhancement", "project", "ikhalsa", "vidurai"}
_EXCLUDED_CONTEXT_PARTS = {".git", ".venv", "venv", "site-packages", "__pycache__", "node_modules", "build", "dist", "scratch", ".gradle", "generated"}
_STATUS_LABELS = {
    "approved_not_started": "Approved — not started",
    "awaiting_human_decision": "Awaiting human decision",
    "awaiting_review": "Awaiting review",
    "change_required": "Change required",
}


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
        return {**defaults, **saved}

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
                "id": "connected",
                "label": "Connected workers",
                "availability": "NONE CONNECTED",
                "capabilities": [],
                "description": "No verified direct-launch adapter is installed in this build.",
                "workers": [],
            },
            {
                "id": "portable",
                "label": "Portable providers",
                "availability": "PORTABLE",
                "capabilities": ["research", "implementation", "review"],
                "description": "Prepare a provider-neutral package for a provider the founder chooses outside Vidurai.",
                "workers": [{"id": worker_id, "label": label} for worker_id, label in PORTABLE_WORKERS],
            },
            {
                "id": "manual",
                "label": "Manual export",
                "availability": "MANUAL",
                "capabilities": ["research", "implementation", "review"],
                "description": "Copy context, save Markdown or JSON, or export a package without dispatching anyone.",
                "workers": [{"id": "copy", "label": "Copy context"}, {"id": "markdown", "label": "Save Markdown"}, {"id": "json", "label": "Save JSON"}],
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
        task = current["task"]
        continuation_task = continuation["task"]
        # The canonical JSON payload deliberately carries both the task title
        # and its objective.  A legacy ``goal`` alias is retained only for
        # consumers outside Human Control that have not yet moved over.
        if continuation_task and task:
            continuation_task = {
                **continuation_task,
                "title": task["title"],
                "objective": task["objective"],
                "goal": task["objective"],
                "approved_scope": task.get("approved_scope", []),
                "acceptance_criteria": task.get("acceptance_criteria", []),
                "constraints": task.get("constraints", []),
                "forbidden_scope": task.get("forbidden_scope", []),
            }
        return {
            "project": snapshot["identity"]["name"],
            "task": continuation_task,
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

    @staticmethod
    def _human_list(value: Any) -> List[str]:
        if isinstance(value, list):
            return [str(item) for item in value if str(item).strip()]
        return [str(value)] if isinstance(value, str) and value.strip() else []

    def _current_truth(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        """Present later governed task truth ahead of stale snapshot prose.

        Historical state remains in storage and in the Advanced view, but its
        earlier "no current task" wording cannot override a later approved
        governed task in normal projections or portable contexts.
        """
        accepted = self._public_accepted_truth(snapshot["accepted_project_truth"])
        task = snapshot["current_state"]["task"]
        stale = re.compile(r"no explicit founder[- ]approved current (development )?task exists", re.I)

        def clean(value: Any) -> Any:
            if isinstance(value, str):
                return None if task and stale.search(value) else value
            if isinstance(value, list):
                return [item for item in (clean(item) for item in value) if item is not None]
            if isinstance(value, dict):
                return {key: item for key, raw in value.items() if (item := clean(raw)) is not None}
            return value

        return clean(accepted)

    def _task_keywords(self, task: Optional[Dict[str, Any]]) -> List[str]:
        if not task:
            return []
        text = " ".join(str(task.get(key, "")) for key in ("title", "objective"))
        words = re.findall(r"[a-zA-Z][a-zA-Z0-9_-]{2,}", text.casefold())
        keywords = [word for word in words if word not in _STOPWORDS]
        if {"reader", "punjabi", "hindi", "english", "language", "ui", "ux"} & set(keywords):
            # These are explicit task semantics, not a fuzzy project-name
            # match.  It deliberately leaves audio/sharing/Ragi work alone.
            return ["reader", "language", "locale", "punjabi", "hindi", "english", "translation", "ui", "ux", "main", "activity"]
        return sorted(set(keywords))

    def _task_repository_context(self, snapshot: Dict[str, Any]) -> Dict[str, Any]:
        task = snapshot["current_state"]["task"]
        repository = snapshot["repository_evidence"]
        keywords = self._task_keywords(task)
        changed = repository.get("changed_files", [])
        relevant, unrelated, unknown = [], [], []
        for path in changed:
            lower = path.casefold()
            word_source = re.sub(r"([a-z])([A-Z])", r"\1 \2", Path(path).name)
            parts = set(re.findall(r"[a-zA-Z]+", word_source.casefold()))
            if any(token in parts for token in keywords):
                relevant.append(path)
            elif any(token in lower for token in ("audio", "share", "ragi", "kirtan", "hukamnama")):
                unrelated.append(path)
            else:
                unknown.append(path)
        root = Path(repository["repository"]) if repository.get("repository") else None
        likely_files: List[str] = []
        if root and root.exists() and task:
            for path in sorted(root.rglob("*")):
                if len(likely_files) >= 12 or not path.is_file() or ".git" in path.parts:
                    continue
                relative = str(path.relative_to(root))
                if any(part.casefold() in _EXCLUDED_CONTEXT_PARTS for part in path.relative_to(root).parts):
                    continue
                word_source = re.sub(r"([a-z])([A-Z])", r"\1 \2", path.name)
                if any(token in set(re.findall(r"[a-zA-Z]+", word_source.casefold())) for token in keywords):
                    likely_files.append(relative)
        return {
            "branch": repository.get("branch"), "head": repository.get("head"),
            "task_relevant": relevant, "unrelated_existing_work": unrelated,
            "unknown": unknown, "likely_files": likely_files,
            "repository_note": repository.get("note"),
        }

    @staticmethod
    def _display_status(value: Any) -> str:
        raw = str(value or "").strip().lower()
        return _STATUS_LABELS.get(raw, raw.replace("_", " ").capitalize() if raw else "Not started")

    @staticmethod
    def _is_deliverable_research(task: Optional[Dict[str, Any]]) -> bool:
        """Separate a real research question from a requested artifact."""
        if not task:
            return False
        text = " ".join(str(task.get(key, "")) for key in ("title", "objective")).strip().casefold()
        question_openers = ("which ", "what ", "when ", "where ", "why ", "how ", "whether ", "clarify ")
        return not ("?" in text or text.startswith(question_openers))

    def _relevant_project_rules(self, snapshot: Dict[str, Any], task: Optional[Dict[str, Any]]) -> List[str]:
        """Return the smallest project-level rule set safe for this task.

        Task constraints are always rendered verbatim.  This filters only
        broader historical project rules, so textual-authenticity details do
        not crowd out a UI/design direction assignment.
        """
        rules = self._human_list(snapshot["no_drift"])
        if not task:
            return rules
        task_values: List[str] = []
        for key in ("title", "objective", "approved_scope", "constraints", "forbidden_scope"):
            task_values.extend(self._human_list(task.get(key, [])))
        task_text = " ".join(task_values).casefold()
        design_task = any(word in task_text for word in ("ui", "ux", "visual", "design", "screen", "imagery", "typography", "hierarchy"))
        if not design_task:
            return rules
        mandatory = ("project isolation", "repository evidence", "canonical/source text", "sacred scripture", "sacred text", "corpus", "reader", "photograph", "image")
        irrelevant_detail = ("vedic", "sandhi", "awadhi", "orthography", "recitation", "textual authenticity")
        relevant = []
        for rule in rules:
            normalized = rule.casefold()
            # The task itself already carries the governing requirement to
            # preserve architecture.  A detailed storage implementation is
            # not useful context for visual-direction research.
            if normalized.startswith("architecture:") or any(marker in normalized for marker in irrelevant_detail):
                continue
            if any(marker in normalized for marker in mandatory):
                relevant.append(rule)
        return relevant

    def _context_rules(self, snapshot: Dict[str, Any], task: Optional[Dict[str, Any]] = None) -> Dict[str, List[str]]:
        rules = self._relevant_project_rules(snapshot, task)
        do_not_reopen = [item for item in rules if any(word in item.casefold() for word in ("canonical", "identity", "direction", "isolated"))]
        not_authorized = [item for item in rules if any(word in item.casefold() for word in ("merge", "push", "release", "approval", "authority"))]
        do_not_change = [item for item in rules if item not in do_not_reopen and item not in not_authorized]
        return {"do_not_reopen": do_not_reopen, "do_not_change": do_not_change, "not_authorized": not_authorized}

    def _material_accepted_facts(self, snapshot: Dict[str, Any], task_rules: Optional[List[str]] = None) -> List[str]:
        task = snapshot["current_state"]["task"]
        facts: List[str] = []
        if task and task.get("approval_state") == "approved":
            facts.append(f"The current task is founder-approved: {task['title']}")
        for value in self._human_list(snapshot["identity"].get("mission")):
            facts.append(value)
        for rule in task_rules if task_rules is not None else snapshot["no_drift"]:
            if any(word in rule.casefold() for word in ("scripture", "content", "isolated", "repository", "canonical", "corpus")):
                facts.append(rule if rule.startswith("Do not ") else rule)
        return list(dict.fromkeys(facts))[:8]

    def _profile_content(self, project: str, profile: str) -> Dict[str, Any]:
        if profile not in CONTEXT_PROFILES:
            raise ValueError("Unsupported portable-context profile.")
        snapshot = self.maintainer.snapshot(project)
        canonical = self.canonical_context(project)
        task = snapshot["current_state"]["task"]
        repo = self._task_repository_context(snapshot)
        relevant_rules = self._relevant_project_rules(snapshot, task)
        task_details = {
            "title": task["title"] if task else None,
            "objective": task["objective"] if task else None,
            "status": task["maintainer_state"]["status"] if task else None,
            "approved_scope": task.get("approved_scope", []) if task else [],
            "acceptance_criteria": task.get("acceptance_criteria", []) if task else [],
            "constraints": task.get("constraints", []) if task else [],
            "forbidden_scope": task.get("forbidden_scope", []) if task else [],
        }
        common = {"project": snapshot["identity"]["name"], "task": task_details if task else None, "accepted_facts": self._material_accepted_facts(snapshot, relevant_rules), "rules": self._context_rules(snapshot, task), "repository": repo}
        if profile == "coding_implementation":
            return {**common, "capability": "Coding / implementation", "implementation_goal": task["objective"] if task else None,
                    "accepted_behaviour": task.get("approved_scope", []) if task else [], "remaining_work": canonical["remaining_work"],
                    "validation_expectations": task.get("acceptance_criteria", []) if task else [],
                    "next_action": canonical["next_action"],
                    "instruction": "Implement only the exact approved task. Preserve unrelated existing work and inspect unknown files before changing them."}
        if profile == "general_chat_research":
            if task and self._is_deliverable_research(task):
                return {**common, "capability": "General chat / research", "research_kind": "deliverable",
                        "deliverable": task["objective"], "must_not_research_or_reopen": relevant_rules,
                        "instruction": "Produce only the approved research/design deliverable. Do not begin or continue implementation, select a final direction, or create an implementation prompt."}
            return {**common, "capability": "General chat / research", "research_kind": "question",
                    "question": task["objective"] if task else "No task is active; discuss accepted facts only.",
                    "unresolved_questions": canonical["blockers"], "must_not_research_or_reopen": relevant_rules,
                    "instruction": "Answer only the governed research question. Do not begin or continue implementation or reopen accepted direction without new governed evidence."}
        ready = bool(task and task["maintainer_state"]["status"] in {"awaiting_review", "awaiting_human_decision", "resolved", "completed"})
        return {**common, "capability": "Review / verification", "work_under_review": task["title"] if ready else None,
                "claimed_changes": snapshot["ai_claims"], "available_evidence": snapshot["recent_activity"],
                "risk_points": snapshot["drag_signals"], "verification_questions": task.get("acceptance_criteria", []) if task else [],
                "verification_questions": task.get("acceptance_criteria", []) if ready and task else [],
                "instruction": "Independently verify; do not implement changes." if ready else "Nothing is ready for implementation review. No implementation evidence is currently available to verify."}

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
                "next_action": re.sub(r"\.{2,}$", ".", snapshot["next_action"]),
            })
        return {"projects": projects, "needs_you": self.needs_you(), "workers": self.workers()}

    def project_detail(self, project: str) -> Dict[str, Any]:
        snapshot = self.maintainer.snapshot(project)
        current = snapshot["current_state"]
        task = current["task"]
        return {
            "project": snapshot["identity"]["name"],
            "where_are_we": {"accepted_truth": self._current_truth(snapshot), "phase": current["phase"], "mission": snapshot["identity"]["mission"]},
            "current_work": {"task": task["title"] if task else None, "status": self._display_status(current["task_status"]), "execution": self.execution_selection(snapshot["identity"]["scope"], task["task_id"] if task else None)},
            "task": task,
            "draft_tasks": [item for item in self.maintainer._tasks(snapshot["identity"]["scope"]) if item["approval_state"] == "draft"],
            "what_changed": {"repository_evidence": self._public_repository(snapshot["repository_evidence"]), "recent_accepted_work": current["recent_accepted_work"], "untracked_work": bool(snapshot["repository_evidence"].get("activity_detected"))},
            "activity": self.activity(project),
            "what_needs_me": [item["summary"] for item in snapshot["human_attention"]],
            "must_not_drift": snapshot["no_drift"],
            "next": re.sub(r"\.{2,}$", ".", snapshot["next_action"]),
            "ai_claims": self.external_claims(project),
            "warnings": snapshot["drag_signals"],
            "advanced_evidence": {"accepted_state": self._public_accepted_truth(snapshot["accepted_project_truth"]), "repository": self._public_repository(snapshot["repository_evidence"]), "history": snapshot["historical_decisions"]},
        }

    def needs_you(self) -> List[Dict[str, str]]:
        items: List[Dict[str, str]] = []
        for snapshot in self.maintainer.projects():
            for attention in snapshot["human_attention"]:
                items.append({"project": snapshot["identity"]["name"], "kind": attention["kind"], "summary": attention["summary"]})
        return items

    def _record_activity(self, scope: str, task_id: Optional[str], kind: str, summary: str, details: Optional[Dict[str, Any]] = None, request_id: Optional[str] = None) -> None:
        """Persist only explicit human actions, never previews or reads."""
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'human_control_activity', ?, ?, 0, 'linked', 'founder human-control activity')""",
            (str(uuid.uuid4()), scope, task_id, request_id or kind.lower(), json.dumps({"kind": kind, "summary": summary, "details": details or {}, "status": "UNACCEPTED"}, sort_keys=True)),
        ).result()

    def activity(self, project: str) -> List[Dict[str, Any]]:
        snapshot = self.maintainer.snapshot(project)
        scope = snapshot["identity"]["scope"]
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """SELECT source_type, source_id, metadata, observed_at, status FROM work_evidence_links
                   WHERE project_scope=? AND source_type IN ('human_control_activity', 'external_ai_claim', 'execution_selection', 'repository_working_baseline')
                   ORDER BY observed_at DESC, rowid DESC LIMIT 50""", (scope,)
            ).fetchall()
        result = []
        for row in rows:
            metadata = json.loads(row["metadata"])
            labels = {"execution_selection": "Execution configured", "repository_working_baseline": "Working baseline confirmed", "external_ai_claim": "External AI claim attached"}
            result.append({"kind": metadata.get("kind", row["source_type"]), "summary": metadata.get("summary", labels.get(row["source_type"], row["source_type"].replace("_", " ").title())), "source": metadata.get("source") or row["source_id"], "status": metadata.get("status", "UNACCEPTED" if row["source_type"] == "external_ai_claim" else row["status"]), "timestamp": row["observed_at"], "details": metadata})
        return result

    def external_claims(self, project: str) -> List[Dict[str, Any]]:
        return [item for item in self.activity(project) if item["kind"] == "external_ai_claim" or item["details"].get("result")]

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

    def default_profile(self, project: str) -> str:
        task = self.maintainer.snapshot(project)["current_state"]["task"]
        if task and str(task.get("requested_role", "")).casefold() in {"research", "research_narrative", "design_research"}:
            return "general_chat_research"
        return "coding_implementation"

    def create_draft_task(self, project: str, title: str, objective: str, requested_role: str,
                          approved_scope: Optional[List[str]] = None, acceptance_criteria: Optional[List[str]] = None,
                          constraints: Optional[List[str]] = None, forbidden_scope: Optional[List[str]] = None) -> Dict[str, Any]:
        snapshot = self.maintainer.snapshot(project)
        if not title.strip() or not objective.strip():
            raise ValueError("Task title and objective are required.")
        role = requested_role.strip() or "implementation_executor"
        task = self.maintainer.orchestration.create_task(
            snapshot["identity"]["scope"], title.strip(), objective.strip(), role,
            approved_scope or [], acceptance_criteria or [], constraints or [], forbidden_scope or [],
            "founder human-control draft",
        )
        return {"task": task, "status": "DRAFT", "project": snapshot["identity"]["name"]}

    def approve_task(self, project: str, task_id: str, confirmed: bool) -> Dict[str, Any]:
        if not confirmed:
            return {"approved": False, "cancelled": True}
        snapshot = self.maintainer.snapshot(project)
        task = self.maintainer.orchestration.get_task(task_id)
        if not task or task["project_scope"] != snapshot["identity"]["scope"]:
            raise ValueError("Task does not belong to the selected project.")
        approved = self.maintainer.orchestration.approve_task(task_id, "founder")
        return {"approved": approved["approval_state"] == "approved", "task": approved, "status": "APPROVED — NOT STARTED"}

    def execution_configuration(self, project: str, mode: str = "auto") -> Dict[str, Any]:
        snapshot = self.maintainer.snapshot(project)
        task = snapshot["current_state"]["task"]
        if not task:
            raise ValueError("No current governed task is available to configure.")
        preview = self.task_preview(project, task["objective"], mode)
        selection = self.execution_selection(snapshot["identity"]["scope"], task["task_id"])
        return {"project": snapshot["identity"]["name"], "task": task["title"], "task_goal": task["objective"], "task_id": task["task_id"], "status": self._display_status(task["maintainer_state"]["status"]), "selected_execution_mode": selection.get("execution_mode") if selection else "AUTO", "execution_styles": [item.upper() for item in HUMAN_EXECUTION_MODES], "recommendation": preview, "worker_routes": self.workers(), "activation_launches_ai": False}

    def start_confirmation(self, project: str, goal: str, mode: str = "auto", providers: Optional[Dict[str, str]] = None) -> Dict[str, Any]:
        """Render confirmation data only; cancelling this result has no side effect."""
        preview = self.task_preview(project, goal, mode)
        return {"confirmation_required": True, "preview": preview, "mode": mode.upper(), "providers": providers or {}, "workers": self.workers(), "will_launch_worker": False}

    def _record_execution_selection(self, scope: str, task_id: str, mode: str, providers: Dict[str, str], request_id: Optional[str] = None) -> Dict[str, Any]:
        content = {"execution_mode": mode.upper(), "providers": providers, "provider_neutral": True}
        if request_id:
            with self.db.get_connection_for_reading() as conn:
                prior = conn.execute("SELECT metadata FROM work_evidence_links WHERE project_scope=? AND task_id=? AND source_type='execution_selection' AND source_id=?", (scope, task_id, request_id)).fetchone()
            if prior:
                return json.loads(prior["metadata"])
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'execution_selection', ?, ?, 0, 'linked', 'founder human-control selection')""",
            (str(uuid.uuid4()), scope, task_id, request_id or mode.lower(), json.dumps(content, sort_keys=True)),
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

    def activate_task(self, project: str, task_id: str, mode: str, providers: Optional[Dict[str, str]], confirmed: bool, request_id: Optional[str] = None) -> Dict[str, Any]:
        if not confirmed:
            return {"started": False, "cancelled": True, "worker_launched": False}
        normalized_mode = mode.lower()
        if normalized_mode not in HUMAN_EXECUTION_MODES:
            raise ValueError("Unsupported execution mode.")
        snapshot = self.maintainer.snapshot(project)
        scope = snapshot["identity"]["scope"]
        active = self.maintainer.orchestration.get_current_state(scope) or {}
        already_active = active.get("current_task_id") == task_id
        result = self.maintainer.orchestration.activate_task(scope, task_id, "founder")
        selection = self._record_execution_selection(scope, task_id, normalized_mode, providers or {}, request_id) if not already_active or request_id else self.execution_selection(scope, task_id)
        return {"started": True, "already_active": already_active, "task_title": result["task"]["title"], "execution": selection, "worker_launched": False}

    def start_work(self, project: str, goal: str, mode: str, providers: Optional[Dict[str, str]], confirmed: bool, request_id: Optional[str] = None) -> Dict[str, Any]:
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
            matching = [item for item in self.maintainer._tasks(snapshot["identity"]["scope"]) if item["objective"] == goal and item["approval_state"] == "approved"]
            task = max(matching, key=lambda item: (item.get("created_at") or "", item["task_id"])) if matching else self.maintainer.start_task(project, goal, effective_mode)["task"]
        # Compatibility path for the older single-action API: each explicit
        # invocation is a separate execution preference selection. The UI uses
        # the task-id endpoint with its own idempotency key.
        return self.activate_task(project, task["task_id"], normalized_mode, providers, confirmed=True, request_id=request_id or str(uuid.uuid4()))

    def portable_handoff(self, project: str, profile: str) -> Dict[str, Any]:
        return {"profile": profile, "canonical_context": self.canonical_context(project), "derived_context": self._profile_content(project, profile), "provider_neutral": True}

    def portable_markdown(self, project: str, profile: str) -> str:
        package = self.portable_handoff(project, profile)
        context = package["derived_context"]
        title = profile.replace("_", " ").title()
        lines = [f"# Vidurai portable {title} context", "", "This package is provider-neutral. Claims and repository evidence are not founder acceptance.", "", "## Project", context["project"]]
        if context["task"]:
            lines.extend(["", "## Task", context["task"]["title"], "", "## Status", self._display_status(context["task"]["status"]), "", "## Objective", context["task"]["objective"], "", "## Working instruction", context["instruction"]])
            for heading, key in (("Approved scope", "approved_scope"), ("Acceptance criteria", "acceptance_criteria"), ("Constraints", "constraints"), ("Forbidden scope", "forbidden_scope")):
                lines.extend(["", f"## {heading}"])
                values = self._human_list(context["task"].get(key, []))
                lines.extend(f"- {item}" for item in values) if values else lines.append("- None recorded.")
        else:
            lines.extend(["", "## Working instruction", context["instruction"]])
        lines.extend(["", "## Relevant accepted project facts"])
        accepted_items = self._human_list(context["accepted_facts"])
        if accepted_items:
            lines.extend(f"- {item}" for item in accepted_items)
        else:
            lines.append("- No task-specific accepted fact is recorded.")
        if title.startswith("Coding"):
            lines.extend(["", "## Likely relevant files"])
            if context["repository"]["likely_files"]:
                lines.extend(f"- {item}" for item in context["repository"]["likely_files"])
            else:
                lines.append("- Inspect repository structure before selecting files.")
            for heading, key, fallback in (("Task-relevant repository activity", "task_relevant", "- None observed."), ("Unrelated existing work — preserve / do not touch", "unrelated_existing_work", "- None deterministically classified."), ("Unknown repository activity — inspect before modifying", "unknown", "- None observed.")):
                lines.extend(["", f"## {heading}"])
                if context["repository"][key]:
                    lines.extend(f"- {item}" for item in context["repository"][key])
                else:
                    lines.append(fallback)
            lines.extend(["", "## Validation"])
            if context.get("validation_expectations", []):
                lines.extend(f"- {item}" for item in context["validation_expectations"])
            else:
                lines.append("- Preserve governed constraints and run relevant tests.")
        elif title.startswith("General"):
            if context.get("research_kind") == "deliverable":
                lines.extend(["", "## Deliverable", context["deliverable"], "", "## Founder decision boundary", "The worker must not select a final direction. The founder will review the deliverable and decide what proceeds.", "", "## Next expected result", "Return the requested deliverable for founder review, not implementation."])
            else:
                lines.extend(["", "## Question", context["question"], "", "## Unresolved questions"])
                if context["unresolved_questions"]:
                    lines.extend(f"- {item}" for item in context["unresolved_questions"])
                else:
                    lines.append("- No unresolved question is recorded.")
        else:
            lines.extend(["", "## Review readiness", context["instruction"]])
            if context["verification_questions"]:
                lines.extend(["", "## Verification questions"])
                lines.extend(f"- {item}" for item in context["verification_questions"])
        for heading, key in (("Do not reopen", "do_not_reopen"), ("Do not change", "do_not_change"), ("Not authorized", "not_authorized")):
            lines.extend(["", f"## {heading}"])
            values = context["rules"][key]
            if values:
                lines.extend(f"- {item}" for item in values)
            else:
                lines.append("- No project-specific rule recorded.")
        return "\n".join(lines) + "\n"

    def prepare_handoff(self, project: str, profile: str = "coding_implementation", destination: str = "manual", request_id: Optional[str] = None) -> Dict[str, Any]:
        """Prepare, but do not dispatch, a current provider-neutral handoff."""
        package = self.portable_handoff(project, profile)
        snapshot = self.maintainer.snapshot(project)
        task = snapshot["current_state"]["task"]
        if request_id:
            with self.db.get_connection_for_reading() as conn:
                seen = conn.execute("SELECT 1 FROM work_evidence_links WHERE project_scope=? AND source_type='human_control_activity' AND source_id=?", (snapshot["identity"]["scope"], request_id)).fetchone()
            if not seen:
                self._record_activity(snapshot["identity"]["scope"], task["task_id"] if task else None, "HANDOFF", "Portable handoff prepared", {"destination": destination, "profile": profile}, request_id=request_id)
        else:
            self._record_activity(snapshot["identity"]["scope"], task["task_id"] if task else None, "HANDOFF", "Portable handoff prepared", {"destination": destination, "profile": profile})
        return {"prepared": True, "worker_launched": False, "destination": destination, "destination_effect": "Destination labels package metadata only; they do not activate work or launch a worker.", "what_will_be_sent": ["Current governed task", "Capability-specific provider-neutral context", "Relevant repository evidence"], "what_will_not_happen": ["No task activation", "No worker launch", "No founder decision or accepted-truth change"], "package": package, "choices": self.workers()}

    def import_external_claim(self, project: str, result: str, evidence: str = "", notes: str = "", task_id: Optional[str] = None, source: str = "", request_id: Optional[str] = None) -> Dict[str, Any]:
        """Keep imported AI output as evidence/claim, never accepted project truth."""
        snapshot = self.maintainer.snapshot(project)
        task = snapshot["current_state"]["task"]
        if not task:
            raise ValueError("Select a current governed task before attaching a claim.")
        if task_id and task_id != task["task_id"]:
            raise ValueError("Claim target does not match this project's current task.")
        if not result.strip():
            raise ValueError("Describe the external result before attaching a claim.")
        if request_id:
            with self.db.get_connection_for_reading() as conn:
                prior = conn.execute("SELECT 1 FROM work_evidence_links WHERE project_scope=? AND task_id=? AND source_type='external_ai_claim' AND source_id=?", (snapshot["identity"]["scope"], task["task_id"], request_id)).fetchone()
            if prior:
                return {"imported": True, "accepted": False, "status": "UNACCEPTED", "target": {"project": snapshot["identity"]["name"], "task": task["title"]}, "message": "Claim already attached as unaccepted evidence."}
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, ?, NULL, 'external_ai_claim', ?, ?, 0, 'linked', 'human imported external result')""",
            (str(uuid.uuid4()), snapshot["identity"]["scope"], task["task_id"], request_id or source.strip() or "external", json.dumps({"kind": "external_ai_claim", "result": result, "evidence": evidence, "notes": notes, "source": source.strip() or "External", "target": {"project": snapshot["identity"]["name"], "task": task["title"]}, "status": "UNACCEPTED"}, sort_keys=True)),
        ).result()
        return {"imported": True, "accepted": False, "status": "UNACCEPTED", "target": {"project": snapshot["identity"]["name"], "task": task["title"]}, "message": "Claim attached as unaccepted evidence."}

    # Discovery is deliberately repository-only.  It never creates a contract,
    # records a baseline, or changes project truth until the founder confirms a
    # separate onboarding proposal.
    @staticmethod
    def _git_at(path: Path, *args: str) -> Optional[str]:
        try:
            result = subprocess.run(["git", "-C", str(path), *args], check=False, capture_output=True, text=True, timeout=4)
        except (OSError, subprocess.SubprocessError):
            return None
        return result.stdout.strip() if result.returncode == 0 else None

    def discovery_roots(self) -> List[str]:
        saved = self.preferences().get("discovery_roots")
        return saved if isinstance(saved, list) and saved else ["/Users/chandan/Developer"]

    def save_discovery_roots(self, roots: List[str]) -> Dict[str, Any]:
        normalized = [str(Path(root).expanduser()) for root in roots if isinstance(root, str) and root.strip()]
        if not normalized:
            raise ValueError("At least one local discovery root is required.")
        merged = self.preferences()
        merged["discovery_roots"] = list(dict.fromkeys(normalized))
        self.preferences_path.parent.mkdir(parents=True, exist_ok=True)
        self.preferences_path.write_text(json.dumps(merged, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        return {"roots": merged["discovery_roots"]}

    def discover_projects(self, roots: Optional[List[str]] = None) -> Dict[str, Any]:
        roots = roots or self.discovery_roots()
        maintained = {str(Path(s["identity"]["repository"]).resolve()): s for s in self.maintainer.projects() if s["identity"].get("repository")}
        by_common: Dict[str, Dict[str, Any]] = {}
        discovered: List[Dict[str, Any]] = []
        for raw_root in roots:
            root = Path(raw_root).expanduser()
            if not root.is_dir():
                continue
            candidates = [child for child in root.iterdir() if child.is_dir() and not child.name.startswith(".")]
            for path in sorted(candidates, key=lambda item: item.name.casefold()):
                if not (path / ".git").exists():
                    continue
                resolved = str(path.resolve())
                common = self._git_at(path, "rev-parse", "--git-common-dir")
                common_path = str((path / common).resolve()) if common else resolved
                remote = self._git_at(path, "remote", "get-url", "origin")
                entry = {"name": path.name, "path": resolved, "remote": remote, "branch": self._git_at(path, "branch", "--show-current") or "detached", "head": self._git_at(path, "rev-parse", "--short", "HEAD"), "last_activity": self._git_at(path, "log", "-1", "--format=%cs %s"), "status": "DISCOVERED", "classification": "DISCOVERED"}
                if resolved in maintained:
                    entry.update({"status": "MAINTAINED", "classification": "MAINTAINED", "project": maintained[resolved]["identity"]["name"]})
                elif common_path in by_common:
                    entry.update({"status": "WORKTREE / DUPLICATE", "classification": "WORKTREE / DUPLICATE", "canonical_path": by_common[common_path]["path"]})
                else:
                    by_common[common_path] = entry
                discovered.append(entry)
        return {"roots": roots, "maintained_count": len([item for item in discovered if item["classification"] == "MAINTAINED"]), "discovered_count": len([item for item in discovered if item["classification"] == "DISCOVERED"]), "projects": discovered}

    def onboarding_preview(self, path: str) -> Dict[str, Any]:
        root = Path(path).expanduser().resolve()
        if not root.is_dir() or not (root / ".git").exists():
            raise ValueError("Select a discovered Git repository.")
        remote = self._git_at(root, "remote", "get-url", "origin")
        readme = next((candidate for candidate in (root / "README.md", root / "README", root / "readme.md") if candidate.exists()), None)
        names = [item.name for item in root.iterdir() if item.is_file()]
        hints = [name for name in names if name in {"package.json", "pyproject.toml", "build.gradle", "build.gradle.kts", "Cargo.toml", "go.mod", "Podfile"}]
        suggested_scope = re.sub(r"[^a-z0-9]+", "-", root.name.casefold()).strip("-")
        return {"status": "PROPOSED", "detected_from_repository": {"name": root.name, "path": str(root), "remote": remote, "readme_present": bool(readme), "framework_hints": hints, "recent_commits": self._git_at(root, "log", "-3", "--format=%h %s").splitlines() if self._git_at(root, "log", "-1", "--format=%h") else []}, "confirmed_project_truth": None, "suggested_scope": suggested_scope, "message": "Repository observations are not founder-confirmed project truth."}

    def confirm_onboarding(self, path: str, scope: str, display_name: str, confirmed: bool) -> Dict[str, Any]:
        if not confirmed:
            return {"onboarded": False, "cancelled": True}
        proposal = self.onboarding_preview(path)
        if any(snapshot["identity"]["scope"] == scope for snapshot in self.maintainer.projects()):
            raise ValueError("That Vidurai project scope already exists.")
        from vidurai.daemon.capsules.contract_service import ContractService
        from vidurai.daemon.capsules.contracts import ContractType
        content = {"project_identity": scope, "display_name": display_name.strip() or proposal["detected_from_repository"]["name"], "canonical_repository": proposal["detected_from_repository"]["path"], "canonical_repository_remote": proposal["detected_from_repository"]["remote"], "mission": "Founder-confirmed project onboarding; product direction remains to be recorded.", "repository_detection": proposal["detected_from_repository"]}
        contract = ContractService(self.db).create_contract(ContractType.PROJECT, content["display_name"], scope, content, "founder human-control onboarding confirmation")
        ContractService(self.db).activate_contract(contract.contract_id)
        self._record_activity(scope, None, "ONBOARDING", "Repository baseline confirmed for onboarding", {"repository": content["canonical_repository"]})
        return {"onboarded": True, "project": content["display_name"], "message": "Project onboarded from a founder-confirmed repository baseline. Product truth remains separate."}

    def confirm_reconciliation(self, project: str, confirmed: bool) -> Dict[str, Any]:
        if not confirmed:
            return {"recorded": False, "cancelled": True}
        snapshot = self.maintainer.snapshot(project)
        result = self.maintainer.reconcile(project, confirm=True)
        task = snapshot["current_state"]["task"]
        self._record_activity(snapshot["identity"]["scope"], task["task_id"] if task else None, "RECONCILIATION", "Working repository baseline confirmed", {"accepted_truth_changed": False})
        return result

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
    """Small dependency-free UI with a human normal mode and explicit advanced evidence."""
    return """<!doctype html><html><head><meta charset='utf-8'><meta name='founder-csrf' content='__FOUNDER_CSRF__'><title>Vidurai — Personal Maintainer</title>
<style>body{font:16px system-ui;margin:0;background:#f7f7f5;color:#18201d}.wrap{max-width:1120px;margin:auto;padding:24px}header{display:flex;justify-content:space-between;align-items:center;gap:12px}nav button,.actions button{margin:4px;padding:9px 12px}.card{background:#fff;border:1px solid #d9ddd8;border-radius:10px;padding:16px;margin:12px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:12px}.muted{color:#58625c}.warn{border-left:4px solid #a66a00;padding-left:10px}.hidden{display:none}textarea,input,select{width:100%;padding:8px;margin:5px 0;box-sizing:border-box}button.primary{background:#145c3b;color:white;border:0;border-radius:6px}button.card{text-align:left}h1{margin:0}h3{margin-bottom:6px}ul{margin-top:5px}.tag{font-size:.8em;color:#58625c}</style></head><body><main class='wrap'>
<header><div><h1>Vidurai</h1><div class='muted'>Your project continuity. Your execution choice.</div></div><div id='needs'></div></header>
<nav><button onclick='show("projects")'>Projects</button><button onclick='show("discovery")'>Discover projects</button><button onclick='show("project")'>Project</button><button onclick='show("task")'>Current task</button><button onclick='show("context")'>Context / handoff</button><button onclick='show("activity")'>Activity / warnings</button></nav>
<section id='projects' class='view'><h2>Projects</h2><div id='summary' class='muted'></div><div id='projectCards' class='grid'></div></section>
<section id='discovery' class='view hidden'><h2>Discover projects</h2><p class='muted'>Discovery reads local Git repositories only. It never starts work or adds a project without your confirmation.</p><label>Discovery root<input id='discoveryRoot' value='/Users/chandan/Developer'></label><button onclick='discover()'>Review discovered repositories</button><div id='discovered'></div></section>
<section id='project' class='view hidden'><h2 id='projectTitle'>Project</h2><div id='projectDetail'></div></section>
<section id='task' class='view hidden'><h2>Current task</h2><label>Project<select id='taskProject' onchange='currentTask()'></select></label><div id='currentTask' class='card'></div><details class='card'><summary>Start a different task</summary><p class='muted'>Preview is read-only. Activation makes a governed task current but never launches an AI.</p><label>Outcome<textarea id='goal' rows='3' placeholder='Describe the outcome.'></textarea></label><label>Execution style<select id='mode'><option value='auto'>Auto</option><option value='lean'>Lean</option><option value='guarded'>Guarded</option><option value='strict'>Strict</option><option value='manual'>Manual</option></select></label><button onclick='previewTask()'>Preview</button><div id='preview' class='hidden'></div><div id='startBox' class='card hidden'><h3>Activate task</h3><p>Activation does not launch a worker.</p><button onclick='cancelStart()'>Cancel</button><button class='primary' onclick='confirmStart()'>Activate task</button></div></details></section>
<section id='context' class='view hidden'><h2>Context / handoff</h2><label>Project<select id='contextProject'></select></label><label>Capability<select id='profile'><option value='coding_implementation'>Coding / implementation</option><option value='general_chat_research'>General chat / research</option><option value='review_verification'>Review / verification</option></select></label><label>Destination<select id='destination'><option value='manual'>Manual export</option><option value='codex'>Codex (portable)</option><option value='claude_code'>Claude Code (portable)</option><option value='antigravity'>Antigravity (portable)</option><option value='chatgpt'>ChatGPT (portable)</option><option value='gemini'>Gemini (portable)</option><option value='generic'>Generic worker (portable)</option></select></label><div class='actions'><button onclick='getContext()'>Preview context</button><button onclick='prepareHandoff()'>Prepare handoff</button><button onclick='copyContext()'>Copy</button><button onclick='downloadContext("md")'>Save Markdown</button><button onclick='downloadContext("json")'>Save JSON</button></div><p id='handoffStatus' class='muted'></p><textarea id='contextText' rows='16' readonly placeholder='Choose a capability-specific package.'></textarea></section>
<section id='activity' class='view hidden'><h2>Activity / warnings</h2><label>Project<select id='activityProject' onchange='activity()'></select></label><div id='warnings'></div><div id='activityList'></div><div class='card'><h3>Bring back external work</h3><p id='claimTarget' class='muted'>Select a project with a current task.</p><label>Source or provider (optional)<input id='claimSource' placeholder='For example: Claude, contractor, manual work'></label><label>Result / notes<textarea id='claim' rows='3'></textarea></label><button onclick='importClaim()'>Attach as unaccepted claim</button></div></section>
</main><script>let selected=null,lastContext='',lastPackage=null,projectRows=[];const founderCsrf=document.querySelector('meta[name="founder-csrf"]').content;const api=(p,o)=>{let x=o||{};if(x.method&&x.method!=='GET'){x.headers={...(x.headers||{}),'X-Founder-CSRF':founderCsrf};x.credentials='same-origin'}return fetch('/api/maintainer/'+p,x).then(async r=>{let d=await r.json();if(!r.ok)throw new Error(d.detail||'Request failed');return d})};const esc=s=>String(s??'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));const list=(items,empty='Nothing recorded.')=>items?.length?'<ul>'+items.map(x=>'<li>'+esc(typeof x==='object'?(x.summary||x.message||x.code):x)+'</li>').join('')+'</ul>':'<p class="muted">'+esc(empty)+'</p>';function show(id){document.querySelectorAll('.view').forEach(x=>x.classList.add('hidden'));document.getElementById(id).classList.remove('hidden')}function options(ps){return ps.map(p=>'<option value="'+esc(p.scope)+'">'+esc(p.name)+'</option>').join('')}async function load(){let d=await api('projects');projectRows=d.projects;document.getElementById('projectCards').innerHTML=d.projects.map(p=>'<button class="card" data-scope="'+esc(p.scope)+'"><b>'+esc(p.name)+' — '+esc(p.status)+'</b><p>'+esc(p.current_task||'No current task')+'</p><p class="muted">'+esc(p.next_action)+'</p></button>').join('');document.querySelectorAll('#projectCards button').forEach(b=>b.onclick=()=>openProject(b.dataset.scope));document.getElementById('summary').textContent='Maintained projects: '+d.projects.length+' · Needs you: '+d.needs_you.length;['taskProject','contextProject','activityProject'].forEach(id=>document.getElementById(id).innerHTML=options(d.projects));document.getElementById('needs').textContent=d.needs_you.length?d.needs_you.length+' needs you':'Nothing needs you';currentTask();activity()}async function openProject(scope){selected=scope;let d=await api('project?project='+encodeURIComponent(scope));let repo=d.what_changed.repository_evidence;document.getElementById('projectTitle').textContent=d.project;document.getElementById('projectDetail').innerHTML='<div class="card"><h3>Where are we?</h3><p><b>Phase:</b> '+esc(d.where_are_we.phase||'Not recorded')+'</p><p><b>Product:</b> '+esc(d.where_are_we.mission||'Not recorded')+'</p><h3>Accepted</h3>'+list(d.where_are_we.accepted_truth.frozen_decisions||d.where_are_we.accepted_truth.accepted_completed_work,'No concise accepted item is recorded.')+'</div><div class="card"><h3>Current work</h3><p><b>'+esc(d.current_work.task||'No approved current task')+'</b></p><p>'+esc(d.current_work.status)+'</p><button id="viewTask">View task</button><button id="prepareContext">Prepare context</button></div><div class="card"><h3>Repository</h3><p>Branch: '+esc(repo.branch||'Unavailable')+' · Current revision: '+esc(repo.head?repo.head.slice(0,8):'Unavailable')+'</p><p>'+esc(repo.clean===false?'Uncommitted activity detected. This is working evidence, not founder acceptance.':'No uncommitted activity detected.')+'</p>'+list(repo.changed_files,'No changed files listed.')+'<button id="reviewRepo">Review repository changes</button></div><div class="card"><h3>What needs me?</h3>'+list(d.what_needs_me,'Nothing pending.')+'<h3>What should happen next?</h3><p>'+esc(d.next)+'</p><h3>Must not drift</h3>'+list(d.must_not_drift)+'</div><details class="card"><summary>Advanced / Evidence / JSON</summary><pre>'+esc(JSON.stringify(d.advanced_evidence,null,2))+'</pre></details>';document.getElementById('viewTask').onclick=()=>show('task');document.getElementById('prepareContext').onclick=()=>show('context');document.getElementById('reviewRepo').onclick=reconcilePreview;show('project')}async function currentTask(){let p=document.getElementById('taskProject').value;if(!p)return;let d=await api('project?project='+encodeURIComponent(p));let work=d.current_work;document.getElementById('currentTask').innerHTML=work.task?'<h3>Current task</h3><p><b>'+esc(work.task)+'</b></p><p>'+esc(work.status)+'</p><button id="taskContext">Prepare context</button><button id="taskExecution">Configure execution</button>':'<h3>No current approved task</h3><p class="muted">Use the separate form below only when you intend to propose a different task.</p>';if(work.task){document.getElementById('taskContext').onclick=()=>show('context');document.getElementById('taskExecution').onclick=()=>show('context')}}async function previewTask(){let p=document.getElementById('taskProject').value,g=document.getElementById('goal').value,m=document.getElementById('mode').value;let d=await api('preview?project='+encodeURIComponent(p)+'&goal='+encodeURIComponent(g)+'&mode='+m);let e=document.getElementById('preview');e.className='card';e.innerHTML='<h3>Preview — read only</h3><p>'+esc(d.task_understood)+'</p><p>Recommended execution: '+esc(d.recommended_execution)+' · Research: '+(d.research_needed?'needed':'not needed')+' · Review: '+(d.review_needed?'needed':'not needed')+'</p>';document.getElementById('startBox').classList.remove('hidden')}function cancelStart(){document.getElementById('startBox').classList.add('hidden');document.getElementById('preview').insertAdjacentHTML('beforeend','<p class="muted">Cancelled. Nothing changed.</p>')}async function confirmStart(){let d=await api('start',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project:document.getElementById('taskProject').value,goal:document.getElementById('goal').value,mode:document.getElementById('mode').value,providers:{},confirmed:true})});alert(d.started?'Task activated. No worker launched.':'Task was not activated.');load()}async function getContext(){let p=document.getElementById('contextProject').value,profile=document.getElementById('profile').value;let d=await api('context?project='+encodeURIComponent(p)+'&profile='+profile);lastContext=d.markdown;lastPackage=d.canonical_context;document.getElementById('contextText').value=lastContext;document.getElementById('handoffStatus').textContent='Preview only — no handoff record or worker dispatch exists.'}async function prepareHandoff(){let p=document.getElementById('contextProject').value,profile=document.getElementById('profile').value,dest=document.getElementById('destination').value;let d=await api('handoff?project='+encodeURIComponent(p)+'&profile='+profile+'&destination='+dest);lastContext=d.markdown;lastPackage=d.package;document.getElementById('contextText').value=lastContext;document.getElementById('handoffStatus').textContent='Package prepared for '+dest+'. No worker was launched and no governed handoff was persisted.'}function copyContext(){navigator.clipboard?.writeText(lastContext)}function downloadContext(kind){let content=kind==='json'?JSON.stringify(lastPackage,null,2):lastContext;let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([content],{type:kind==='json'?'application/json':'text/markdown'}));a.download='vidurai-context.'+kind;a.click()}async function activity(){let p=document.getElementById('activityProject').value;if(!p)return;let d=await api('project?project='+encodeURIComponent(p));document.getElementById('warnings').innerHTML=(d.warnings||[]).map(w=>'<div class="card warn"><b>What happened:</b> '+esc(w.code.replaceAll('_',' '))+'<p><b>Why it matters:</b> '+esc(w.message)+'</p><p><b>Recommended action:</b> '+esc(w.recommendation)+'</p></div>').join('')||'<p class="muted">No active governance warnings.</p>';document.getElementById('activityList').innerHTML='<div class="card"><h3>Activity</h3>'+list(d.activity,'No recorded task activity.')+list(d.ai_claims,'No AI claims.')+'</div>';document.getElementById('claimTarget').textContent=d.current_work.task?'Project: '+d.project+' · Task: '+d.current_work.task:'No current governed task is available for a claim target.'}async function importClaim(){let p=document.getElementById('activityProject').value;let d=await api('claim',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({project:p,result:document.getElementById('claim').value,source:document.getElementById('claimSource').value})});alert(d.message);activity()}async function reconcilePreview(){let r=await api('reconcile-preview?project='+encodeURIComponent(selected));let e=r.repository_evidence;alert('Repository preview — branch: '+(e.branch||'unavailable')+', revision: '+(e.head||'unavailable')+', changed files: '+(e.changed_file_count||0)+'. This is read-only. A working baseline is not founder acceptance.')}async function discover(){let root=document.getElementById('discoveryRoot').value;let d=await api('discovery?root='+encodeURIComponent(root));document.getElementById('discovered').innerHTML='<p class="muted">Maintained: '+d.maintained_count+' · Discovered: '+d.discovered_count+'</p>'+d.projects.map((x,i)=>'<div class="card"><b>'+esc(x.name)+' — '+esc(x.status)+'</b><p>'+esc(x.path)+'</p><p class="muted">'+esc(x.branch)+' · '+esc(x.last_activity||'No commit information')+'</p>'+(x.classification==='DISCOVERED'?'<button data-index="'+i+'">Add to Vidurai</button>':'')+'</div>').join('');document.querySelectorAll('#discovered button').forEach(b=>b.onclick=()=>onboardPreview(d.projects[Number(b.dataset.index)].path))}async function onboardPreview(path){let d=await api('onboarding-preview?path='+encodeURIComponent(path));alert('Proposed baseline for '+d.detected_from_repository.name+'. Detected repository facts are not confirmed product truth. Cancelled; no project was added.')}load();</script></body></html>""".replace("__FOUNDER_CSRF__", csrf_nonce)
