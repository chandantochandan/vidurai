"""
Structured Decision Registry on Schema v15 (V-PROJ-01)

Stores structured Architecture Decision Records (ADRs) cleanly inside the
existing v15 `memories` table (`category='decision'`) + `memory_state_history`,
enforcing the V-CORE-01 epistemic firewall with zero schema migration.
"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from vidurai.core.ingestion.sanitizer import sanitize_text
from vidurai.storage.database import (
    EpistemicViolationError,
    MemoryDatabase,
    SalienceLevel,
    normalize_epistemic_status,
)

_ADR_SCHEMA = "vidurai_adr_v1"


@dataclass
class ProjectDecision:
    decision_id: int
    project_uuid: str
    statement: str
    rationale: str = ""
    alternatives_rejected: List[str] = field(default_factory=list)
    scope: str = "architecture"
    reconsider_when: Optional[str] = None
    evidence_ids: List[str] = field(default_factory=list)
    decision_owner: str = "human"
    confirmation_status: str = "unconfirmed"  # user_confirmed | unconfirmed | superseded
    superseded_by: Optional[int] = None
    created_at: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision_id": self.decision_id,
            "project_uuid": self.project_uuid,
            "statement": self.statement,
            "rationale": self.rationale,
            "alternatives_rejected": list(self.alternatives_rejected),
            "scope": self.scope,
            "reconsider_when": self.reconsider_when,
            "evidence_ids": list(self.evidence_ids),
            "decision_owner": self.decision_owner,
            "confirmation_status": self.confirmation_status,
            "superseded_by": self.superseded_by,
            "created_at": self.created_at,
        }


def _serialize_adr(
    statement: str,
    rationale: str,
    alternatives_rejected: List[str],
    scope: str,
    reconsider_when: Optional[str],
    evidence_ids: List[str],
    decision_owner: str,
) -> str:
    payload = {
        "schema": _ADR_SCHEMA,
        "statement": sanitize_text(statement),
        "rationale": sanitize_text(rationale),
        "alternatives_rejected": [sanitize_text(str(a)) for a in alternatives_rejected if str(a).strip()],
        "scope": sanitize_text(scope or "architecture"),
        "reconsider_when": sanitize_text(reconsider_when) if reconsider_when else None,
        "evidence_ids": [str(e).strip() for e in evidence_ids if str(e).strip()],
        "decision_owner": sanitize_text(decision_owner or "human"),
    }
    return json.dumps(payload, sort_keys=True)


def _row_to_decision(row: Dict[str, Any], project_uuid: str) -> ProjectDecision:
    raw_conf = str(row.get("confirmation_status") or "").strip().lower()
    superseded_by = row.get("superseded_by")
    if superseded_by is not None or raw_conf == "superseded":
        conf_status = "superseded"
    elif raw_conf in {"confirmed", "user_confirmed"}:
        conf_status = "user_confirmed"
    else:
        conf_status = "unconfirmed"

    raw_verbatim = str(row.get("verbatim") or "")
    parsed: Optional[Dict[str, Any]] = None
    if raw_verbatim.startswith("{"):
        try:
            candidate = json.loads(raw_verbatim)
            if isinstance(candidate, dict) and candidate.get("schema") == _ADR_SCHEMA:
                parsed = candidate
        except json.JSONDecodeError:
            parsed = None

    if parsed is not None:
        return ProjectDecision(
            decision_id=int(row["id"]),
            project_uuid=project_uuid,
            statement=sanitize_text(str(parsed.get("statement") or row.get("gist") or "")),
            rationale=sanitize_text(str(parsed.get("rationale") or "")),
            alternatives_rejected=[sanitize_text(str(a)) for a in (parsed.get("alternatives_rejected") or [])],
            scope=sanitize_text(str(parsed.get("scope") or "architecture")),
            reconsider_when=sanitize_text(str(parsed["reconsider_when"])) if parsed.get("reconsider_when") else None,
            evidence_ids=[str(e) for e in (parsed.get("evidence_ids") or [])],
            decision_owner=sanitize_text(str(parsed.get("decision_owner") or "human")),
            confirmation_status=conf_status,
            superseded_by=int(superseded_by) if superseded_by is not None else None,
            created_at=str(row.get("created_at") or ""),
        )

    # Graceful backward compatibility for legacy plain-text decision memories
    return ProjectDecision(
        decision_id=int(row["id"]),
        project_uuid=project_uuid,
        statement=sanitize_text(str(row.get("gist") or raw_verbatim)),
        rationale="",
        alternatives_rejected=[],
        scope="architecture",
        reconsider_when=None,
        evidence_ids=[f"memory:{row['id']}"],
        decision_owner="legacy",
        confirmation_status=conf_status,
        superseded_by=int(superseded_by) if superseded_by is not None else None,
        created_at=str(row.get("created_at") or ""),
    )


class DecisionRegistry:
    """
    Structured ADR decision registry backed by v15 `memories` and `memory_state_history`.
    Enforces V-CORE-01 epistemic firewall on all supersession operations.
    """

    def __init__(self, db: MemoryDatabase):
        self.db = db

    def _resolve_project(self, project_path: str, project_uuid: Optional[str] = None, create: bool = False) -> Tuple[Optional[int], str]:
        with self.db.get_connection_for_reading() as conn:
            if project_uuid:
                row = conn.execute(
                    "SELECT id, project_uuid FROM projects WHERE project_uuid = ? LIMIT 1",
                    (project_uuid,),
                ).fetchone()
                if row:
                    return int(row[0]), str(row[1] or project_uuid)
            if project_path:
                row = conn.execute(
                    """
                    SELECT p.id, p.project_uuid
                    FROM projects p
                    LEFT JOIN project_aliases a ON a.project_id = p.id
                    WHERE p.path = ? OR a.path = ?
                    LIMIT 1
                    """,
                    (project_path, project_path),
                ).fetchone()
                if row:
                    return int(row[0]), str(row[1] or project_uuid or "")

        if create and project_path:
            ident = {"project_uuid": project_uuid or str(uuid.uuid4())}
            pid = self.db.get_or_create_project(project_path, identity=ident)
            with self.db.get_connection_for_reading() as conn:
                prow = conn.execute("SELECT project_uuid FROM projects WHERE id = ?", (pid,)).fetchone()
            return pid, str((prow[0] if prow and prow[0] else ident["project_uuid"]))

        return None, str(project_uuid or "")

    def record_decision(
        self,
        project_path: str,
        statement: str,
        rationale: str = "",
        *,
        alternatives_rejected: Optional[List[str]] = None,
        scope: str = "architecture",
        reconsider_when: Optional[str] = None,
        evidence_ids: Optional[List[str]] = None,
        decision_owner: str = "human",
        human_confirmed: bool = False,
        epistemic_status: Optional[str] = None,
        supersedes_id: Optional[int] = None,
        project_uuid: Optional[str] = None,
        client_id: str = "local",
    ) -> ProjectDecision:
        if not statement or not statement.strip():
            raise ValueError("Decision statement is required")

        # Determine effective epistemic/confirmation state
        if human_confirmed:
            stored_status = "user_confirmed"
            src_epistemic = "user_confirmed"
        else:
            src_epistemic = normalize_epistemic_status(epistemic_status or "ai_inferred")
            if src_epistemic == "user_confirmed":
                # Only explicit human_confirmed=True may mint user_confirmed decisions
                src_epistemic = "ai_inferred"
            stored_status = "unconfirmed"

        pid, resolved_uuid = self._resolve_project(project_path, project_uuid=project_uuid, create=True)
        if pid is None:
            raise ValueError(f"Could not resolve project: {project_path}")

        # Pre-check epistemic firewall BEFORE inserting a new record if superseding an existing decision
        prev_state: Optional[str] = None
        if supersedes_id is not None:
            with self.db.get_connection_for_reading() as conn:
                old_row = conn.execute(
                    "SELECT id, project_id, confirmation_status, category FROM memories WHERE id = ?",
                    (supersedes_id,),
                ).fetchone()
            if not old_row or int(old_row["project_id"]) != pid:
                raise ValueError(f"Decision {supersedes_id} not found in this project")
            prev_state = str(old_row["confirmation_status"] or "unconfirmed")
            old_norm = normalize_epistemic_status(prev_state)
            if old_norm in {"user_confirmed", "observed"} and not human_confirmed:
                raise EpistemicViolationError(
                    f"Epistemic firewall blocked unconfirmed/{src_epistemic} decision from superseding "
                    f"'{old_norm}' decision {supersedes_id} without human_confirmed=True."
                )

        clean_statement = sanitize_text(statement.strip())
        clean_rationale = sanitize_text((rationale or "").strip())
        alts = list(alternatives_rejected or [])
        evs = list(evidence_ids or [])
        adr_json = _serialize_adr(
            clean_statement,
            clean_rationale,
            alts,
            scope,
            reconsider_when,
            evs,
            decision_owner,
        )

        # Store using sanitized statement as gist (for FTS5 & ContextCompiler) and ADR JSON in verbatim
        tags = ["decision", f"scope:{scope or 'architecture'}"]
        new_id = self.db.store_memory(
            project_path=project_path,
            verbatim=adr_json,
            gist=clean_statement,
            salience=SalienceLevel.CRITICAL if human_confirmed else SalienceLevel.HIGH,
            event_type="decision",
            tags=tags,
            identity={"project_uuid": resolved_uuid},
        )

        queries: List[Tuple[str, tuple]] = [
            (
                "UPDATE memories SET category = 'decision', confirmation_status = ?, pinned = ? WHERE id = ?",
                (stored_status, 1 if human_confirmed else 0, new_id),
            ),
            (
                "INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
                (new_id, "record_decision", client_id, clean_rationale or "decision recorded", "new", stored_status),
            ),
        ]
        self.db._enqueue_transaction(queries).result()

        if supersedes_id is not None:
            self.db.supersede_memory(
                supersedes_id,
                new_id,
                source_status=src_epistemic,
                human_confirmed=human_confirmed,
            )
            self.db._enqueue(
                "INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
                (supersedes_id, "supersede_decision", client_id, f"Superseded by {new_id}", prev_state or "unconfirmed", "superseded"),
            ).result()

        with self.db.get_connection_for_reading() as conn:
            row = conn.execute("SELECT * FROM memories WHERE id = ?", (new_id,)).fetchone()
        return _row_to_decision(dict(row), resolved_uuid)

    def supersede_decision(
        self,
        old_decision_id: int,
        project_path: str,
        statement: str,
        rationale: str = "",
        *,
        alternatives_rejected: Optional[List[str]] = None,
        scope: str = "architecture",
        reconsider_when: Optional[str] = None,
        evidence_ids: Optional[List[str]] = None,
        decision_owner: str = "human",
        human_confirmed: bool = True,
        client_id: str = "local",
    ) -> ProjectDecision:
        return self.record_decision(
            project_path=project_path,
            statement=statement,
            rationale=rationale,
            alternatives_rejected=alternatives_rejected,
            scope=scope,
            reconsider_when=reconsider_when,
            evidence_ids=evidence_ids,
            decision_owner=decision_owner,
            human_confirmed=human_confirmed,
            supersedes_id=old_decision_id,
            client_id=client_id,
        )

    def list_decisions(
        self,
        project_path: str,
        include_superseded: bool = False,
        scope: Optional[str] = None,
        project_uuid: Optional[str] = None,
    ) -> List[ProjectDecision]:
        pid, resolved_uuid = self._resolve_project(project_path, project_uuid=project_uuid, create=False)
        if pid is None:
            return []

        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                """
                SELECT * FROM memories
                WHERE project_id = ?
                  AND (category = 'decision' OR LOWER(COALESCE(tags, '')) LIKE '%decision%')
                ORDER BY id DESC
                """,
                (pid,),
            ).fetchall()

        decisions: List[ProjectDecision] = []
        target_scope = scope.strip().lower() if scope else None
        for r in rows:
            dec = _row_to_decision(dict(r), resolved_uuid)
            if not include_superseded and dec.confirmation_status == "superseded":
                continue
            if target_scope and dec.scope.strip().lower() != target_scope:
                continue
            decisions.append(dec)
        return decisions
