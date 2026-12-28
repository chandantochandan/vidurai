---
sidebar_position: 1
---

# Three-Kosha & 7-Layer Storage Architecture

Vidurai `v3.0.0-beta.1` preserves its conceptual **Three-Kosha** metaphor while grounding execution in a strict **7-layer modular monolith** on **SQLite WAL (`schema v15`) + FTS5**:

- **Hot Active Store (`memory.db`):** Structured memories, FTS5 full-text index (`memories_fts`), `projects`, `project_aliases`, `project_current_states`, `memory_contradictions`, `memory_state_history`, `governed_tasks`, `handoff_capsules`, and `agent_sessions`.
- **Reversible Cold Archive (`archive/YYYY/MM/*.jsonl.gz`):** Stdlib gzipped JSONL bundles written by `PortableArchiver` with SHA-256 integrity checks and atomic purge propagation on hard delete.
- **Audit & Backups (`forgetting_ledger.jsonl`, `backups/*.tar.gz`):** Append-only lifecycle events and WAL-safe `sqlite3.Connection.backup()` snapshots excluding credentials by default.

All layers pass through `PIISanitizer` and enforce `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing on context delivery.
