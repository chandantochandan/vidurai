---
sidebar_position: 2
---

# Memory Management

Manage project memories safely with Vidurai v3.0.0-beta.1:

- **Pin critical context:** `vidurai pin` / `vidurai unpin` / `vidurai pins` protect important memories from archival or consolidation.
- **Protect architectural decisions:** Use `vidurai decide ... --confirmed` so the storage epistemic firewall prevents `ai_inferred` overwrites.
- **Review before compacting:** `vidurai hygiene --path .` runs in safe `dry_run=True` mode by default; pass `--apply` to consolidate duplicates and archive stale low-salience entries to `.jsonl.gz`.
- **Restore cold archives:** `vidurai restore <archive_id> --path .` verifies SHA-256 checksums and restores records into SQLite + FTS5.
- **Audit every lifecycle action:** `vidurai forgetting-log` inspects append-only `forgetting_ledger.jsonl` records.
- **Hard delete propagation:** Deleting a memory atomically clears `memories`, `memories_fts`, `audience_gists`, and matching records in cold archives so deleted data cannot resurrect.
