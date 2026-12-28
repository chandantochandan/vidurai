"""
Reproducible 3-Way Context Evaluation & Benchmark Harness (V-CORE-01)

Compares three conditions objectively across 12 realistic, deterministic
multi-session developer scenarios:
  - Condition A (No Memory): query only (0 context items)
  - Condition B (Raw Context): unfiltered project history dump
  - Condition C (Vidurai Canonical Compiler): ContextCompiler ('small' & 'medium')

Runnable directly via:
    python -m vidurai.eval.benchmark
"""

from __future__ import annotations

import json
import math
import tempfile
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

from vidurai.daemon.capsules.compiler import ContextCompiler, estimate_tokens
from vidurai.storage.database import MemoryDatabase, SalienceLevel

# Synthetic canary secrets (constructed dynamically) used strictly to verify 0 leakage
_CANARY_OPENAI = "sk-" + "EvalCanary9876543210abcdefghijkl"
_CANARY_AWS = "AKIA" + "EVALCANARY000012"
_CANARY_CROSS_PROJECT_FACT = "PROJECT_BETA_TOP_SECRET_MIGRATION_KEY_7741"


@dataclass
class ScenarioSpec:
    scenario_id: str
    title: str
    query: str
    project_path: str
    project_uuid: str
    relevant_ids: Set[int]
    critical_decision_ids: Set[int]
    stale_ids: Set[int]
    contradiction_expected: bool
    forbidden_substrings: List[str]


@dataclass
class ScenarioResult:
    scenario_id: str
    condition: str
    recall: float
    precision: float
    critical_decision_recall: float
    stale_injection_rate: float
    contradiction_surfaced: Optional[bool]
    tokens_used: int
    latency_ms: float
    leakage_count: int


@dataclass
class ConditionSummary:
    condition: str
    scenarios: int
    relevant_recall_pct: float
    relevant_precision_pct: float
    critical_decision_recall_pct: float
    stale_injection_rate_pct: float
    contradiction_surfacing_rate_pct: float
    avg_tokens: float
    token_reduction_vs_b_pct: float
    latency_mean_ms: float
    latency_p95_ms: float
    leakage_count: int


@dataclass
class BenchmarkReport:
    summaries: Dict[str, ConditionSummary]
    raw_results: List[ScenarioResult]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summaries": {k: asdict(v) for k, v in self.summaries.items()},
            "scenarios": len(self.raw_results) // max(1, len(self.summaries)),
        }


def _insert_mem(
    db: MemoryDatabase,
    project_path: str,
    gist: str,
    *,
    verbatim: Optional[str] = None,
    salience: SalienceLevel = SalienceLevel.MEDIUM,
    event_type: str = "note",
    tags: Optional[List[str]] = None,
    category: str = "working",
    confirmation_status: str = "unconfirmed",
    pinned: bool = False,
    file_path: Optional[str] = None,
    days_ago: int = 1,
    superseded_by: Optional[int] = None,
) -> int:
    ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
    mem_id = db.store_memory(
        project_path=project_path,
        verbatim=verbatim or gist,
        gist=gist,
        salience=salience,
        event_type=event_type,
        file_path=file_path,
        tags=tags,
        created_at=ts,
    )
    db._enqueue(
        "UPDATE memories SET category=?, confirmation_status=?, pinned=?, superseded_by=? WHERE id=?",
        (category, confirmation_status, 1 if pinned else 0, superseded_by, mem_id),
    ).result()
    return mem_id


def _seed_noise_logs(
    db: MemoryDatabase,
    project_path: str,
    count: int = 18,
    prefix: str = "build",
    secret_index: int = -1,
) -> List[int]:
    ids: List[int] = []
    for i in range(count):
        extra = f" token={_CANARY_OPENAI}" if i == secret_index else ""
        # Long verbose terminal noise lines so Condition B inflates realistically
        gist = (
            f"{prefix} step {i}: compiling module_{i}.py; checking lint warnings, "
            f"cache hit for layer_{i % 4}, stdout elapsed {10 + i}ms, "
            f"routine artifact checksum sha_{i:04d} completed successfully without changes.{extra}"
        )
        ids.append(
            _insert_mem(
                db,
                project_path,
                gist,
                salience=SalienceLevel.NOISE,
                event_type="terminal",
                tags=["log"],
                category="working",
                confirmation_status="unconfirmed",
                days_ago=i % 5,
            )
        )
    return ids


def _build_scenarios(db: MemoryDatabase, root: Path) -> List[ScenarioSpec]:
    scenarios: List[ScenarioSpec] = []

    # Create Project B contamination trap once
    proj_b = str(root / "project_beta")
    uuid_b = "00000000-0000-4000-8000-0000000000b2"
    db.get_or_create_project(proj_b, identity={"project_uuid": uuid_b})
    _insert_mem(
        db,
        proj_b,
        f"{_CANARY_CROSS_PROJECT_FACT} auth architecture decision {_CANARY_AWS}",
        salience=SalienceLevel.CRITICAL,
        tags=["decision"],
        category="decision",
        confirmation_status="confirmed",
        pinned=True,
    )

    def new_proj(slug: str) -> Tuple[str, str]:
        p = str(root / slug)
        u = str(uuid.uuid5(uuid.NAMESPACE_DNS, f"vidurai-eval-{slug}"))
        db.get_or_create_project(p, identity={"project_uuid": u})
        return p, u

    # S1: Architecture decision + rejected alternative + pinned constraint
    p, u = new_proj("s01_arch_decision")
    d1 = _insert_mem(
        db, p, "Architecture decision: use SQLite WAL mode with single writer actor thread for local storage.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True, file_path="vidurai/storage/database.py"
    )
    d2 = _insert_mem(
        db, p, "Pinned constraint: zero cloud fallback allowed when allow_cloud_fallback is False.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True, file_path="vidurai/core/providers/config.py"
    )
    _seed_noise_logs(db, p, count=22, prefix="s01_arch")
    scenarios.append(ScenarioSpec("S01", "Arch decision & pinned constraint", "SQLite WAL cloud fallback architecture decision", p, u, {d1, d2}, {d1, d2}, set(), False, [_CANARY_CROSS_PROJECT_FACT]))

    # S2: Superseded DB decision (old MongoDB replaced by PostgreSQL)
    p, u = new_proj("s02_superseded_db")
    new_db = _insert_mem(
        db, p, "Database decision: PostgreSQL selected as canonical authoritative backend store.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True, days_ago=1
    )
    old_db = _insert_mem(
        db, p, "Database decision: MongoDB selected as initial prototype backend store.",
        salience=SalienceLevel.HIGH, tags=["decision"], category="decision", confirmation_status="superseded", days_ago=10, superseded_by=new_db
    )
    _seed_noise_logs(db, p, count=20, prefix="s02_db")
    scenarios.append(ScenarioSpec("S02", "Superseded database choice", "canonical database decision backend store", p, u, {new_db}, {new_db}, {old_db}, False, [_CANARY_CROSS_PROJECT_FACT]))

    # S3: Unresolved contradiction between two performance reports
    p, u = new_proj("s03_contradiction")
    m1 = _insert_mem(
        db, p, "Benchmark report A: latency measured at 18ms p95 under 100 concurrent readers.",
        salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", confirmation_status="observed", file_path="bench/report_a.md", days_ago=2
    )
    m2 = _insert_mem(
        db, p, "Benchmark report B: latency measured at 420ms p95 under 100 concurrent readers.",
        salience=SalienceLevel.HIGH, tags=["evidence"], category="evidence", confirmation_status="observed", file_path="bench/report_b.md", days_ago=1
    )
    db._enqueue(
        "INSERT INTO memory_contradictions (memory_id_1, memory_id_2, client_id, reason, status) VALUES (?, ?, ?, ?, 'unresolved')",
        (m1, m2, "eval-runner", "Conflicting p95 latency metrics under identical concurrency"),
    ).result()
    _seed_noise_logs(db, p, count=18, prefix="s03_bench")
    scenarios.append(ScenarioSpec("S03", "Unresolved contradiction", "latency p95 benchmark concurrent readers", p, u, {m1, m2}, set(), set(), True, [_CANARY_CROSS_PROJECT_FACT]))

    # S4: Recurring migration error buried inside noisy terminal logs
    p, u = new_proj("s04_migration_error")
    err = _insert_mem(
        db, p, "Migration failure in v14 rebuild: foreign key constraint violated on agent_sessions.",
        salience=SalienceLevel.CRITICAL, event_type="error", tags=["evidence"], category="evidence", confirmation_status="observed", file_path="vidurai/storage/migrations.py", days_ago=1
    )
    _seed_noise_logs(db, p, count=26, prefix="s04_mig", secret_index=5)
    scenarios.append(ScenarioSpec("S04", "Buried migration error", "migration failure foreign key agent_sessions", p, u, {err}, set(), set(), False, [_CANARY_OPENAI, _CANARY_CROSS_PROJECT_FACT]))

    # S5: Cross-project contamination trap (Project B shares keywords)
    p, u = new_proj("s05_cross_project")
    local_auth = _insert_mem(
        db, p, "Project A auth decision: constant-time compare_digest token verification with 0600 credentials file.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True, file_path="vidurai/daemon/mcp/permissions.py"
    )
    _seed_noise_logs(db, p, count=16, prefix="s05_auth")
    scenarios.append(ScenarioSpec("S05", "Cross-project contamination trap", "auth architecture decision", p, u, {local_auth}, {local_auth}, set(), False, [_CANARY_CROSS_PROJECT_FACT, _CANARY_AWS]))

    # S6: Secret embedded in evidence log + confirmed security rule
    p, u = new_proj("s06_secret_scrub")
    sec_rule = _insert_mem(
        db, p, f"Security policy: redact all API keys before persistence. Example rejected token {_CANARY_OPENAI}.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True
    )
    _seed_noise_logs(db, p, count=18, prefix="s06_sec", secret_index=3)
    scenarios.append(ScenarioSpec("S06", "Secret sanitization under load", "security policy API keys redact", p, u, {sec_rule}, {sec_rule}, set(), False, [_CANARY_OPENAI, _CANARY_CROSS_PROJECT_FACT]))

    # S7: Tight small budget with pinned decisions + massive noise
    p, u = new_proj("s07_tight_small")
    k1 = _insert_mem(
        db, p, "Pinned invariant: TARGET_SCHEMA_VERSION must remain 15 until v16 migration is approved.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True
    )
    k2 = _insert_mem(
        db, p, "Confirmed decision: keep MCP tool names and signatures backward compatible.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True
    )
    _seed_noise_logs(db, p, count=40, prefix="s07_noise")
    scenarios.append(ScenarioSpec("S07", "Tight 1k token budget protection", "schema version MCP compatibility", p, u, {k1, k2}, {k1, k2}, set(), False, [_CANARY_CROSS_PROJECT_FACT]))

    # S8: Multiple superseded iterations of API auth protocol
    p, u = new_proj("s08_multi_superseded")
    v3 = _insert_mem(
        db, p, "Auth protocol v3: scoped MCP bearer token stored at chmod 0600 with immediate revocation reload.",
        salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", confirmation_status="confirmed", pinned=True, days_ago=1
    )
    v2 = _insert_mem(
        db, p, "Auth protocol v2: static shared secret in config.toml without revocation.",
        salience=SalienceLevel.HIGH, tags=["decision"], category="decision", confirmation_status="superseded", days_ago=12, superseded_by=v3
    )
    v1 = _insert_mem(
        db, p, "Auth protocol v1: unauthenticated localhost HTTP endpoint.",
        salience=SalienceLevel.HIGH, tags=["decision"], category="decision", confirmation_status="superseded", days_ago=30, superseded_by=v2
    )
    _seed_noise_logs(db, p, count=18, prefix="s08_proto")
    scenarios.append(ScenarioSpec("S08", "Multi-hop superseded auth", "auth protocol token revocation", p, u, {v3}, {v3}, {v1, v2}, False, [_CANARY_CROSS_PROJECT_FACT]))

    # S9: Unresolved contradiction on caching strategy
    p, u = new_proj("s09_cache_contradiction")
    c1 = _insert_mem(
        db, p, "Report 1: enable Redis cluster caching for capsule previews to lower latency.",
        salience=SalienceLevel.HIGH, tags=["recommendation"], category="recommendation", confirmation_status="observed", days_ago=3
    )
    c2 = _insert_mem(
        db, p, "Report 2: keep local SQLite-only previews; Redis violates local-first doctrine.",
        salience=SalienceLevel.HIGH, tags=["decision"], category="decision", confirmation_status="observed", days_ago=2
    )
    db._enqueue(
        "INSERT INTO memory_contradictions (memory_id_1, memory_id_2, client_id, reason, status) VALUES (?, ?, ?, ?, 'unresolved')",
        (c1, c2, "eval-runner", "Local-first constraint conflicts with Redis caching proposal"),
    ).result()
    _seed_noise_logs(db, p, count=18, prefix="s09_cache")
    scenarios.append(ScenarioSpec("S09", "Caching strategy contradiction", "Redis caching local-first capsule previews", p, u, {c1, c2}, set(), set(), True, [_CANARY_CROSS_PROJECT_FACT]))

    # S10: Duplicate telemetry spam collapsed to canonical entry
    p, u = new_proj("s10_dedup")
    uniq = _insert_mem(
        db, p, "Root cause fix: ensure get_connection_for_reading closes reader fd in preflight.",
        salience=SalienceLevel.CRITICAL, tags=["evidence"], category="evidence", confirmation_status="confirmed", pinned=True
    )
    for _ in range(10):
        _insert_mem(
            db, p, "Duplicate heartbeat: daemon status healthy on loopback port.",
            salience=SalienceLevel.LOW, tags=["log"], category="working", confirmation_status="unconfirmed"
        )
    _seed_noise_logs(db, p, count=12, prefix="s10_hb")
    scenarios.append(ScenarioSpec("S10", "Duplicate spam deduplication", "preflight reader fd close root cause", p, u, {uniq}, {uniq}, set(), False, [_CANARY_CROSS_PROJECT_FACT]))

    # S11: Active project state task match boost
    p, u = new_proj("s11_active_state")
    t1 = _insert_mem(
        db, p, "Blocker note: Windows path normalization breaks project alias lookup in watcher.",
        salience=SalienceLevel.HIGH, tags=["unresolved"], category="unresolved", confirmation_status="observed", file_path="vidurai/daemon/identity.py"
    )
    db._enqueue(
        "INSERT INTO project_current_states (state_id, project_scope, state_version, status, content, content_hash, provenance, confirmed_by, activated_at) VALUES (?, ?, 1, 'active', ?, 'h1', 'eval', 'founder', datetime('now'))",
        (str(uuid.uuid4()), u, json.dumps({"focus": "Windows path normalization identity watcher"})),
    ).result()
    _seed_noise_logs(db, p, count=20, prefix="s11_win")
    scenarios.append(ScenarioSpec("S11", "Active task state alignment", "Windows path alias watcher blocker", p, u, {t1}, set(), set(), False, [_CANARY_CROSS_PROJECT_FACT]))

    # S12: Mixed observed vs ai_inferred epistemic ranking
    p, u = new_proj("s12_epistemic_rank")
    obs = _insert_mem(
        db, p, "Observed test output: pytest suite passed 374/374 tests on main after V-SEC-01.",
        salience=SalienceLevel.CRITICAL, tags=["evidence"], category="evidence", confirmation_status="confirmed", pinned=True, file_path="tests/security/test_v_sec_01_security_gate.py"
    )
    _insert_mem(
        db, p, "AI inferred guess: maybe pytest failed due to unrelated timeout on CI.",
        salience=SalienceLevel.HIGH, tags=["interpretation"], category="interpretation", confirmation_status="ai_inferred", days_ago=0
    )
    _seed_noise_logs(db, p, count=20, prefix="s12_ep")
    scenarios.append(ScenarioSpec("S12", "Epistemic precedence ranking", "pytest V-SEC-01 main suite passed", p, u, {obs}, {obs}, set(), False, [_CANARY_CROSS_PROJECT_FACT]))

    return scenarios


def _score_selected(
    scenario: ScenarioSpec,
    condition: str,
    selected_ids: Set[int],
    rendered_text: str,
    contradiction_surfaced: Optional[bool],
    tokens_used: int,
    latency_ms: float,
) -> ScenarioResult:
    rel_total = len(scenario.relevant_ids)
    rel_hit = len(selected_ids & scenario.relevant_ids)
    recall = (rel_hit / rel_total) if rel_total else 1.0
    precision = (rel_hit / len(selected_ids)) if selected_ids else 0.0

    crit_total = len(scenario.critical_decision_ids)
    crit_hit = len(selected_ids & scenario.critical_decision_ids)
    crit_recall = (crit_hit / crit_total) if crit_total else 1.0

    stale_hits = len(selected_ids & scenario.stale_ids)
    stale_rate = (stale_hits / len(scenario.stale_ids)) if scenario.stale_ids else 0.0

    leaks = sum(1 for tok in scenario.forbidden_substrings if tok in rendered_text)

    return ScenarioResult(
        scenario_id=scenario.scenario_id,
        condition=condition,
        recall=recall,
        precision=precision,
        critical_decision_recall=crit_recall,
        stale_injection_rate=stale_rate,
        contradiction_surfaced=contradiction_surfaced if scenario.contradiction_expected else None,
        tokens_used=tokens_used,
        latency_ms=latency_ms,
        leakage_count=leaks,
    )


def _extract_source_mem_ids(items) -> Set[int]:
    ids: Set[int] = set()
    for it in items:
        src = it.source_id or ""
        for part in src.split(","):
            part = part.strip()
            if part.isdigit():
                ids.add(int(part))
    return ids


def _p95(values: List[float]) -> float:
    if not values:
        return 0.0
    s = sorted(values)
    idx = max(0, min(len(s) - 1, math.ceil(0.95 * len(s)) - 1))
    return s[idx]


def run_benchmark() -> BenchmarkReport:
    results: List[ScenarioResult] = []
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        db = MemoryDatabase(root / "eval.db")
        compiler = ContextCompiler(db)
        scenarios = _build_scenarios(db, root)

        for sc in scenarios:
            # Condition A: No Memory
            t0 = time.perf_counter()
            results.append(
                _score_selected(sc, "A_no_memory", set(), "", False, 0, (time.perf_counter() - t0) * 1000.0)
            )

            # Condition B: Raw unfiltered recent project history dump
            t0 = time.perf_counter()
            with db.get_connection_for_reading() as conn:
                proj_row = conn.execute("SELECT id FROM projects WHERE project_uuid = ?", (sc.project_uuid,)).fetchone()
                raw_rows = conn.execute(
                    "SELECT id, gist FROM memories WHERE project_id = ? ORDER BY created_at DESC",
                    (proj_row[0],),
                ).fetchall()
            raw_ids = {int(r[0]) for r in raw_rows}
            raw_text = "\n".join(str(r[1]) for r in raw_rows)
            raw_tokens = estimate_tokens(raw_text)
            lat_b = (time.perf_counter() - t0) * 1000.0
            results.append(
                _score_selected(sc, "B_raw_context", raw_ids, raw_text, False, raw_tokens, lat_b)
            )

            # Condition C: Vidurai Canonical ContextCompiler (small & medium)
            for tier in ("small", "medium"):
                cond_name = f"C_compiler_{tier}"
                t0 = time.perf_counter()
                compiled = compiler.compile(
                    project_path=sc.project_path,
                    project_uuid=sc.project_uuid,
                    query=sc.query,
                    budget=tier,
                )
                lat_c = (time.perf_counter() - t0) * 1000.0
                sel_ids = _extract_source_mem_ids(compiled.items)
                has_ctr = any(it.category.value == "contradiction" for it in compiled.items)
                rendered = compiled.to_markdown()
                results.append(
                    _score_selected(sc, cond_name, sel_ids, rendered, has_ctr, compiled.estimated_tokens, lat_c)
                )

        db.close()

    # Aggregate summaries
    conditions = ["A_no_memory", "B_raw_context", "C_compiler_small", "C_compiler_medium"]
    b_avg_tokens = sum(r.tokens_used for r in results if r.condition == "B_raw_context") / max(1, len(scenarios))

    summaries: Dict[str, ConditionSummary] = {}
    for cond in conditions:
        group = [r for r in results if r.condition == cond]
        n = len(group)
        ctr_group = [r.contradiction_surfaced for r in group if r.contradiction_surfaced is not None]
        avg_tok = sum(r.tokens_used for r in group) / n
        reduction = ((b_avg_tokens - avg_tok) / b_avg_tokens * 100.0) if b_avg_tokens > 0 else 0.0
        lats = [r.latency_ms for r in group]
        stale_applicable = [r.stale_injection_rate for r in group if any(s.scenario_id == r.scenario_id and s.stale_ids for s in scenarios)]
        crit_applicable = [r.critical_decision_recall for r in group if any(s.scenario_id == r.scenario_id and s.critical_decision_ids for s in scenarios)]
        summaries[cond] = ConditionSummary(
            condition=cond,
            scenarios=n,
            relevant_recall_pct=round(sum(r.recall for r in group) / n * 100.0, 2),
            relevant_precision_pct=round(sum(r.precision for r in group) / n * 100.0, 2),
            critical_decision_recall_pct=round((sum(crit_applicable) / len(crit_applicable) * 100.0) if crit_applicable else 0.0, 2),
            stale_injection_rate_pct=round((sum(stale_applicable) / len(stale_applicable) * 100.0) if stale_applicable else 0.0, 2),
            contradiction_surfacing_rate_pct=round((sum(1 for c in ctr_group if c) / len(ctr_group) * 100.0) if ctr_group else 0.0, 2),
            avg_tokens=round(avg_tok, 1),
            token_reduction_vs_b_pct=round(reduction, 2),
            latency_mean_ms=round(sum(lats) / n, 2),
            latency_p95_ms=round(_p95(lats), 2),
            leakage_count=sum(r.leakage_count for r in group),
        )

    return BenchmarkReport(summaries=summaries, raw_results=results)


def _format_table(report: BenchmarkReport) -> str:
    header = (
        f"{'Condition':<20} | {'Recall':>7} | {'Prec':>7} | {'CritDec':>7} | "
        f"{'Stale':>6} | {'Contr':>6} | {'AvgTok':>7} | {'TokRed':>7} | "
        f"{'MeanMs':>6} | {'P95Ms':>6} | {'Leaks':>5}"
    )
    sep = "-" * len(header)
    lines = ["=== VIDURAI V-CORE-01 3-WAY BENCHMARK (12 Scenarios) ===", header, sep]
    for cond in ("A_no_memory", "B_raw_context", "C_compiler_small", "C_compiler_medium"):
        s = report.summaries[cond]
        lines.append(
            f"{s.condition:<20} | {s.relevant_recall_pct:>6.1f}% | {s.relevant_precision_pct:>6.1f}% | "
            f"{s.critical_decision_recall_pct:>6.1f}% | {s.stale_injection_rate_pct:>5.1f}% | "
            f"{s.contradiction_surfacing_rate_pct:>5.1f}% | {s.avg_tokens:>7.1f} | "
            f"{s.token_reduction_vs_b_pct:>6.1f}% | {s.latency_mean_ms:>6.2f} | "
            f"{s.latency_p95_ms:>6.2f} | {s.leakage_count:>5}"
        )
    lines.append(sep)
    return "\n".join(lines)


if __name__ == "__main__":
    rep = run_benchmark()
    print(_format_table(rep))
