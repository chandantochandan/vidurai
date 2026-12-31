---
sidebar_position: 2
title: Vismriti 3.0 Lifecycle
---

# Vismriti 3.0 Lifecycle

`VismritiLifecycleEngine` (`vidurai/core/vismriti_lifecycle.py`) runs deterministic, policy-driven, reversible memory hygiene on SQLite schema v15—with zero optional extras required.

## Guarantees

1. **Dry-Run Default:** `vidurai hygiene` previews the exact plan without mutating `memory.db`; pass `--apply` to execute.
2. **Hard Immunity Rules:** Never consolidates, auto-archives, or deletes:
   - `pinned == 1` memories
   - `category == 'decision'` with `confirmation_status == 'user_confirmed'`
   - Memories linked to unresolved `memory_contradictions` or open blockers/tasks
3. **Traceable Consolidation:** Collapses repetitive noisy logs into a single episodic record preserving `consolidated_source_ids[]` and timestamps, while archiving raw duplicates reversibly.
4. **Contradiction Detection:** Populates `memory_contradictions` idempotently while keeping both opposing memories intact.
5. **Reversible Cold Archives & Purge Cascade:** `PortableArchiver` writes sanitized `.jsonl.gz` bundles verified by SHA-256 (`vidurai restore <archive_id>`). Hard deletion removes rows from SQLite, FTS5, `audience_gists`, and cold archives so deleted content never resurrects.

## Verified Local Benchmark

Run `python -m vidurai.eval.vismriti_benchmark` (synthetic 265-memory fixture):

- **Noise reduction:** `265 → 23` active memories (**91.3%**)
- **Confirmed decision & blocker survival:** **100.0%**
- **Retrieval precision:** **15.1% → 88.9%** (recall **100.0%**)
- **Archive → restore fidelity:** **100.0%**; resurrections: **0**; leaks: **0**
- **P95 local compile latency:** **12.76 ms**
