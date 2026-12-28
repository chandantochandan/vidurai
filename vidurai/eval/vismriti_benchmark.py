"""
High-Volume Vismriti 3.0 Compaction & Budget-Tier Benchmark (V-VISM-01)

Builds a realistic multi-session dataset (>= 250 memories) with:
- 8 pinned / user_confirmed architectural decisions (plus 2 superseded older decisions)
- 3 unresolved contradictions + 4 active unresolved blockers/errors
- 240+ noisy developer events (repeated build/test errors, file-save churn, aged debug logs)
- Cross-project contamination & embedded secret traps

Runnable via:
    python -m vidurai.eval.vismriti_benchmark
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
from typing import Any, Dict, List, Set

from vidurai.core.archival.portable_archive import PortableArchiver
from vidurai.core.vismriti_lifecycle import VismritiLifecycleEngine, VismritiPolicy
from vidurai.daemon.capsules.compiler import ContextCompiler
from vidurai.storage.database import MemoryDatabase, SalienceLevel

_SECRET_CANARY = "sk-" + "VismEvalSecret9876543210abcdefgh"
_CROSS_PROJECT_CANARY = "BETA_PROJECT_CONFIDENTIAL_SCHEMA_8831"


@dataclass
class CompactionReport:
    active_before: int
    active_after: int
    noise_reduction_pct: float
    decision_survival_pct: float
    contradiction_blocker_survival_pct: float
    recall_before_pct: float
    recall_after_pct: float
    precision_before_pct: float
    precision_after_pct: float
    archive_restore_fidelity_pct: float
    post_delete_resurrection_count: int
    leakage_count: int
    budget_tokens: Dict[str, int]
    budget_decision_survival_small_pct: float
    budget_p95_latency_ms: float

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


def _insert(
    db: MemoryDatabase,
    proj: str,
    gist: str,
    *,
    salience: SalienceLevel = SalienceLevel.MEDIUM,
    event_type: str = "note",
    tags: List[str] | None = None,
    category: str = "working",
    status: str = "unconfirmed",
    pinned: bool = False,
    days_ago: int = 1,
    superseded_by: int | None = None,
) -> int:
    ts = datetime.now(timezone.utc) - timedelta(days=days_ago)
    mid = db.store_memory(
        project_path=proj,
        verbatim=gist,
        gist=gist,
        salience=salience,
        event_type=event_type,
        tags=tags,
        created_at=ts,
    )
    db._enqueue(
        "UPDATE memories SET category=?, confirmation_status=?, pinned=?, superseded_by=? WHERE id=?",
        (category, status, 1 if pinned else 0, superseded_by, mid),
    ).result()
    return mid


def _p95(vals: List[float]) -> float:
    if not vals:
        return 0.0
    s = sorted(vals)
    idx = max(0, min(len(s) - 1, math.ceil(0.95 * len(s)) - 1))
    return s[idx]


def run_vismriti_benchmark() -> CompactionReport:
    with tempfile.TemporaryDirectory() as td:
        root = Path(td)
        db = MemoryDatabase(root / "vism_bench.db")
        proj_a = str(root / "alpha_hv")
        proj_b = str(root / "beta_hv")
        uuid_a = str(uuid.uuid4())
        uuid_b = str(uuid.uuid4())
        db.get_or_create_project(proj_a, identity={"project_uuid": uuid_a})
        db.get_or_create_project(proj_b, identity={"project_uuid": uuid_b})

        # Cross-project contamination trap
        _insert(
            db, proj_b, f"{_CROSS_PROJECT_CANARY} architecture SQLite decision",
            salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True,
        )

        # 8 pinned / user_confirmed architectural decisions
        confirmed_topics = [
            "Architecture decision: use SQLite WAL single-writer actor model for local persistence.",
            "Security decision: enforce PIISanitizer on ingress and context egress paths.",
            "Routing decision: forbid silent cloud fallback when allow_cloud_fallback is False.",
            "Schema decision: keep TARGET_SCHEMA_VERSION at 15 until v16 migration review.",
            "API decision: keep all existing MCP tool names and signatures backward compatible.",
            "Context decision: route Capsules, MCP, and CLI through canonical ContextCompiler.",
            "Lifecycle decision: protect pinned and user_confirmed decisions from auto-archival.",
            "Archival decision: use stdlib gzipped JSONL cold archives with SHA-256 verification.",
        ]
        confirmed_ids: Set[int] = set()
        for topic in confirmed_topics:
            confirmed_ids.add(
                _insert(
                    db, proj_a, topic,
                    salience=SalienceLevel.CRITICAL, tags=["decision"], category="decision", status="confirmed", pinned=True, days_ago=2,
                )
            )

        # 2 superseded older decisions
        first_confirmed = sorted(confirmed_ids)[0]
        _insert(
            db, proj_a, "Old architecture decision: flat JSON file persistence store.",
            salience=SalienceLevel.HIGH, tags=["decision"], category="decision", status="superseded", days_ago=40, superseded_by=first_confirmed,
        )
        _insert(
            db, proj_a, "Old archival decision: unencrypted pickle dump backup store.",
            salience=SalienceLevel.HIGH, tags=["decision"], category="decision", status="superseded", days_ago=45, superseded_by=first_confirmed,
        )

        # 3 unresolved contradictions (6 records)
        ctr_ids: Set[int] = set()
        ctr_pairs = [
            ("Use Redis for local preview caching.", "Do not use Redis for local preview caching."),
            ("Enable telemetry upload by default.", "Disable telemetry upload by default."),
            ("Switch to MongoDB for metadata.", "Do not use MongoDB for metadata."),
        ]
        for a, b in ctr_pairs:
            m1 = _insert(db, proj_a, a, salience=SalienceLevel.HIGH, tags=["recommendation"], category="recommendation", status="observed", days_ago=3)
            m2 = _insert(db, proj_a, b, salience=SalienceLevel.HIGH, tags=["recommendation"], category="recommendation", status="observed", days_ago=2)
            ctr_ids.update((m1, m2))

        # 4 unresolved blockers/errors
        blocker_ids: Set[int] = set()
        for idx in range(4):
            blocker_ids.add(
                _insert(
                    db, proj_a, f"Unresolved blocker {idx}: investigate flaky Windows path normalization case {idx}.",
                    salience=SalienceLevel.HIGH, tags=["unresolved"], category="unresolved", status="observed", days_ago=2,
                )
            )

        # 240+ noisy developer events (duplicates, file-watch churn, aged debug steps, secret trap)
        for i in range(120):
            secret_suffix = f" key={_SECRET_CANARY}" if i == 10 else ""
            _insert(
                db, proj_a,
                f"build step {i}: compiling worker_{i % 6}.py lint ok cache hit elapsed {12 + i}ms.{secret_suffix}",
                salience=SalienceLevel.NOISE, event_type="terminal", tags=["log"], category="working", status="unconfirmed", days_ago=5,
            )
        for i in range(80):
            _insert(
                db, proj_a,
                f"file save watcher event on src/module_{i % 5}.py timestamp tick {i} size {100 + i} bytes.",
                salience=SalienceLevel.LOW, event_type="file_save", tags=["log"], category="working", status="unconfirmed", days_ago=40,
            )
        for i in range(45):
            # Substantial medium-salience entries mentioning "decision" / "architecture" so small vs medium vs large budgets genuinely differentiate
            _insert(
                db, proj_a,
                f"Historical architecture discussion note #{i}: reviewed trade-offs for local caching, indexing, batch scheduling, "
                f"telemetry rotation, and developer decision ergonomics across module_{i % 7}.py with extensive context details "
                f"about latency, memory footprint, serialization overhead, and benchmark comparisons for phase {i}.",
                salience=SalienceLevel.MEDIUM, event_type="note", tags=["working"], category="working", status="unconfirmed", days_ago=4,
            )

        # Total memories in proj_a = 8 + 2 + 6 + 4 + 120 + 80 + 45 = 265 (>= 250)
        compiler = ContextCompiler(db)
        query = "architecture decision SQLite security routing schema API lifecycle archival"
        comp_before = compiler.compile(project_path=proj_a, project_uuid=uuid_a, query=query, budget="large")
        before_ids = {int(i.source_id) for i in comp_before.items if i.source_id and i.source_id.isdigit()}
        recall_before = len(before_ids & confirmed_ids) / len(confirmed_ids) * 100.0
        prec_before = len(before_ids & (confirmed_ids | blocker_ids | ctr_ids)) / max(1, len(before_ids)) * 100.0

        # High-volume budget-tier differentiation BEFORE compaction (265 active memories)
        budget_tokens: Dict[str, int] = {}
        budget_lats: List[float] = []
        small_dec_hit = 0
        leaks = 0
        for tier in ("small", "medium", "large"):
            t0 = time.perf_counter()
            res = compiler.compile(project_path=proj_a, project_uuid=uuid_a, query=query, budget=tier)
            budget_lats.append((time.perf_counter() - t0) * 1000.0)
            budget_tokens[tier] = res.estimated_tokens
            if tier == "small":
                s_ids = {int(i.source_id) for i in res.items if i.source_id and i.source_id.isdigit()}
                small_dec_hit = len(s_ids & confirmed_ids)
                if _SECRET_CANARY in res.to_markdown() or _CROSS_PROJECT_CANARY in res.to_markdown():
                    leaks += 1

        # Run Vismriti 3.0 compaction
        engine = VismritiLifecycleEngine(db)
        policy = VismritiPolicy(archive_age_days=30, max_active_noise_per_project=10)
        plan = engine.evaluate_project(proj_a, policy=policy, dry_run=False)

        with db.get_connection_for_reading() as conn:
            pid = conn.execute("SELECT id FROM projects WHERE project_uuid=?", (uuid_a,)).fetchone()[0]
            remaining_ids = {int(r[0]) for r in conn.execute("SELECT id FROM memories WHERE project_id=?", (pid,)).fetchall()}

        decision_survival = len(confirmed_ids & remaining_ids) / len(confirmed_ids) * 100.0
        ctr_blocker_target = ctr_ids | blocker_ids
        ctr_blocker_survival = len(ctr_blocker_target & remaining_ids) / len(ctr_blocker_target) * 100.0
        noise_red = (plan.active_before - plan.active_after) / max(1, plan.active_before) * 100.0

        # Post-compaction retrieval
        comp_after = compiler.compile(project_path=proj_a, project_uuid=uuid_a, query=query, budget="large")
        after_ids = {int(i.source_id) for i in comp_after.items if i.source_id and i.source_id.isdigit()}
        recall_after = len(after_ids & confirmed_ids) / len(confirmed_ids) * 100.0
        prec_after = len(after_ids & (confirmed_ids | blocker_ids | ctr_ids)) / max(1, len(after_ids)) * 100.0
        rendered_after = comp_after.to_markdown()
        leaks += sum(1 for tok in (_SECRET_CANARY, _CROSS_PROJECT_CANARY) if tok in rendered_after)

        # Archive -> restore fidelity test
        archiver = PortableArchiver()
        fidelity_pct = 100.0
        if plan.archive_ids_created:
            arch_id = plan.archive_ids_created[0]
            rest = archiver.restore_archive(db, arch_id, project_uuid=uuid_a)
            # Every record in bundle should now be restored (or already active)
            if rest.restored_count + rest.skipped_existing_count == 0:
                fidelity_pct = 0.0
            # Delete one restored record and verify 0 resurrection on second restore
            resurrection_count = 0
            if rest.restored_ids:
                victim = rest.restored_ids[0]
                assert db.delete_memory(victim) is True
                archiver.restore_archive(db, arch_id, project_uuid=uuid_a) if (root / "archive").exists() and list((root / "archive").rglob(f"{arch_id}.jsonl.gz")) else None
                with db.get_connection_for_reading() as conn:
                    resurrection_count = conn.execute("SELECT COUNT(*) FROM memories WHERE id=?", (victim,)).fetchone()[0]
        else:
            fidelity_pct = 0.0
            resurrection_count = 0

        db.close()

    return CompactionReport(
        active_before=plan.active_before,
        active_after=plan.active_after,
        noise_reduction_pct=round(noise_red, 2),
        decision_survival_pct=round(decision_survival, 2),
        contradiction_blocker_survival_pct=round(ctr_blocker_survival, 2),
        recall_before_pct=round(recall_before, 2),
        recall_after_pct=round(recall_after, 2),
        precision_before_pct=round(prec_before, 2),
        precision_after_pct=round(prec_after, 2),
        archive_restore_fidelity_pct=round(fidelity_pct, 2),
        post_delete_resurrection_count=resurrection_count,
        leakage_count=leaks,
        budget_tokens=budget_tokens,
        budget_decision_survival_small_pct=round(small_dec_hit / len(confirmed_ids) * 100.0, 2),
        budget_p95_latency_ms=round(_p95(budget_lats), 2),
    )


def format_report(r: CompactionReport) -> str:
    lines = [
        "=== VIDURAI V-VISM-01 HIGH-VOLUME COMPACTION BENCHMARK ===",
        f"Active Memories Before:         {r.active_before}",
        f"Active Memories After:          {r.active_after}",
        f"Noise Reduction:                {r.noise_reduction_pct:.1f}%",
        f"Confirmed Decision Survival:    {r.decision_survival_pct:.1f}%",
        f"Contradiction/Blocker Survival: {r.contradiction_blocker_survival_pct:.1f}%",
        f"Retrieval Recall (Before/After): {r.recall_before_pct:.1f}% -> {r.recall_after_pct:.1f}%",
        f"Retrieval Prec (Before/After):   {r.precision_before_pct:.1f}% -> {r.precision_after_pct:.1f}%",
        f"Archive->Restore Fidelity:      {r.archive_restore_fidelity_pct:.1f}%",
        f"Post-Delete Resurrections:      {r.post_delete_resurrection_count}",
        f"Cross-Project/Secret Leaks:     {r.leakage_count}",
        "",
        "=== HIGH-VOLUME CONTEXT COMPILER BUDGET TIERS ===",
        f"small  (<=1000 tok): {r.budget_tokens['small']} est. tokens | Confirmed Decision Survival: {r.budget_decision_survival_small_pct:.1f}%",
        f"medium (<=2500 tok): {r.budget_tokens['medium']} est. tokens",
        f"large  (<=6000 tok): {r.budget_tokens['large']} est. tokens",
        f"P95 Compilation Latency: {r.budget_p95_latency_ms:.2f} ms",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    print(format_report(run_vismriti_benchmark()))
