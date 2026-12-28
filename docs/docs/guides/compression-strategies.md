---
sidebar_position: 3
---

# Context Compilation & Compaction Strategies

Vidurai `v3.0.0-beta.1` separates **query-time context budgeting** from **storage-time lifecycle compaction**:

## Query-Time: `ContextCompiler` Token Budgets (`V-CORE-01`)
- Hard scope (`project_uuid`, optional `branch`) and `superseded_by IS NULL` filters run **before** scoring.
- Deterministic hybrid scoring combines lexical FTS5 BM25 (`L`), optional embeddings (`S`, re-normalized cleanly if unavailable), task match (`T`), epistemic/decision precedence (`D`), and recency/evidence (`E`).
- Budget tiers: `small` (1,000 est. tokens), `medium` (2,500 est. tokens, default), `large` (6,000 est. tokens).

```bash
vidurai context --budget small
vidurai resume --budget medium
```

## Storage-Time: Vismriti 3.0 Lifecycle (`V-VISM-01`)
- Protects pinned memories, `user_confirmed` decisions, and open contradictions/blockers.
- Consolidates repetitive noisy logs with `consolidated_source_ids[]` provenance and archives raw duplicates to reversible `.jsonl.gz` bundles.
- Run `python -m vidurai.eval.benchmark` and `python -m vidurai.eval.vismriti_benchmark` to reproduce verified local metrics (`docs/BENCHMARKS.md`).
