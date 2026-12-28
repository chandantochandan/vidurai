---
sidebar_position: 1
---

# Welcome to Vidurai (v3.0.0-beta.1)

**Vidurai** (`3.0.0b1`) is a **local-first context intelligence and governance platform** for software teams and AI coding agents.

> **विस्मृति भी विद्या है** — *"Forgetting too is knowledge."*

It gives Claude, Codex, Cursor, and local LLMs persistent, decision-aware, evidence-backed project context—stored locally under `$VIDURAI_HOME` (`~/.vidurai`) on **SQLite WAL (`TARGET_SCHEMA_VERSION = 15`) + FTS5**, without uploading your code or memories to third-party vector clouds.

## What's New in v3.0.0-beta.1

- **Project Continuity & Resume (`V-PROJ-01`):** `vidurai resume` and MCP `get_project_brief` compile a deterministic `ProjectBrief` combining objective, active tasks, confirmed decisions, blockers, contradictions, pending handoffs, advisory drag findings (`advisory_only=True`), and evidence citations.
- **Structured ADR Decisions (`V-PROJ-01`):** Record Architecture Decision Records on schema v15 (`vidurai decide` / `vidurai decisions`) with rationale, rejected alternatives, scope, and reconsider conditions.
- **Epistemic Promotion Firewall (`V-CORE-01`):** `ai_inferred` or unconfirmed claims **cannot** overwrite or supersede `observed` or `user_confirmed` facts (`EpistemicViolationError`).
- **Canonical `ContextCompiler` (`V-CORE-01`):** Hard scope and supersession filters run before deterministic hybrid scoring across `small` (1,000), `medium` (2,500), and `large` (6,000) token budgets.
- **31-Tool Permissioned MCP Gateway (`V-SEC-01` / `V-VISM-01`):** Stdio gateway (`vidurai mcp-gateway`) with scoped credentials, audit logging, `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing, and unified `PIISanitizer` (including `>100 KB` chunked scanning).
- **Vismriti 3.0 Lifecycle (`V-VISM-01`):** Policy-driven duplicate consolidation, deterministic contradiction detection, hard immunity for pinned and confirmed decisions, portable `.jsonl.gz` cold archives verified by SHA-256, and atomic hard-delete purge propagation.
- **Optional Local AI Runtime (`V-AI-01`):** OpenAI-compatible adapter (`127.0.0.1:1234/v1`) enforcing `LOCAL_ONLY` loopback routing, calibrated RAM/swap circuit breaking, grounded citation validation, and automatic deterministic fallback.
- **Onboarding & Safe Backup (`V-PROD-01`):** `vidurai init`, `vidurai doctor`, WAL-safe `vidurai backup` / `vidurai backup-restore` (credentials excluded by default, TarSlip & SHA-256 protection), and read-only loopback `/api/v3/*` inspector endpoints.

## Verified Local Benchmarks

Measured offline on synthetic deterministic fixtures via Vidurai's reproducible local benchmark suite (`python -m vidurai.eval.benchmark` and `python -m vidurai.eval.vismriti_benchmark`). These measure retrieval, compaction, governance, and latency—not live-LLM downstream answer quality.

| Metric | Result | Source |
| :--- | ---: | :--- |
| ContextCompiler recall / precision (`small` & `medium`) | **100.0% / 83.8%** | `V-CORE-01` (12 scenarios) |
| Stale / superseded fact injection rate | **0.0%** | `V-CORE-01` |
| Token reduction vs. raw context dump | **89.3%** | `V-CORE-01` (`997.5 → 107.0` avg tokens) |
| Vismriti 3.0 noise reduction | **91.3%** | `V-VISM-01` (`265 → 23` active memories) |
| Retrieval precision (before → after compaction) | **15.1% → 88.9%** | `V-VISM-01` |
| Confirmed decision & blocker survival | **100.0%** | `V-VISM-01` |
| Archive → restore fidelity | **100.0%** | `V-VISM-01` |
| P95 compilation latency (265 memories) | **12.76 ms** | `V-VISM-01` |
| Cross-project leaks & post-delete resurrections | **0** | `V-CORE-01` & `V-VISM-01` |

## Component Status

- **Core SDK, CLI, Storage v15, 31-Tool MCP Gateway, Read-Only Inspector:** Beta (`3.0.0b1`)
- **VS Code Extension (`vidurai-vscode-extension`):** Maintained (`2.2.0`)
- **Legacy HTTP MCP Server (`vidurai/mcp_server.py`):** Deprecated (use `vidurai mcp-gateway`)
- **`vidurai-proxy` & `vidurai-browser-extension`:** Frozen / Experimental Prototypes
- **RL / Q-learning (`rl_agent_v2.py`, `rl/dreamer.py`):** Quarantined outside default lifecycle path

## Next Steps

- [Installation](./installation.md) — Python 3.12 setup with zero optional extras required
- [Quick Start](./quickstart.md) — 2-minute `init` → `doctor` → `decide` → `resume` → `mcp-gateway`
- [API & CLI Reference](./api-reference.md) — Canonical CLI commands, 31-tool MCP gateway, and `/api/v3/*` endpoints
