---
sidebar_position: 1
title: Architecture Overview
---

# Architecture Overview

Vidurai is a local-first modular monolith backed by **SQLite WAL (schema v15) + FTS5** under `~/.vidurai`. Core execution requires Python 3.12 standard dependencies only—no optional extras, cloud database, or running LLM server.

## Five Runtime Layers

1. **Entry Surfaces:** CLI (`vidurai init`, `doctor`, `decide`, `resume`, `hygiene`, `restore`, `backup`), the 31-tool stdio MCP gateway (`vidurai mcp-gateway`), VS Code extension IPC, and read-only loopback inspector endpoints (`/api/v3/project-brief`, `/api/v3/memory-hygiene` on `127.0.0.1:7788`).
2. **Local Trust Boundary:** Unified `PIISanitizer` (vendor API keys, JWT/Bearer, PEM/SSH, credentialed URLs, high-entropy secrets, `>100 KB` chunked scanning), scoped MCP credentials with audit logs, and `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing.
3. **Core Engines:**
   - **Context Compiler:** Hard scope and supersession filters run before deterministic hybrid scoring across `small` (1,000), `medium` (2,500), and `large` (6,000) estimated token budgets.
   - **Project Intelligence:** Structured ADR registry (`DecisionRegistry`) and unified `ProjectBrief` assembly with advisory drag findings (`advisory_only=True`).
   - **Vismriti 3.0 Lifecycle:** Policy-driven duplicate consolidation, deterministic contradiction detection, and reversible `.jsonl.gz` archival.
4. **Optional Local AI Runtime:** OpenAI-compatible adapter (`127.0.0.1:1234/v1`) enforcing strict `LOCAL_ONLY` loopback routing, calibrated RAM/swap circuit breaking, citation validation, and automatic deterministic fallback.
5. **Local Data Plane:**
   - `~/.vidurai/memory.db` — SQLite WAL (`schema v15`) + FTS5 (`memories_fts`)
   - `~/.vidurai/archive/YYYY/MM/` — SHA-256 verified `.jsonl.gz` cold archives
   - `~/.vidurai/forgetting_ledger.jsonl` — Append-only lifecycle audit log
   - `~/.vidurai/backups/` — WAL-safe `.tar.gz` snapshots (credentials excluded by default)

## Core Invariants

- **Epistemic Firewall:** `ai_inferred` or unconfirmed records cannot overwrite or supersede `observed` or `user_confirmed` facts (`EpistemicViolationError`).
- **Hard Deletion Cascade:** Explicit deletion removes records atomically from `memories`, `memories_fts`, `audience_gists`, and cold archives so deleted data cannot resurrect.
- **Deterministic Default:** Identical database state, query, scope, and budget always produce identical ordering and content hash.
- **Zero Cloud Fallback:** With `allow_cloud_fallback=False`, non-loopback or spoofed hosts are rejected loudly before any HTTP call.
