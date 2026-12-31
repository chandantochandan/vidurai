---
sidebar_position: 3
title: Quickstart
---

# Quickstart

Get governed project continuity running locally in under 2 minutes.

## 1. Initialize & Verify

```bash
vidurai init --path .
vidurai doctor --path .
```

## 2. Record a Confirmed Decision

```bash
vidurai decide "Use SQLite WAL + FTS5 for local memory" \
  --rationale "Zero external server dependency with deterministic search" \
  --rejected "Cloud vector DB,Standalone Postgres" \
  --scope storage \
  --confirmed
```

## 3. Resume Context Deterministically

```bash
vidurai resume --path .
# Machine-readable JSON:
vidurai resume --path . --json
# Optional local AI enrichment (falls back deterministically if offline):
vidurai resume --path . --ai
```

## 4. Connect the 31-Tool MCP Gateway

Add Vidurai to Claude Desktop, Codex, or Cursor:

```json
{
  "mcpServers": {
    "vidurai": {
      "command": "vidurai",
      "args": ["mcp-gateway"]
    }
  }
}
```

## 5. Hygiene, Restore & Backups

```bash
vidurai hygiene --path .         # dry-run preview
vidurai hygiene --path . --apply # consolidate & archive
vidurai restore <archive_id>     # SHA-256 verified restore

vidurai backup
vidurai backup-restore <archive_path> --target-home /path/to/restore
```

## 6. Reproducible Benchmarks

```bash
python -m vidurai.eval.benchmark
python -m vidurai.eval.vismriti_benchmark
```
