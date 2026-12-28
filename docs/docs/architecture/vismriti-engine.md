---
sidebar_position: 2
---

# Vismriti 3.0 Lifecycle Engine

`VismritiLifecycleEngine` (`vidurai/core/vismriti_lifecycle.py`) implements deterministic, policy-driven, reversible memory hygiene over SQLite schema v15—requiring zero optional `[archival]` or `[ai]` extras.

## Core Guarantees

1. **Dry-Run Default:** `vidurai hygiene` previews the complete `LifecyclePlan` without mutating `memory.db`; pass `--apply` to execute.
2. **Hard Immunity Rules (Before Any Compaction):**
   - `pinned == 1` memories
   - `category == 'decision'` with `confirmation_status == 'user_confirmed'`
   - Memories referenced by open/unresolved `memory_contradictions` or unresolved blockers/tasks
3. **Traceable Duplicate Consolidation:** Collapses repetitive noisy logs into a single episodic record preserving `consolidated_source_ids[]` and timestamps, archiving raw duplicates reversibly.
4. **Deterministic Contradiction Detection:** Populates `memory_contradictions` idempotently while keeping both opposing memories intact.
5. **Reversible Cold Archives & Purge Propagation:** `PortableArchiver` stores sanitized `.jsonl.gz` bundles verified by SHA-256 (`vidurai restore <archive_id>`). Hard deletion (`delete_memory` / `delete_project_memories`) removes rows from SQLite, FTS5, `audience_gists`, **and** cold archives so deleted content never resurrects.

## Verified Local Benchmark (`python -m vidurai.eval.vismriti_benchmark`)

On a synthetic 265-memory project fixture:
- **Noise reduction:** `265 → 23` active memories (**91.3%**)
- **Confirmed decision & blocker survival:** **100.0%**
- **Retrieval precision:** **15.1% → 88.9%** (recall **100.0% → 100.0%**)
- **Archive → restore fidelity:** **100.0%**; post-delete resurrections: **0**; leaks: **0**
- **P95 compilation latency:** **12.76 ms**
