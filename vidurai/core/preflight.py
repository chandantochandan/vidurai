import os
import shutil
import subprocess
import dataclasses
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, Callable
import logging

from vidurai.config import get_vidurai_home
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION, get_current_version

logger = logging.getLogger("vidurai.preflight")


class PreflightError(Exception):
    pass


@dataclasses.dataclass
class PreflightResult:
    status: str  # "READY" or "BLOCKED"
    executable_path: Optional[str] = None
    executable_version: Optional[str] = None
    runtime_schema_version: int = TARGET_SCHEMA_VERSION
    db_schema_version: Optional[int] = None
    reason: Optional[str] = None
    vidurai_home: Optional[str] = None
    journal_mode: Optional[str] = None
    runner: Optional[str] = None
    scope: str = "full"  # "core", "runner", or "full"

    def dict(self) -> Dict[str, Any]:
        return dataclasses.asdict(self)


def discover_codex() -> Tuple[Optional[str], Optional[str], Optional[str]]:
    """
    Returns (resolved_path, version, error_reason).
    1. CODEX_BIN if set
    2. PATH
    3. MacOS default bundle
    4. ~/.vidurai/bin
    5. Node global paths
    """
    candidates = []

    # 1. Configured path
    if env_path := os.environ.get("CODEX_BIN"):
        candidates.append(Path(env_path))

    # 2. PATH
    if path_bin := shutil.which("codex"):
        candidates.append(Path(path_bin))

    home = Path.home()
    # 3-5. Fallbacks
    candidates.extend([
        Path("/Applications/ChatGPT.app/Contents/Resources/codex"),
        home / ".vidurai" / "bin" / "codex",
        home / ".npm-global" / "bin" / "codex",
        home / ".nvm" / "versions" / "node" / "current" / "bin" / "codex",
        Path.cwd() / "node_modules" / ".bin" / "codex",
    ])

    exists_but_failed = False
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            exists_but_failed = True
            try:
                # Validate by fetching version
                proc = subprocess.run(
                    [str(candidate), "--version"],
                    capture_output=True,
                    text=True,
                    timeout=5,
                )
                if proc.returncode == 0:
                    version = proc.stdout.strip() or proc.stderr.strip()
                    return str(candidate), version, None
            except Exception:
                # If execution fails, continue to next candidate
                continue

    if exists_but_failed:
        # If we had candidates but none executed properly
        return (
            None,
            None,
            "Codex executable discovered but failed validation or threw an error on execution.",
        )
    return None, None, "No valid Codex executable discovered in any standard paths."


SUPPORTED_RUNNERS: Dict[str, Callable[[], Tuple[Optional[str], Optional[str], Optional[str]]]] = {
    "codex": discover_codex,
}


def run_core_preflight(db) -> PreflightResult:
    """
    Validate local Vidurai core/domain invariants only.

    Checks (strictly read-only, no external agent CLI required):
    1. VIDURAI_HOME resolution
    2. Local SQLite read access and WAL journal mode (when backed by a file DB)
    3. Exact schema compatibility (db_schema == TARGET_SCHEMA_VERSION)
    """
    # 1. Resolve canonical VIDURAI_HOME
    try:
        vidurai_home = get_vidurai_home()
        if not str(vidurai_home).strip():
            return PreflightResult(
                "BLOCKED",
                scope="core",
                reason="VIDURAI_HOME resolved to an empty path.",
            )
    except Exception as e:
        return PreflightResult(
            "BLOCKED",
            scope="core",
            reason=f"Failed to resolve VIDURAI_HOME: {e}",
        )

    # 2. Read-only DB connectivity, WAL mode, and schema version
    journal_mode: Optional[str] = None
    conn_ctx = None
    try:
        conn_ctx = db.get_connection_for_reading()
        with conn_ctx as conn:
            if hasattr(conn, "execute"):
                row = conn.execute("PRAGMA journal_mode").fetchone()
                if row is not None:
                    journal_mode = str(row[0]).lower()
                    if journal_mode not in {"wal", "memory"}:
                        return PreflightResult(
                            "BLOCKED",
                            vidurai_home=str(vidurai_home),
                            journal_mode=journal_mode,
                            scope="core",
                            reason=f"SQLite journal mode is '{journal_mode}', expected 'wal'.",
                        )
            db_schema = get_current_version(conn)
    except Exception as e:
        return PreflightResult(
            "BLOCKED",
            vidurai_home=str(vidurai_home),
            journal_mode=journal_mode,
            scope="core",
            reason=f"Failed to read database schema: {e}",
        )
    finally:
        close = getattr(conn_ctx, "close", None)
        if callable(close):
            close()

    if db_schema != TARGET_SCHEMA_VERSION:
        if db_schema > TARGET_SCHEMA_VERSION:
            return PreflightResult(
                "BLOCKED",
                db_schema_version=db_schema,
                vidurai_home=str(vidurai_home),
                journal_mode=journal_mode,
                scope="core",
                reason=(
                    f"Database schema version {db_schema} is newer than supported runtime "
                    f"version {TARGET_SCHEMA_VERSION}. Please upgrade Vidurai."
                ),
            )
        return PreflightResult(
            "BLOCKED",
            db_schema_version=db_schema,
            vidurai_home=str(vidurai_home),
            journal_mode=journal_mode,
            scope="core",
            reason=(
                f"Database schema version {db_schema} is older than required runtime "
                f"version {TARGET_SCHEMA_VERSION}. Please run migrations before invoking agents."
            ),
        )

    return PreflightResult(
        "READY",
        runtime_schema_version=TARGET_SCHEMA_VERSION,
        db_schema_version=db_schema,
        vidurai_home=str(vidurai_home),
        journal_mode=journal_mode,
        scope="core",
    )


def assert_core_preflight(db) -> PreflightResult:
    """
    Validate local Vidurai core/domain invariants and raise PreflightError if BLOCKED.
    Safe to call from domain orchestration/workflow services without external agent CLIs.
    """
    result = run_core_preflight(db)
    if result.status == "BLOCKED":
        raise PreflightError(result.reason)
    return result


def run_runner_preflight(runner_name: str = "codex") -> PreflightResult:
    """
    Validate external agent runner executable availability and version.
    Enforced only at the external runner adapter boundary (or explicit full preflight).
    """
    normalized = (runner_name or "").strip().lower()
    discover_fn = SUPPORTED_RUNNERS.get(normalized)
    if discover_fn is None:
        return PreflightResult(
            "BLOCKED",
            runner=runner_name,
            scope="runner",
            reason=f"Unsupported external runner '{runner_name}'.",
        )

    exe_path, exe_version, exe_reason = discover_fn()
    if not exe_path:
        return PreflightResult(
            "BLOCKED",
            runner=normalized,
            scope="runner",
            reason=exe_reason or f"{normalized} executable not found.",
        )

    return PreflightResult(
        "READY",
        executable_path=exe_path,
        executable_version=exe_version,
        runtime_schema_version=TARGET_SCHEMA_VERSION,
        runner=normalized,
        scope="runner",
    )


def assert_runner_preflight(runner_name: str = "codex") -> PreflightResult:
    """
    Validate an external runner adapter executable and raise PreflightError if BLOCKED.
    """
    result = run_runner_preflight(runner_name)
    if result.status == "BLOCKED":
        raise PreflightError(result.reason)
    return result


def run_preflight(db, runner_name: Optional[str] = "codex") -> PreflightResult:
    """
    Execute full preflight verification (core invariants + optional external runner check).
    Defaults to checking the 'codex' runner for backward compatibility.
    """
    core_result = run_core_preflight(db)
    if core_result.status == "BLOCKED":
        return core_result

    if not runner_name:
        return core_result

    runner_result = run_runner_preflight(runner_name)
    if runner_result.status == "BLOCKED":
        return PreflightResult(
            "BLOCKED",
            db_schema_version=core_result.db_schema_version,
            vidurai_home=core_result.vidurai_home,
            journal_mode=core_result.journal_mode,
            runner=runner_result.runner,
            scope="full",
            reason=runner_result.reason,
        )

    return PreflightResult(
        "READY",
        executable_path=runner_result.executable_path,
        executable_version=runner_result.executable_version,
        runtime_schema_version=TARGET_SCHEMA_VERSION,
        db_schema_version=core_result.db_schema_version,
        vidurai_home=core_result.vidurai_home,
        journal_mode=core_result.journal_mode,
        runner=runner_result.runner,
        scope="full",
    )


def assert_preflight(db, runner_name: Optional[str] = "codex") -> PreflightResult:
    """
    Run full preflight (core + external runner) and raise PreflightError if BLOCKED.
    """
    result = run_preflight(db, runner_name=runner_name)
    if result.status == "BLOCKED":
        raise PreflightError(result.reason)
    return result
