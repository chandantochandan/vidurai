"""DRAG-02 checkpoint-driven normalization and advisory task-health loop."""
import json
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from vidurai.daemon.orchestration import OrchestrationService, semantic_hash
from vidurai.daemon.project_drag import ProjectDragService
from vidurai.storage.database import MemoryDatabase


OBSERVATION_TYPES = {
    "implementation_change", "test_run", "review", "approval_request", "approval_result", "handoff",
    "context_delivery", "context_repeat", "scope_change", "blocker", "completion_claim", "human_decision", "execution_update", "research_completion",
}
CHECKPOINTS = OBSERVATION_TYPES
EVIDENCE_TYPE_MAP = {
    "test_run": "test_run", "review": "review", "approval_request": "approval_request",
    "scope_change": "scope_activity", "context_delivery": "context_request", "context_repeat": "context_request", "implementation_change": "scope_activity",
    "blocker": "scope_activity", "approval_result": "repository_activity", "human_decision": "repository_activity", "execution_update": "execution_update",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class LiveDragService:
    """Converts existing governed checkpoints into small reusable observation links."""
    def __init__(self, db: MemoryDatabase):
        self.db = db
        self.orchestration = OrchestrationService(db)
        self.drag = ProjectDragService(db)

    def observe(self, project_scope: str, observation_type: str, provenance: str, *, task_id: Optional[str] = None,
                session_id: Optional[str] = None, evidence_refs: Optional[List[str]] = None, scope_delta: Optional[str] = None,
                context_hash: Optional[str] = None, baseline_hash: Optional[str] = None, risk_tags: Optional[List[str]] = None,
                acceptance_criteria_refs: Optional[List[str]] = None, material_change: bool = False,
                details: Optional[Dict[str, Any]] = None, refresh: bool = True) -> Dict[str, Any]:
        if observation_type not in OBSERVATION_TYPES:
            raise ValueError("unsupported drag observation type")
        scope = self.orchestration.resolve_scope(project_scope)
        session = self.orchestration.get_session(session_id) if session_id else None
        task_id = task_id or (session.get("task_id") if session else None)
        if task_id and not self.orchestration.get_task(task_id):
            raise ValueError("task_id must refer to a governed task")
        # A repeat is evidence only when stable context was actually delivered
        # again.  A same-session delta (including an unchanged delta) cites the
        # baseline deliberately and must not become a repetition advisory.
        if observation_type == "context_delivery" and baseline_hash and session:
            delivery = (details or {}).get("delivery_mode", "full")
            with self.db.get_connection_for_reading() as conn:
                prior = conn.execute("SELECT 1 FROM project_drag_observations WHERE session_id=? AND baseline_hash=? AND observation_type IN ('context_delivery', 'context_repeat') LIMIT 1", (session_id, baseline_hash)).fetchone()
            exception = any((details or {}).get(key) for key in ("human_requested", "explicit_resend", "stale_refresh", "role_changed", "valid_refresh_reason"))
            if prior and delivery == "full" and not exception:
                observation_type = "context_repeat"
        observation_id = str(uuid.uuid4())
        refs, risks, criteria = evidence_refs or [], risk_tags or [], acceptance_criteria_refs or []
        self.db._enqueue("""INSERT INTO project_drag_observations(observation_id, project_scope, task_id, session_id, client_id, agent_role, observation_type, evidence_refs, scope_delta, context_hash, baseline_hash, risk_tags, acceptance_criteria_refs, material_change, provenance)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (observation_id, scope, task_id, session_id, session.get("client_id") if session else None, session.get("role") if session else None,
             observation_type, json.dumps(refs), scope_delta, context_hash, baseline_hash, json.dumps(risks), json.dumps(criteria), int(material_change), provenance)).result()
        payload = dict(details or {}); payload.update({"risk_tags": risks, "material_change": material_change, "acceptance_criteria_refs": criteria})
        if observation_type == "context_repeat": payload.update({"acknowledged_baseline": True, "baseline_hash": baseline_hash, "delivery_mode": "full"})
        elif observation_type == "context_delivery" and baseline_hash:
            payload.update({
                "acknowledged_baseline": bool(session and session.get("known_baseline_hash") == baseline_hash),
                "baseline_hash": baseline_hash,
                "delivery_mode": payload.get("delivery_mode", "full"),
            })
        if observation_type == "scope_change": payload.update({"outside_approved_scope": bool(scope_delta)})
        if observation_type in EVIDENCE_TYPE_MAP:
            evidence = self.drag.record_evidence(scope, EVIDENCE_TYPE_MAP[observation_type], payload, provenance, task_id, session_id)
            refs = sorted(set(refs + [evidence["evidence_id"]]))
        result = {"observation_id": observation_id, "project": scope, "task_id": task_id, "session_id": session_id,
                  "observation_type": observation_type, "evidence_refs": refs, "material_change": material_change, "provenance": provenance}
        if refresh and task_id and observation_type in CHECKPOINTS:
            result["task_health"] = self.refresh_health(scope, task_id, "automatic checkpoint: " + observation_type)
        return result

    def observe_handoff(self, handoff: Dict[str, Any], consumed_by: Optional[str] = None) -> Dict[str, Any]:
        material = bool(handoff.get("evidence")) or handoff.get("handoff_type") in {"work_completion", "decision_delta"}
        return self.observe(handoff["project_scope"], "handoff", "governed handoff", task_id=handoff.get("task_id"),
            session_id=consumed_by or handoff.get("from_session_id"), evidence_refs=[handoff["handoff_id"]], material_change=material,
            details={"handoff_type": handoff.get("handoff_type"), "content_hash": handoff.get("content_hash")})

    def _observations(self, scope: str, task_id: Optional[str]) -> List[Dict[str, Any]]:
        query, params = "SELECT * FROM project_drag_observations WHERE project_scope=?", [scope]
        if task_id: query += " AND (task_id=? OR task_id IS NULL)"; params.append(task_id)
        query += " ORDER BY observed_at, rowid"
        with self.db.get_connection_for_reading() as conn: rows = conn.execute(query, params).fetchall()
        items = [dict(row) for row in rows]
        for item in items:
            for key in ("evidence_refs", "risk_tags", "acceptance_criteria_refs"): item[key] = json.loads(item[key])
            item["material_change"] = bool(item["material_change"])
        return items

    def refresh_health(self, project_scope: str, task_id: Optional[str] = None, provenance: str = "manual refresh") -> Dict[str, Any]:
        scope = self.orchestration.resolve_scope(project_scope)
        task = self.orchestration.get_task(task_id) if task_id else self.orchestration.get_current_task(scope)
        if not task or task.get("status") == "no_approved_task":
            return {"project": scope, "task_id": None, "status": "awaiting_human_decision", "reason": "no approved task"}
        task_id, observations = task["task_id"], self._observations(scope, task["task_id"])
        assessment = self.drag.assess(scope, task_id, persist=True)
        active = [f for f in assessment["findings"] if f["resolution_state"] == "unresolved" and f["advisory_state"] != "legitimate_expansion"]
        legitimate = [f for f in assessment["findings"] if f["advisory_state"] == "legitimate_expansion" or f["resolution_state"] == "legitimate"]
        blockers = [o for o in observations if o["observation_type"] == "blocker"]
        risk = sorted({tag for item in observations for tag in item["risk_tags"]})
        progress = self.drag.acceptance_progress(scope, task_id)
        status = "blocked" if blockers else ("potential_drag" if any(f["advisory_state"] == "potential_drag" for f in active) else ("needs_attention" if active else ("legitimate_expansion" if legitimate else "on_track")))
        if status == "on_track" and any(o["observation_type"] == "approval_request" for o in observations): status = "awaiting_human_decision"
        with self.db.get_connection_for_reading() as conn:
            awaiting_human = conn.execute("SELECT 1 FROM agent_sessions WHERE project_scope=? AND task_id=? AND session_state='awaiting_human_decision' AND role IN ('implementation_executor', 'research_narrative') LIMIT 1", (scope, task_id)).fetchone()

        from vidurai.daemon.workflow import WorkLifecycleService
        wf = WorkLifecycleService(self.db).get_workflow_position(scope)
        if status == "on_track" and (awaiting_human or wf.get("human_decision_required")):
            status = "awaiting_human_decision"
        recommendation = (active[0]["recommended_fastest_safe_path"] if active else ("Resolve the recorded blocker." if blockers else ("Record the governed human decision." if status == "awaiting_human_decision" else ("Continue targeted validation." if legitimate else "Continue within the approved task."))))
        refs = sorted({ref for observation in observations for ref in observation["evidence_refs"]})
        eta_updates = [o for o in observations if o["observation_type"] == "execution_update"]
        content = {"project": scope, "task_id": task_id, "status": status, "agent_sessions": sorted({o["session_id"] for o in observations if o["session_id"]}),
                   "scope_adherence": "outside_scope" if any(o["scope_delta"] for o in observations) else "within_recorded_scope",
                   "acceptance_progress": progress, "active_drag_findings": [f["finding_id"] for f in active], "legitimate_expansions": [f["finding_id"] for f in legitimate],
                   "blockers": [o["observation_id"] for o in blockers], "current_risk": risk, "recommended_fastest_safe_path": recommendation,
                   "human_decision_required": bool(active) or status == "awaiting_human_decision", "eta_growth": "unavailable" if len(eta_updates) < 2 else "evidence_recorded", "evidence_refs": refs, "updated_at": _now()}
        encoded, digest = json.dumps(content, sort_keys=True), semantic_hash(content)
        with self.db.get_connection_for_reading() as conn: old = conn.execute("SELECT health_id, content_hash FROM project_task_health WHERE project_scope=? AND task_id=?", (scope, task_id)).fetchone()
        health_id = old["health_id"] if old else str(uuid.uuid4())
        if not old:
            self.db._enqueue_transaction([("INSERT INTO project_task_health(health_id, project_scope, task_id, status, content, content_hash, provenance, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)", (health_id, scope, task_id, status, encoded, digest, provenance, _now())), ("INSERT INTO project_task_health_history(history_id, health_id, status, content_hash, provenance) VALUES (?, ?, ?, ?, ?)", (str(uuid.uuid4()), health_id, status, digest, provenance))]).result()
        elif old["content_hash"] != digest:
            self.db._enqueue_transaction([("UPDATE project_task_health SET status=?, content=?, content_hash=?, provenance=?, updated_at=? WHERE health_id=?", (status, encoded, digest, provenance, _now(), health_id)), ("INSERT INTO project_task_health_history(history_id, health_id, status, content_hash, provenance) VALUES (?, ?, ?, ?, ?)", (str(uuid.uuid4()), health_id, status, digest, provenance))]).result()
        return self.get_task_health(scope, task_id) or content

    def get_task_health(self, project_scope: str, task_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        scope = self.orchestration.resolve_scope(project_scope)
        if not task_id:
            task = self.orchestration.get_current_task(scope); task_id = task.get("task_id") if task else None
        if not task_id: return None
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM project_task_health WHERE project_scope=? AND task_id=?", (scope, task_id)).fetchone()
        if not row: return None
        content = json.loads(row["content"]); content.update({"health_id": row["health_id"], "updated_at": row["updated_at"], "provenance": row["provenance"]})
        return content

    def active_advisories(self, project_scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        return [f for f in self.drag.get_findings(project_scope, task_id) if f["resolution_state"] == "unresolved"]

    def export_report(self, project_scope: str, task_id: Optional[str] = None, output_format: str = "markdown") -> str:
        health = self.get_task_health(project_scope, task_id) or self.refresh_health(project_scope, task_id, "report refresh")
        advisories = self.active_advisories(project_scope, health.get("task_id"))
        if output_format == "json": return json.dumps({"task_health": health, "advisories": advisories}, indent=2)
        lines = ["# Vidurai Task Health", "", f"- Project: {health['project']}", f"- Task: {health.get('task_id') or 'none'}", f"- Status: {health['status'].upper()}", f"- Recommendation: {health.get('recommended_fastest_safe_path', 'Await explicit task approval.')}", f"- Human decision required: {'Yes' if health.get('human_decision_required') else 'No'}", "", "## Evidence"]
        lines += [f"- {ref}" for ref in health.get("evidence_refs", [])] or ["- No relevant evidence recorded."]
        if advisories:
            lines += ["", "## Active advisories"]
            for finding in advisories: lines.append(f"- **{finding['category']}**: {finding['why_flagged']} Recommendation: {finding['recommended_fastest_safe_path']}")
        return "\n".join(lines) + "\n"
