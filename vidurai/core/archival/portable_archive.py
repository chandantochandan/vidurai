"""
Portable Reversible Cold Archive (V-VISM-01)

Stdlib-only gzipped JSONL archival under `<archive_dir>/YYYY/MM/<archive_id>.jsonl.gz`.
Zero dependency on optional [archival] (pandas/pyarrow) or [ai] extras.

Guarantees:
- Sanitizes all payloads via PIISanitizer before writing to disk.
- Records SHA-256 integrity checksum in header; rejects tampered archives on restore.
- Atomically removes archived rows from memories, memories_fts, and audience_gists.
- Logs auditable reversible events to forgetting_ledger.jsonl.
- Supports hard purge propagation so deleted memories can NEVER be resurrected.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Set, Tuple

from vidurai.config import get_vidurai_home
from vidurai.core.forgetting_ledger import ForgettingEvent, ForgettingLedger
from vidurai.core.ingestion.sanitizer import sanitize_obj

ARCHIVE_SCHEMA = "vidurai_portable_archive_v1"


@dataclass
class ArchiveBundle:
    archive_id: str
    archive_path: str
    project_uuid: str
    record_count: int
    sha256: str
    created_at: str
    archived_ids: List[int] = field(default_factory=list)
    reason: str = ""
    policy: str = "vismriti_v3"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "archive_id": self.archive_id,
            "archive_path": self.archive_path,
            "project_uuid": self.project_uuid,
            "record_count": self.record_count,
            "sha256": self.sha256,
            "created_at": self.created_at,
            "archived_ids": self.archived_ids,
            "reason": self.reason,
            "policy": self.policy,
        }


@dataclass
class RestoreResult:
    archive_id: str
    project_uuid: str
    restored_count: int
    skipped_existing_count: int
    restored_ids: List[int] = field(default_factory=list)
    archive_path: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "archive_id": self.archive_id,
            "project_uuid": self.project_uuid,
            "restored_count": self.restored_count,
            "skipped_existing_count": self.skipped_existing_count,
            "restored_ids": self.restored_ids,
            "archive_path": self.archive_path,
        }


def _records_sha256(records: Sequence[Dict[str, Any]]) -> str:
    canonical = json.dumps(list(records), sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def _resolve_archive_dir(archive_dir: Optional[Path] = None, db=None) -> Path:
    if archive_dir is not None:
        return Path(archive_dir)
    if db is not None and getattr(db, "db_path", None):
        return Path(db.db_path).parent / "archive"
    return get_vidurai_home() / "archive"


def _resolve_ledger(ledger_path: Optional[Path] = None, archive_dir: Optional[Path] = None, db=None) -> ForgettingLedger:
    if ledger_path is not None:
        return ForgettingLedger(str(ledger_path))
    base = _resolve_archive_dir(archive_dir, db).parent
    return ForgettingLedger(str(base / "forgetting_ledger.jsonl"))


class PortableArchiver:
    """
    Reversible gzipped JSONL cold archiver with SHA-256 verification and
    hard-deletion purge propagation.
    """

    def __init__(
        self,
        archive_dir: Optional[Path] = None,
        ledger_path: Optional[Path] = None,
    ):
        self.archive_dir = Path(archive_dir) if archive_dir is not None else None
        self.ledger_path = Path(ledger_path) if ledger_path is not None else None

    def _effective_dir(self, db=None) -> Path:
        return _resolve_archive_dir(self.archive_dir, db)

    def _effective_ledger(self, db=None) -> ForgettingLedger:
        return _resolve_ledger(self.ledger_path, self.archive_dir, db)

    def _find_archive_file(self, archive_id: str, db=None) -> Optional[Path]:
        root = self._effective_dir(db)
        if not root.exists():
            return None
        matches = list(root.rglob(f"{archive_id}.jsonl.gz"))
        return matches[0] if matches else None

    def _write_bundle(self, path: Path, header: Dict[str, Any], records: Sequence[Dict[str, Any]]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with gzip.open(path, "wt", encoding="utf-8") as fh:
            fh.write(json.dumps(header, sort_keys=True) + "\n")
            for rec in records:
                fh.write(json.dumps(rec, sort_keys=True) + "\n")

    def _read_bundle(self, path: Path) -> Tuple[Dict[str, Any], List[Dict[str, Any]]]:
        with gzip.open(path, "rt", encoding="utf-8") as fh:
            lines = [line.strip() for line in fh if line.strip()]
        if not lines:
            raise ValueError(f"Archive {path.name} is empty")
        header = json.loads(lines[0])
        records = [json.loads(line) for line in lines[1:]]
        expected_sha = header.get("sha256", "")
        actual_sha = _records_sha256(records)
        if expected_sha != actual_sha:
            raise ValueError(
                f"Archive integrity check failed for {header.get('archive_id', path.name)}: "
                f"expected sha256 {expected_sha[:12]}, got {actual_sha[:12]}"
            )
        return header, records

    def archive_records(
        self,
        db,
        project_uuid: str,
        project_path: str,
        records: Sequence[Dict[str, Any]],
        reason: str,
        policy: str = "vismriti_v3",
        event_type: str = "archive",
        consolidated_into: Optional[List[int]] = None,
    ) -> ArchiveBundle:
        """
        Sanitize, gzip-archive, atomically remove from SQLite (memories,
        memories_fts, audience_gists), and log a reversible forgetting ledger event.
        """
        if not records:
            raise ValueError("Cannot create archive with zero records")

        now_dt = datetime.now(timezone.utc)
        archive_id = f"arch-{now_dt.strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:8]}"
        root = self._effective_dir(db)
        rel_dir = root / now_dt.strftime("%Y") / now_dt.strftime("%m")
        archive_path = rel_dir / f"{archive_id}.jsonl.gz"

        # Sanitize all string fields before writing to cold storage
        clean_records: List[Dict[str, Any]] = []
        archived_ids: List[int] = []
        for rec in records:
            row_copy = {
                "id": int(rec["id"]),
                "project_id": int(rec["project_id"]) if rec.get("project_id") is not None else None,
                "verbatim": rec.get("verbatim") or "",
                "gist": rec.get("gist") or "",
                "event_type": rec.get("event_type") or "note",
                "file_path": rec.get("file_path"),
                "line_number": rec.get("line_number"),
                "salience": rec.get("salience") or "MEDIUM",
                "access_count": int(rec.get("access_count") or 0),
                "last_accessed": rec.get("last_accessed"),
                "tags": rec.get("tags"),
                "pinned": int(rec.get("pinned") or 0),
                "pin_reason": rec.get("pin_reason"),
                "pinned_at": rec.get("pinned_at"),
                "created_at": rec.get("created_at"),
                "expires_at": rec.get("expires_at"),
                "occurrence_count": int(rec.get("occurrence_count") or 1),
                "category": rec.get("category") or "evidence",
                "confirmation_status": rec.get("confirmation_status") or "unconfirmed",
                "superseded_by": rec.get("superseded_by"),
            }
            clean_rec = sanitize_obj(row_copy)
            clean_records.append(clean_rec)
            archived_ids.append(int(rec["id"]))

        sha = _records_sha256(clean_records)
        header = {
            "schema": ARCHIVE_SCHEMA,
            "archive_id": archive_id,
            "project_uuid": project_uuid,
            "project_path": project_path,
            "created_at": now_dt.isoformat().replace("+00:00", "Z"),
            "record_count": len(clean_records),
            "sha256": sha,
            "reason": reason,
            "policy": policy,
        }
        self._write_bundle(archive_path, header, clean_records)

        # Count before removal
        with db.get_connection_for_reading() as conn:
            pid_row = conn.execute(
                "SELECT id FROM projects WHERE project_uuid = ? OR path = ? LIMIT 1",
                (project_uuid, project_path),
            ).fetchone()
            pid = int(pid_row[0]) if pid_row else None
            before_count = (
                conn.execute("SELECT COUNT(*) FROM memories WHERE project_id = ?", (pid,)).fetchone()[0]
                if pid is not None
                else len(archived_ids)
            )

        # Atomically remove archived rows from active SQLite tables
        placeholders = ",".join("?" for _ in archived_ids)
        id_tuple = tuple(archived_ids)
        queries = [
            (f"DELETE FROM memories_fts WHERE memory_id IN ({placeholders})", id_tuple),
            (f"DELETE FROM audience_gists WHERE memory_id IN ({placeholders})", id_tuple),
            (f"DELETE FROM memories WHERE id IN ({placeholders})", id_tuple),
        ]
        db._enqueue_transaction(queries).result()

        after_count = max(0, before_count - len(archived_ids))
        ledger = self._effective_ledger(db)
        ledger.log_event(
            ForgettingEvent(
                timestamp=datetime.now(),
                event_type=event_type,
                action="portable_archive_gz",
                project_path=project_path,
                memories_before=before_count,
                memories_after=after_count,
                memories_removed=archived_ids,
                consolidated_into=list(consolidated_into or []),
                entities_preserved=0,
                root_causes_preserved=0,
                resolutions_preserved=0,
                reason=reason,
                policy=policy,
                reversible=True,
                details={
                    "archive_id": archive_id,
                    "archive_path": str(archive_path),
                    "project_uuid": project_uuid,
                    "sha256": sha,
                },
            )
        )

        return ArchiveBundle(
            archive_id=archive_id,
            archive_path=str(archive_path),
            project_uuid=project_uuid,
            record_count=len(clean_records),
            sha256=sha,
            created_at=header["created_at"],
            archived_ids=archived_ids,
            reason=reason,
            policy=policy,
        )

    def restore_archive(
        self,
        db,
        archive_id: str,
        project_uuid: Optional[str] = None,
    ) -> RestoreResult:
        """
        Verify SHA-256 integrity, optionally check project_uuid scope, and
        atomically restore records into memories + memories_fts without duplicating
        already-present IDs.
        """
        archive_path = self._find_archive_file(archive_id, db)
        if archive_path is None:
            raise FileNotFoundError(f"Archive '{archive_id}' not found under {self._effective_dir(db)}")

        header, records = self._read_bundle(archive_path)
        arch_puuid = str(header.get("project_uuid") or "")
        arch_path = str(header.get("project_path") or "")
        if project_uuid and arch_puuid and arch_puuid != project_uuid:
            raise ValueError(
                f"Archive '{archive_id}' belongs to project '{arch_puuid}', not '{project_uuid}'"
            )

        pid = db.get_or_create_project(arch_path or arch_puuid, identity={"project_uuid": arch_puuid} if arch_puuid else None)

        with db.get_connection_for_reading() as conn:
            existing_ids = {
                int(r[0])
                for r in conn.execute("SELECT id FROM memories").fetchall()
            }
            before_count = conn.execute("SELECT COUNT(*) FROM memories WHERE project_id = ?", (pid,)).fetchone()[0]

        restored_ids: List[int] = []
        skipped = 0
        queries: List[Tuple[str, tuple]] = []

        for rec in records:
            mid = int(rec["id"])
            if mid in existing_ids:
                skipped += 1
                continue
            queries.append(
                (
                    """
                    INSERT INTO memories (
                        id, project_id, verbatim, event_type, file_path, line_number,
                        salience, access_count, last_accessed, gist, tags, pinned,
                        pin_reason, pinned_at, created_at, expires_at, occurrence_count,
                        category, confirmation_status, superseded_by
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        mid,
                        pid,
                        rec.get("verbatim") or "",
                        rec.get("event_type") or "note",
                        rec.get("file_path"),
                        rec.get("line_number"),
                        rec.get("salience") or "MEDIUM",
                        int(rec.get("access_count") or 0),
                        rec.get("last_accessed"),
                        rec.get("gist") or "",
                        rec.get("tags"),
                        int(rec.get("pinned") or 0),
                        rec.get("pin_reason"),
                        rec.get("pinned_at"),
                        rec.get("created_at"),
                        rec.get("expires_at"),
                        int(rec.get("occurrence_count") or 1),
                        rec.get("category") or "evidence",
                        rec.get("confirmation_status") or "unconfirmed",
                        rec.get("superseded_by"),
                    ),
                )
            )
            queries.append(
                (
                    "INSERT INTO memories_fts (memory_id, gist, verbatim, tags) VALUES (?, ?, ?, ?)",
                    (mid, rec.get("gist") or "", rec.get("verbatim") or "", rec.get("tags")),
                )
            )
            restored_ids.append(mid)

        if queries:
            db._enqueue_transaction(queries).result()

        ledger = self._effective_ledger(db)
        ledger.log_event(
            ForgettingEvent(
                timestamp=datetime.now(),
                event_type="restore",
                action="restore_portable_archive",
                project_path=arch_path,
                memories_before=before_count,
                memories_after=before_count + len(restored_ids),
                memories_removed=[],
                consolidated_into=restored_ids,
                entities_preserved=len(restored_ids),
                root_causes_preserved=0,
                resolutions_preserved=0,
                reason=f"Restored archive {archive_id}",
                policy="manual_restore",
                reversible=True,
                details={
                    "archive_id": archive_id,
                    "project_uuid": arch_puuid,
                    "skipped_existing": skipped,
                },
            )
        )

        return RestoreResult(
            archive_id=archive_id,
            project_uuid=arch_puuid,
            restored_count=len(restored_ids),
            skipped_existing_count=skipped,
            restored_ids=restored_ids,
            archive_path=str(archive_path),
        )


def purge_memory_from_archives(
    archive_dir: Path,
    *,
    memory_ids: Optional[Set[int]] = None,
    project_uuid: Optional[str] = None,
) -> int:
    """
    Hard deletion propagation: remove matching memory IDs (or all records for
    project_uuid) from every portable cold archive under archive_dir and update
    each modified archive's SHA-256 checksum atomically so deleted records can
    NEVER be resurrected via restore_archive().
    """
    root = Path(archive_dir)
    if not root.exists():
        return 0
    if not memory_ids and not project_uuid:
        return 0

    purged_total = 0
    archiver = PortableArchiver(archive_dir=root)
    for path in root.rglob("*.jsonl.gz"):
        try:
            header, records = archiver._read_bundle(path)
        except Exception:
            continue

        if project_uuid and str(header.get("project_uuid") or "") == project_uuid and not memory_ids:
            purged_total += len(records)
            path.unlink(missing_ok=True)
            continue

        if memory_ids:
            kept = [r for r in records if int(r.get("id", -1)) not in memory_ids]
            removed = len(records) - len(kept)
            if removed > 0:
                purged_total += removed
                if not kept:
                    path.unlink(missing_ok=True)
                else:
                    header["record_count"] = len(kept)
                    header["sha256"] = _records_sha256(kept)
                    archiver._write_bundle(path, header, kept)

    return purged_total
