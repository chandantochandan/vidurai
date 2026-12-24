"""Personal Maintainer V1: derived, local-first project continuity views.

This module deliberately owns no project truth.  It reads the existing
contracts, accepted states, governed tasks, evidence, handoffs, DRAG findings,
and (where available) repository state to give a founder a compact view of
what is actually known.  Repository observations and AI claims are never
promoted to accepted state here.
"""
from __future__ import annotations

import json
import subprocess
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional

from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.capsules.contract_service import ContractService
from vidurai.daemon.capsules.contracts import ContractType
from vidurai.daemon.project_drag import ProjectDragService
from vidurai.storage.database import MemoryDatabase


EXECUTION_MODES = ("auto", "lean", "guarded", "strict")
HIGH_RISK_TERMS = {
    "authentication", "authorization", "credential", "security", "payment",
    "production", "database", "migration", "deploy", "release", "privacy",
    "tenant", "backup", "data loss",
}
EDITORIAL_TERMS = {
    "scripture", "sacred", "canonical", "source text", "translation",
    "transliteration", "editorial", "authenticity",
}


def _text(value: Any) -> str:
    """Return deterministic, bounded text suitable for matching only."""
    return json.dumps(value, ensure_ascii=False, sort_keys=True).lower()


def _first(values: Iterable[Any], default: Optional[str] = None) -> Optional[str]:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return default


class MaintainerService:
    """Read-only human-facing projections over existing Vidurai truth."""

    def __init__(
        self,
        db: MemoryDatabase,
        run_command: Callable[..., subprocess.CompletedProcess] = subprocess.run,
        checkout_root: Optional[Path] = None,
    ) -> None:
        self.db = db
        self.orchestration = OrchestrationService(db)
        self.drag = ProjectDragService(db)
        self._run_command = run_command
        self._checkout_root = checkout_root or Path("/Users/chandan/Developer")

    # ------------------------------------------------------------------
    # Identity and evidence
    # ------------------------------------------------------------------
    def _project_contracts(self) -> List[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """SELECT oc.scope, oc.name, cv.content
                   FROM operating_contracts oc
                   JOIN contract_versions cv
                     ON cv.contract_id=oc.contract_id AND cv.version=oc.current_version
                   WHERE oc.contract_type='project' AND oc.status='active'
                   ORDER BY oc.scope"""
            ).fetchall()
        result: List[Dict[str, Any]] = []
        for row in rows:
            content = json.loads(row["content"])
            # Test/sandbox state is governed but is not a founder-maintained
            # project dashboard entry.
            if str(row["scope"]).startswith("/sandbox/") or content.get("project_identity") == "sandbox":
                continue
            result.append({"scope": row["scope"], "contract_name": row["name"], "content": content})
        return result

    def _project(self, identifier: str) -> Dict[str, Any]:
        requested = identifier.strip()
        lowered = requested.casefold()
        for project in self._project_contracts():
            content = project["content"]
            names = {
                str(project["scope"]),
                str(content.get("project_identity", "")),
                str(content.get("display_name", "")),
                str(content.get("naming_and_branding", {}).get("public_application_name", "")),
                str(content.get("naming_and_branding", {}).get("repository_display_name", "")),
                str(content.get("canonical_repository", "")),
            }
            if any(lowered == name.casefold() for name in names if name):
                return project
        resolved = self.orchestration.resolve_scope(requested)
        for project in self._project_contracts():
            if project["scope"] == resolved:
                return project
        raise ValueError(f"No maintained project matches '{identifier}'.")

    @staticmethod
    def _display_name(project: Dict[str, Any]) -> str:
        content = project["content"]
        return _first(
            (
                content.get("display_name"),
                content.get("naming_and_branding", {}).get("public_application_name"),
                content.get("project_identity"),
                project["scope"],
            ),
            project["scope"],
        ) or project["scope"]

    @staticmethod
    def _repository_path(content: Dict[str, Any]) -> Optional[str]:
        repository = content.get("canonical_repository")
        if isinstance(repository, str) and repository:
            return repository
        # This repository is an explicit activation target for Maintainer V1.
        # Swarajya deliberately has no equivalent fallback: its path must come
        # from governed or local evidence rather than a guess.
        if content.get("project_identity") == "vidurai":
            canonical = Path("/Users/chandan/Developer/vidurai")
            if canonical.exists():
                return str(canonical)
        return None

    def _git(self, repository: Path, *args: str) -> Optional[str]:
        try:
            completed = self._run_command(
                ["git", "-C", str(repository), *args],
                check=False,
                capture_output=True,
                text=True,
                timeout=5,
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return completed.stdout.rstrip() if completed.returncode == 0 else None

    def _repository_identity_candidates(self, project: Dict[str, Any]) -> List[Dict[str, str]]:
        """Find local checkout candidates from remote identity, never directory name."""
        identity = str(project["content"].get("project_identity", project["scope"])).casefold()
        if not self._checkout_root.exists():
            return []
        candidates: List[Dict[str, str]] = []
        for child in sorted(self._checkout_root.iterdir(), key=lambda value: value.name.casefold()):
            if not (child / ".git").exists():
                continue
            remote = self._git(child, "remote", "get-url", "origin")
            if not remote:
                continue
            normalized = remote.removesuffix(".git").replace(":", "/").rstrip("/").casefold()
            remote_name = normalized.rsplit("/", 1)[-1]
            if remote_name == identity:
                candidates.append({"repository": str(child), "remote": remote})
        return candidates

    def resolve_repository_identity(self, project: str) -> Dict[str, Any]:
        """Resolve a missing canonical repository only from a unique Git remote match."""
        item = self._project(project)
        recorded = self._repository_path(item["content"])
        if recorded:
            return {"status": "recorded", "repository": recorded, "candidates": []}
        candidates = self._repository_identity_candidates(item)
        if len(candidates) == 1:
            return {"status": "proven", "repository": candidates[0]["repository"], "remote": candidates[0]["remote"], "candidates": candidates}
        return {
            "status": "blocked" if candidates else "unresolved",
            "repository": None,
            "candidates": candidates,
            "reason": "Multiple remote-identity matches require a founder choice." if len(candidates) > 1 else "No local checkout is proven by project and Git remote identity.",
        }

    def record_repository_identity(self, project: str) -> Dict[str, Any]:
        """Persist a uniquely proven repository path as a versioned project-contract fact."""
        item = self._project(project)
        resolution = self.resolve_repository_identity(item["scope"])
        if resolution["status"] == "recorded":
            return resolution
        if resolution["status"] != "proven":
            raise ValueError(resolution["reason"])
        contracts = ContractService(self.db)
        contract = contracts.get_active_contract(ContractType.PROJECT, item["scope"])
        if not contract:
            raise ValueError("No active project contract can record the repository identity.")
        content = dict(item["content"])
        content["canonical_repository"] = resolution["repository"]
        content["canonical_repository_remote"] = resolution["remote"]
        contracts.supersede_contract(
            contract.contract_id,
            content,
            "founder",
            "Maintainer reconciliation: uniquely proven local Git remote identity.",
        )
        return {**resolution, "status": "recorded"}

    def _working_baseline(self, scope: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                """SELECT source_id, metadata, observed_at FROM work_evidence_links
                   WHERE project_scope=? AND source_type='repository_working_baseline'
                     AND status='linked' ORDER BY observed_at DESC, link_id DESC LIMIT 1""",
                (scope,),
            ).fetchone()
        if not row:
            return None
        return {"source_id": row["source_id"], "observed_at": row["observed_at"], **json.loads(row["metadata"])}

    def repository_evidence(self, repository: Optional[str], scope: Optional[str] = None) -> Dict[str, Any]:
        """Read Git state only.  Failures are evidence-unavailable, never errors."""
        result: Dict[str, Any] = {
            "kind": "repository_evidence",
            "repository": repository,
            "exists": False,
            "git_repository": False,
            "branch": None,
            "head": None,
            "clean": None,
            "changed_files": [],
            "changed_file_count": 0,
            "latest_commit": None,
            "note": "Repository evidence does not establish founder acceptance.",
        }
        if not repository:
            result["note"] = "No canonical repository path is recorded."
            return result
        root = Path(repository)
        result["exists"] = root.exists()
        if not root.exists():
            result["note"] = "Recorded repository path is not available locally."
            return result
        if not (root / ".git").exists():
            result["note"] = "Repository path exists, but Git metadata is unavailable."
            return result

        branch = self._git(root, "branch", "--show-current")
        head = self._git(root, "rev-parse", "HEAD")
        porcelain = self._git(root, "status", "--porcelain")
        latest = self._git(root, "log", "-1", "--format=%s")
        remote = self._git(root, "remote", "get-url", "origin")
        changed_files = [line[3:] for line in (porcelain or "").splitlines() if len(line) > 3]
        result.update(
            {
                "git_repository": head is not None,
                "branch": branch or "detached",
                "head": head,
                "clean": porcelain == "" if porcelain is not None else None,
                "remote": remote,
                "changed_files": changed_files[:12],
                "changed_file_count": len(changed_files),
                "latest_commit": latest,
            }
        )
        if scope:
            baseline = self._working_baseline(scope)
            result["working_baseline"] = baseline
            if baseline:
                baseline_head = baseline.get("head")
                commits = self._git(root, "rev-list", "--count", f"{baseline_head}..{head}") if baseline_head and head else None
                result["commits_since_baseline"] = int(commits) if commits and commits.isdigit() else None
                baseline_files = list(baseline.get("changed_files", []))
                current_state = {"head": head, "branch": branch or "detached", "changed_files": changed_files}
                result["activity_detected"] = current_state != {"head": baseline.get("head"), "branch": baseline.get("branch"), "changed_files": baseline_files}
                if result["commits_since_baseline"]:
                    committed_files = self._git(root, "diff", "--name-only", f"{baseline_head}..{head}") or ""
                    result["changed_files"] = list(dict.fromkeys(changed_files + committed_files.splitlines()))[:12]
            else:
                result["commits_since_baseline"] = None
                result["activity_detected"] = bool(changed_files)
        return result

    def reconcile(self, project: str, confirm: bool = False) -> Dict[str, Any]:
        """Inspect repository delta; confirmation records evidence only, never acceptance."""
        item = self._project(project)
        resolution = self.resolve_repository_identity(item["scope"])
        if resolution["status"] == "blocked":
            return {"project": self._display_name(item), "status": "blocked", "repository_identity": resolution, "confirmed": False}
        repository = resolution.get("repository") or self._repository_path(item["content"])
        evidence = self.repository_evidence(repository, item["scope"])
        result: Dict[str, Any] = {
            "project": self._display_name(item),
            "status": "preview",
            "repository_identity": resolution,
            "repository_evidence": evidence,
            "accepted_truth_changed": False,
            "confirmed": False,
        }
        if not confirm:
            return result
        if resolution["status"] == "proven":
            resolution = self.record_repository_identity(item["scope"])
            repository = resolution["repository"]
            evidence = self.repository_evidence(repository, item["scope"])
        if not evidence.get("git_repository"):
            raise ValueError("A Git repository is required to record a working baseline.")
        metadata = {
            "repository": repository,
            "branch": evidence["branch"],
            "head": evidence["head"],
            "changed_files": evidence["changed_files"],
            "changed_file_count": evidence["changed_file_count"],
        }
        self.db._enqueue(
            """INSERT INTO work_evidence_links(link_id, project_scope, task_id, session_id, source_type, source_id, metadata, material_change, status, provenance)
               VALUES (?, ?, NULL, NULL, 'repository_working_baseline', ?, ?, 0, 'linked', ?)""",
            (str(uuid.uuid4()), item["scope"], evidence["head"] or "no-head", json.dumps(metadata, sort_keys=True), "founder-confirmed maintainer reconciliation"),
        ).result()
        return {
            **result,
            "status": "recorded",
            "repository_identity": resolution,
            "repository_evidence": self.repository_evidence(repository, item["scope"]),
            "confirmed": True,
        }

    # ------------------------------------------------------------------
    # Existing governed state projections
    # ------------------------------------------------------------------
    def _tasks(self, scope: str) -> List[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                "SELECT * FROM governed_tasks WHERE project_scope=? ORDER BY created_at DESC, task_id DESC",
                (scope,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            for source, target in (
                ("approved_scope", "approved_scope"),
                ("acceptance_criteria", "acceptance_criteria"),
                ("constraints_json", "constraints"),
                ("forbidden_scope_json", "forbidden_scope"),
            ):
                item[target] = json.loads(item.pop(source))
            result.append(item)
        return result

    @staticmethod
    def _terminal_decision(content: Dict[str, Any]) -> Optional[str]:
        """Classify an explicit governed decision, never a free-form claim."""
        decision = content.get("human_decision", content.get("decision", content.get("decision_delta")))
        if not isinstance(decision, dict):
            return None
        raw = decision.get("decision", decision.get("outcome", decision.get("status", "")))
        normalized = str(raw).casefold().replace("-", "_").replace(" ", "_")
        if normalized in {"", "pending", "not_generated", "not_requested"}:
            return None
        if any(token in normalized for token in ("reject", "revoke", "declin", "withhold", "fail")):
            return "rejected"
        if any(token in normalized for token in ("accept", "approv", "complete", "confirm")):
            return "accepted"
        mapping = decision.get("acceptance_criteria_mapping")
        if isinstance(mapping, dict) and mapping:
            values = []
            for value in mapping.values():
                values.append(str(value.get("status", "")) if isinstance(value, dict) else str(value))
            if values and all(value.casefold() in {"human_accepted", "accepted", "pass", "passed"} for value in values):
                return "accepted"
        return None

    def _decision_resolution(self, scope: str, task_id: str) -> Optional[Dict[str, Any]]:
        """Return the latest governed terminal decision for a task, if any."""
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """SELECT content, created_at FROM handoff_capsules
                   WHERE project_scope=? AND task_id=? AND handoff_type='decision_delta'
                   ORDER BY created_at DESC, handoff_id DESC""",
                (scope, task_id),
            ).fetchall()
        for row in rows:
            resolution = self._terminal_decision(json.loads(row["content"]))
            if resolution:
                return {"status": resolution, "at": row["created_at"]}
        return None

    def _project_level_task_resolution(self, scope: str, task: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Recognise a later project-level governed decision that names this task.

        Some early pilot records wrote a founder decision at project scope while
        retaining a task-scoped review handoff.  The later decision is preserved
        as history, but it must supersede the old actionable projection.
        """
        short_title = task["title"].split("—", 1)[0].strip().casefold()
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """SELECT content, created_at FROM handoff_capsules
                   WHERE project_scope=? AND task_id IS NULL AND handoff_type='decision_delta'
                   ORDER BY created_at DESC, handoff_id DESC""",
                (scope,),
            ).fetchall()
        for row in rows:
            content = json.loads(row["content"])
            accepted = content.get("accepted")
            if not isinstance(accepted, dict):
                continue
            names = {str(key).casefold() for key in accepted}
            if task["task_id"].casefold() in names or short_title in names:
                return {"status": "accepted", "at": row["created_at"], "source": "project_decision"}
        return None

    def _historical_decisions(self, scope: str) -> List[Dict[str, Any]]:
        """Expose resolved decisions only in detail/debug projections."""
        entries = []
        for task in self._tasks(scope):
            resolution = self._decision_resolution(scope, task["task_id"]) or self._project_level_task_resolution(scope, task)
            if resolution or task["approval_state"] == "completed":
                entries.append({
                    "task": task["title"],
                    "resolution": (resolution or {"status": "completed", "at": task.get("completed_at")})["status"],
                    "at": (resolution or {"status": "completed", "at": task.get("completed_at")})["at"],
                })
        return sorted(entries, key=lambda item: item.get("at") or "", reverse=True)[:8]

    def _deferred_work(self, scope: str) -> List[str]:
        """Read explicit founder-deferred items from terminal decision deltas."""
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """SELECT content FROM handoff_capsules
                   WHERE project_scope=? AND handoff_type='decision_delta'
                   ORDER BY created_at DESC, handoff_id DESC""",
                (scope,),
            ).fetchall()
        deferred: List[str] = []
        for row in rows:
            content = json.loads(row["content"])
            decision = content.get("human_decision")
            if not isinstance(decision, dict) or self._terminal_decision(content) is None:
                continue
            for item in decision.get("deferred", []):
                if isinstance(item, str) and item not in deferred:
                    deferred.append(item)
        return deferred

    def _task_state(self, scope: str, task: Dict[str, Any]) -> Dict[str, Any]:
        task_id = task["task_id"]
        with self.db.get_connection_for_reading() as conn:
            health = conn.execute(
                "SELECT status, content, updated_at FROM project_task_health WHERE project_scope=? AND task_id=?",
                (scope, task_id),
            ).fetchone()
            sessions = conn.execute(
                """SELECT session_state FROM agent_sessions
                   WHERE project_scope=? AND task_id=? ORDER BY last_seen DESC, started_at DESC""",
                (scope, task_id),
            ).fetchall()
            founder_handoff = conn.execute(
                """SELECT handoff_type FROM handoff_capsules
                   WHERE project_scope=? AND task_id=? AND to_role='founder' AND status='ready'
                   ORDER BY created_at DESC LIMIT 1""",
                (scope, task_id),
            ).fetchone()
        health_content = json.loads(health["content"]) if health else {}
        session_states = {row["session_state"] for row in sessions}
        decision_resolution = self._decision_resolution(scope, task_id) or self._project_level_task_resolution(scope, task)
        if task["approval_state"] == "completed":
            status = "completed"
        elif decision_resolution:
            # A terminal decision on the same governed task supersedes an
            # earlier founder-request handoff.  Keep that request in history,
            # but never report it as current attention.
            status = "resolved"
        elif (health and health["status"] == "awaiting_human_decision") or "awaiting_human_decision" in session_states or founder_handoff:
            status = "awaiting_human_decision"
        elif "blocked" in session_states or (health and health["status"] == "blocked"):
            status = "blocked"
        elif "change_required" in session_states:
            status = "change_required"
        elif "awaiting_review" in session_states:
            status = "awaiting_review"
        elif session_states & {"working", "context_ready", "new"}:
            status = "active"
        elif task["approval_state"] == "approved":
            status = "approved_not_started"
        else:
            status = task["approval_state"]
        return {
            "status": status,
            "health": health_content,
            "health_status": health["status"] if health else None,
            "updated_at": health["updated_at"] if health else None,
            "decision_resolution": decision_resolution,
        }

    @staticmethod
    def _explicit_activation(task: Dict[str, Any]) -> bool:
        try:
            provenance = json.loads(task.get("source_provenance", ""))
        except (TypeError, json.JSONDecodeError):
            return False
        return provenance.get("kind") == "maintainer_task_activation"

    def _current_task(self, scope: str) -> Optional[Dict[str, Any]]:
        current_state = self.orchestration.get_current_state(scope) or {}
        marked_task_id = current_state.get("current_task_id")
        if isinstance(marked_task_id, str):
            marked = self.orchestration.get_task(marked_task_id)
            if marked and marked["project_scope"] == scope and marked["approval_state"] == "approved":
                return {**marked, "maintainer_state": {**self._task_state(scope, marked), "status": "active"}}
        candidates: List[Dict[str, Any]] = []
        for task in self._tasks(scope):
            state = self._task_state(scope, task)
            if task.get("title", "").strip() and state["status"] not in {"completed", "resolved", "draft", "rejected", "superseded", "orphaned"}:
                candidates.append({**task, "maintainer_state": state})
        if not candidates:
            return None
        # A founder explicitly activated task is the current human work item.
        # It supersedes old nonterminal pilot records in this projection without
        # deleting or rewriting their governed history.
        explicitly_activated = [task for task in candidates if self._explicit_activation(task)]
        if explicitly_activated:
            return max(explicitly_activated, key=lambda task: (task.get("created_at") or "", task["task_id"]))
        priority = {
            "awaiting_human_decision": 0,
            "blocked": 1,
            "change_required": 2,
            "awaiting_review": 3,
            "active": 4,
            "approved_not_started": 5,
        }
        # Without an explicit activation marker, newest approved work is the
        # founder-visible task to approve or activate; stale sessions cannot
        # steal the projection.
        approved = [task for task in candidates if task["approval_state"] == "approved"]
        if approved:
            return max(approved, key=lambda task: (task.get("created_at") or "", task["task_id"]))
        return min(candidates, key=lambda task: priority.get(task["maintainer_state"]["status"], 9))

    def _recent_activity(self, scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        clauses = ["project_scope=?"]
        parameters: List[Any] = [scope]
        if task_id:
            clauses.append("task_id=?")
            parameters.append(task_id)
        where = " AND ".join(clauses)
        with self.db.get_connection_for_reading() as conn:
            links = conn.execute(
                f"SELECT source_type, source_id, material_change, observed_at FROM work_evidence_links WHERE {where} AND status='linked' ORDER BY observed_at DESC LIMIT 6",
                parameters,
            ).fetchall()
            handoffs = conn.execute(
                f"SELECT handoff_type, to_role, created_at FROM handoff_capsules WHERE {where} ORDER BY created_at DESC LIMIT 6",
                parameters,
            ).fetchall()
        entries = [
            {"kind": "evidence", "summary": f"{row['source_type'].replace('_', ' ')} recorded", "at": row["observed_at"], "material": bool(row["material_change"])}
            for row in links
        ]
        entries.extend(
            {"kind": "handoff", "summary": f"{row['handoff_type'].replace('_', ' ')} prepared for {row['to_role'].replace('_', ' ')}", "at": row["created_at"], "material": True}
            for row in handoffs
        )
        return sorted(entries, key=lambda item: item["at"], reverse=True)[:8]

    def _ai_claims(self, scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Expose the existence of claims without presenting them as truth."""
        query = "SELECT claimed_status, created_at FROM agent_work_reports WHERE project_scope=?"
        params: List[Any] = [scope]
        if task_id:
            query += " AND task_id=?"
            params.append(task_id)
        query += " ORDER BY created_at DESC LIMIT 5"
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(query, params).fetchall()
        return [
            {
                "kind": "ai_claim",
                "summary": f"Agent claimed {row['claimed_status'].replace('_', ' ')}; evidence and acceptance remain separate.",
                "at": row["created_at"],
            }
            for row in rows
        ]

    def drag_signals(self, project: str, observed: Optional[Dict[str, Any]] = None) -> List[Dict[str, str]]:
        """Surface deterministic DRAG signals; never infer an LLM's intentions."""
        item = self._project(project)
        scope, content = item["scope"], item["content"]
        observed = observed or {}
        signals: List[Dict[str, str]] = []
        accepted = _text(content.get("frozen_decisions", [])) + _text(self.orchestration.get_current_state(scope) or {})
        if observed.get("proposes_reopen") and accepted:
            signals.append({"code": "REOPENING_ACCEPTED_DECISION", "message": "An accepted decision is being reconsidered without recorded new evidence.", "recommendation": "Continue from accepted truth or record the concrete new evidence."})
        if observed.get("research_requested") and (observed.get("direction_exists") or observed.get("restore_existing")):
            signals.append({"code": "UNNECESSARY_RESEARCH", "message": "The requested direction is already available in governed context.", "recommendation": "Use the accepted direction and proceed with the minimum necessary work."})
        if observed.get("outside_scope"):
            signals.append({"code": "SCOPE_EXPANSION", "message": "Observed work is outside the stated task scope.", "recommendation": "Return to the approved task or request an explicit scope decision."})
        if observed.get("repeat_review_no_new_evidence"):
            signals.append({"code": "REPEATED_REVIEW_LOOP", "message": "A review is repeating without a new defect or new evidence.", "recommendation": "Use the existing review result; request a delta review only for new evidence."})
        if observed.get("work_cycles_without_progress"):
            signals.append({"code": "NO_MEANINGFUL_PROGRESS", "message": "Multiple work cycles show no meaningful evidence or state change.", "recommendation": "Stop the loop and identify the concrete blocker or next smallest action."})
        if observed.get("asks_human_to_check") and observed.get("tooling_can_resolve"):
            signals.append({"code": "HUMAN_ESCALATION_NOT_REQUIRED", "message": "The requested human check can be resolved from available tooling or project context.", "recommendation": "Perform the bounded verification and report evidence instead of escalating."})
        if observed.get("unresolved_decision"):
            signals.append({"code": "GENUINE_HUMAN_DECISION", "message": "A product, content, or architecture choice is not resolved by accepted project truth.", "recommendation": "Surface the decision and its options to the founder; do not manufacture a choice."})
        # Existing unresolved DRAG findings are already governed observations.
        for finding in self.drag.get_findings(scope):
            if finding.get("resolution_state") != "unresolved":
                continue
            mapping = {
                "scope_expansion": "SCOPE_EXPANSION",
                "accepted_architecture_reopened": "REOPENING_ACCEPTED_DECISION",
                "redundant_review": "REPEATED_REVIEW_LOOP",
            }
            code = mapping.get(finding.get("category"))
            if code and not any(signal["code"] == code for signal in signals):
                signals.append({"code": code, "message": finding["why_flagged"], "recommendation": finding["recommended_fastest_safe_path"]})
        return signals

    def snapshot(self, project: str) -> Dict[str, Any]:
        item = self._project(project)
        scope, content = item["scope"], item["content"]
        accepted_state = self.orchestration.get_current_state(scope) or {}
        task = self._current_task(scope)
        repository_resolution = self.resolve_repository_identity(scope)
        repository = self.repository_evidence(repository_resolution.get("repository") or self._repository_path(content), scope)
        signals = self.drag_signals(scope)
        current_status = task["maintainer_state"]["status"] if task else "idle"
        human_attention: List[Dict[str, str]] = []
        if task and current_status == "awaiting_human_decision":
            human_attention.append({"kind": "founder_decision", "summary": f"A founder decision is pending for {task['title']}."})
        if task and current_status == "blocked":
            human_attention.append({"kind": "blocker", "summary": f"{task['title']} is blocked by recorded task state."})
        for signal in signals:
            if signal["code"] in {"GENUINE_HUMAN_DECISION", "SCOPE_EXPANSION"}:
                human_attention.append({"kind": signal["code"].lower(), "summary": signal["message"]})
        repository_activity = bool(repository.get("activity_detected"))
        if current_status == "blocked":
            health = "blocked"
        elif human_attention or signals or current_status in {"awaiting_review", "change_required"}:
            health = "attention"
        elif task:
            health = "working"
        elif repository_activity:
            health = "untracked_work"
        else:
            health = "idle"
        if current_status == "awaiting_human_decision":
            next_action = "Record the governed founder decision; no implementation is authorised by this status alone."
        elif current_status == "blocked":
            next_action = "Resolve the recorded blocker before continuing work."
        elif task:
            next_action = f"Continue the approved task: {task['title']}."
        elif repository_activity:
            next_action = "Reconcile the repository evidence or start an explicitly governed task."
        else:
            next_action = "No approved task is active. Review accepted state before proposing the next task."
        completed = [task_item["title"] for task_item in self._tasks(scope) if task_item["approval_state"] == "completed"][:5]
        accepted_work = completed or next(
            (
                value
                for value in (
                    accepted_state.get("accepted_completed_work"),
                    accepted_state.get("recent_relevant_accepted_changes"),
                    content.get("accepted_work_packages"),
                )
                if value
            ),
            [],
        )
        if not isinstance(accepted_work, list):
            accepted_work = [accepted_work]
        return {
            "identity": {"name": self._display_name(item), "scope": scope, "mission": content.get("mission"), "repository": repository.get("repository")},
            "accepted_project_truth": accepted_state,
            "ai_claims": self._ai_claims(scope, task["task_id"] if task else None),
            "historical_decisions": self._historical_decisions(scope),
            "repository_evidence": repository,
            "repository_identity": repository_resolution,
            "current_state": {
                "phase": _first((accepted_state.get("current_phase"), accepted_state.get("current_milestone"), accepted_state.get("current_accepted_project_state", {}).get("current_phase"), content.get("current_roadmap", {}).get("phase"))),
                "task": task,
                "task_status": current_status,
                "recent_accepted_work": accepted_work,
                "completed_tasks": completed,
                "deferred_work": self._deferred_work(scope),
            },
            "human_attention": human_attention,
            "next_action": next_action,
            "health": health,
            "no_drift": list(dict.fromkeys(content.get("frozen_decisions", []) + content.get("development_constraints", []) + content.get("forbidden_changes", [])))[:12],
            "recent_activity": self._recent_activity(scope, task["task_id"] if task else None),
            "drag_signals": signals,
        }

    # ------------------------------------------------------------------
    # Task recommendation and continuation
    # ------------------------------------------------------------------
    def task_intake(self, project: str, goal: str, mode: str = "auto") -> Dict[str, Any]:
        if mode not in EXECUTION_MODES:
            raise ValueError(f"mode must be one of: {', '.join(EXECUTION_MODES)}")
        item = self._project(project)
        content, scope = item["content"], item["scope"]
        normalized_goal = goal.lower()
        high_risk = sorted(term for term in HIGH_RISK_TERMS if term in normalized_goal)
        editorial = sorted(term for term in EDITORIAL_TERMS if term in normalized_goal)
        restore_existing = any(term in normalized_goal for term in ("restore", "existing", "fix", "regression"))
        mandatory_strict = bool(content.get("mandatory_execution_mode") == "strict" or content.get("mandatory_safety_gates"))
        unknown_direction = any(term in normalized_goal for term in ("which direction", "choose architecture", "decide architecture", "what should we build"))
        # Classify the proposed task, not the project's whole domain.  A
        # non-sacred copy-only correction must not inherit scripture-content
        # governance merely because its project contains sacred material.
        copy_only_ui = (
            any(term in normalized_goal for term in ("typo", "label", "copy", "wording"))
            and any(term in normalized_goal for term in ("ui", "screen", "button", "label"))
            and any(term in normalized_goal for term in ("no behavior", "without changing any behavior", "non-sacred"))
        )
        substantive_editorial = bool(editorial) and not copy_only_ui

        if mandatory_strict or substantive_editorial:
            recommendation, reason = "strict", "The project contract requires content/editorial authority before changing this category of work."
        elif mode != "auto":
            recommendation, reason = mode, "Founder-selected execution mode override."
        elif high_risk:
            recommendation, reason = "guarded", f"The task includes higher-risk terms: {', '.join(high_risk)}."
        else:
            recommendation, reason = "lean", "The task is bounded and does not carry a recorded operational or content-risk trigger."

        research_required = bool(substantive_editorial and not restore_existing) or unknown_direction
        review_required = recommendation in {"guarded", "strict"}
        human_required = unknown_direction or (bool(substantive_editorial) and not restore_existing)
        capabilities = ["implementation"]
        if research_required:
            capabilities.insert(0, "research")
        if review_required:
            capabilities.append("independent review")
        signals = self.drag_signals(scope, {
            "proposes_reopen": any(term in normalized_goal for term in ("reopen", "reconsider", "redesign")),
            "research_requested": "research" in normalized_goal,
            "direction_exists": restore_existing,
            "restore_existing": restore_existing,
            "unresolved_decision": human_required,
        })
        relevant_context = {
            "accepted_decisions": content.get("frozen_decisions", []),
            "constraints": content.get("development_constraints", []) + content.get("content_or_domain_rules", []),
            "forbidden_changes": content.get("forbidden_changes", []),
        }
        reopening = any(signal["code"] == "REOPENING_ACCEPTED_DECISION" for signal in signals)
        return {
            "project": {"name": self._display_name(item), "scope": scope},
            "understood_goal": goal,
            "relevant_context": relevant_context,
            "missing_information": ["Founder decision required before direction can be selected."] if human_required else [],
            "risk": "high" if high_risk else ("editorial" if editorial else "low"),
            "recommended_execution_mode": recommendation.upper(),
            "disposition": "CONTINUE_ACCEPTED_DIRECTION" if reopening else "START_NEW_TASK",
            "why": reason,
            "capabilities": capabilities,
            "research_required": research_required,
            "independent_review_required": review_required,
            "human_decision_required_now": human_required,
            "minimum_context_package": {
                "goal": goal,
                "accepted_decisions": relevant_context["accepted_decisions"],
                "constraints": relevant_context["constraints"],
                "do_not_reopen": relevant_context["accepted_decisions"],
            },
            "drag_signals": signals,
        }

    def start_task(self, project: str, goal: str, mode: str = "auto") -> Dict[str, Any]:
        """Create and approve a founder-confirmed current task without launching an agent."""
        intake = self.task_intake(project, goal, mode)
        if intake["human_decision_required_now"]:
            raise ValueError("This goal needs a founder direction decision before it can become a task.")
        context = intake["minimum_context_package"]
        provenance = json.dumps({
            "kind": "maintainer_task_activation",
            "confirmed_by": "founder",
            "execution_mode": intake["recommended_execution_mode"],
            "disposition": intake["disposition"],
        }, sort_keys=True)
        task = self.orchestration.create_task(
            intake["project"]["scope"],
            goal,
            goal,
            "implementation_executor",
            [goal],
            ["Complete the founder-approved goal while preserving recorded constraints."],
            context["constraints"] + [f"Selected execution mode: {intake['recommended_execution_mode']}"],
            context["do_not_reopen"],
            provenance,
        )
        approved = self.orchestration.approve_task(task["task_id"], "founder")
        return {"task": approved, "intake": intake, "agent_started": False}

    def continuation(self, project: str) -> Dict[str, Any]:
        snapshot = self.snapshot(project)
        task = snapshot["current_state"]["task"]
        if not task:
            return {
                "project": snapshot["identity"]["name"],
                "task": None,
                "accepted_direction": snapshot["accepted_project_truth"],
                "current_repository_state": snapshot["repository_evidence"],
                "work_completed": snapshot["current_state"]["recent_accepted_work"],
                "remaining_work": [],
                "known_blockers": [],
                "do_not_reopen": snapshot["no_drift"][:6],
                "next_action": snapshot["next_action"],
                "note": "No active task is inferred. This capsule does not invent one.",
            }
        state = task["maintainer_state"]["status"]
        activity = self._recent_activity(snapshot["identity"]["scope"], task["task_id"])
        remaining = []
        if state == "awaiting_human_decision":
            remaining.append("Wait for the governed founder decision; do not begin implementation from this capsule.")
        elif state == "blocked":
            remaining.append("Resolve the recorded blocker before resuming execution.")
        else:
            remaining.append(f"Continue the approved task within its acceptance criteria: {task['title']}.")
        return {
            "project": snapshot["identity"]["name"],
            # Keep the governed task's identity and its requested outcome
            # separate.  ``goal`` remains for old consumers, but portable
            # Human Control surfaces must use ``title`` and ``objective``.
            "task": {"title": task["title"], "objective": task["objective"], "goal": task["objective"], "status": state},
            "accepted_direction": snapshot["accepted_project_truth"],
            "current_repository_state": snapshot["repository_evidence"],
            "work_completed": activity,
            "repository_delta": snapshot["repository_evidence"],
            "remaining_work": remaining,
            "known_blockers": [entry["summary"] for entry in snapshot["human_attention"] if entry["kind"] == "blocker"],
            "do_not_reopen": snapshot["no_drift"][:6],
            "no_drift_rules": snapshot["no_drift"][:6],
            "next_action": snapshot["next_action"],
            "model_neutral": True,
        }

    def projects(self) -> List[Dict[str, Any]]:
        return [self.snapshot(project["scope"]) for project in self._project_contracts()]

    def next_actions(self) -> List[Dict[str, str]]:
        items = []
        for snapshot in self.projects():
            items.append({
                "project": snapshot["identity"]["name"],
                "health": snapshot["health"],
                "next_action": snapshot["next_action"],
                "human_attention": "; ".join(item["summary"] for item in snapshot["human_attention"]) or "None",
            })
        order = {"blocked": 0, "attention": 1, "working": 2, "untracked_work": 3, "idle": 4}
        return sorted(items, key=lambda item: (order[item["health"]], item["project"].casefold()))


def render_snapshot(snapshot: Dict[str, Any], verbose: bool = False) -> str:
    """Founder-oriented rendering; identifiers remain in JSON/debug output only."""
    identity = snapshot["identity"]
    current = snapshot["current_state"]
    lines = [f"{identity['name']} — {snapshot['health'].replace('_', ' ').upper()}"]
    if identity.get("mission"):
        lines.append(identity["mission"])
    if current.get("phase"):
        lines.append(f"Current state: {current['phase']}")
    task = current.get("task")
    if task:
        lines.append(f"Current task: {task['title']} ({current['task_status'].replace('_', ' ')})")
    else:
        lines.append("Current task: No approved task is active.")
    repository = snapshot["repository_evidence"]
    if snapshot["health"] == "untracked_work":
        if repository.get("changed_file_count"):
            lines.append(f"Ungoverned repository activity: {repository['changed_file_count']} uncommitted change(s) are evidence only and have not been accepted as project truth.")
        elif repository.get("commits_since_baseline"):
            lines.append(f"Ungoverned repository activity: {repository['commits_since_baseline']} commit(s) since the recorded working baseline are evidence only and have not been accepted as project truth.")
    if current.get("recent_accepted_work"):
        lines.append("Recent accepted work: " + "; ".join(str(item) for item in current["recent_accepted_work"][:3]))
    elif current.get("completed_tasks"):
        lines.append("Recently completed: " + "; ".join(current["completed_tasks"][:3]))
    if current.get("deferred_work"):
        lines.append("Deferred: " + "; ".join(current["deferred_work"][:3]))
    if snapshot.get("ai_claims"):
        lines.append("AI claims: " + "; ".join(item["summary"] for item in snapshot["ai_claims"][:2]))
    attention = snapshot["human_attention"]
    lines.append("Human attention: " + ("; ".join(item["summary"] for item in attention) if attention else "Nothing pending."))
    lines.append(f"Next: {snapshot['next_action']}")
    if snapshot["no_drift"]:
        lines.append("Do not reopen: " + "; ".join(snapshot["no_drift"][:3]))
    if repository.get("git_repository"):
        cleanliness = "clean" if repository.get("clean") else "has uncommitted changes"
        lines.append(f"Repository evidence: {repository.get('branch')} at {(repository.get('head') or '')[:12]} ({cleanliness}).")
    else:
        identity = snapshot.get("repository_identity", {})
        if identity.get("status") == "blocked":
            lines.append("Repository evidence: Canonical repository identity is blocked by multiple remote matches.")
        elif identity.get("status") == "proven":
            lines.append("Repository evidence: A local repository is uniquely proven by Git remote identity; use reconcile --confirm to record it.")
        else:
            lines.append(f"Repository evidence: {repository['note']}")
    if verbose:
        lines.append("\nEvidence boundary: repository observations and AI claims do not establish accepted project truth.")
    return "\n".join(lines)


def render_continuation(capsule: Dict[str, Any]) -> str:
    lines = [f"# Continue {capsule['project']}", ""]
    task = capsule.get("task")
    if task:
        lines.extend(["## Task", task["goal"], "", "## Status", task["status"].replace("_", " ")])
    else:
        lines.extend(["## Status", capsule.get("note", "No active task.")])
    accepted = capsule.get("accepted_direction", {})
    direction = _first((accepted.get("current_phase"), accepted.get("current_milestone"), accepted.get("product_mission")))
    if direction:
        lines.extend(["", "## Accepted direction", direction])
    repository = capsule.get("current_repository_state", {})
    if repository.get("git_repository"):
        cleanliness = "clean" if repository.get("clean") else "has uncommitted changes"
        lines.extend(["", "## Current repository state", f"{repository.get('branch')} at {(repository.get('head') or '')[:12]} ({cleanliness})."])
        if repository.get("changed_files"):
            lines.append("Relevant changed files: " + ", ".join(repository["changed_files"][:6]))
        if repository.get("commits_since_baseline"):
            lines.append(f"Commits since working baseline: {repository['commits_since_baseline']}")
    lines.extend(["", "## Work completed"])
    completed = capsule.get("work_completed", [])
    if completed:
        for item in completed[:6]:
            lines.append(f"- {item['summary']}" if isinstance(item, dict) else f"- {item}")
    else:
        lines.append("- No task-specific progress is recorded.")
    lines.extend(["", "## Remaining work"])
    if capsule["remaining_work"]:
        lines.extend(f"- {item}" for item in capsule["remaining_work"])
    else:
        lines.append("- None recorded.")
    if capsule.get("known_blockers"):
        lines.extend(["", "## Known blockers"])
        lines.extend(f"- {item}" for item in capsule["known_blockers"])
    lines.extend(["", "## Do not reopen"])
    if capsule["do_not_reopen"]:
        lines.extend(f"- {item}" for item in capsule["do_not_reopen"])
    else:
        lines.append("- No project-specific rule recorded.")
    lines.extend(["", "## Next action", capsule["next_action"]])
    return "\n".join(lines)
