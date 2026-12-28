"""
V-CORE-01 Tests: Canonical ContextCompiler, Epistemic Promotion Firewall,
Entrypoint Integration, and 3-Way Evaluation Benchmark Gate.
"""

import json
import uuid
from datetime import datetime, timezone

import pytest

from vidurai.daemon.capsules.compiler import BUDGET_TIERS, ContextCompiler, estimate_tokens
from vidurai.daemon.capsules.models import UNTRUSTED_DATA_NOTICE, CapsuleCategory
from vidurai.daemon.capsules.service import CapsuleService
from vidurai.eval.benchmark import run_benchmark
from vidurai.storage.database import EpistemicViolationError, MemoryDatabase, SalienceLevel
from vidurai.storage.migrations import TARGET_SCHEMA_VERSION


def _setup_project(tmp_path, name="proj_core"):
    db = MemoryDatabase(tmp_path / "core_test.db")
    proj_path = str(tmp_path / name)
    proj_uuid = str(uuid.uuid4())
    db.get_or_create_project(proj_path, identity={"project_uuid": proj_uuid})
    return db, proj_path, proj_uuid


def _store(db, proj, gist, *, salience=SalienceLevel.MEDIUM, tags=None, category="working", status="unconfirmed", pinned=False, superseded_by=None):
    mid = db.store_memory(proj, gist, gist, salience, "note", tags=tags, created_at=datetime.now(timezone.utc))
    db._enqueue(
        "UPDATE memories SET category=?, confirmation_status=?, pinned=?, superseded_by=? WHERE id=?",
        (category, status, 1 if pinned else 0, superseded_by, mid),
    ).result()
    return mid


# 1. Deterministic reproducibility (same state -> identical content_hash & order)
def test_01_deterministic_reproducibility(tmp_path):
    db, proj, puuid = _setup_project(tmp_path)
    _store(db, proj, "Auth decision: use scoped bearer tokens", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True)
    _store(db, proj, "Observed error: timeout on token refresh", salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", status="observed")
    _store(db, proj, "Routine build log alpha", salience=SalienceLevel.LOW, tags=["log"])

    fixed_now = datetime(2026, 12, 27, 12, 0, tzinfo=timezone.utc)
    compiler = ContextCompiler(db)
    r1 = compiler.compile(project_path=proj, project_uuid=puuid, query="token auth", budget="medium", reference_time=fixed_now)
    r2 = compiler.compile(project_path=proj, project_uuid=puuid, query="token auth", budget="medium", reference_time=fixed_now)

    assert r1.content_hash == r2.content_hash
    assert [i.source_id for i in r1.items] == [i.source_id for i in r2.items]
    assert r1.trust_boundary == "untrusted_historical_data"
    assert r1.untrusted_data_notice == UNTRUSTED_DATA_NOTICE
    for item in r1.items:
        assert item.inclusion_reason
        assert item.provenance
        assert item.epistemic_status in {"user_confirmed", "observed", "ai_inferred"}
        assert set(item.score_breakdown.keys()) == {"lexical", "semantic", "task_match", "decision_epistemic", "recency_evidence"}
    db.close()


# 2. Epistemic promotion firewall in storage layer
def test_02_epistemic_promotion_firewall(tmp_path):
    db, proj, _ = _setup_project(tmp_path)
    confirmed_id = _store(db, proj, "Confirmed architecture decision", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed")
    observed_id = _store(db, proj, "Observed benchmark output", salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", status="observed")
    inferred_id = _store(db, proj, "AI inferred alternative", salience=SalienceLevel.HIGH, tags=["interpretation"], category="interpretation", status="ai_inferred")

    # ai_inferred MUST NOT supersede user_confirmed or observed without human confirmation
    with pytest.raises(EpistemicViolationError):
        db.supersede_memory(confirmed_id, inferred_id)
    with pytest.raises(EpistemicViolationError):
        db.supersede_memory(observed_id, inferred_id)
    with pytest.raises(EpistemicViolationError):
        db.update_memory_epistemic_state(confirmed_id, "ai_inferred")

    # Explicit human confirmation succeeds
    assert db.supersede_memory(confirmed_id, inferred_id, human_confirmed=True) is True
    with db.get_connection_for_reading() as conn:
        row = conn.execute("SELECT confirmation_status, superseded_by FROM memories WHERE id=?", (confirmed_id,)).fetchone()
    assert row[0] == "superseded"
    assert row[1] == inferred_id
    db.close()


# 3. Superseded exclusion & explicit contradiction surfacing
def test_03_superseded_excluded_and_contradictions_surfaced(tmp_path):
    db, proj, puuid = _setup_project(tmp_path)
    new_dec = _store(db, proj, "DB decision: SQLite WAL canonical", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True)
    old_dec = _store(db, proj, "DB decision: obsolete prototype JSON store", salience=SalienceLevel.HIGH, tags=["decision"], category="decision", status="superseded", superseded_by=new_dec)

    m1 = _store(db, proj, "Report A: latency is 20ms", salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", status="observed")
    m2 = _store(db, proj, "Report B: latency is 400ms", salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", status="observed")
    db._enqueue(
        "INSERT INTO memory_contradictions (memory_id_1, memory_id_2, client_id, reason, status) VALUES (?, ?, ?, ?, 'unresolved')",
        (m1, m2, "test-client", "conflicting latency numbers"),
    ).result()

    compiled = ContextCompiler(db).compile(project_path=proj, project_uuid=puuid, query="DB latency", budget="medium")
    included_sources = {i.source_id for i in compiled.items}
    assert str(old_dec) not in included_sources
    assert str(new_dec) in included_sources
    assert any(e.item_id == f"mem-{old_dec}" and e.exclusion_reason == "superseded" for e in compiled.excluded_items)

    ctr_items = [i for i in compiled.items if i.category == CapsuleCategory.CONTRADICTION]
    assert len(ctr_items) == 1
    assert f"vidurai://memory/{m1}" in ctr_items[0].provenance
    assert f"vidurai://memory/{m2}" in ctr_items[0].provenance
    db.close()


# 4. Budget tiers enforced & pinned/confirmed decisions protected under small budget
def test_04_budget_tiers_and_protection(tmp_path):
    db, proj, puuid = _setup_project(tmp_path)
    pinned_id = _store(db, proj, "PINNED RULE: never bypass security gate", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True)
    for i in range(60):
        _store(db, proj, f"Filler security telemetry entry {i}: " + ("verbose detail " * 30), salience=SalienceLevel.MEDIUM, tags=["working"])

    compiler = ContextCompiler(db)
    small = compiler.compile(project_path=proj, project_uuid=puuid, query="security", budget="small")
    medium = compiler.compile(project_path=proj, project_uuid=puuid, query="security", budget="medium")
    large = compiler.compile(project_path=proj, project_uuid=puuid, query="security", budget="large")

    assert small.token_limit == BUDGET_TIERS["small"] == 1000
    assert medium.token_limit == BUDGET_TIERS["medium"] == 2500
    assert large.token_limit == BUDGET_TIERS["large"] == 6000
    assert small.estimated_tokens <= 1000
    assert medium.estimated_tokens <= 2500
    assert large.estimated_tokens <= 6000
    assert small.estimated_tokens < medium.estimated_tokens < large.estimated_tokens
    assert str(pinned_id) in {i.source_id for i in small.items}
    assert any(e.exclusion_reason == "budget_exceeded" for e in small.excluded_items)
    db.close()


# 5. Graceful fallback when vector_brain / embeddings are unavailable
def test_05_graceful_fallback_without_embeddings(tmp_path):
    db, proj, puuid = _setup_project(tmp_path)
    _store(db, proj, "Fallback test decision", salience=SalienceLevel.HIGH, tags=["decision"], category="decision", status="confirmed")

    compiler = ContextCompiler(db, semantic_scorer=None)
    res = compiler.compile(project_path=proj, project_uuid=puuid, query="fallback", budget="medium")
    assert res.semantic_enabled is False
    assert res.weights_used["semantic"] == 0.0
    assert abs(sum(res.weights_used.values()) - 1.0) < 1e-6
    assert len(res.items) == 1

    # With explicit semantic scorer injected, weights include semantic=0.15
    compiler_sem = ContextCompiler(db, semantic_scorer=lambda q, t: 0.9)
    res_sem = compiler_sem.compile(project_path=proj, project_uuid=puuid, query="fallback", budget="medium")
    assert res_sem.semantic_enabled is True
    assert res_sem.weights_used["semantic"] == 0.15
    assert abs(sum(res_sem.weights_used.values()) - 1.0) < 1e-6
    db.close()


# 6. CapsuleService delegates to ContextCompiler cleanly
def test_06_capsule_service_uses_compiler(tmp_path):
    db, proj, puuid = _setup_project(tmp_path)
    new_dec = _store(db, proj, "Active capsule decision", salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True)
    old_dec = _store(db, proj, "Superseded capsule decision", salience=SalienceLevel.HIGH, tags=["decision"], category="decision", status="superseded", superseded_by=new_dec)

    svc = CapsuleService(db)
    cap = svc.generate_preview("c1", puuid, "main", "capsule decision", [CapsuleCategory.DECISION], project_path=proj, budget="small")
    included_sources = {i.source_id for i in cap.items}
    assert str(new_dec) in included_sources
    assert str(old_dec) not in included_sources
    assert svc.approve_capsule("c1", cap.capsule_id, project_path=proj) is True
    db.close()


# 7. Benchmark gate assertions on vidurai/eval/benchmark.py
def test_07_benchmark_gate_assertions():
    report = run_benchmark()
    b = report.summaries["B_raw_context"]
    c_small = report.summaries["C_compiler_small"]
    c_med = report.summaries["C_compiler_medium"]

    for c in (c_small, c_med):
        assert c.relevant_recall_pct >= 90.0, f"{c.condition} recall {c.relevant_recall_pct} < 90%"
        assert c.critical_decision_recall_pct == 100.0, f"{c.condition} crit recall {c.critical_decision_recall_pct} != 100%"
        assert c.stale_injection_rate_pct == 0.0, f"{c.condition} stale rate {c.stale_injection_rate_pct} != 0%"
        assert c.contradiction_surfacing_rate_pct == 100.0, f"{c.condition} contradiction rate {c.contradiction_surfacing_rate_pct} != 100%"
        assert c.latency_p95_ms < 500.0, f"{c.condition} p95 latency {c.latency_p95_ms}ms >= 500ms"
        assert c.avg_tokens < b.avg_tokens, f"{c.condition} tokens {c.avg_tokens} not < raw {b.avg_tokens}"
        assert c.relevant_precision_pct > b.relevant_precision_pct, f"{c.condition} precision {c.relevant_precision_pct} not > raw {b.relevant_precision_pct}"
        assert c.leakage_count == 0, f"{c.condition} leaked {c.leakage_count} forbidden strings"

    # Schema version MUST remain 15
    assert TARGET_SCHEMA_VERSION == 15
