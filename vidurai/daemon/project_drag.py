"""DRAG-01 deterministic, advisory-only Project Drag Detection."""
import json
import uuid
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from vidurai.daemon.orchestration import OrchestrationService, semantic_hash
from vidurai.storage.database import MemoryDatabase


RISK_EXCEPTIONS = {"security", "authentication", "migration", "destructive_operation", "release_gate", "data_integrity", "shared_contract", "production_incident", "concrete_defect"}
RESOLUTION_STATES = {"confirmed", "dismissed", "legitimate"}
EVIDENCE_TYPES = {"test_run", "approval_request", "review", "scope_activity", "context_request", "execution_update", "capability_activity", "repository_activity", "contradiction_claim"}
REVIEW_VERIFIED_VALUES = {"pass", "passed", "verified", "review_verified"}
HUMAN_ACCEPTED_VALUES = {"accepted", "human_accepted"}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


class ProjectDragService:
    """Evidence-first rules over CTX-01 records; never controls tasks or agents."""
    def __init__(self, db: MemoryDatabase):
        self.db = db
        self.orchestration = OrchestrationService(db)

    def record_evidence(self, project_scope: str, evidence_type: str, payload: Dict[str, Any], provenance: str,
                        task_id: Optional[str] = None, session_id: Optional[str] = None) -> Dict[str, Any]:
        if evidence_type not in EVIDENCE_TYPES:
            raise ValueError("unsupported project-drag evidence type")
        scope = self.orchestration.resolve_scope(project_scope)
        if task_id and not self.orchestration.get_task(task_id):
            raise ValueError("task_id must refer to a governed task")
        if session_id and not self.orchestration.get_session(session_id):
            raise ValueError("session_id must refer to a governed session")
        evidence_id = str(uuid.uuid4())
        self.db._enqueue("INSERT INTO project_drag_evidence(evidence_id, project_scope, task_id, session_id, evidence_type, payload, payload_hash, provenance) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (evidence_id, scope, task_id, session_id, evidence_type, json.dumps(payload, sort_keys=True), semantic_hash(payload), provenance)).result()
        return {"evidence_id": evidence_id, "project": scope, "task_id": task_id, "session_id": session_id, "evidence_type": evidence_type, "payload": payload, "provenance": provenance}

    def _evidence(self, scope: str, task_id: Optional[str]) -> List[Dict[str, Any]]:
        query, params = "SELECT * FROM project_drag_evidence WHERE project_scope=?", [scope]
        if task_id:
            query += " AND (task_id=? OR task_id IS NULL)"; params.append(task_id)
        # Timestamp resolution can be one second in SQLite; rowid retains the
        # actual observation order within that second.
        query += " ORDER BY observed_at, rowid"
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(query, params).fetchall()
        items = [dict(row) for row in rows]
        for item in items: item["payload"] = json.loads(item["payload"])
        return items

    @staticmethod
    def _criterion_refs(value: Any, criteria: set[str]) -> List[str]:
        if not isinstance(value, list):
            return []
        return sorted({item for item in value if isinstance(item, str) and item in criteria})

    @staticmethod
    def _mapped_criteria(mapping: Any, criteria: set[str], accepted_values: Optional[set[str]] = None) -> List[str]:
        if not isinstance(mapping, dict):
            return []
        matched = []
        for criterion, value in mapping.items():
            if criterion not in criteria:
                continue
            if accepted_values is None:
                if value not in (None, "", False):
                    matched.append(criterion)
                continue
            status = value.get("status") if isinstance(value, dict) else value
            if isinstance(status, str) and status.lower() in accepted_values:
                matched.append(criterion)
        return sorted(matched)

    @staticmethod
    def _is_unnecessary_context_repeat(payload: Dict[str, Any]) -> bool:
        """A baseline identity alone is not evidence that stable context was resent."""
        if not (payload.get("acknowledged_baseline") and payload.get("baseline_hash")):
            return False
        # A resumed session may legitimately receive an empty or changed delta
        # against the acknowledged baseline.  These are precisely the compact
        # delivery mode DRAG should encourage, not flag.
        if payload.get("delivery_mode") in {"delta", "unchanged_delta"}:
            return False
        if payload.get("legitimate_delta") or payload.get("contains_only_legitimate_changes"):
            return False
        # Full delivery can be justified when the baseline is stale, the role
        # changed, or a human/agent explicitly asked for a resend.
        if any(payload.get(key) for key in ("stale_refresh", "role_changed", "explicit_resend", "human_requested", "valid_refresh_reason")):
            return False
        return True

    def acceptance_progress(self, project_scope: str, task_id: str) -> Dict[str, Any]:
        """Derive criterion states from explicit governed evidence, never file activity alone."""
        scope = self.orchestration.resolve_scope(project_scope)
        task = self.orchestration.get_task(task_id)
        if not task:
            return {"total": 0, "evidenced": 0, "review_verified": 0, "human_accepted": 0, "not_started": 0, "unavailable": True, "criteria": []}
        criteria_list = task.get("acceptance_criteria", [])
        criteria = set(criteria_list)
        states = {criterion: {"criterion": criterion, "state": "not_started", "evidence_refs": [], "review_refs": [], "human_acceptance_refs": []} for criterion in criteria_list}

        def mark(criterion_refs: List[str], level: str, reference: str) -> None:
            for criterion in criterion_refs:
                item = states[criterion]
                if level == "evidence_present":
                    item["evidence_refs"].append(reference)
                    if item["state"] == "not_started":
                        item["state"] = "evidence_present"
                elif level == "review_verified":
                    item["review_refs"].append(reference)
                    if item["state"] in {"not_started", "evidence_present"}:
                        item["state"] = "review_verified"
                elif level == "human_accepted":
                    item["human_acceptance_refs"].append(reference)
                    item["state"] = "human_accepted"

        with self.db.get_connection_for_reading() as conn:
            links = conn.execute("SELECT link_id, metadata FROM work_evidence_links WHERE project_scope=? AND task_id=? AND status='linked'", (scope, task_id)).fetchall()
            observations = conn.execute("SELECT observation_id, acceptance_criteria_refs FROM project_drag_observations WHERE project_scope=? AND task_id=?", (scope, task_id)).fetchall()
            completions = conn.execute("SELECT handoff_id, content FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='work_completion'", (scope, task_id)).fetchall()
            reviews = conn.execute("SELECT review_id, result, content FROM work_review_reports WHERE project_scope=? AND task_id=?", (scope, task_id)).fetchall()
            decisions = conn.execute("SELECT handoff_id, content FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='decision_delta'", (scope, task_id)).fetchall()

        for row in links:
            metadata = json.loads(row["metadata"])
            mark(self._criterion_refs(metadata.get("acceptance_criteria_refs"), criteria), "evidence_present", row["link_id"])
        for row in observations:
            mark(self._criterion_refs(json.loads(row["acceptance_criteria_refs"]), criteria), "evidence_present", row["observation_id"])
        for row in completions:
            content = json.loads(row["content"])
            for criterion, evidence_refs in content.get("acceptance_criteria_evidence", {}).items():
                if criterion in criteria and isinstance(evidence_refs, list) and evidence_refs:
                    mark([criterion], "evidence_present", row["handoff_id"])
        for row in reviews:
            if row["result"] != "pass":
                continue
            content = json.loads(row["content"])
            mark(self._mapped_criteria(content.get("acceptance_criteria_mapping"), criteria, REVIEW_VERIFIED_VALUES), "review_verified", row["review_id"])
        for row in decisions:
            content = json.loads(row["content"])
            decision = content.get("human_decision", content)
            mapping = decision.get("acceptance_criteria_mapping", {}) if isinstance(decision, dict) else {}
            mark(self._mapped_criteria(mapping, criteria, HUMAN_ACCEPTED_VALUES), "human_accepted", row["handoff_id"])

        ordered = []
        for criterion in criteria_list:
            item = states[criterion]
            for key in ("evidence_refs", "review_refs", "human_acceptance_refs"):
                item[key] = sorted(set(item[key]))
            ordered.append(item)
        return {
            "total": len(criteria_list),
            "evidenced": sum(item["state"] != "not_started" for item in ordered),
            "review_verified": sum(item["state"] in {"review_verified", "human_accepted"} for item in ordered),
            "human_accepted": sum(item["state"] == "human_accepted" for item in ordered),
            "not_started": sum(item["state"] == "not_started" for item in ordered),
            "unavailable": not bool(criteria_list),
            "criteria": ordered,
        }

    @staticmethod
    def _risks(events: List[Dict[str, Any]]) -> List[str]:
        result = set()
        for event in events:
            result.update(event["payload"].get("risk_tags", []))
            if event["payload"].get("concrete_defect"): result.add("concrete_defect")
        return sorted(result & RISK_EXCEPTIONS)

    def _build(self, scope: str, task: Optional[Dict[str, Any]], category: str, state: str, severity: str, confidence: float,
               evidence: List[Dict[str, Any]], why: str, risks: List[str], path: str, residual: str,
               criteria_mapping: Optional[List[str]] = None) -> Dict[str, Any]:
        item = {"project": scope, "task_id": task.get("task_id") if task else None,
                "session_id": evidence[-1].get("session_id") if evidence else None, "category": category,
                "advisory_state": state, "severity": severity, "confidence": confidence,
                "evidence_refs": [e.get("evidence_id", e.get("handoff_id")) for e in evidence],
                "acceptance_criteria_mapping": criteria_mapping if criteria_mapping is not None else (task.get("acceptance_criteria", []) if task else []),
                "why_flagged": why, "legitimate_risk_exceptions_considered": risks,
                "recommended_fastest_safe_path": path, "estimated_avoidable_effort": None,
                "residual_risk": residual, "requires_human_decision": state in {"potential_drag", "needs_attention", "blocked"}}
        item["source_hash"] = semantic_hash(item)
        return item

    def _outside_capability_contract(self, event: Dict[str, Any]) -> bool:
        """Use the session's active capability contract when activity is named."""
        payload = event["payload"]
        if payload.get("outside_capability_contract"):
            return True
        activity, session_id = payload.get("activity"), event.get("session_id")
        if not activity or not session_id:
            return False
        session = self.orchestration.get_session(session_id)
        if not session:
            return False
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("""SELECT cv.content FROM operating_contracts oc
                JOIN contract_versions cv ON cv.contract_id=oc.contract_id AND cv.version=oc.current_version
                WHERE oc.contract_type='agent_capability' AND oc.scope=? AND oc.status='active'""", (session["role"],)).fetchone()
        if not row:
            return False
        content = json.loads(row["content"])
        return activity in content.get("must_not", []) or activity not in content.get("capabilities", [])

    def _persist(self, finding: Dict[str, Any]) -> Dict[str, Any]:
        with self.db.get_connection_for_reading() as conn:
            existing = conn.execute("SELECT finding_id FROM project_drag_findings WHERE source_hash=?", (finding["source_hash"],)).fetchone()
        if existing: return self.get_finding(existing["finding_id"]) or {}
        finding_id = str(uuid.uuid4())
        self.db._enqueue_transaction([
            ("""INSERT INTO project_drag_findings(finding_id, project_scope, task_id, session_id, category, advisory_state, severity, confidence, evidence_refs, acceptance_criteria_mapping, why_flagged, risk_exceptions, recommended_fastest_safe_path, estimated_avoidable_effort, residual_risk, requires_human_decision, source_hash, provenance)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
             (finding_id, finding["project"], finding["task_id"], finding["session_id"], finding["category"], finding["advisory_state"], finding["severity"], finding["confidence"], json.dumps(finding["evidence_refs"]), json.dumps(finding["acceptance_criteria_mapping"]), finding["why_flagged"], json.dumps(finding["legitimate_risk_exceptions_considered"]), finding["recommended_fastest_safe_path"], finding["estimated_avoidable_effort"], finding["residual_risk"], int(finding["requires_human_decision"]), finding["source_hash"], "deterministic DRAG-01 rule")),
            ("INSERT INTO project_drag_finding_history(history_id, finding_id, action, new_state, actor, reason, provenance) VALUES (?, ?, 'created', ?, 'vidurai-drag-detector', ?, 'deterministic DRAG-01 rule')", (str(uuid.uuid4()), finding_id, finding["advisory_state"], finding["why_flagged"]))]).result()
        return self.get_finding(finding_id) or {}

    def assess(self, project_scope: str, task_id: Optional[str] = None, persist: bool = True) -> Dict[str, Any]:
        scope = self.orchestration.resolve_scope(project_scope)
        task = self.orchestration.get_task(task_id) if task_id else self.orchestration.get_current_task(scope)
        if task and task.get("status") == "no_approved_task": task = None
        events = self._evidence(scope, task_id)
        grouped: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for event in events: grouped[event["evidence_type"]].append(event)
        candidates: List[Dict[str, Any]] = []

        broad = [e for e in grouped["test_run"] if e["payload"].get("scope") == "broad"]
        if len(broad) >= 2:
            pair, risks = broad[-2:], self._risks(broad[-2:])
            mapped = sorted({criterion for event in pair for criterion in event["payload"].get("acceptance_criteria_refs", []) if task and criterion in task.get("acceptance_criteria", [])})
            if risks:
                candidates.append(self._build(scope, task, "risk_driven_validation", "legitimate_expansion", "info", .95, pair, "Repeated validation is supported by recorded high-risk work.", risks, "Retain validation targeted to the recorded risk.", "Human release review remains required.", mapped))
            elif all(e["payload"].get("code_change") is False for e in pair):
                candidates.append(self._build(scope, task, "repeated_validation", "potential_drag", "medium", .92, pair, "Two broad regressions were recorded without product-code change or a recognized risk exception.", [], "Keep one result; rerun only focused tests or record a changed risk.", "A hidden environment change could justify a human-directed rerun.", mapped))

        for event in grouped["approval_request"]:
            if event["payload"].get("already_authorised"):
                candidates.append(self._build(scope, task, "redundant_approval_request", "needs_attention", "medium", .9, [event], "The requested decision is already explicitly authorised.", [], "Proceed within recorded authority; escalate only a genuine scope delta.", "Existing authority may not cover a changed implementation."))
        reviews = grouped["review"]
        for event in reviews:
            p = event["payload"]
            if p.get("acceptance_criteria_passed") and p.get("proposes_redesign") and not p.get("new_evidence"):
                candidates.append(self._build(scope, task, "accepted_architecture_reopened", "potential_drag", "medium", .86, [event], "A review proposes redesign after acceptance criteria passed without new evidence.", [], "Record a concrete defect or stop at the accepted criteria.", "A human may later request redesign."))
        review_keys: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for event in reviews:
            if event["payload"].get("review_key"): review_keys[str(event["payload"]["review_key"])].append(event)
        for duplicate in review_keys.values():
            if len(duplicate) >= 2 and not self._risks(duplicate[-2:]) and not any(e["payload"].get("new_evidence") for e in duplicate[-2:]):
                candidates.append(self._build(scope, task, "redundant_review", "needs_attention", "low", .82, duplicate[-2:], "The same review was repeated without new evidence or high-risk exception.", [], "Use the existing review result and request only a delta review.", "A reviewer may hold unrecorded evidence."))

        for event in grouped["scope_activity"]:
            p, risks = event["payload"], self._risks([event])
            if p.get("outside_approved_scope"):
                if risks:
                    candidates.append(self._build(scope, task, "risk_driven_scope_expansion", "legitimate_expansion", "info", .94, [event], "Out-of-scope work is tied to a recorded concrete risk.", risks, "Contain remediation and present evidence for human scope confirmation.", "Founder scope approval remains required."))
                else:
                    candidates.append(self._build(scope, task, "scope_expansion", "potential_drag", "high", .9, [event], "Activity is outside the approved task without a concrete risk exception.", [], "Return to acceptance criteria or request an explicit scope decision.", "The activity may reveal a risk not yet captured."))
            if p.get("speculative") and not risks:
                candidates.append(self._build(scope, task, "speculative_edge_case_expansion", "needs_attention", "low", .8, [event], "Speculative edge-case work has no linked concrete risk.", [], "Park it unless linked to a criterion or recorded defect.", "A human may choose broader hardening."))

        contexts: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        for event in grouped["context_request"]:
            p = event["payload"]
            if self._is_unnecessary_context_repeat(p):
                contexts[str(p["baseline_hash"])].append(event)
        for duplicate in contexts.values():
            if len(duplicate) >= 2:
                candidates.append(self._build(scope, task, "context_repetition", "needs_attention", "low", .88, duplicate[-2:], "Stable context was requested after the same baseline was acknowledged.", [], "Use delta context or cite the acknowledged baseline.", "A role or task change may require fresh context."))
        updates = grouped["execution_update"]
        if len(updates) >= 2:
            pair = updates[-2:]; before, after = pair[0]["payload"].get("eta_hours"), pair[1]["payload"].get("eta_hours")
            if isinstance(before, (int, float)) and isinstance(after, (int, float)) and after > before and not self._risks(pair):
                candidates.append(self._build(scope, task, "unexplained_execution_growth", "needs_attention", "medium", .78, pair, "Estimated execution time increased without linked concrete risk evidence.", [], "Record the blocking evidence or reset to the accepted minimum.", "Estimates are inherently uncertain."))
        for event in grouped["capability_activity"]:
            if self._outside_capability_contract(event):
                candidates.append(self._build(scope, task, "capability_contract_drift", "potential_drag", "high", .93, [event], "Recorded activity is outside the agent role capability contract.", [], "Route activity to the authorised role or human.", "The contract may need explicit revision."))
        if task:
            for event in events:
                # Project-level observations (for example a reviewer receiving
                # their first context) are not executor activity for this task.
                if event.get("session_id") and event.get("task_id") == task["task_id"]:
                    session = self.orchestration.get_session(event["session_id"])
                    authorised_review = bool(
                        session
                        and session["role"] == "senior_engineering_reviewer"
                        and (
                            event["evidence_type"] == "review"
                            or event["payload"].get("session_started") is True
                        )
                    )
                    if session and session["role"] != task["requested_role"] and not authorised_review:
                        candidates.append(self._build(scope, task, "task_role_mismatch", "potential_drag", "high", .95, [event], "The session role does not match the approved task's requested role.", [], "Route the task to the approved role or obtain a human-approved reassignment.", "A founder may explicitly reassign the task."))
                        break
        if self.orchestration.get_current_task(scope).get("status") == "no_approved_task":
            for event in grouped["repository_activity"]:
                if event["payload"].get("claims_founder_approval"):
                    candidates.append(self._build(scope, task, "repository_is_not_approval", "potential_drag", "high", .97, [event], "Repository activity was represented as founder-approved despite no approved governed task.", [], "Treat repository evidence as implementation evidence only; request explicit approval.", "A founder may approve later, but not retroactively."))
        for event in grouped["contradiction_claim"]:
            p = event["payload"]
            if p.get("unresolved_contradiction") and p.get("promoted_to_truth"):
                candidates.append(self._build(scope, task, "unresolved_contradiction_promoted", "potential_drag", "high", .96, [event], "An unresolved contradiction was represented as established truth.", [], "Keep it unresolved and route it to the authority owner.", "A later confirmed decision may resolve it."))
        with self.db.get_connection_for_reading() as conn:
            handoffs = conn.execute("SELECT handoff_id, content_hash, task_id, from_session_id FROM handoff_capsules WHERE project_scope=? ORDER BY created_at, handoff_id", (scope,)).fetchall()
        duplicates: Dict[str, List[Any]] = defaultdict(list)
        for handoff in handoffs:
            if not task_id or handoff["task_id"] in (None, task_id): duplicates[handoff["content_hash"]].append(dict(handoff))
        for duplicate in duplicates.values():
            if len(duplicate) >= 3:
                candidates.append(self._build(scope, task, "excessive_handoff", "needs_attention", "medium", .89, duplicate, "Three or more handoffs repeat the same material content without a delta.", [], "Send one delta handoff and reference the acknowledged baseline.", "A recipient change can justify a concise handoff."))
        findings = [self._persist(candidate) for candidate in candidates] if persist else candidates
        state = "on_track" if not findings else ("potential_drag" if any(f["advisory_state"] == "potential_drag" for f in findings) else findings[0]["advisory_state"])
        return {"project": scope, "task_id": task.get("task_id") if task else None, "advisory_state": state, "findings": findings, "detector": "deterministic-rule-based", "model_interpretation_used": False}

    def _format(self, row, history) -> Dict[str, Any]:
        item = dict(row)
        for key in ("evidence_refs", "acceptance_criteria_mapping", "risk_exceptions"): item[key] = json.loads(item[key])
        item["project"] = item.pop("project_scope"); item["legitimate_risk_exceptions_considered"] = item.pop("risk_exceptions")
        item["requires_human_decision"] = bool(item["requires_human_decision"]); item["history"] = [dict(x) for x in history]
        return item

    def get_finding(self, finding_id: str) -> Optional[Dict[str, Any]]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM project_drag_findings WHERE finding_id=?", (finding_id,)).fetchone()
            history = conn.execute("SELECT * FROM project_drag_finding_history WHERE finding_id=? ORDER BY created_at, history_id", (finding_id,)).fetchall()
        return self._format(row, history) if row else None

    def get_findings(self, project_scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        scope = self.orchestration.resolve_scope(project_scope); query, params = "SELECT * FROM project_drag_findings WHERE project_scope=?", [scope]
        if task_id: query += " AND task_id=?"; params.append(task_id)
        query += " ORDER BY created_at, finding_id"
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(query, params).fetchall()
            histories = {row["finding_id"]: conn.execute("SELECT * FROM project_drag_finding_history WHERE finding_id=? ORDER BY created_at, history_id", (row["finding_id"],)).fetchall() for row in rows}
        return [self._format(row, histories[row["finding_id"]]) for row in rows]

    def resolve_finding(self, finding_id: str, resolution: str, actor: str, reason: str, provenance: str) -> Dict[str, Any]:
        if resolution not in RESOLUTION_STATES or not actor or not reason: raise ValueError("resolution, actor, and reason are required")
        current = self.get_finding(finding_id)
        if not current: raise ValueError("finding not found")
        self.db._enqueue_transaction([
            ("UPDATE project_drag_findings SET resolution_state=?, resolution_reason=?, resolved_by=?, resolved_at=?, updated_at=? WHERE finding_id=?", (resolution, reason, actor, _now(), _now(), finding_id)),
            ("INSERT INTO project_drag_finding_history(history_id, finding_id, action, previous_state, new_state, actor, reason, provenance) VALUES (?, ?, 'human_resolution', ?, ?, ?, ?, ?)", (str(uuid.uuid4()), finding_id, current["resolution_state"], resolution, actor, reason, provenance))]).result()
        return self.get_finding(finding_id) or {}
