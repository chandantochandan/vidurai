"""
V-VISM-01 Tests: Vismriti 3.0 Policy-Driven Lifecycle, Reversible Cold Archival,
Hard Purge Propagation, Contradiction Detection, CLI/MCP Hygiene & Benchmark Gate.
"""

import gzip
import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from click.testing import CliRunner
from mcp import types

from vidurai.cli import cli
from vidurai.core.archival.portable_archive import PortableArchiver
from vidurai.core.vismriti_lifecycle import VismritiLifecycleEngine, VismritiPolicy
from vidurai.daemon.mcp.gateway import MCPGateway
from vidurai.daemon.mcp.permissions import ClientAuthenticator, Permission, PermissionManager
from vidurai.eval.vismriti_benchmark import run_vismriti_benchmark
from vidurai.storage.database import MemoryDatabase, SalienceLevel
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION


def _setup(tmp_path):
    db_path = tmp_path / "memory.db"
    db = MemoryDatabase(db_path)
    proj = str(tmp_path / "proj_vism")
    puuid = str(uuid.uuid4())
    db.get_or_create_project(proj, identity={"project_uuid": puuid})
    return db, str(db_path), proj, puuid


def _insert(db, proj, gist, *, salience=SalienceLevel.MEDIUM, tags=None, category="working", status="unconfirmed", pinned=False, days_ago=0):
    ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
    mid = db.store_memory(proj, gist, gist, salience, "note", tags=tags, created_at=ts)
    db._enqueue(
        "UPDATE memories SET category=?, confirmation_status=?, pinned=? WHERE id=?",
        (category, status, 1 if pinned else 0, mid),
    ).result()
    return mid


# 1. Protected decision & pinned memory immunity under aggressive policy
def test_01_protection_immunity(tmp_path):
    db, _, proj, _ = _setup(tmp_path)
    pinned_id = _insert(db, proj, "Pinned note", salience=SalienceLevel.NOISE, pinned=True, days_ago=120)
    dec_id = _insert(db, proj, "Confirmed decision: keep SQLite WAL", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", days_ago=120)
    blocker_id = _insert(db, proj, "Open unresolved blocker", salience=SalienceLevel.LOW, tags=["unresolved"], category="unresolved", status="observed", days_ago=120)
    for i in range(15):
        _insert(db, proj, f"Disposable old noise log {i}", salience=SalienceLevel.NOISE, tags=["log"], days_ago=60)

    aggressive = VismritiPolicy(archive_age_days=1, max_active_noise_per_project=0)
    plan = VismritiLifecycleEngine(db).evaluate_project(proj, policy=aggressive, dry_run=False)

    with db.get_connection_for_reading() as conn:
        ids = {int(r[0]) for r in conn.execute("SELECT id FROM memories").fetchall()}
    assert {pinned_id, dec_id, blocker_id}.issubset(ids)
    assert len(ids) == 3
    assert plan.active_after == 3
    db.close()


# 2. Duplicate cluster consolidation + provenance + forgetting ledger audit
def test_02_duplicate_consolidation_and_ledger(tmp_path):
    db, _, proj, _ = _setup(tmp_path)
    dup_ids = [
        _insert(db, proj, f"build step {i}: compile ok elapsed {10 + i}ms", salience=SalienceLevel.NOISE, tags=["log"], days_ago=2)
        for i in range(5)
    ]

    engine = VismritiLifecycleEngine(db)
    dry = engine.evaluate_project(proj, dry_run=True)
    assert dry.dry_run is True
    assert len(dry.duplicate_clusters) == 1
    assert dry.active_after == 1

    applied = engine.evaluate_project(proj, dry_run=False)
    assert applied.active_before == 5
    assert applied.active_after == 1
    assert applied.archive_ids_created

    with db.get_connection_for_reading() as conn:
        row = conn.execute("SELECT id, occurrence_count, tags FROM memories").fetchone()
    assert int(row["occurrence_count"]) == 5
    assert "consolidated_from:" in row["tags"]

    ledger_path = tmp_path / "forgetting_ledger.jsonl"
    assert ledger_path.exists()
    events = [json.loads(line) for line in ledger_path.read_text().splitlines() if line.strip()]
    assert any(e["event_type"] == "consolidation" and e["reversible"] is True for e in events)
    db.close()


# 3. Deterministic contradiction detection (idempotent, preserves both sides)
def test_03_contradiction_detection_idempotent(tmp_path):
    db, _, proj, _ = _setup(tmp_path)
    m1 = _insert(db, proj, "Use Redis for capsule caching.", salience=SalienceLevel.HIGH, tags=["recommendation"], category="recommendation")
    m2 = _insert(db, proj, "Do not use Redis for capsule caching.", salience=SalienceLevel.HIGH, tags=["recommendation"], category="recommendation")

    engine = VismritiLifecycleEngine(db)
    c1 = engine.detect_contradictions(proj, persist=True)
    c2 = engine.detect_contradictions(proj, persist=True)
    assert len(c1) == 1
    assert c1[0]["memory_id_1"] == min(m1, m2)
    assert c1[0]["memory_id_2"] == max(m1, m2)
    assert c2[0]["already_persisted"] is True

    with db.get_connection_for_reading() as conn:
        ctr_count = conn.execute("SELECT COUNT(*) FROM memory_contradictions").fetchone()[0]
        mem_count = conn.execute("SELECT COUNT(*) FROM memories").fetchone()[0]
    assert ctr_count == 1
    assert mem_count == 2  # Both sides preserved intact
    db.close()


# 4. Reversible cold archive -> restore roundtrip + SHA-256 tamper rejection
def test_04_archive_restore_and_tamper_rejection(tmp_path):
    db, _, proj, puuid = _setup(tmp_path)
    mid = _insert(db, proj, "ephemeral_archive_token_8841 log line", salience=SalienceLevel.LOW, tags=["log"], days_ago=45)

    with db.get_connection_for_reading() as conn:
        rec = dict(conn.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone())

    archiver = PortableArchiver()
    bundle = archiver.archive_records(db, puuid, proj, [rec], reason="unit test archive")
    assert Path(bundle.archive_path).exists()

    with db.get_connection_for_reading() as conn:
        assert conn.execute("SELECT COUNT(*) FROM memories WHERE id=?", (mid,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM memories_fts WHERE memories_fts MATCH 'ephemeral_archive_token_8841'").fetchone()[0] == 0

    # Restore cleanly
    rest = archiver.restore_archive(db, bundle.archive_id, project_uuid=puuid)
    assert rest.restored_count == 1
    with db.get_connection_for_reading() as conn:
        assert conn.execute("SELECT COUNT(*) FROM memories WHERE id=?", (mid,)).fetchone()[0] == 1
        assert conn.execute("SELECT COUNT(*) FROM memories_fts WHERE memories_fts MATCH 'ephemeral_archive_token_8841'").fetchone()[0] == 1

    # Tamper archive payload -> restore must reject SHA-256 mismatch
    with gzip.open(bundle.archive_path, "rt", encoding="utf-8") as fh:
        lines = fh.read().splitlines()
    tampered_rec = json.loads(lines[1])
    tampered_rec["gist"] = "tampered content"
    with gzip.open(bundle.archive_path, "wt", encoding="utf-8") as fh:
        fh.write(lines[0] + "\n" + json.dumps(tampered_rec) + "\n")
    with pytest.raises(ValueError, match="integrity check failed"):
        archiver.restore_archive(db, bundle.archive_id, project_uuid=puuid)
    db.close()


# 5. Hard deletion propagation into cold archives (0 resurrection)
def test_05_hard_delete_purges_cold_archives_no_resurrection(tmp_path):
    db, _, proj, puuid = _setup(tmp_path)
    victim_id = _insert(db, proj, "delete_me_forever_token_7712", salience=SalienceLevel.LOW, tags=["log"], days_ago=45)
    survivor_id = _insert(db, proj, "keep_me_in_archive_token_3311", salience=SalienceLevel.LOW, tags=["log"], days_ago=45)

    with db.get_connection_for_reading() as conn:
        recs = [dict(r) for r in conn.execute("SELECT * FROM memories WHERE id IN (?, ?)", (victim_id, survivor_id)).fetchall()]

    archiver = PortableArchiver()
    bundle = archiver.archive_records(db, puuid, proj, recs, reason="test purge")

    # Delete ALREADY-archived victim_id
    assert db.delete_memory(victim_id) is True

    # Restore archive -> only survivor_id comes back; victim_id MUST stay purged
    rest = archiver.restore_archive(db, bundle.archive_id, project_uuid=puuid)
    assert rest.restored_ids == [survivor_id]
    with db.get_connection_for_reading() as conn:
        assert conn.execute("SELECT COUNT(*) FROM memories WHERE id=?", (victim_id,)).fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM memories_fts WHERE memories_fts MATCH 'delete_me_forever_token_7712'").fetchone()[0] == 0
    db.close()


# 6. High-volume benchmark gate assertions
def test_06_high_volume_benchmark_gate():
    r = run_vismriti_benchmark()
    assert r.active_before >= 250
    assert r.noise_reduction_pct >= 50.0
    assert r.decision_survival_pct == 100.0
    assert r.contradiction_blocker_survival_pct == 100.0
    assert r.recall_after_pct >= 90.0
    assert r.archive_restore_fidelity_pct == 100.0
    assert r.post_delete_resurrection_count == 0
    assert r.leakage_count == 0
    assert r.budget_tokens["small"] < r.budget_tokens["medium"] <= r.budget_tokens["large"]
    assert r.budget_decision_survival_small_pct == 100.0
    assert r.budget_p95_latency_ms < 500.0
    assert TARGET_SCHEMA_VERSION == 15


# 7. CLI (hygiene dry-run, --apply, restore) & MCP get_memory_hygiene_report (31 tools)
@pytest.mark.anyio
async def test_07_cli_and_mcp_hygiene_surfaces(tmp_path, monkeypatch):
    monkeypatch.setenv("VIDURAI_HOME", str(tmp_path))
    monkeypatch.setattr("vidurai.storage.database.VIDURAI_HOME", tmp_path)
    proj = tmp_path / "cli_vism_proj"
    proj.mkdir()
    db_path = tmp_path / "memory.db"
    db = MemoryDatabase(db_path)
    db.get_or_create_project(str(proj), identity={"project_uuid": str(uuid.uuid4())})
    for i in range(6):
        _insert(db, str(proj), f"old noisy event {i}", salience=SalienceLevel.NOISE, tags=["log"], days_ago=60)
    db.close()

    runner = CliRunner()
    r_dry = runner.invoke(cli, ["hygiene", "--path", str(proj), "--json"])
    assert r_dry.exit_code == 0, r_dry.output
    dry_data = json.loads(r_dry.output)
    assert dry_data["dry_run"] is True
    assert dry_data["active_before"] == 6

    r_apply = runner.invoke(cli, ["hygiene", "--path", str(proj), "--apply", "--json"])
    assert r_apply.exit_code == 0, r_apply.output
    app_data = json.loads(r_apply.output)
    assert app_data["dry_run"] is False
    assert app_data["archive_ids_created"]
    arch_id = app_data["archive_ids_created"][0]

    r_rest = runner.invoke(cli, ["restore", arch_id, "--path", str(proj)])
    assert r_rest.exit_code == 0, r_rest.output
    assert "Restored" in r_rest.output

    # MCP read-only get_memory_hygiene_report + total tool count == 31
    auth = ClientAuthenticator(tmp_path)
    pm = PermissionManager(tmp_path)
    tok = auth.generate_credential("hyg-client")
    pm.grant("hyg-client", Permission.READ_ONLY)
    gw = MCPGateway(client_id="hyg-client", token=tok, db_path=str(db_path), config_dir=tmp_path)
    res = await gw.call_tool(
        None,
        types.CallToolRequestParams(name="get_memory_hygiene_report", arguments={"project_path": str(proj)}),
    )
    assert res.is_error is False
    rep = json.loads(res.content[0].text)
    assert rep["dry_run"] is True
    tools = await gw.list_tools(None, types.ListToolsRequest(method="tools/list").params)
    assert len(tools.tools) == 31
    assert any(t.name == "get_memory_hygiene_report" for t in tools.tools)
