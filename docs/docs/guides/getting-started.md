---
sidebar_position: 1
---

# Getting Started Guide

Follow the canonical `v3.0.0-beta.1` developer workflow:

```bash
# 1. Install (Python 3.12, zero optional extras)
pipx install vidurai

# 2. Initialize & verify local store
vidurai init --path .
vidurai doctor --path .

# 3. Record a confirmed ADR decision
vidurai decide "Use SQLite WAL + FTS5" --rationale "Local-first reliability" --confirmed

# 4. Resume project context deterministically
vidurai resume --path .

# 5. Preview & run Vismriti 3.0 memory hygiene
vidurai hygiene --path .
vidurai hygiene --path . --apply

# 6. Create a safe WAL-snapshot backup
vidurai backup
```

For agent integration, register `vidurai mcp-gateway` (31-tool stdio MCP server) in your MCP client config—see [Quick Start](../quickstart.md).
