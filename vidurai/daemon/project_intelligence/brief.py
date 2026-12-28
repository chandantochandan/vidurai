"""
Unified Project Intelligence Service (V-PROJ-01 — Developer MVP)

Assembles a single, model-independent ProjectBrief over Vidurai's existing
schema v15 tables:
- project_current_states & governed_tasks
- handoff_capsules & agent_sessions
- DecisionRegistry (structured ADRs)
- ContextCompiler (V-CORE-01: evidence, unresolved issues, contradictions)
- project_drag_findings & project_task_health (DRAG-01..03, advisory_only=True)

Deterministic first (<500ms, zero LLM needed). Optional local AI enrichment
via IntelligenceRuntime (V-AI-01) with automatic graceful fallback.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vidurai.core.ingestion.sanitizer import sanitize_obj, sanitize_text
from vidurai.core.intelligence.runtime import IntelligenceRuntime
from vidurai.core.providers.config import LocalInferenceConfig
from vidurai.daemon.capsules.compiler import ContextCompiler
from vidurai.daemon.capsules.models import (
    UNTRUSTED_DATA_NOTICE,
    CapsuleCategory,
    escape_framing_delimiters,
)
from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
from vidurai.storage.database import MemoryDatabase


def _safe(text: Any) -> str:
    return escape_framing_delimiters(sanitize_text(str(text or "")))


@dataclass
class ProjectBrief:
    project_name: str
    project_uuid: str
    branch: Optional[str]
    generated_at: str
    mode: str  # "deterministic" or "local_ai_enriched"
    fallback_reason: Optional[str]
    content_hash: str
    current_objective: Optional[str] = None
    active_tasks: List[Dict[str, Any]] = field(default_factory=list)
    completed_recent: List[Dict[str, Any]] = field(default_factory=list)
    confirmed_decisions: List[Dict[str, Any]] = field(default_factory=list)
    unresolved_blockers: List[Dict[str, Any]] = field(default_factory=list)
    contradictions: List[Dict[str, Any]] = field(default_factory=list)
    active_handoffs: List[Dict[str, Any]] = field(default_factory=list)
    active_sessions: List[Dict[str, Any]] = field(default_factory=list)
    drag_advisories: List[Dict[str, Any]] = field(default_factory=list)
    recommended_next_steps: List[Dict[str, Any]] = field(default_factory=list)
    evidence_index: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    executive_summary: Optional[str] = None
    ungrounded_citations_stripped: List[str] = field(default_factory=list)
    trust_boundary: str = "untrusted_historical_data"
    untrusted_data_notice: str = UNTRUSTED_DATA_NOTICE

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_name": self.project_name,
            "project_uuid": self.project_uuid,
            "branch": self.branch,
            "generated_at": self.generated_at,
            "mode": self.mode,
            "fallback_reason": self.fallback_reason,
            "content_hash": self.content_hash,
            "trust_boundary": self.trust_boundary,
            "untrusted_data_notice": self.untrusted_data_notice,
            "executive_summary": self.executive_summary,
            "current_objective": self.current_objective,
            "active_tasks": self.active_tasks,
            "completed_recent": self.completed_recent,
            "confirmed_decisions": self.confirmed_decisions,
            "unresolved_blockers": self.unresolved_blockers,
            "contradictions": self.contradictions,
            "active_handoffs": self.active_handoffs,
            "active_sessions": self.active_sessions,
            "drag_advisories": self.drag_advisories,
            "recommended_next_steps": self.recommended_next_steps,
            "evidence_index": self.evidence_index,
            "ungrounded_citations_stripped": self.ungrounded_citations_stripped,
        }

    def to_markdown(self) -> str:
        lines = [
            f"# Project Continuity Brief — {self.project_name}",
            f"> Project UUID: `{self.project_uuid}` | Branch: `{self.branch or 'default'}` | Mode: `{self.mode}` | Hash: `{self.content_hash[:12]}`",
        ]
        if self.fallback_reason:
            lines.append(f"> AI Enrichment Fallback: `{self.fallback_reason}`")
        lines.append(f"> {self.untrusted_data_notice}")
        lines.append("")

        if self.executive_summary:
            lines.extend(["## Executive Summary", self.executive_summary, ""])

        lines.append("## Current Objective")
        lines.append(self.current_objective or "(none set)")
        lines.append("")

        lines.append("## Active Tasks")
        if not self.active_tasks:
            lines.append("- None")
        else:
            for t in self.active_tasks:
                lines.append(f"- [{t.get('approval_state', 'unknown')}] **{t.get('title', '')}** (`{t.get('task_id', '')}`) — {t.get('objective', '')}")
        lines.append("")

        lines.append("## Confirmed Decisions")
        if not self.confirmed_decisions:
            lines.append("- None")
        else:
            for d in self.confirmed_decisions:
                rat = f" | Rationale: {d['rationale']}" if d.get("rationale") else ""
                lines.append(f"- [#{d.get('decision_id')}] ({d.get('scope', 'architecture')}) {d.get('statement', '')}{rat}")
        lines.append("")

        lines.append("## Unresolved Blockers")
        if not self.unresolved_blockers:
            lines.append("- None")
        else:
            for b in self.unresolved_blockers:
                lines.append(f"- {b.get('content', b)}")
        lines.append("")

        if self.contradictions:
            lines.append("## Contradictions")
            for c in self.contradictions:
                lines.append(f"- {c.get('content', c)} (provenance: {c.get('provenance', '')})")
            lines.append("")

        lines.append("## Active Handoffs")
        if not self.active_handoffs:
            lines.append("- None")
        else:
            for h in self.active_handoffs:
                lines.append(f"- [{h.get('handoff_type')}/{h.get('status')}] -> `{h.get('to_role')}` (`{h.get('handoff_id')}`)")
        lines.append("")

        if self.drag_advisories:
            lines.append("## Drag Advisories (Advisory Only — Human Decision Required)")
            for adv in self.drag_advisories:
                lines.append(
                    f"- [{adv.get('severity')}/{adv.get('advisory_state')}] {adv.get('category')}: "
                    f"Evidence={adv.get('why_flagged')} | Counsel={adv.get('recommended_fastest_safe_path')}"
                )
            lines.append("")

        lines.append("## Recommended Next Steps")
        if not self.recommended_next_steps:
            lines.append("- No immediate blockers; proceed with the approved plan.")
        else:
            for step in self.recommended_next_steps:
                lines.append(f"- {step.get('action', '')} — {step.get('rationale', '')}")
        lines.append("")

        if self.evidence_index:
            lines.append("## Evidence Index")
            for sid, meta in list(self.evidence_index.items())[:15]:
                lines.append(f"- `{sid}`: {meta.get('provenance', meta.get('type', 'record'))}")
            lines.append("")

        return sanitize_text("\n".join(lines))


def _compute_brief_hash(payload: Dict[str, Any]) -> str:
    raw = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


class ProjectIntelligenceService:
    """
    Canonical Developer MVP service unifying state, tasks, handoffs, decisions,
    drag advisories, and ContextCompiler into a single ProjectBrief.
    """

    def __init__(
        self,
        db: MemoryDatabase,
        ai_config: Optional[LocalInferenceConfig] = None,
        ai_runtime: Optional[IntelligenceRuntime] = None,
    ):
        self.db = db
        self.decisions = DecisionRegistry(db)
        self.compiler = ContextCompiler(db)
        self._ai_config = ai_config
        self._ai_runtime = ai_runtime

    def _resolve_scope_keys(self, project_path: str) -> Tuple[Optional[int], str, str, Set[str]]:
        """
        Return (project_id, project_uuid, project_name, scope_keys) strictly
        scoped to the canonical project and its registered aliases.
        """
        keys: Set[str] = set()
        abs_path = str(Path(project_path).resolve()) if project_path else ""
        if project_path:
            keys.add(project_path)
            keys.add(abs_path)
            keys.add(Path(project_path).name)

        pid: Optional[int] = None
        puuid = ""
        pname = Path(project_path).name if project_path else "unknown"

        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                """
                SELECT p.id, p.project_uuid, p.path, p.name
                FROM projects p
                LEFT JOIN project_aliases a ON a.project_id = p.id
                WHERE p.path IN (?, ?) OR a.path IN (?, ?) OR p.project_uuid = ?
                LIMIT 1
                """,
                (project_path, abs_path, project_path, abs_path, project_path),
            ).fetchone()
            if row:
                pid = int(row[0])
                puuid = str(row[1] or "")
                pname = str(row[3] or Path(str(row[2])).name)
                if puuid:
                    keys.add(puuid)
                if row[2]:
                    keys.add(str(row[2]))
                for arow in conn.execute("SELECT path FROM project_aliases WHERE project_id = ?", (pid,)).fetchall():
                    keys.add(str(arow[0]))

            # Expand registered project_scope_aliases pointing to any known key
            if keys:
                placeholders = ",".join("?" for _ in keys)
                kt = tuple(keys)
                try:
                    for srow in conn.execute(
                        f"SELECT alias, project_scope FROM project_scope_aliases WHERE alias IN ({placeholders}) OR project_scope IN ({placeholders})",
                        kt + kt,
                    ).fetchall():
                        keys.add(str(srow[0]))
                        keys.add(str(srow[1]))
                except Exception:
                    pass

        return pid, puuid, pname, {k for k in keys if k}

    def get_project_brief(
        self,
        project_path: str,
        *,
        branch: Optional[str] = None,
        budget: str = "medium",
        use_local_ai: bool = False,
        query: Optional[str] = None,
    ) -> ProjectBrief:
        pid, puuid, pname, scope_keys = self._resolve_scope_keys(project_path)
        generated_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        evidence_index: Dict[str, Dict[str, Any]] = {}

        current_objective: Optional[str] = None
        active_tasks: List[Dict[str, Any]] = []
        completed_recent: List[Dict[str, Any]] = []
        active_handoffs: List[Dict[str, Any]] = []
        active_sessions: List[Dict[str, Any]] = []
        drag_advisories: List[Dict[str, Any]] = []

        if scope_keys:
            ph = ",".join("?" for _ in scope_keys)
            kt = tuple(scope_keys)
            with self.db.get_connection_for_reading() as conn:
                # 1. Current accepted state
                st_row = conn.execute(
                    f"SELECT state_id, content, state_version, confirmed_by, activated_at FROM project_current_states WHERE project_scope IN ({ph}) AND status = 'active' ORDER BY activated_at DESC LIMIT 1",
                    kt,
                ).fetchone()
                if st_row:
                    try:
                        st_content = json.loads(st_row["content"])
                        if isinstance(st_content, dict):
                            obj = st_content.get("objective") or st_content.get("current_objective") or st_content.get("summary") or st_content.get("focus")
                            if obj:
                                current_objective = _safe(obj)
                    except json.JSONDecodeError:
                        current_objective = _safe(st_row["content"])
                    evidence_index[f"state:{st_row['state_id']}"] = {
                        "type": "project_current_state",
                        "provenance": f"state v{st_row['state_version']} confirmed by {st_row['confirmed_by']}",
                        "timestamp": str(st_row["activated_at"] or ""),
                    }

                # 2. Governed tasks
                for trow in conn.execute(
                    f"SELECT task_id, title, objective, requested_role, approval_state, created_at, completed_at FROM governed_tasks WHERE project_scope IN ({ph}) ORDER BY created_at DESC LIMIT 20",
                    kt,
                ).fetchall():
                    t_item = {
                        "task_id": str(trow["task_id"]),
                        "title": _safe(trow["title"]),
                        "objective": _safe(trow["objective"]),
                        "requested_role": _safe(trow["requested_role"]),
                        "approval_state": str(trow["approval_state"]),
                    }
                    evidence_index[str(trow["task_id"])] = {
                        "type": "governed_task",
                        "provenance": f"governed_tasks/{trow['task_id']}",
                        "timestamp": str(trow["created_at"] or ""),
                    }
                    if trow["approval_state"] in {"draft", "approved"}:
                        active_tasks.append(t_item)
                        if not current_objective and trow["approval_state"] == "approved":
                            current_objective = t_item["objective"]
                    elif trow["approval_state"] == "completed":
                        completed_recent.append(t_item)

                # 3. Handoff capsules (active ready / acknowledged)
                for hrow in conn.execute(
                    f"SELECT handoff_id, handoff_type, task_id, to_role, status, content_hash, provenance, created_at FROM handoff_capsules WHERE project_scope IN ({ph}) AND status IN ('ready', 'acknowledged') ORDER BY created_at DESC LIMIT 10",
                    kt,
                ).fetchall():
                    active_handoffs.append({
                        "handoff_id": str(hrow["handoff_id"]),
                        "handoff_type": str(hrow["handoff_type"]),
                        "task_id": hrow["task_id"],
                        "to_role": _safe(hrow["to_role"]),
                        "status": str(hrow["status"]),
                        "content_hash": str(hrow["content_hash"]),
                    })
                    evidence_index[str(hrow["handoff_id"])] = {
                        "type": "handoff_capsule",
                        "provenance": _safe(hrow["provenance"]),
                        "timestamp": str(hrow["created_at"] or ""),
                    }

                # 4. Active agent sessions
                for srow in conn.execute(
                    f"SELECT session_id, client_id, agent_identity, role, task_id, session_state, last_seen FROM agent_sessions WHERE project_scope IN ({ph}) AND session_state NOT IN ('closed', 'completed') ORDER BY last_seen DESC LIMIT 10",
                    kt,
                ).fetchall():
                    active_sessions.append({
                        "session_id": str(srow["session_id"]),
                        "client_id": _safe(srow["client_id"]),
                        "agent_identity": _safe(srow["agent_identity"]),
                        "role": _safe(srow["role"]),
                        "task_id": srow["task_id"],
                        "session_state": str(srow["session_state"]),
                    })

                # 5. Unresolved drag advisories (DRAG-01..03, strictly advisory_only=True)
                for frow in conn.execute(
                    f"SELECT finding_id, task_id, category, advisory_state, severity, confidence, why_flagged, recommended_fastest_safe_path, residual_risk, provenance, created_at FROM project_drag_findings WHERE project_scope IN ({ph}) AND resolution_state = 'unresolved' ORDER BY created_at DESC LIMIT 10",
                    kt,
                ).fetchall():
                    drag_advisories.append({
                        "finding_id": str(frow["finding_id"]),
                        "task_id": frow["task_id"],
                        "category": _safe(frow["category"]),
                        "advisory_state": str(frow["advisory_state"]),
                        "severity": str(frow["severity"]),
                        "confidence": float(frow["confidence"]),
                        "why_flagged": _safe(frow["why_flagged"]),
                        "recommended_fastest_safe_path": _safe(frow["recommended_fastest_safe_path"]),
                        "residual_risk": _safe(frow["residual_risk"]),
                        "advisory_only": True,
                        "human_decision_required": True,
                    })
                    evidence_index[str(frow["finding_id"])] = {
                        "type": "drag_finding",
                        "provenance": _safe(frow["provenance"]),
                        "timestamp": str(frow["created_at"] or ""),
                    }

        # 6. Confirmed decisions from DecisionRegistry
        confirmed_decisions: List[Dict[str, Any]] = []
        if pid is not None:
            all_decs = self.decisions.list_decisions(project_path, include_superseded=False, project_uuid=puuid)
            for dec in all_decs:
                if dec.confirmation_status == "user_confirmed":
                    d_dict = sanitize_obj(dec.to_dict())
                    confirmed_decisions.append(d_dict)
                    evidence_index[str(dec.decision_id)] = {
                        "type": "confirmed_decision",
                        "provenance": f"vidurai://memory/{dec.decision_id}",
                        "timestamp": str(dec.created_at or ""),
                    }

        # 7. Canonical ContextCompiler (V-CORE-01) for blockers, contradictions, evidence
        compiled = self.compiler.compile(
            project_path=project_path,
            project_uuid=puuid or None,
            branch=branch,
            query=query or "",
            budget=budget,
        )

        unresolved_blockers: List[Dict[str, Any]] = []
        contradictions: List[Dict[str, Any]] = []
        for item in compiled.items:
            if item.source_id:
                evidence_index.setdefault(
                    str(item.source_id),
                    {
                        "type": item.category.value,
                        "provenance": item.provenance,
                        "timestamp": str(item.created_at or ""),
                    },
                )
            if item.category == CapsuleCategory.UNRESOLVED:
                unresolved_blockers.append({
                    "source_id": item.source_id,
                    "content": item.content,
                    "provenance": item.provenance,
                })
            elif item.category == CapsuleCategory.CONTRADICTION:
                contradictions.append({
                    "source_id": item.source_id,
                    "content": item.content,
                    "provenance": item.provenance,
                })

        # 8. Deterministic prioritized recommended_next_steps
        next_steps: List[Dict[str, Any]] = []
        if contradictions:
            next_steps.append({
                "action": "Resolve open contradictions before approving dependent changes.",
                "rationale": f"{len(contradictions)} unresolved contradiction(s) detected.",
                "source_ids": [contradictions[0]["source_id"]] if contradictions[0].get("source_id") else [],
            })
        if unresolved_blockers:
            next_steps.append({
                "action": f"Clear blocker: {unresolved_blockers[0]['content'][:100]}",
                "rationale": f"{len(unresolved_blockers)} unresolved blocker(s) open.",
                "source_ids": [unresolved_blockers[0]["source_id"]] if unresolved_blockers[0].get("source_id") else [],
            })
        if active_handoffs:
            h0 = active_handoffs[0]
            next_steps.append({
                "action": f"Consume/review pending {h0['handoff_type']} handoff routed to '{h0['to_role']}'.",
                "rationale": f"Handoff {h0['handoff_id']} is in '{h0['status']}' state.",
                "source_ids": [h0["handoff_id"]],
            })
        if drag_advisories:
            a0 = drag_advisories[0]
            next_steps.append({
                "action": f"Review drag advisory: {a0['recommended_fastest_safe_path'][:100]}",
                "rationale": f"Advisory-only ({a0['severity']}/{a0['advisory_state']}): {a0['why_flagged'][:100]}",
                "source_ids": [a0["finding_id"]],
            })
        if active_tasks:
            t0 = active_tasks[0]
            next_steps.append({
                "action": f"Continue task '{t0['title']}' ({t0['approval_state']}).",
                "rationale": t0["objective"][:120],
                "source_ids": [t0["task_id"]],
            })

        mode = "deterministic"
        fallback_reason: Optional[str] = None
        executive_summary: Optional[str] = None
        stripped_citations: List[str] = []

        # 9. Optional local AI enrichment (strictly grounded + graceful deterministic fallback)
        if use_local_ai:
            rt = self._ai_runtime or IntelligenceRuntime(self.db, config=self._ai_config or LocalInferenceConfig.from_env())
            ai_brief = rt.summarize_project_state(
                project_path=project_path,
                query=query or current_objective or "",
                budget="small",
                branch=branch,
            )
            if ai_brief.mode == "local_llm":
                mode = "local_ai_enriched"
                executive_summary = _safe(ai_brief.summary)
                stripped_citations = list(ai_brief.ungrounded_citations_stripped)
                if ai_brief.advisory_next_steps:
                    next_steps = sanitize_obj(ai_brief.advisory_next_steps)
            else:
                mode = "deterministic"
                fallback_reason = ai_brief.fallback_reason or "local_ai_unavailable"

        hash_payload = {
            "project_uuid": puuid,
            "branch": branch,
            "current_objective": current_objective,
            "active_tasks": active_tasks,
            "confirmed_decisions": confirmed_decisions,
            "unresolved_blockers": unresolved_blockers,
            "contradictions": contradictions,
            "active_handoffs": active_handoffs,
            "drag_advisories": drag_advisories,
            "compiler_hash": compiled.content_hash,
        }
        content_hash = _compute_brief_hash(hash_payload)

        return ProjectBrief(
            project_name=_safe(pname),
            project_uuid=puuid,
            branch=branch,
            generated_at=generated_at,
            mode=mode,
            fallback_reason=fallback_reason,
            content_hash=content_hash,
            current_objective=current_objective,
            active_tasks=active_tasks,
            completed_recent=completed_recent[:5],
            confirmed_decisions=confirmed_decisions,
            unresolved_blockers=unresolved_blockers,
            contradictions=contradictions,
            active_handoffs=active_handoffs,
            active_sessions=active_sessions,
            drag_advisories=drag_advisories,
            recommended_next_steps=next_steps,
            evidence_index=evidence_index,
            executive_summary=executive_summary,
            ungrounded_citations_stripped=stripped_citations,
        )
