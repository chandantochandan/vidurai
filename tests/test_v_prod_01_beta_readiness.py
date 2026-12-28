"""
V-PROD-01 Developer Beta Readiness Test Suite (v3.0.0-beta.1)

Covers:
1. Version consistency across package, CLI, daemon, pyproject.toml, and manifest.
2. Full fresh-developer CLI journey across isolated temp VIDURAI_HOME directories:
   init -> doctor -> decide --confirmed -> resume --json -> hygiene --apply
   -> backup -> backup-restore (second clean home) -> resume --json + FTS5 search.
3. Backup security invariants: excludes mcp_credentials.json & secrets by default,
   rejects tampered SHA-256, blocks TarSlip path traversal / symlinks / absolute
   paths, refuses overwrite without --force.
4. Read-only /api/v3/project-brief and /api/v3/memory-hygiene inspector endpoints
   (sanitized output, zero secret leaks, no wildcard CORS header).
"""

from __future__ import annotations

import io
import json
import sqlite3
import subprocess
import tarfile
from pathlib import Path

import pytest
import tomllib
from click.testing import CliRunner
from fastapi.testclient import TestClient

import vidurai
import vidurai.cli as cli_mod
import vidurai.config as config_mod
import vidurai.daemon.version as daemon_version_mod
import vidurai.storage.database as db_mod
import vidurai.version as version_mod
from vidurai.core.backup import (
    BACKUP_MANIFEST_NAME,
    BackupError,
    BackupSecurityError,
    create_backup,
    restore_backup,
)
from vidurai.human_control_server import create_app
from vidurai.storage.database import MemoryDatabase, SalienceLevel
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION

REPO_ROOT = Path(__file__).resolve().parent.parent


def _set_temp_vidurai_home(monkeypatch: pytest.MonkeyPatch, home: Path) -> None:
    monkeypatch.setenv("VIDURAI_HOME", str(home))
    monkeypatch.setattr(config_mod, "VIDURAI_HOME", home)
    monkeypatch.setattr(db_mod, "VIDURAI_HOME", home)


def _init_git_repo(repo_dir: Path) -> None:
    repo_dir.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "init"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "beta@vidurai.test"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Beta Test"], cwd=repo_dir, check=True, capture_output=True)
    (repo_dir / "README.md").write_text("# Demo\n", encoding="utf-8")
    subprocess.run(["git", "add", "README.md"], cwd=repo_dir, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", "init"], cwd=repo_dir, check=True, capture_output=True)


def test_version_consistency_3_0_0b1():
    expected = "3.0.0b1"
    with (REPO_ROOT / "pyproject.toml").open("rb") as fh:
        pyproject = tomllib.load(fh)
    manifest = json.loads((REPO_ROOT / "docs" / "version-manifest.json").read_text(encoding="utf-8"))

    assert pyproject["project"]["version"] == expected
    assert vidurai.__version__ == expected
    assert version_mod.__version__ == expected
    assert daemon_version_mod.__version__ == expected
    assert cli_mod.__version__ == expected
    assert manifest["version"] == expected
    assert manifest["components"]["core"] == expected
    assert manifest["components"]["daemon"] == expected
    assert manifest["schema"]["sqlite_version"] == TARGET_SCHEMA_VERSION == 15


def test_fresh_developer_cli_journey_and_backup_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    runner = CliRunner()
    home1 = tmp_path / "home1"
    home2 = tmp_path / "home2"
    repo_dir = tmp_path / "demo_repo"
    archive_path = tmp_path / "vidurai-beta.tar.gz"
    _init_git_repo(repo_dir)

    # Ensure offline/disabled local AI doesn't slow down doctor
    monkeypatch.setenv("VIDURAI_LLM_ENABLED", "false")

    # 1. init -> doctor
    _set_temp_vidurai_home(monkeypatch, home1)
    res_init = runner.invoke(cli_mod.cli, ["init", "--path", str(repo_dir), "--json"])
    assert res_init.exit_code == 0, res_init.output
    init_data = json.loads(res_init.output)
    assert init_data["vidurai_version"] == "3.0.0b1"
    assert init_data["schema_version"] == 15
    assert init_data["journal_mode"] == "wal"
    assert init_data["mcp_config"]["mcpServers"]["vidurai"]["args"] == ["mcp-gateway"]

    res_doc = runner.invoke(cli_mod.cli, ["doctor", "--path", str(repo_dir), "--json"])
    assert res_doc.exit_code == 0, res_doc.output
    doc_data = json.loads(res_doc.output)
    assert doc_data["status"] == "OK"
    assert doc_data["target_schema_version"] == 15

    # 2. decide --confirmed -> resume --json
    decision_text = "Adopt SQLite WAL + FTS5 for local storage"
    res_dec = runner.invoke(
        cli_mod.cli,
        [
            "decide",
            decision_text,
            "--path",
            str(repo_dir),
            "--rationale",
            "Deterministic zero-dependency local storage",
            "--rejected",
            "Cloud Vector DB",
            "--scope",
            "storage",
            "--confirmed",
        ],
    )
    assert res_dec.exit_code == 0, res_dec.output

    res_resume1 = runner.invoke(cli_mod.cli, ["resume", "--path", str(repo_dir), "--json"])
    assert res_resume1.exit_code == 0, res_resume1.output
    brief1 = json.loads(res_resume1.output)
    assert any(decision_text in d["statement"] for d in brief1["confirmed_decisions"])

    # 3. hygiene --apply
    res_hyg = runner.invoke(cli_mod.cli, ["hygiene", "--path", str(repo_dir), "--apply", "--json"])
    assert res_hyg.exit_code == 0, res_hyg.output

    # Drop synthetic credential files into home1 to verify backup excludes them
    (home1 / "mcp_credentials.json").write_text('{"secret":"DO_NOT_BACKUP"}', encoding="utf-8")
    (home1 / "founder-control.token").write_text("SYNTHETIC_FOUNDER_TOKEN_12345", encoding="utf-8")

    # 4. backup
    res_bak = runner.invoke(
        cli_mod.cli,
        ["backup", "--output", str(archive_path), "--json"],
    )
    assert res_bak.exit_code == 0, res_bak.output
    bak_data = json.loads(res_bak.output)
    assert bak_data["schema_version"] == 15
    assert "mcp_credentials.json" in bak_data["files_excluded_credentials"]
    assert "founder-control.token" in bak_data["files_excluded_credentials"]
    assert "mcp_credentials.json" not in bak_data["files_included"]
    assert "founder-control.token" not in bak_data["files_included"]

    # 5. backup-restore into clean second VIDURAI_HOME
    res_rest = runner.invoke(
        cli_mod.cli,
        ["backup-restore", str(archive_path), "--target-home", str(home2), "--json"],
    )
    assert res_rest.exit_code == 0, res_rest.output
    rest_data = json.loads(res_rest.output)
    assert rest_data["schema_version"] == 15
    assert rest_data["integrity_check"].lower() == "ok"
    assert not (home2 / "mcp_credentials.json").exists()
    assert not (home2 / "founder-control.token").exists()

    # 6. resume --json + FTS5 search on restored home2
    _set_temp_vidurai_home(monkeypatch, home2)
    res_resume2 = runner.invoke(cli_mod.cli, ["resume", "--path", str(repo_dir), "--json"])
    assert res_resume2.exit_code == 0, res_resume2.output
    brief2 = json.loads(res_resume2.output)
    assert any(decision_text in d["statement"] for d in brief2["confirmed_decisions"])

    restored_db = MemoryDatabase(db_path=home2 / "memory.db")
    try:
        with restored_db.get_connection_for_reading() as conn:
            fts_hits = conn.execute(
                "SELECT COUNT(*) FROM memories_fts WHERE memories_fts MATCH ?",
                ("SQLite",),
            ).fetchone()[0]
        assert fts_hits >= 1
    finally:
        restored_db.close()


def test_backup_security_invariants(tmp_path: Path):
    home = tmp_path / "src_home"
    home.mkdir()
    db = MemoryDatabase(db_path=home / "memory.db")
    db.close()
    (home / "mcp_credentials.json").write_text('{"tok":"SECRET"}', encoding="utf-8")
    (home / "api_secret.txt").write_text("SECRET", encoding="utf-8")
    (home / "forgetting_ledger.jsonl").write_text('{"event":"test"}\n', encoding="utf-8")

    # Default backup excludes credential/secret files
    arc = tmp_path / "safe.tar.gz"
    res = create_backup(home, output_path=arc, include_credentials=False)
    assert "mcp_credentials.json" not in res.files_included
    assert "api_secret.txt" not in res.files_included
    assert "forgetting_ledger.jsonl" in res.files_included

    # Refuse overwrite of existing non-empty memory.db unless force=True
    with pytest.raises(BackupError, match="Refusing to overwrite"):
        restore_backup(arc, home, force=False)

    # Tampered file inside archive must fail SHA-256 verification
    tampered_arc = tmp_path / "tampered.tar.gz"
    with tarfile.open(arc, "r:gz") as src_tf, tarfile.open(tampered_arc, "w:gz") as dst_tf:
        for member in src_tf.getmembers():
            data = src_tf.extractfile(member).read()
            if member.name == "forgetting_ledger.jsonl":
                data = b'{"event":"TAMPERED"}\n'
            info = tarfile.TarInfo(name=member.name)
            info.size = len(data)
            info.mode = 0o600
            dst_tf.addfile(info, io.BytesIO(data))
    with pytest.raises(BackupSecurityError, match="SHA-256"):
        restore_backup(tampered_arc, tmp_path / "dst_tampered")

    # TarSlip path traversal (../evil) must be rejected loudly
    evil_arc = tmp_path / "tarslip.tar.gz"
    with tarfile.open(evil_arc, "w:gz") as tf:
        payload = b"pwned"
        info = tarfile.TarInfo(name="../evil.txt")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    with pytest.raises(BackupSecurityError, match="Path traversal"):
        restore_backup(evil_arc, tmp_path / "dst_evil")

    # Absolute path must be rejected loudly
    abs_arc = tmp_path / "abspath.tar.gz"
    with tarfile.open(abs_arc, "w:gz") as tf:
        payload = b"pwned"
        info = tarfile.TarInfo(name="/tmp/evil.txt")
        info.size = len(payload)
        tf.addfile(info, io.BytesIO(payload))
    with pytest.raises(BackupSecurityError, match="Absolute path"):
        restore_backup(abs_arc, tmp_path / "dst_abs")

    # Symlink member must be rejected loudly
    sym_arc = tmp_path / "symlink.tar.gz"
    with tarfile.open(sym_arc, "w:gz") as tf:
        info = tarfile.TarInfo(name="link.txt")
        info.type = tarfile.SYMTYPE
        info.linkname = "/etc/passwd"
        tf.addfile(info)
    with pytest.raises(BackupSecurityError, match="Unsafe|Unsupported"):
        restore_backup(sym_arc, tmp_path / "dst_sym")


def test_v3_read_only_inspector_endpoints(tmp_path: Path):
    db = MemoryDatabase(db_path=tmp_path / "memory.db")
    project_dir = tmp_path / "inspector_proj"
    project_dir.mkdir()
    try:
        # Synthetic secret-like string should never leak in rendered brief
        fake_key = "sk-" + "Z" * 32
        db.store_memory(
            project_path=str(project_dir),
            verbatim=f"Debug note with leaked key {fake_key}",
            gist="Debug note with API key",
            salience=SalienceLevel.MEDIUM,
            event_type="note",
        )
        app = create_app(db=db)
        client = TestClient(app)

        resp_brief = client.get(
            "/api/v3/project-brief",
            params={"project_path": str(project_dir), "budget": "medium"},
        )
        assert resp_brief.status_code == 200
        assert "access-control-allow-origin" not in {k.lower() for k in resp_brief.headers.keys()}
        body_text = resp_brief.text
        assert fake_key not in body_text
        data_brief = resp_brief.json()
        assert data_brief["mode"] == "deterministic"
        assert data_brief["trust_boundary"] == "untrusted_historical_data"

        resp_bad = client.get(
            "/api/v3/project-brief",
            params={"project_path": str(project_dir), "budget": "huge"},
        )
        assert resp_bad.status_code == 400

        resp_hyg = client.get(
            "/api/v3/memory-hygiene",
            params={"project_path": str(project_dir)},
        )
        assert resp_hyg.status_code == 200
        assert "access-control-allow-origin" not in {k.lower() for k in resp_hyg.headers.keys()}
        data_hyg = resp_hyg.json()
        assert data_hyg["dry_run"] is True
        assert "active_before" in data_hyg
        assert "active_after" in data_hyg
    finally:
        db.close()
