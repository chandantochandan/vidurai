---
slug: /
sidebar_position: 1
title: Introduction
---

# Vidurai

Persistent memory for AI coding agents.

Vidurai (`v3.0.0-beta.1`) stores project context, confirmed decisions, and lifecycle history locally under `~/.vidurai` on **SQLite WAL (schema v15) + FTS5**—and serves it through a **31-tool stdio MCP gateway** with zero mandatory cloud or running LLM.

```bash
pipx install vidurai && vidurai init && vidurai resume
```

## Core Capabilities

- **Project Continuity:** `vidurai resume` and MCP `get_project_brief` compile deterministic briefs containing objectives, active tasks, confirmed decisions, blockers, contradictions, and citations.
- **Decision Tracking:** `vidurai decide` records structured ADRs with rationale and rejected alternatives. An epistemic firewall prevents `ai_inferred` claims from overwriting `user_confirmed` facts.
- **Vismriti 3.0 Lifecycle:** `vidurai hygiene` consolidates duplicate logs and archives low-salience noise into reversible, SHA-256 verified `.jsonl.gz` bundles (`vidurai restore`).
- **31-Tool MCP Gateway:** `vidurai mcp-gateway` connects Claude Desktop, Codex, and Cursor with scoped credentials, audit logging, `PIISanitizer` redaction, and `UNTRUSTED_DATA_BOUNDARY` prompt framing.
- **Optional Local AI:** Connects to any OpenAI-compatible local server (`127.0.0.1:1234/v1`) under strict `LOCAL_ONLY` loopback routing with a RAM/swap circuit breaker and deterministic fallback.

## Local Benchmark Summary

Measured offline on synthetic deterministic fixtures via `python -m vidurai.eval.benchmark` and `python -m vidurai.eval.vismriti_benchmark` (retrieval, compaction, governance, and latency—not live-LLM downstream answer quality):

| Metric | Result |
| :--- | ---: |
| ContextCompiler recall / precision | **100.0% / 83.8%** |
| Token reduction vs. raw context dump | **89.3%** |
| Vismriti 3.0 noise reduction (`265 → 23` active) | **91.3%** |
| Confirmed decision & blocker survival | **100.0%** |
| Archive → restore fidelity | **100.0%** |
| P95 local compile latency (265 items) | **12.76 ms** |
| Cross-project leaks & resurrections | **0** |

## Component Status

- **Core SDK, CLI, SQLite v15, 31-tool MCP Gateway:** Beta (`3.0.0b1`)
- **VS Code Extension:** Maintained (`2.2.0`)
- **Legacy HTTP MCP Server (`vidurai server`):** Deprecated (use `vidurai mcp-gateway`)
- **`vidurai-proxy` & `vidurai-browser-extension`:** Frozen / experimental prototypes

## Next Steps

- [Installation](./installation) — Python 3.12 setup (zero optional extras required)
- [Quickstart](./quickstart) — Initialize, record a decision, resume, and wire MCP
- [Architecture Overview](./architecture/overview) — How Vidurai enforces local security and determinism
