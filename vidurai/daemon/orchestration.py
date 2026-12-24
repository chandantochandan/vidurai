"""CTX-01 governed operating state, task, session, and handoff lifecycle."""
import hashlib
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from vidurai.storage.database import MemoryDatabase


def semantic_hash(value: Dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class OrchestrationService:
    """All operational mutations are explicit, versioned, and actor-queued."""
    def __init__(self, db: MemoryDatabase):
        self.db = db

    def _observe_live(self, project_scope: str, observation_type: str, provenance: str, **kwargs) -> None:
        """Best-effort DRAG-02 checkpoint hook; never blocks governed work."""
        try:
            from vidurai.daemon.drag_live import LiveDragService
            LiveDragService(self.db).observe(project_scope, observation_type, provenance, **kwargs)
        except Exception:
            # Advisory observation cannot change task/session/handoff semantics.
            pass

    def resolve_scope(self, scope: str) -> str:
        """Resolve only registered aliases or a contract's explicit canonical path."""
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT project_scope FROM project_scope_aliases WHERE alias = ?", (scope,)).fetchone()
            if row:
                return row["project_scope"]
            direct = conn.execute("SELECT 1 FROM operating_contracts WHERE contract_type='project' AND scope=? AND status='active'", (scope,)).fetchone()
            if direct:
                return scope
            if scope.startswith("/"):
                rows = conn.execute("""SELECT oc.scope, cv.content FROM operating_contracts oc
                    JOIN contract_versions cv ON cv.contract_id=oc.contract_id AND cv.version=oc.current_version
                    WHERE oc.contract_type='project' AND oc.status='active'""").fetchall()
                target = str(Path(scope).resolve())
                for candidate in rows:
                    content = json.loads(candidate["content"])
                    canonical = content.get("canonical_repository")
                    if canonical and str(Path(canonical).resolve()) == target:
                        return candidate["scope"]
        return scope

    def register_alias(self, project_scope: str, alias: str, provenance: str) -> None:
        self.db._enqueue("INSERT OR REPLACE INTO project_scope_aliases(alias, project_scope, provenance) VALUES (?, ?, ?)", (alias, project_scope, provenance)).result()

    def promote_state(self, project_scope: str, content: Dict[str, Any], provenance: str, confirmed_by: str) -> Dict[str, Any]:
        if not confirmed_by:
            raise ValueError("confirmed_by is required; repository evidence cannot promote state")
        scope = self.resolve_scope(project_scope)
        content_hash = semantic_hash(content)
        with self.db.get_connection_for_reading() as conn:
            old = conn.execute("SELECT state_id, state_version FROM project_current_states WHERE project_scope=?", (scope,)).fetchone()
        state_id = old["state_id"] if old else str(uuid.uuid4())
        version = (old["state_version"] + 1) if old else 1
        now = _now()
        queries = []
        if old:
            queries.append(("UPDATE project_current_states SET state_version=?, status='active', content=?, content_hash=?, provenance=?, confirmed_by=?, activated_at=? WHERE state_id=?", (version, json.dumps(content, sort_keys=True), content_hash, provenance, confirmed_by, now, state_id)))
        else:
            queries.append(("INSERT INTO project_current_states(state_id, project_scope, state_version, status, content, content_hash, provenance, confirmed_by, activated_at) VALUES (?, ?, ?, 'active', ?, ?, ?, ?, ?)", (state_id, scope, version, json.dumps(content, sort_keys=True), content_hash, provenance, confirmed_by, now)))
        queries.append(("INSERT INTO project_state_versions(version_id, state_id, state_version, content, content_hash, provenance, confirmed_by, activated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (str(uuid.uuid4()), state_id, version, json.dumps(content, sort_keys=True), content_hash, provenance, confirmed_by, now)))
        self.db._enqueue_transaction(queries).result()
        return self.get_current_state(scope) or {}

    def get_current_state(self, project_scope: str) -> Optional[Dict[str, Any]]:
        scope = self.resolve_scope(project_scope)
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM project_current_states WHERE project_scope=? AND status='active'", (scope,)).fetchone()
        if not row:
            return None
        result = json.loads(row["content"])
        result.update({k: row[k] for k in ("state_id", "project_scope", "state_version", "content_hash", "provenance", "confirmed_by", "created_at", "activated_at")})
        return result

    def create_task(self, project_scope: str, title: str, objective: str, requested_role: str, approved_scope: List[str], acceptance_criteria: List[str], constraints: List[str], forbidden_scope: List[str], provenance: str) -> Dict[str, Any]:
        scope = self.resolve_scope(project_scope)
        content = {"project_scope": scope, "title": title, "objective": objective, "requested_role": requested_role, "approved_scope": approved_scope, "acceptance_criteria": acceptance_criteria, "constraints": constraints, "forbidden_scope": forbidden_scope, "source_provenance": provenance}
        task_id = str(uuid.uuid4())
        self.db._enqueue("""INSERT INTO governed_tasks(task_id, project_scope, title, objective, requested_role, approved_scope, acceptance_criteria, constraints_json, forbidden_scope_json, source_provenance, approval_state, content_hash) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'draft', ?)""", (task_id, scope, title, objective, requested_role, json.dumps(approved_scope), json.dumps(acceptance_criteria), json.dumps(constraints), json.dumps(forbidden_scope), provenance, semantic_hash(content))).result()
        return self.get_task(task_id) or {}

    def approve_task(self, task_id: str, approved_by: str) -> Dict[str, Any]:
        if not approved_by:
            raise ValueError("approved_by is required")
        self.db._enqueue("UPDATE governed_tasks SET approval_state='approved' WHERE task_id=? AND approval_state='draft'", (task_id,)).result()
        result = self.get_task(task_id) or {}
        if result: self._observe_live(result["project_scope"], "human_decision", "task approved by " + approved_by, task_id=task_id, details={"decision": "task_approved", "approved_by": approved_by})
        return result

    def get_task(self, task_id: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM governed_tasks WHERE task_id=?", (task_id,)).fetchone()
        return self._task_row(row) if row else None

    def get_current_task(self, project_scope: str) -> Dict[str, Any]:
        scope = self.resolve_scope(project_scope)
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM governed_tasks WHERE project_scope=? AND approval_state='approved' ORDER BY created_at DESC LIMIT 1", (scope,)).fetchone()
        return self._task_row(row) if row else {"status": "no_approved_task"}

    def _task_row(self, row) -> Dict[str, Any]:
        result = dict(row)
        for key in ("approved_scope", "acceptance_criteria", "constraints_json", "forbidden_scope_json"):
            result[key.replace("_json", "")] = json.loads(result.pop(key))
        return result

    def start_session(self, client_id: str, agent_identity: str, role: str, project_scope: str, task_id: Optional[str] = None) -> Dict[str, Any]:
        from vidurai.core.preflight import assert_core_preflight
        assert_core_preflight(self.db)
        
        scope = self.resolve_scope(project_scope)
        if task_id:
            task = self.get_task(task_id)
            if not task or task["approval_state"] != "approved":
                raise ValueError("session task must be explicitly approved")
        session_id = str(uuid.uuid4())
        self.db._enqueue("INSERT INTO agent_sessions(session_id, client_id, agent_identity, role, project_scope, task_id, session_state) VALUES (?, ?, ?, ?, ?, ?, 'new')", (session_id, client_id, agent_identity, role, scope, task_id)).result()
        result = self.get_session(session_id) or {}
        self._observe_live(scope, "implementation_change", "agent session started", task_id=task_id, session_id=session_id, details={"session_started": True})
        return result

    def acknowledge_session(self, session_id: str, baseline_hash: str, context_hash: str) -> Dict[str, Any]:
        self.db._enqueue("UPDATE agent_sessions SET known_baseline_hash=?, last_context_hash=?, session_state='context_ready', last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (baseline_hash, context_hash, session_id)).result()
        # Acknowledgement is a receipt, not another delivery.  Delivery is
        # observed by the assignment path with its full/delta semantics.
        return self.get_session(session_id) or {}

    def get_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM agent_sessions WHERE session_id=?", (session_id,)).fetchone()
        return dict(row) if row else None

    def create_handoff(self, handoff_type: str, project_scope: str, to_role: str, content: Dict[str, Any], provenance: str, task_id: Optional[str] = None, from_session_id: Optional[str] = None) -> Dict[str, Any]:
        if handoff_type not in {"task", "work_completion", "review", "decision_delta", "research_completion"}:
            raise ValueError("unsupported handoff type")
        for forbidden in ("raw_terminal_log", "terminal_log"):
            content.pop(forbidden, None)
        handoff_id = str(uuid.uuid4())
        scope = self.resolve_scope(project_scope)
        self.db._enqueue("INSERT INTO handoff_capsules(handoff_id, handoff_type, project_scope, task_id, from_session_id, to_role, content, content_hash, provenance, status) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'ready')", (handoff_id, handoff_type, scope, task_id, from_session_id, to_role, json.dumps(content, sort_keys=True), semantic_hash(content), provenance)).result()
        result = self.get_handoff(handoff_id) or {}
        try:
            from vidurai.daemon.drag_live import LiveDragService
            LiveDragService(self.db).observe_handoff(result)
        except Exception:
            pass
        return result

    def add_handoff_evidence(self, handoff_id: str, evidence_type: str, content: str, provenance: str) -> None:
        self.db._enqueue("INSERT INTO handoff_evidence(evidence_id, handoff_id, evidence_type, content, provenance) VALUES (?, ?, ?, ?, ?)", (str(uuid.uuid4()), handoff_id, evidence_type, content, provenance)).result()

    def get_handoff(self, handoff_id: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM handoff_capsules WHERE handoff_id=?", (handoff_id,)).fetchone()
            evidence = conn.execute("SELECT evidence_type, content, provenance, created_at FROM handoff_evidence WHERE handoff_id=? ORDER BY created_at, evidence_id", (handoff_id,)).fetchall()
        if not row:
            return None
        result = dict(row); result["content"] = json.loads(result["content"]); result["evidence"] = [dict(e) for e in evidence]
        return result

    def acknowledge_handoff(self, handoff_id: str, session_id: str) -> Dict[str, Any]:
        self.db._enqueue_transaction([("UPDATE handoff_capsules SET status='acknowledged', acknowledged_at=? WHERE handoff_id=?", (_now(), handoff_id)), ("UPDATE agent_sessions SET last_handoff_consumed=?, last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (handoff_id, session_id))]).result()
        result = self.get_handoff(handoff_id) or {}
        try:
            from vidurai.daemon.drag_live import LiveDragService
            LiveDragService(self.db).observe_handoff(result, consumed_by=session_id)
        except Exception:
            pass
        return result

    def export_handoff_markdown(self, handoff_id: str) -> str:
        handoff = self.get_handoff(handoff_id)
        if not handoff:
            raise ValueError("handoff not found")
        lines = ["> Vidurai governed handoff. Evidence and claims remain distinct.", "", f"## {handoff['handoff_type'].replace('_', ' ').title()}", f"- Project: {handoff['project_scope']}", f"- To role: {handoff['to_role']}", f"- Content hash: `{handoff['content_hash']}`", "", "## Context"]
        for key, value in handoff["content"].items():
            lines.append(f"- **{key}**: {json.dumps(value, ensure_ascii=False) if not isinstance(value, str) else value}")
        if handoff["evidence"]:
            lines += ["", "## Evidence"]
            for item in handoff["evidence"]:
                lines.append(f"- **{item['evidence_type']}**: {item['content']} ({item['provenance']})")
        return "\n".join(lines) + "\n"
