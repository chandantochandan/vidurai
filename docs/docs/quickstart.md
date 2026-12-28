---
sidebar_position: 3
---

# Quick Start

Get governed project continuity running locally in under 2 minutes—no cloud account and no running LLM required.

## 1. Initialize & Verify

```bash
vidurai init --path .
vidurai doctor --path .
```

This creates `$VIDURAI_HOME/memory.db` (`~/.vidurai/memory.db`, SQLite WAL, schema v15) and registers your repository's canonical `project_uuid`.

## 2. Record a Confirmed Architectural Decision (ADR)

```bash
vidurai decide "Use SQLite WAL + FTS5 for local memory" \
  --rationale "Zero external server dependency with deterministic local search" \
  --rejected "Cloud vector DB,Standalone Postgres" \
  --scope storage \
  --confirmed

vidurai decisions --path .
```

## 3. Generate a Project Continuity Brief

```bash
vidurai resume --path .
# Machine-readable JSON:
vidurai resume --path . --json
# Optional local AI enrichment (falls back deterministically if stopped):
vidurai resume --path . --ai
```

## 4. Connect the 31-Tool Stdio MCP Gateway

Add Vidurai to Claude Desktop, Codex, or any MCP-compatible client:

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

> **Note:** Legacy HTTP `vidurai server` (`vidurai/mcp_server.py`) is deprecated in favor of `vidurai mcp-gateway`.

## 5. Run Reversible Memory Hygiene & Backups

```bash
# Preview compaction plan (dry-run by default)
vidurai hygiene --path .

# Apply consolidation and portable .jsonl.gz archival
vidurai hygiene --path . --apply

# Restore an archived bundle if needed
vidurai restore <archive_id> --path .

# WAL-safe backup (excludes mcp_credentials.json & secrets by default)
vidurai backup
vidurai backup-restore <archive_path> --target-home /path/to/restore
```

## 6. Run Reproducible Local Benchmarks

```bash
python -m vidurai.eval.benchmark          # V-CORE-01 3-way ContextCompiler evaluation
python -m vidurai.eval.vismriti_benchmark # V-VISM-01 high-volume compaction & budget tiers
```
