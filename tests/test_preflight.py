import os
import pytest
from pathlib import Path
from unittest.mock import patch, MagicMock

from vidurai.core.preflight import (
    run_preflight,
    assert_preflight,
    run_core_preflight,
    assert_core_preflight,
    run_runner_preflight,
    assert_runner_preflight,
    PreflightError,
)
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION

class DummyDB:
    def get_connection_for_reading(self):
        class DummyConnContext:
            def __enter__(self): return self
            def __exit__(self, *args): pass
        return DummyConnContext()

@pytest.fixture
def mock_subprocess():
    with patch("vidurai.core.preflight.subprocess.run") as mock_run:
        mock_proc = MagicMock()
        mock_proc.returncode = 0
        mock_proc.stdout = "Codex v1.0"
        mock_run.return_value = mock_proc
        yield mock_run

@pytest.fixture
def mock_access():
    with patch("vidurai.core.preflight.os.access", return_value=True) as mock_acc:
        yield mock_acc

@pytest.fixture
def mock_exists():
    with patch("pathlib.Path.exists", return_value=True) as mock_ex:
        yield mock_ex

@pytest.fixture
def mock_shutil_which():
    with patch("vidurai.core.preflight.shutil.which") as mock_which:
        mock_which.return_value = None
        yield mock_which

@pytest.fixture
def mock_schema():
    with patch("vidurai.core.preflight.get_current_version") as mock_ver:
        mock_ver.return_value = TARGET_SCHEMA_VERSION
        yield mock_ver

# 1. configured executable valid
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_configured_executable_valid(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    db = DummyDB()
    result = run_preflight(db)
    assert result.status == "READY"
    assert result.executable_path == "/custom/path/codex"
    assert result.executable_version == "Codex v1.0"

# 2. PATH executable valid
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_path_executable_valid(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    mock_shutil_which.return_value = "/usr/bin/codex"
    db = DummyDB()
    result = run_preflight(db)
    assert result.status == "READY"
    assert result.executable_path == "/usr/bin/codex"

# 3. bundled ChatGPT Codex discovered
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_bundled_chatgpt_codex(mock_exists, mock_subprocess, mock_shutil_which, mock_schema):
    def access_side_effect(path, mode):
        return "ChatGPT.app" in str(path)
    with patch("vidurai.core.preflight.os.access", side_effect=access_side_effect):
        db = DummyDB()
        result = run_preflight(db)
        assert result.status == "READY"
        assert result.executable_path == "/Applications/ChatGPT.app/Contents/Resources/codex"

# 4. configured executable invalid -> fallback
@patch.dict(os.environ, {"CODEX_BIN": "/invalid/codex"})
def test_configured_invalid_fallback(mock_exists, mock_subprocess, mock_shutil_which, mock_schema):
    def access_side_effect(path, mode):
        return str(path) == "/usr/bin/codex"
    mock_shutil_which.return_value = "/usr/bin/codex"
    with patch("vidurai.core.preflight.os.access", side_effect=access_side_effect):
        db = DummyDB()
        result = run_preflight(db)
        assert result.status == "READY"
        assert result.executable_path == "/usr/bin/codex"

# 5. no Codex available -> BLOCKED
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_no_codex_available(mock_subprocess, mock_shutil_which, mock_schema):
    with patch("pathlib.Path.exists", return_value=False):
        db = DummyDB()
        result = run_preflight(db)
        assert result.status == "BLOCKED"
        assert "discovered" in result.reason

# 6. executable exists but cannot run -> BLOCKED
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_executable_cannot_run(mock_exists, mock_access, mock_shutil_which, mock_schema):
    with patch("vidurai.core.preflight.subprocess.run") as mock_run:
        mock_proc = MagicMock()
        mock_proc.returncode = 1
        mock_run.return_value = mock_proc
        db = DummyDB()
        result = run_preflight(db)
        assert result.status == "BLOCKED"
        assert "Codex executable discovered but failed validation" in result.reason

# 7. runtime schema == DB schema -> READY
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_runtime_schema_equals_db_schema(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    db = DummyDB()
    result = run_preflight(db)
    assert result.status == "READY"
    assert result.runtime_schema_version == TARGET_SCHEMA_VERSION
    assert result.db_schema_version == TARGET_SCHEMA_VERSION

# 9. runtime older/incompatible with DB -> BLOCKED
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_runtime_older_than_db(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    mock_schema.return_value = TARGET_SCHEMA_VERSION + 1
    db = DummyDB()
    result = run_preflight(db)
    assert result.status == "BLOCKED"
    assert result.db_schema_version == TARGET_SCHEMA_VERSION + 1
    assert "newer than supported runtime version" in result.reason

# 10. runtime newer but incompatible -> BLOCKED
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_runtime_newer_than_db(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    mock_schema.return_value = TARGET_SCHEMA_VERSION - 1
    db = DummyDB()
    result = run_preflight(db)
    assert result.status == "BLOCKED"
    assert result.db_schema_version == TARGET_SCHEMA_VERSION - 1
    assert "older than required runtime version" in result.reason

# 11. preflight failure prevents dispatch
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_preflight_failure_prevents_dispatch(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    mock_schema.return_value = TARGET_SCHEMA_VERSION - 1
    db = DummyDB()
    with pytest.raises(PreflightError) as exc:
        assert_preflight(db)
    assert "older than required runtime version" in str(exc.value)

# 12. successful preflight exposes resolved values deterministically
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_preflight_exposes_resolved_values(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    db = DummyDB()
    result = run_preflight(db)
    data = result.dict()
    assert data["status"] == "READY"
    assert data["executable_path"] == "/custom/path/codex"
    assert data["executable_version"] == "Codex v1.0"
    assert data["runtime_schema_version"] == TARGET_SCHEMA_VERSION

# 13. no DB mutation during compatibility check
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_no_db_mutation(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    mock_schema.return_value = TARGET_SCHEMA_VERSION - 1
    db = DummyDB()
    run_preflight(db)
    mock_schema.assert_called_once()

# 14. repeated preflight is idempotent
@patch.dict(os.environ, {"CODEX_BIN": "/custom/path/codex"})
def test_repeated_preflight_idempotent(mock_exists, mock_access, mock_subprocess, mock_shutil_which, mock_schema):
    db = DummyDB()
    result1 = run_preflight(db)
    result2 = run_preflight(db)
    assert result1 == result2


# --- V-STAB-01: Two-layer preflight decoupling tests ---

# 15. Core preflight succeeds with zero Codex binary available
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_core_preflight_succeeds_without_codex(tmp_path, mock_shutil_which):
    from vidurai.storage.database import MemoryDatabase

    with patch("pathlib.Path.exists", return_value=False):
        db = MemoryDatabase(tmp_path / "core.db")
        result = run_core_preflight(db)
        assert result.status == "READY"
        assert result.scope == "core"
        assert result.db_schema_version == TARGET_SCHEMA_VERSION
        assert result.journal_mode == "wal"
        assert result.executable_path is None
        assert result.vidurai_home

        asserted = assert_core_preflight(db)
        assert asserted.status == "READY"


# 16. Core preflight rejects non-WAL journal mode
def test_core_preflight_blocks_non_wal_journal_mode(tmp_path):
    import sqlite3
    from vidurai.storage.migrations import run_migrations

    db_path = tmp_path / "delete_mode.db"
    setup_conn = sqlite3.connect(db_path)
    setup_conn.execute("PRAGMA journal_mode=DELETE")
    run_migrations(setup_conn)
    setup_conn.close()

    class DeleteModeDB:
        def get_connection_for_reading(self):
            return sqlite3.connect(db_path)

    result = run_core_preflight(DeleteModeDB())
    assert result.status == "BLOCKED"
    assert result.scope == "core"
    assert result.journal_mode == "delete"
    assert "expected 'wal'" in result.reason


# 17. Domain orchestration & workflow services succeed without Codex on PATH
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_domain_services_work_without_codex(tmp_path, mock_shutil_which):
    from vidurai.storage.database import MemoryDatabase
    from vidurai.daemon.orchestration import OrchestrationService
    from vidurai.daemon.workflow import WorkLifecycleService

    with patch("vidurai.core.preflight.discover_codex") as mock_discover:
        db = MemoryDatabase(tmp_path / "domain.db")
        orch = OrchestrationService(db)
        wf = WorkLifecycleService(db)

        task = orch.create_task(
            "proj-a",
            "Domain test",
            "Verify no external CLI required",
            "implementation_executor",
            ["work"],
            ["c1"],
            [],
            [],
            "founder",
        )
        orch.approve_task(task["task_id"], "founder")
        session = orch.start_session(
            "local-client", "terra", "implementation_executor", "proj-a", task["task_id"]
        )
        assert session["session_id"]

        review_handoff = orch.create_handoff(
            "review",
            "proj-a",
            "senior_engineering_reviewer",
            {"completion_handoff_id": "dummy"},
            "test",
            task["task_id"],
            session["session_id"],
        )
        reviewer_session = wf.establish_reviewer_session(
            "proj-a",
            task["task_id"],
            "senior_engineering_reviewer",
            review_handoff["handoff_id"],
            "sol-client",
            "sol",
        )
        assert reviewer_session["session_id"]
        mock_discover.assert_not_called()


# 18. External Codex runner adapter preflight still fails loudly when missing
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_runner_preflight_codex_missing_raises(mock_shutil_which):
    with patch("pathlib.Path.exists", return_value=False):
        result = run_runner_preflight("codex")
        assert result.status == "BLOCKED"
        assert result.scope == "runner"
        assert result.runner == "codex"
        assert "discovered" in result.reason

        with pytest.raises(PreflightError) as exc:
            assert_runner_preflight("codex")
        assert "No valid Codex executable" in str(exc.value)


# 19. Unsupported runner name fails loudly at adapter boundary
def test_runner_preflight_unsupported_runner_raises():
    result = run_runner_preflight("nonexistent-runner")
    assert result.status == "BLOCKED"
    assert result.scope == "runner"
    assert "Unsupported external runner" in result.reason

    with pytest.raises(PreflightError):
        assert_runner_preflight("nonexistent-runner")


# 20. Full preflight blocks when core is READY but Codex runner is missing
@patch.dict(os.environ, {"CODEX_BIN": ""})
def test_full_preflight_blocks_when_runner_missing(tmp_path, mock_shutil_which):
    from vidurai.storage.database import MemoryDatabase

    with patch("pathlib.Path.exists", return_value=False):
        db = MemoryDatabase(tmp_path / "full.db")
        result = run_preflight(db)
        assert result.status == "BLOCKED"
        assert result.scope == "full"
        assert result.db_schema_version == TARGET_SCHEMA_VERSION
        assert result.journal_mode == "wal"
        with pytest.raises(PreflightError):
            assert_preflight(db)
