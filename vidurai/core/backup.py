"""
Safe Local Backup & Restore Engine for Vidurai (V-PROD-01)

Provides WAL-safe online SQLite snapshots (via ``sqlite3.Connection.backup``)
packaged with cold archives, forgetting ledger, and non-secret config into a
SHA-256 checksummed ``.tar.gz`` bundle using Python stdlib only.

Security invariants:
- Excludes ``mcp_credentials.json`` and any ``*token*`` / ``*secret*`` files
  by default (``include_credentials=False``).
- Blocks path traversal (``..``, absolute paths, symlinks, hardlinks, device
  nodes) during restore (TarSlip / ZipSlip defense).
- Verifies per-file SHA-256 checksums against ``backup_manifest.json`` before
  moving any restored file into ``target_home``.
- Refuses to overwrite an existing non-empty ``memory.db`` unless ``force=True``.
- Verifies restored SQLite database passes ``PRAGMA integrity_check`` and has
  schema version matching ``TARGET_SCHEMA_VERSION`` (15).
"""

from __future__ import annotations

import dataclasses
import fnmatch
import hashlib
import io
import json
import os
import shutil
import sqlite3
import tarfile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from vidurai.storage.migrations import TARGET_SCHEMA_VERSION, get_current_version
from vidurai.version import __version__ as VIDURAI_VERSION

BACKUP_MANIFEST_NAME = "backup_manifest.json"
BACKUP_FORMAT = "vidurai_backup_v1"

_CREDENTIAL_PATTERNS = (
    "mcp_credentials.json",
    "*token*",
    "*secret*",
    "*credential*",
    "*.key",
    "*.pem",
)

# Runtime/ephemeral files that should not be snapshotted into backups
_EXCLUDED_RUNTIME_NAMES = {
    "memory.db-wal",
    "memory.db-shm",
    "memory.db-journal",
    "daemon.pid",
    "human-control.pid",
    "vidurai.sock",
    "vidurai.log",
}

_EXCLUDED_DIR_NAMES = {
    "backups",
    "__pycache__",
    ".pytest_cache",
}


class BackupError(Exception):
    """Raised when backup creation or restore validation fails."""


class BackupSecurityError(BackupError):
    """Raised when an archive violates path-safety or integrity invariants."""


@dataclasses.dataclass
class BackupResult:
    archive_path: str
    size_bytes: int
    file_count: int
    vidurai_version: str
    schema_version: int
    include_credentials: bool
    manifest_sha256: str
    files_included: List[str]
    files_excluded_credentials: List[str]
    created_at: str

    def to_dict(self) -> Dict[str, object]:
        return dataclasses.asdict(self)


@dataclasses.dataclass
class BackupRestoreResult:
    archive_path: str
    target_home: str
    restored_files: List[str]
    file_count: int
    schema_version: int
    integrity_check: str
    vidurai_version: str
    forced_overwrite: bool

    def to_dict(self) -> Dict[str, object]:
        return dataclasses.asdict(self)


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _is_credential_file(rel_posix: str) -> bool:
    name = Path(rel_posix).name.lower()
    lower_rel = rel_posix.lower()
    for pat in _CREDENTIAL_PATTERNS:
        if fnmatch.fnmatch(name, pat) or fnmatch.fnmatch(lower_rel, pat):
            return True
    return False


def _should_skip_file(rel_path: Path) -> bool:
    if any(part in _EXCLUDED_DIR_NAMES for part in rel_path.parts):
        return True
    name = rel_path.name
    if name in _EXCLUDED_RUNTIME_NAMES:
        return True
    if name.endswith((".db-wal", ".db-shm", ".db-journal", ".sock", ".pid")):
        return True
    return False


def _validate_relative_member(name: str) -> Path:
    """Validate that a tar member name is a safe relative path (TarSlip guard)."""
    if not name or "\x00" in name:
        raise BackupSecurityError(f"Unsafe archive member name: {name!r}")
    normalized = name.replace("\\", "/")
    if normalized.startswith("/") or normalized.startswith("~"):
        raise BackupSecurityError(f"Absolute path forbidden in backup archive: {name!r}")
    # Check Windows drive prefixes like C:/...
    if len(normalized) >= 2 and normalized[1] == ":":
        raise BackupSecurityError(f"Drive-prefixed path forbidden in backup archive: {name!r}")
    parts = [p for p in normalized.split("/") if p not in ("", ".")]
    if not parts:
        raise BackupSecurityError(f"Invalid empty archive member path: {name!r}")
    if any(p == ".." for p in parts):
        raise BackupSecurityError(f"Path traversal forbidden in backup archive: {name!r}")
    return Path(*parts)


def _snapshot_sqlite_wal_safe(src_db: Path, dst_db: Path) -> int:
    """Create a WAL-safe consistent snapshot using ``sqlite3.Connection.backup``."""
    src_conn = sqlite3.connect(str(src_db), timeout=30.0)
    try:
        schema_ver = get_current_version(src_conn)
        dst_conn = sqlite3.connect(str(dst_db))
        try:
            src_conn.backup(dst_conn)
            dst_conn.commit()
        finally:
            dst_conn.close()
    finally:
        src_conn.close()
    return schema_ver


def create_backup(
    vidurai_home: Path | str,
    output_path: Optional[Path | str] = None,
    include_credentials: bool = False,
) -> BackupResult:
    """
    Create a checksummed, WAL-safe ``.tar.gz`` backup of ``vidurai_home``.

    By default ``include_credentials=False`` excludes ``mcp_credentials.json``
    and any ``*token*`` / ``*secret*`` / ``*credential*`` / ``*.key`` / ``*.pem``
    files so backups cannot accidentally leak live MCP tokens or secrets.
    """
    home = Path(vidurai_home).expanduser().resolve()
    if not home.exists() or not home.is_dir():
        raise BackupError(f"VIDURAI_HOME does not exist or is not a directory: {home}")

    created_at = datetime.now(timezone.utc).isoformat()
    if output_path is None:
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_path = home / "backups" / f"vidurai-backup-{stamp}.tar.gz"
    else:
        out_path = Path(output_path).expanduser().resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    files_to_pack: List[Tuple[str, Path]] = []
    excluded_creds: List[str] = []
    schema_version = TARGET_SCHEMA_VERSION

    with tempfile.TemporaryDirectory(prefix="vidurai_backup_") as tmpdir:
        tmp_path = Path(tmpdir)
        db_src = home / "memory.db"
        if db_src.exists() and db_src.is_file():
            db_snap = tmp_path / "memory.db"
            schema_version = _snapshot_sqlite_wal_safe(db_src, db_snap)
            files_to_pack.append(("memory.db", db_snap))

        # Collect forgetting_ledger.jsonl, archive/ cold bundles, and non-secret configs
        for root, dirs, filenames in os.walk(home):
            root_path = Path(root)
            rel_root = root_path.relative_to(home)
            # Prune excluded dirs in-place so os.walk does not descend
            dirs[:] = sorted(d for d in dirs if d not in _EXCLUDED_DIR_NAMES)
            for fname in sorted(filenames):
                full = root_path / fname
                if full.is_symlink():
                    continue
                rel = rel_root / fname if str(rel_root) != "." else Path(fname)
                rel_posix = rel.as_posix()
                if rel_posix == "memory.db" or _should_skip_file(rel):
                    continue
                if full.resolve() == out_path:
                    continue
                if _is_credential_file(rel_posix) and not include_credentials:
                    excluded_creds.append(rel_posix)
                    continue
                # Snapshot any other stray SQLite .db files safely via backup API
                if full.suffix.lower() == ".db":
                    snap_file = tmp_path / rel
                    snap_file.parent.mkdir(parents=True, exist_ok=True)
                    _snapshot_sqlite_wal_safe(full, snap_file)
                    files_to_pack.append((rel_posix, snap_file))
                else:
                    files_to_pack.append((rel_posix, full))

        # Deterministic ordering
        files_to_pack.sort(key=lambda pair: pair[0])

        checksums: Dict[str, str] = {}
        sizes: Dict[str, int] = {}
        for rel_posix, src in files_to_pack:
            checksums[rel_posix] = _sha256_file(src)
            sizes[rel_posix] = src.stat().st_size

        manifest = {
            "format": BACKUP_FORMAT,
            "vidurai_version": VIDURAI_VERSION,
            "schema_version": schema_version,
            "created_at": created_at,
            "include_credentials": bool(include_credentials),
            "file_count": len(files_to_pack),
            "files": checksums,
            "sizes": sizes,
        }
        manifest_bytes = json.dumps(manifest, indent=2, sort_keys=True).encode("utf-8")
        manifest_sha = hashlib.sha256(manifest_bytes).hexdigest()

        # Write archive atomically via temp file in destination directory
        fd, tmp_tar_name = tempfile.mkstemp(
            prefix=".vidurai_backup_", suffix=".tar.gz.tmp", dir=str(out_path.parent)
        )
        os.close(fd)
        tmp_tar_path = Path(tmp_tar_name)
        try:
            with tarfile.open(tmp_tar_path, mode="w:gz") as tf:
                m_info = tarfile.TarInfo(name=BACKUP_MANIFEST_NAME)
                m_info.size = len(manifest_bytes)
                m_info.mode = 0o600
                tf.addfile(m_info, io.BytesIO(manifest_bytes))

                for rel_posix, src in files_to_pack:
                    info = tf.gettarinfo(str(src), arcname=rel_posix)
                    # Restrict file permissions inside archive for privacy
                    if info.isfile():
                        info.mode = 0o600
                        with src.open("rb") as fh:
                            tf.addfile(info, fh)
            os.replace(tmp_tar_path, out_path)
            os.chmod(out_path, 0o600)
        except Exception:
            tmp_tar_path.unlink(missing_ok=True)
            raise

    return BackupResult(
        archive_path=str(out_path),
        size_bytes=out_path.stat().st_size,
        file_count=len(files_to_pack),
        vidurai_version=VIDURAI_VERSION,
        schema_version=schema_version,
        include_credentials=bool(include_credentials),
        manifest_sha256=manifest_sha,
        files_included=[rel for rel, _ in files_to_pack],
        files_excluded_credentials=sorted(excluded_creds),
        created_at=created_at,
    )


def restore_backup(
    archive_path: Path | str,
    target_home: Path | str,
    force: bool = False,
) -> BackupRestoreResult:
    """
    Safely verify and restore a Vidurai ``.tar.gz`` backup into ``target_home``.

    - Blocks path traversal (``..``, absolute paths) and special members (symlinks,
      hardlinks, FIFOs, devices).
    - Verifies every file's SHA-256 against ``backup_manifest.json`` before
      moving anything into ``target_home``.
    - Refuses to overwrite an existing non-empty ``memory.db`` unless ``force=True``.
    - Verifies restored SQLite DB passes ``PRAGMA integrity_check`` and matches
      ``TARGET_SCHEMA_VERSION`` (15).
    """
    arc = Path(archive_path).expanduser().resolve()
    if not arc.exists() or not arc.is_file():
        raise BackupError(f"Backup archive not found: {arc}")

    dest = Path(target_home).expanduser().resolve()
    existing_db = dest / "memory.db"
    forced_overwrite = False
    if existing_db.exists() and existing_db.stat().st_size > 0:
        if not force:
            raise BackupError(
                f"Refusing to overwrite existing non-empty database at {existing_db}. "
                "Re-run with force=True (--force) to replace it."
            )
        forced_overwrite = True

    with tempfile.TemporaryDirectory(prefix="vidurai_restore_") as tmpdir:
        stage_dir = Path(tmpdir)
        seen_members: Dict[str, Path] = {}

        try:
            tf = tarfile.open(arc, mode="r:*")
        except tarfile.TarError as exc:
            raise BackupError(f"Invalid or corrupted backup archive: {exc}") from exc

        with tf:
            for member in tf.getmembers():
                # Reject symlinks, hardlinks, FIFOs, device nodes
                if not member.isfile():
                    if member.isdir():
                        _validate_relative_member(member.name)
                        continue
                    raise BackupSecurityError(
                        f"Unsupported/unsafe archive member type for {member.name!r}"
                    )

                safe_rel = _validate_relative_member(member.name)
                rel_posix = safe_rel.as_posix()
                if rel_posix in seen_members:
                    raise BackupSecurityError(f"Duplicate member in archive: {rel_posix!r}")

                out_file = (stage_dir / safe_rel).resolve()
                if not out_file.is_relative_to(stage_dir.resolve()):
                    raise BackupSecurityError(
                        f"Archive member escapes staging directory: {member.name!r}"
                    )
                out_file.parent.mkdir(parents=True, exist_ok=True)
                extracted = tf.extractfile(member)
                if extracted is None:
                    raise BackupError(f"Could not read archive member: {member.name!r}")
                with extracted, out_file.open("wb") as fh:
                    shutil.copyfileobj(extracted, fh)
                seen_members[rel_posix] = out_file

        manifest_file = seen_members.get(BACKUP_MANIFEST_NAME)
        if manifest_file is None:
            raise BackupSecurityError(
                f"Backup archive is missing required {BACKUP_MANIFEST_NAME}."
            )

        try:
            manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BackupSecurityError(f"Invalid {BACKUP_MANIFEST_NAME}: {exc}") from exc

        if not isinstance(manifest, dict) or manifest.get("format") != BACKUP_FORMAT:
            raise BackupSecurityError(
                f"Unsupported backup format in {BACKUP_MANIFEST_NAME}: "
                f"{manifest.get('format') if isinstance(manifest, dict) else type(manifest).__name__}"
            )

        expected_files = manifest.get("files")
        if not isinstance(expected_files, dict):
            raise BackupSecurityError(f"Invalid 'files' map in {BACKUP_MANIFEST_NAME}.")

        # Ensure every manifested file exists and matches SHA-256
        for rel_key, expected_sha in expected_files.items():
            safe_rel = _validate_relative_member(str(rel_key))
            rel_posix = safe_rel.as_posix()
            staged = seen_members.get(rel_posix)
            if staged is None:
                raise BackupSecurityError(
                    f"Manifest lists missing file in archive: {rel_posix!r}"
                )
            actual_sha = _sha256_file(staged)
            if actual_sha != str(expected_sha):
                raise BackupSecurityError(
                    f"SHA-256 checksum mismatch for {rel_posix!r}: "
                    f"expected {expected_sha}, got {actual_sha}"
                )

        # Reject unexpected unmanifested files inside archive
        extra_members = sorted(
            k for k in seen_members.keys() if k != BACKUP_MANIFEST_NAME and k not in expected_files
        )
        if extra_members:
            raise BackupSecurityError(
                f"Archive contains unmanifested file(s): {', '.join(extra_members)}"
            )

        # Validate SQLite DB integrity & schema version BEFORE touching target_home
        integrity_status = "no_db"
        restored_schema = int(manifest.get("schema_version") or 0)
        staged_db = seen_members.get("memory.db")
        if staged_db is not None:
            conn = sqlite3.connect(str(staged_db))
            try:
                row = conn.execute("PRAGMA integrity_check").fetchone()
                integrity_status = str(row[0]) if row else "unknown"
                if integrity_status.lower() != "ok":
                    raise BackupError(
                        f"Restored memory.db failed PRAGMA integrity_check: {integrity_status}"
                    )
                restored_schema = get_current_version(conn)
                if restored_schema != TARGET_SCHEMA_VERSION:
                    raise BackupError(
                        f"Restored database schema version ({restored_schema}) does not match "
                        f"supported TARGET_SCHEMA_VERSION ({TARGET_SCHEMA_VERSION})."
                    )
            finally:
                conn.close()
        elif restored_schema != TARGET_SCHEMA_VERSION:
            raise BackupError(
                f"Backup manifest schema version ({restored_schema}) does not match "
                f"supported TARGET_SCHEMA_VERSION ({TARGET_SCHEMA_VERSION})."
            )

        # All checks passed — copy verified files into target_home
        dest.mkdir(parents=True, exist_ok=True)
        # Clear stale WAL/SHM sidecars if replacing memory.db
        if staged_db is not None:
            for sidecar in ("memory.db-wal", "memory.db-shm", "memory.db-journal"):
                (dest / sidecar).unlink(missing_ok=True)

        restored_list: List[str] = []
        for rel_posix in sorted(expected_files.keys()):
            safe_rel = _validate_relative_member(rel_posix)
            staged = seen_members[safe_rel.as_posix()]
            final_path = dest / safe_rel
            final_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(staged, final_path)
            os.chmod(final_path, 0o600)
            restored_list.append(safe_rel.as_posix())

    return BackupRestoreResult(
        archive_path=str(arc),
        target_home=str(dest),
        restored_files=restored_list,
        file_count=len(restored_list),
        schema_version=restored_schema,
        integrity_check=integrity_status,
        vidurai_version=str(manifest.get("vidurai_version") or "unknown"),
        forced_overwrite=forced_overwrite,
    )
