# Vidurai — Local-First Context Intelligence & Governance Platform

[![PyPI](https://img.shields.io/pypi/v/vidurai)](https://pypi.org/project/vidurai/)
[![License](https://img.shields.io/pypi/l/vidurai)](https://opensource.org/licenses/MIT)
[![Python](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/downloads/)

**Vidurai** (`v3.0.0-beta.1` / `3.0.0b1`) is a local-first context intelligence and governance platform for software teams and AI coding agents. It gives Claude, Codex, Cursor, and local LLMs persistent, decision-aware, evidence-backed project context—without uploading your code or memories to third-party vector clouds.

Everything runs locally in `$VIDURAI_HOME` (`~/.vidurai`), backed by SQLite WAL (`schema v15`) + FTS5, unified PII/secret redaction, untrusted-data prompt framing, reversible Vismriti 3.0 archival, and a 31-tool stdio MCP gateway.

> *विस्मृति भी विद्या है (Forgetting too is knowledge)* — Preserve confirmed decisions and active blockers; consolidate and reversibly archive routine noise.

---

## 2-Minute Quickstart

Requires **Python 3.12** (zero optional extras required for core functionality).

```bash
# 1. Install (isolated recommended)
pipx install vidurai
# OR editable local install from source:
# pip install -e .

# 2. Initialize local store ($VIDURAI_HOME, schema v15) and register this repo
vidurai init --path .

# 3. Verify local health, FTS5, PIISanitizer, and optional local AI runtime
vidurai doctor --path .

# 4. Record your first confirmed architectural decision (ADR)
vidurai decide "Use SQLite WAL + FTS5 for local memory" \
  --rationale "Zero external server dependency with deterministic local search" \
  --rejected "Cloud vector DB,Standalone Postgres" \
  --scope storage \
  --confirmed

# 5. Generate a deterministic Project Continuity Brief (no LLM required)
vidurai resume --path .
```

### Connect to MCP Clients (31-Tool Stdio Gateway)

Add the following to your MCP client configuration (e.g., Claude Desktop / Codex):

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

> **Note:** The legacy HTTP server (`vidurai server` / `vidurai/mcp_server.py`) is deprecated in favor of `vidurai mcp-gateway`.

---

## Key Capabilities in v3.0.0-beta.1

| Area | Command / Surface | Highlights |
| :--- | :--- | :--- |
| **Canonical Context Compiler** (`V-CORE-01`) | `vidurai context --budget small\|medium\|large`, MCP `get_project_context` | Deterministic hybrid scoring (FTS5 BM25 + optional embeddings + task/epistemic/recency), token budget tiers (`1000` / `2500` / `6000`), contradiction surfacing, epistemic promotion firewall. |
| **Unified Security Gate** (`V-SEC-01`) | `PIISanitizer` (ingress + egress) | Multi-class vendor key, JWT/Bearer, PEM/SSH, connection URL, and high-entropy KV redaction; chunked scanning for `>100 KB` payloads; `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing; atomic SQLite + FTS5 + archive purge propagation. |
| **Project Intelligence** (`V-PROJ-01`) | `vidurai resume`, `vidurai decide`, `vidurai decisions` | Structured ADR decisions on schema v15, unified `ProjectBrief` combining objective, active tasks, decisions, blockers, handoffs, drag advisories (`advisory_only=True`), and evidence citations. |
| **Local AI Runtime (Optional)** (`V-AI-01`) | `vidurai ai-status`, `vidurai resume --ai` | Provider-neutral OpenAI-compatible local adapter (`urllib.request`, `LOCAL_ONLY` strict loopback routing), calibrated macOS RAM/swap circuit breaker, grounded citation validation, automatic deterministic fallback. |
| **Vismriti 3.0 Lifecycle** (`V-VISM-01`) | `vidurai hygiene [--apply]`, `vidurai restore <archive_id>`, `vidurai forgetting-log` | Policy-driven duplicate consolidation, deterministic contradiction detection, protected confirmed decisions/pins, portable stdlib `.jsonl.gz` cold archives with SHA-256 verification and purge propagation. |
| **Onboarding & Safe Backup** (`V-PROD-01`) | `vidurai init`, `vidurai doctor`, `vidurai backup`, `vidurai backup-restore` | Online WAL-safe `sqlite3.Connection.backup()` snapshots, excludes `mcp_credentials.json`/secrets by default, TarSlip/ZipSlip defense, SHA-256 verification before restore. |
| **Read-Only Local Inspector** (`V-PROD-01`) | `GET /api/v3/project-brief`, `GET /api/v3/memory-hygiene` | Loopback-only (`127.0.0.1:7788`) read-only inspector endpoints reusing `human_control_server.py` controls (no CORS middleware). |

---

## Benchmarks

Synthetic deterministic benchmark suites are bundled and runnable offline:

```bash
python -m vidurai.eval.benchmark          # V-CORE-01 3-way ContextCompiler evaluation
python -m vidurai.eval.vismriti_benchmark # V-VISM-01 high-volume compaction & budget tiers
```

See [docs/BENCHMARKS.md](docs/BENCHMARKS.md) for exact verified results, methodology, and caveats.

---

## Essential CLI Reference

```bash
# Onboarding, Diagnostics & Backup
vidurai init [--path .] [--json]
vidurai doctor [--path .] [--json]
vidurai backup [--output PATH] [--include-credentials] [--json]
vidurai backup-restore <archive_path> [--target-home PATH] [--force] [--json]

# Project Intelligence & Decisions
vidurai resume [--path .] [--branch NAME] [--budget small|medium|large] [--ai] [--json]
vidurai decide "<statement>" --rationale "<why>" [--rejected "a,b"] [--scope S] [--reconsider R] [--supersedes ID] [--confirmed]
vidurai decisions [--path .] [--all] [--scope S]

# Context & Optional Local AI
vidurai context [--budget small|medium|large]
vidurai get-context-json [--budget small|medium|large]
vidurai ai-status

# Vismriti 3.0 Memory Hygiene & Reversible Archival
vidurai hygiene [--path .] [--apply] [--archive-age-days N] [--json]
vidurai restore <archive_id> [--path .]
vidurai forgetting-log
vidurai pin / unpin / pins

# MCP Gateway (31 tools over stdio)
vidurai mcp-gateway
vidurai mcp-grant / mcp-revoke
```

---

## Component Status

| Component | Status | Notes |
| :--- | :--- | :--- |
| `vidurai` (Core SDK, CLI, Storage v15) | **Beta (`3.0.0b1`)** | Zero optional extras required; tested across security, compiler, AI fallback, ADR, Vismriti, and backup/restore suites. |
| `vidurai mcp-gateway` | **Beta (`3.0.0b1`)** | Canonical 31-tool stdio MCP gateway with scoped credentials and audit logging. |
| `vidurai/human_control_server.py` | **Beta (`3.0.0b1`)** | Loopback-only (`127.0.0.1:7788`) human control & read-only `/api/v3/*` inspector. |
| `vidurai-vscode-extension` | Maintained (`2.2.0`) | IDE integration synced via daemon IPC. |
| `vidurai/mcp_server.py` (HTTP port 8765) | **Deprecated** | Retained temporarily for legacy compatibility; use `vidurai mcp-gateway`. |
| `vidurai-proxy` | **Frozen / Experimental Prototype** | Not part of the v3.0.0-beta.1 core surface. |
| `vidurai-browser-extension` | **Frozen / Experimental Prototype** | Not part of the v3.0.0-beta.1 core surface. |

---

## Optional Extras

Core Vidurai requires no optional extras. Install extras only if needed:

- `pip install "vidurai[local-embeddings]"` — optional `sentence-transformers` + `sqlite-vec` semantic boost for `ContextCompiler`
- `pip install "vidurai[archival]"` — optional Parquet/DuckDB archival dependencies
- `pip install "vidurai[ingestion]"` — optional `ijson` streaming ingestion parser
- `pip install "vidurai[ai]"` — optional cloud SDK/tokenizer libraries (not used in default `LOCAL_ONLY` mode)

---

## Data Directory

```text
~/.vidurai/
├── memory.db                # SQLite WAL database (schema v15 + FTS5)
├── forgetting_ledger.jsonl  # Append-only auditable lifecycle events
├── mcp_credentials.json     # Scoped MCP client tokens (excluded from default backups)
├── archive/YYYY/MM/         # Reversible Vismriti 3.0 .jsonl.gz cold bundles
└── backups/                 # Checksummed .tar.gz snapshots from `vidurai backup`
```

---

## Documentation

| Document | Description |
| :--- | :--- |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Canonical v3.0 modular-monolith architecture |
| [docs/BENCHMARKS.md](docs/BENCHMARKS.md) | Reproducible V-CORE-01 & V-VISM-01 benchmark results |
| [CHANGELOG.md](CHANGELOG.md) | Release history including `[3.0.0-beta.1]` |
| [docs/SECURITY.md](docs/SECURITY.md) | Security policy and threat model |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Common issues and solutions |
