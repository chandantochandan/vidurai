"""
Vismriti 3.0 Policy-Driven Lifecycle Engine (V-VISM-01)

Deterministic, explainable memory hygiene over schema v15:
- Hard protection rules (pinned, user_confirmed decisions, unresolved contradictions/blockers)
- Duplicate & near-duplicate noisy log consolidation with consolidated_source_ids provenance
- Reversible archival via PortableArchiver (stdlib gzipped JSONL, zero [archival]/[ai] extras)
- Deterministic contradiction detection (closes legacy vismriti.py:155 TODO)
- Strict separation of dry_run preview (default) and explicit apply

RL / Q-learning remains strictly quarantined out of the default lifecycle path.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from vidurai.core.archival.portable_archive import ArchiveBundle, PortableArchiver
from vidurai.core.ingestion.sanitizer import sanitize_text
from vidurai.storage.database import MemoryDatabase, SalienceLevel

_TOKEN_RE = re.compile(r"[a-zA-Z0-9_]{2,}")
_STOPWORDS: Set[str] = {
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "not", "but", "into", "about", "our", "your", "use",
    "using", "used", "step", "module", "line", "file", "log",
}

_USE_RE = re.compile(
    r"\b(?:use|adopt|select|enable|keep|prefer|switch\s+to|move\s+to)\s+([a-zA-Z][a-zA-Z0-9_\-]{2,24})\b",
    re.IGNORECASE,
)
_AVOID_RE = re.compile(
    r"\b(?:do\s+not\s+use|don't\s+use|avoid|reject|disable|remove|drop|replace|switch\s+from|migrate\s+from)\s+([a-zA-Z][a-zA-Z0-9_\-]{2,24})\b",
    re.IGNORECASE,
)
_COMMON_NON_TECH = {
    "the", "this", "that", "local", "new", "old", "all", "any", "for", "from",
    "with", "when", "into", "mode", "data", "code", "test", "tests", "only",
    "default", "strict", "active", "stale", "raw", "full", "more", "less",
}


@dataclass
class VismritiPolicy:
    name: str = "vismriti_v3_default"
    duplicate_similarity_threshold: float = 0.72
    archive_age_days: int = 30
    low_salience_threshold: int = 2  # <= LOW (NOISE=1, LOW=2)
    max_active_noise_per_project: int = 20
    protect_confirmed_decisions: bool = True
    protect_pinned: bool = True
    protect_unresolved_contradictions: bool = True

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "duplicate_similarity_threshold": self.duplicate_similarity_threshold,
            "archive_age_days": self.archive_age_days,
            "low_salience_threshold": self.low_salience_threshold,
            "max_active_noise_per_project": self.max_active_noise_per_project,
            "protect_confirmed_decisions": self.protect_confirmed_decisions,
            "protect_pinned": self.protect_pinned,
            "protect_unresolved_contradictions": self.protect_unresolved_contradictions,
        }


@dataclass
class LifecyclePlan:
    project_path: str
    project_uuid: str
    dry_run: bool
    policy: Dict[str, Any]
    active_before: int
    active_after: int
    protected_ids: List[int] = field(default_factory=list)
    duplicate_clusters: List[Dict[str, Any]] = field(default_factory=list)
    archive_candidate_ids: List[int] = field(default_factory=list)
    contradictions_detected: List[Dict[str, Any]] = field(default_factory=list)
    archive_ids_created: List[str] = field(default_factory=list)
    actions: List[Dict[str, Any]] = field(default_factory=list)
    recent_ledger_events: List[Dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "project_path": self.project_path,
            "project_uuid": self.project_uuid,
            "dry_run": self.dry_run,
            "policy": self.policy,
            "active_before": self.active_before,
            "active_after": self.active_after,
            "protected_count": len(self.protected_ids),
            "protected_ids": self.protected_ids,
            "duplicate_cluster_count": len(self.duplicate_clusters),
            "duplicate_clusters": self.duplicate_clusters,
            "archive_candidate_count": len(self.archive_candidate_ids),
            "archive_candidate_ids": self.archive_candidate_ids,
            "contradictions_detected_count": len(self.contradictions_detected),
            "contradictions_detected": self.contradictions_detected,
            "archive_ids_created": self.archive_ids_created,
            "actions": self.actions,
            "recent_ledger_events": self.recent_ledger_events,
        }


_SAL_NUM = {"CRITICAL": 5, "HIGH": 4, "MEDIUM": 3, "LOW": 2, "NOISE": 1}


def _tokens(text: str) -> Set[str]:
    return {
        t.lower()
        for t in _TOKEN_RE.findall(text or "")
        if t.lower() not in _STOPWORDS and not t.isdigit()
    }


def _jaccard(a: Set[str], b: Set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _normalize_log_signature(text: str) -> str:
    # Collapse digits/hex/line numbers so repeated build/test error logs cluster cleanly
    s = re.sub(r"\b[0-9a-f]{6,}\b", "<HEX>", (text or "").lower())
    s = re.sub(r"\d+", "<N>", s)
    return " ".join(s.split())


def _age_days(raw_ts: Optional[str], now: datetime) -> float:
    if not raw_ts:
        return 0.0
    try:
        dt = datetime.fromisoformat(str(raw_ts).strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return max(0.0, (now - dt).total_seconds() / 86400.0)
    except ValueError:
        return 0.0


def _extract_polarity_claims(text: str) -> Tuple[Set[str], Set[str]]:
    pos: Set[str] = set()
    neg: Set[str] = set()
    for m in _AVOID_RE.finditer(text or ""):
        subj = m.group(1).lower()
        if subj not in _COMMON_NON_TECH:
            neg.add(subj)
    for m in _USE_RE.finditer(text or ""):
        subj = m.group(1).lower()
        if subj not in _COMMON_NON_TECH and subj not in neg:
            pos.add(subj)
    # Remove any positive match that actually came from inside "do not use X"
    for n in list(neg):
        if re.search(rf"\b(?:do\s+not\s+use|don't\s+use|avoid|reject|disable|remove|drop|replace|switch\s+from|migrate\s+from)\s+{re.escape(n)}\b", text or "", re.IGNORECASE):
            pos.discard(n)
    return pos, neg


class VismritiLifecycleEngine:
    """
    Policy-driven Vismriti 3.0 lifecycle manager (zero RL, zero optional ML deps).
    """

    def __init__(
        self,
        db: MemoryDatabase,
        archive_dir: Optional[Path] = None,
        ledger_path: Optional[Path] = None,
    ):
        self.db = db
        self.archiver = PortableArchiver(archive_dir=archive_dir, ledger_path=ledger_path)

    def _resolve_project(self, project_path: str) -> Tuple[Optional[int], str, str]:
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                """
                SELECT p.id, p.project_uuid, p.path
                FROM projects p
                LEFT JOIN project_aliases a ON a.project_id = p.id
                WHERE p.path = ? OR a.path = ? OR p.project_uuid = ?
                LIMIT 1
                """,
                (project_path, project_path, project_path),
            ).fetchone()
            if row:
                return int(row[0]), str(row[1] or ""), str(row[2] or project_path)
        return None, "", project_path

    def _is_protected(
        self,
        mem: Dict[str, Any],
        policy: VismritiPolicy,
        contradiction_ids: Set[int],
    ) -> Tuple[bool, Optional[str]]:
        mid = int(mem["id"])
        if policy.protect_pinned and mem.get("pinned"):
            return True, "pinned"
        conf = str(mem.get("confirmation_status") or "").strip().lower()
        cat = str(mem.get("category") or "").strip().lower()
        tags = str(mem.get("tags") or "").lower()
        if policy.protect_confirmed_decisions and (cat == "decision" or "decision" in tags) and conf in {"confirmed", "user_confirmed"}:
            return True, "user_confirmed_decision"
        if policy.protect_unresolved_contradictions:
            if mid in contradiction_ids:
                return True, "unresolved_contradiction"
            if cat == "unresolved" or "unresolved" in tags or conf == "contradictory":
                return True, "unresolved_blocker"
        return False, None

    def detect_contradictions(
        self,
        project_path: str,
        *,
        persist: bool = True,
        client_id: str = "vismriti_v3",
    ) -> List[Dict[str, Any]]:
        """
        Deterministic rule-based contradiction detector (replaces legacy TODO in
        vidurai/core/vismriti.py:155). Identifies active opposing polarity claims
        on the same component/subject without supersession and records unresolved
        entries in memory_contradictions idempotently while keeping both intact.
        """
        pid, _, _ = self._resolve_project(project_path)
        if pid is None:
            return []

        with self.db.get_connection_for_reading() as conn:
            rows = [
                dict(r)
                for r in conn.execute(
                    """
                    SELECT id, gist, category, confirmation_status, superseded_by, tags
                    FROM memories
                    WHERE project_id = ?
                      AND superseded_by IS NULL
                      AND COALESCE(confirmation_status, '') NOT IN ('superseded', 'rejected')
                      AND (category IN ('decision', 'recommendation', 'evidence', 'interpretation')
                           OR LOWER(COALESCE(tags, '')) LIKE '%decision%'
                           OR LOWER(COALESCE(tags, '')) LIKE '%recommendation%')
                    ORDER BY id ASC
                    """,
                    (pid,),
                ).fetchall()
            ]
            existing_pairs = {
                (min(int(r[0]), int(r[1])), max(int(r[0]), int(r[1])))
                for r in conn.execute("SELECT memory_id_1, memory_id_2 FROM memory_contradictions").fetchall()
            }

        claims = []
        for r in rows:
            pos, neg = _extract_polarity_claims(str(r.get("gist") or ""))
            if pos or neg:
                claims.append((int(r["id"]), pos, neg, str(r.get("gist") or "")))

        found: List[Dict[str, Any]] = []
        seen_new: Set[Tuple[int, int]] = set()
        for i in range(len(claims)):
            id1, pos1, neg1, g1 = claims[i]
            for j in range(i + 1, len(claims)):
                id2, pos2, neg2, g2 = claims[j]
                conflicts = (pos1 & neg2) | (neg1 & pos2)
                if not conflicts:
                    continue
                pair = (min(id1, id2), max(id1, id2))
                if pair in seen_new:
                    continue
                seen_new.add(pair)
                subj = sorted(conflicts)[0]
                reason = f"Opposing active claims regarding '{subj}'"
                already_persisted = pair in existing_pairs
                found.append({
                    "memory_id_1": pair[0],
                    "memory_id_2": pair[1],
                    "subject": subj,
                    "reason": reason,
                    "already_persisted": already_persisted,
                })
                if persist and not already_persisted:
                    self.db._enqueue(
                        "INSERT INTO memory_contradictions (memory_id_1, memory_id_2, client_id, reason, status) VALUES (?, ?, ?, ?, 'unresolved')",
                        (pair[0], pair[1], client_id, reason),
                    ).result()
                    existing_pairs.add(pair)

        return found

    def evaluate_project(
        self,
        project_path: str,
        policy: Optional[VismritiPolicy] = None,
        dry_run: bool = True,
        reference_time: Optional[datetime] = None,
    ) -> LifecyclePlan:
        pol = policy or VismritiPolicy()
        now = reference_time or datetime.now(timezone.utc)
        if now.tzinfo is None:
            now = now.replace(tzinfo=timezone.utc)

        pid, puuid, resolved_path = self._resolve_project(project_path)
        if pid is None:
            return LifecyclePlan(
                project_path=project_path,
                project_uuid="",
                dry_run=dry_run,
                policy=pol.to_dict(),
                active_before=0,
                active_after=0,
            )

        # 1. Detect contradictions first (so newly flagged pairs are protected!)
        detected_ctrs = self.detect_contradictions(resolved_path, persist=not dry_run)

        with self.db.get_connection_for_reading() as conn:
            memories = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM memories WHERE project_id = ? ORDER BY id ASC",
                    (pid,),
                ).fetchall()
            ]
            open_ctr_ids: Set[int] = set()
            for r in conn.execute(
                """
                SELECT c.memory_id_1, c.memory_id_2
                FROM memory_contradictions c
                JOIN memories m1 ON m1.id = c.memory_id_1
                JOIN memories m2 ON m2.id = c.memory_id_2
                WHERE c.status = 'unresolved' AND m1.project_id = ? AND m2.project_id = ?
                """,
                (pid, pid),
            ).fetchall():
                open_ctr_ids.add(int(r[0]))
                open_ctr_ids.add(int(r[1]))

        for ctr in detected_ctrs:
            open_ctr_ids.add(int(ctr["memory_id_1"]))
            open_ctr_ids.add(int(ctr["memory_id_2"]))

        protected_ids: List[int] = []
        eligible: List[Dict[str, Any]] = []
        actions: List[Dict[str, Any]] = []

        for mem in memories:
            mid = int(mem["id"])
            is_prot, prot_reason = self._is_protected(mem, pol, open_ctr_ids)
            if is_prot:
                protected_ids.append(mid)
                actions.append({"action": "pin_protected", "memory_id": mid, "reason": prot_reason})
            else:
                eligible.append(mem)

        # 2. Cluster duplicate & near-duplicate non-protected memories
        consumed_by_cluster: Set[int] = set()
        duplicate_clusters: List[Dict[str, Any]] = []
        sig_groups: Dict[str, List[Dict[str, Any]]] = {}
        for mem in eligible:
            sig = _normalize_log_signature(str(mem.get("gist") or ""))
            sig_groups.setdefault(sig, []).append(mem)

        # First pass: normalized exact-template groups
        unclustered: List[Dict[str, Any]] = []
        for sig, group in sig_groups.items():
            if len(group) >= 2:
                # Keep newest record as representative
                group_sorted = sorted(group, key=lambda r: int(r["id"]))
                keeper = group_sorted[-1]
                dups = group_sorted[:-1]
                dup_ids = [int(d["id"]) for d in dups]
                consumed_by_cluster.update(dup_ids)
                consumed_by_cluster.add(int(keeper["id"]))
                duplicate_clusters.append({
                    "keeper_id": int(keeper["id"]),
                    "duplicate_ids": dup_ids,
                    "occurrence_count": sum(int(x.get("occurrence_count") or 1) for x in group_sorted),
                    "earliest_ts": str(group_sorted[0].get("created_at") or ""),
                    "latest_ts": str(keeper.get("created_at") or ""),
                    "reason": "normalized_duplicate_cluster",
                })
            else:
                unclustered.append(group[0])

        # Second pass: lexical Jaccard near-duplicates on remaining LOW/NOISE logs
        low_unclustered = [m for m in unclustered if _SAL_NUM.get(str(m.get("salience") or "MEDIUM").upper(), 3) <= pol.low_salience_threshold]
        used_fuzzy: Set[int] = set()
        for i in range(len(low_unclustered)):
            m1 = low_unclustered[i]
            id1 = int(m1["id"])
            if id1 in used_fuzzy:
                continue
            t1 = _tokens(str(m1.get("gist") or ""))
            if not t1:
                continue
            cluster = [m1]
            for j in range(i + 1, len(low_unclustered)):
                m2 = low_unclustered[j]
                id2 = int(m2["id"])
                if id2 in used_fuzzy:
                    continue
                if _jaccard(t1, _tokens(str(m2.get("gist") or ""))) >= pol.duplicate_similarity_threshold:
                    cluster.append(m2)
                    used_fuzzy.add(id2)
            if len(cluster) >= 2:
                used_fuzzy.add(id1)
                cluster_sorted = sorted(cluster, key=lambda r: int(r["id"]))
                keeper = cluster_sorted[-1]
                dups = cluster_sorted[:-1]
                dup_ids = [int(d["id"]) for d in dups]
                consumed_by_cluster.update(dup_ids)
                consumed_by_cluster.add(int(keeper["id"]))
                duplicate_clusters.append({
                    "keeper_id": int(keeper["id"]),
                    "duplicate_ids": dup_ids,
                    "occurrence_count": sum(int(x.get("occurrence_count") or 1) for x in cluster_sorted),
                    "earliest_ts": str(cluster_sorted[0].get("created_at") or ""),
                    "latest_ts": str(keeper.get("created_at") or ""),
                    "reason": "near_duplicate_noise_cluster",
                })

        # 3. Identify archival candidates among remaining non-protected items
        archive_candidates: List[Dict[str, Any]] = []
        noise_remaining: List[Dict[str, Any]] = []
        dup_id_set = {did for cl in duplicate_clusters for did in cl["duplicate_ids"]}

        for mem in eligible:
            mid = int(mem["id"])
            if mid in dup_id_set:
                continue
            sal_num = _SAL_NUM.get(str(mem.get("salience") or "MEDIUM").upper(), 3)
            age = _age_days(mem.get("created_at"), now)
            if sal_num <= pol.low_salience_threshold and age >= pol.archive_age_days:
                archive_candidates.append(mem)
                actions.append({"action": "archive", "memory_id": mid, "reason": f"low_salience_aged_{int(age)}d"})
            elif sal_num <= pol.low_salience_threshold and mid not in consumed_by_cluster:
                noise_remaining.append(mem)

        # Enforce max_active_noise_per_project (archive oldest excess noise)
        if len(noise_remaining) > pol.max_active_noise_per_project:
            noise_sorted = sorted(noise_remaining, key=lambda r: (str(r.get("created_at") or ""), int(r["id"])))
            excess = noise_sorted[: len(noise_sorted) - pol.max_active_noise_per_project]
            for mem in excess:
                archive_candidates.append(mem)
                actions.append({"action": "archive", "memory_id": int(mem["id"]), "reason": "noise_cap_exceeded"})

        for cl in duplicate_clusters:
            actions.append({
                "action": "consolidate",
                "keeper_id": cl["keeper_id"],
                "duplicate_ids": cl["duplicate_ids"],
                "occurrence_count": cl["occurrence_count"],
                "reason": cl["reason"],
            })

        archive_candidate_ids = [int(m["id"]) for m in archive_candidates]
        active_before = len(memories)
        removed_projected = len(dup_id_set) + len(archive_candidate_ids)
        archive_ids_created: List[str] = []

        # 4. Execute transactionally when dry_run=False
        if not dry_run:
            mem_by_id = {int(m["id"]): m for m in memories}

            # Consolidate duplicate clusters (update keeper provenance + archive duplicates)
            all_dup_records: List[Dict[str, Any]] = []
            keeper_ids_all: List[int] = []
            for cl in duplicate_clusters:
                kid = cl["keeper_id"]
                keeper_ids_all.append(kid)
                keeper = mem_by_id[kid]
                try:
                    tags = json.loads(keeper["tags"]) if keeper.get("tags") else []
                    if not isinstance(tags, list):
                        tags = []
                except Exception:
                    tags = []
                # Attach traceable consolidated_source_ids marker
                existing_src_tag = f"consolidated_count:{cl['occurrence_count']}"
                tags = [t for t in tags if not str(t).startswith(("consolidated_count:", "consolidated_from:"))]
                tags.append(existing_src_tag)
                tags.append(f"consolidated_from:{','.join(str(x) for x in cl['duplicate_ids'][:25])}")
                updated_gist = sanitize_text(str(keeper.get("gist") or ""))
                self.db._enqueue(
                    "UPDATE memories SET occurrence_count = ?, tags = ?, gist = ? WHERE id = ?",
                    (cl["occurrence_count"], json.dumps(tags), updated_gist, kid),
                ).result()
                for did in cl["duplicate_ids"]:
                    if did in mem_by_id:
                        all_dup_records.append(mem_by_id[did])

            if all_dup_records:
                bundle = self.archiver.archive_records(
                    self.db,
                    project_uuid=puuid,
                    project_path=resolved_path,
                    records=all_dup_records,
                    reason=f"Consolidated {len(all_dup_records)} duplicate/near-duplicate records into {len(keeper_ids_all)} keepers",
                    policy=pol.name,
                    event_type="consolidation",
                    consolidated_into=keeper_ids_all,
                )
                archive_ids_created.append(bundle.archive_id)

            if archive_candidates:
                bundle2 = self.archiver.archive_records(
                    self.db,
                    project_uuid=puuid,
                    project_path=resolved_path,
                    records=archive_candidates,
                    reason=f"Archived {len(archive_candidates)} low-salience/aged/excess noise memories",
                    policy=pol.name,
                    event_type="archive",
                )
                archive_ids_created.append(bundle2.archive_id)

            with self.db.get_connection_for_reading() as conn:
                active_after = conn.execute("SELECT COUNT(*) FROM memories WHERE project_id = ?", (pid,)).fetchone()[0]
        else:
            active_after = max(0, active_before - removed_projected)

        # Attach recent ledger events (read-only)
        recent_events: List[Dict[str, Any]] = []
        try:
            ledger = self.archiver._effective_ledger(self.db)
            for ev in ledger.get_events(project=resolved_path, limit=5):
                recent_events.append(ev.to_dict())
        except Exception:
            pass

        return LifecyclePlan(
            project_path=resolved_path,
            project_uuid=puuid,
            dry_run=dry_run,
            policy=pol.to_dict(),
            active_before=active_before,
            active_after=active_after,
            protected_ids=protected_ids,
            duplicate_clusters=duplicate_clusters,
            archive_candidate_ids=archive_candidate_ids,
            contradictions_detected=detected_ctrs,
            archive_ids_created=archive_ids_created,
            actions=actions,
            recent_ledger_events=recent_events,
        )
