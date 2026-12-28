---
sidebar_position: 4
---

# Troubleshooting

## Start with `vidurai doctor`
```bash
vidurai doctor --path .
```
Checks Python 3.12, `$VIDURAI_HOME`, core preflight (SQLite WAL + schema v15), FTS5 health, `PIISanitizer`, optional local AI runtime + calibrated RAM/swap breaker, and installed extras.

## Common Issues

- **`local_ai_runtime` shows `unavailable` or `PAUSED_PRESSURE`:**
  This is informational only and does **not** block core Vidurai. `vidurai resume` and `ContextCompiler` run deterministically without an LLM. Inspect thresholds via `vidurai ai-status`.
- **Legacy `vidurai server` warning:**
  `vidurai/mcp_server.py` (HTTP port 8765) is deprecated. Switch your MCP client config to `vidurai mcp-gateway` (31-tool stdio gateway).
- **Schema version mismatch error:**
  Vidurai `3.0.0b1` targets **`TARGET_SCHEMA_VERSION = 15`**. Never run older binaries against a newer `memory.db`. Create a backup with `vidurai backup` before any upgrade.
- **Restoring a backup refuses overwrite:**
  `vidurai backup-restore` protects existing non-empty `memory.db` files by default. Restore into a clean `--target-home` directory or pass `--force` explicitly.
- **Need to verify redaction or isolation locally?**
  Run `pytest -q tests/security/` from the repository root.
