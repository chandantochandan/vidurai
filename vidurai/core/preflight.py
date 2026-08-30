import os
import shutil
import subprocess
import dataclasses
from pathlib import Path
from typing import Optional, Dict, Any, Tuple
import logging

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
        Path.cwd() / "node_modules" / ".bin" / "codex"
    ])
    
    exists_but_failed = False
    for candidate in candidates:
        if candidate.exists() and os.access(candidate, os.X_OK):
            exists_but_failed = True
            try:
                # Validate by fetching version
                proc = subprocess.run([str(candidate), "--version"], capture_output=True, text=True, timeout=5)
                if proc.returncode == 0:
                    version = proc.stdout.strip() or proc.stderr.strip()
                    return str(candidate), version, None
            except Exception as e:
                # If execution fails, continue to next candidate
                continue
                
    if exists_but_failed:
        # If we had candidates but none executed properly
        return None, None, "Codex executable discovered but failed validation or threw an error on execution."
    return None, None, "No valid Codex executable discovered in any standard paths."

def run_preflight(db) -> PreflightResult:
    """
    Execute full preflight verification.
    """
    # 1. Database Schema
    try:
        with db.get_connection_for_reading() as conn:
            db_schema = get_current_version(conn)
    except Exception as e:
        return PreflightResult("BLOCKED", reason=f"Failed to read database schema: {e}")
        
    if db_schema != TARGET_SCHEMA_VERSION:
        if db_schema > TARGET_SCHEMA_VERSION:
            return PreflightResult(
                "BLOCKED", 
                db_schema_version=db_schema,
                reason=f"Database schema version {db_schema} is newer than supported runtime version {TARGET_SCHEMA_VERSION}. Please upgrade Vidurai."
            )
        else:
            return PreflightResult(
                "BLOCKED",
                db_schema_version=db_schema,
                reason=f"Database schema version {db_schema} is older than required runtime version {TARGET_SCHEMA_VERSION}. Please run migrations before invoking agents."
            )

    # 2. Codex Executable Discovery
    exe_path, exe_version, exe_reason = discover_codex()
    if not exe_path:
        return PreflightResult(
            "BLOCKED",
            db_schema_version=db_schema,
            reason=exe_reason or "Codex executable not found."
        )

    # READY
    return PreflightResult(
        "READY",
        executable_path=exe_path,
        executable_version=exe_version,
        runtime_schema_version=TARGET_SCHEMA_VERSION,
        db_schema_version=db_schema
    )

def assert_preflight(db) -> PreflightResult:
    """
    Run preflight and raise an exception if BLOCKED.
    Used by the orchestrator to physically prevent execution.
    """
    result = run_preflight(db)
    if result.status == "BLOCKED":
        raise PreflightError(result.reason)
    return result
