# Changelog

All notable changes to this project will be documented in this file.

This project follows semantic versioning:
https://semver.org/

---

## [3.0.0-beta.1] — 2026-12-28
### **Vidurai v3.0.0-beta.1 — Developer Beta Readiness**

Major consolidation from legacy v2.2.0 into the local-first Context Intelligence & Governance Platform on **SQLite WAL (`TARGET_SCHEMA_VERSION = 15`) + FTS5**, requiring Python 3.12 core dependencies only (zero optional extras required).

#### **Work Packages Included**
- **`V-STAB-01` / `V-STAB-01B` — Canonical Baseline & Preflight Decoupling:** Decoupled local core preflight (`assert_core_preflight`) from external runner adapter preflight (`assert_runner_preflight`), integrated maintainer/human-control flows, removed obsolete root scripts and dead `vidurai/core/discovery.py`, and revoked a leaked test token.
- **`V-SEC-01` — Unified Security & Governance Release Gate:** Upgraded `PIISanitizer` (vendor keys, JWT/Bearer, PEM/SSH, credentialed URLs, high-entropy KV, `>100 KB` chunked scanning), wired ingress + egress sanitization, added `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing and delimiter escaping, hardened approval expiry/hash-tamper checks, enforced strict loopback URL validation, fixed event-receipt idempotency, ensured atomic `memories` + `memories_fts` + `audience_gists` deletion, and added `tests/security/test_v_sec_01_security_gate.py`.
- **`V-CORE-01` — Canonical Context Compiler & 3-Way Eval Harness:** Added deterministic `ContextCompiler` (hard scope/supersession filters, hybrid scoring, `small`/`medium`/`large` token budgets, contradiction surfacing, graceful fallback without embeddings), enforced the storage-layer epistemic promotion firewall (`EpistemicViolationError`), unified `CapsuleService`/MCP/CLI `--budget`, and added `python -m vidurai.eval.benchmark` (`100.0%` recall, `83.8%` precision, `89.3%` token reduction, `0%` stale injection, `0` leaks).
- **`V-AI-01` — Provider-Neutral Local Intelligence Runtime:** Added `OpenAICompatibleLocalProvider` (stdlib `urllib.request`, `LOCAL_ONLY` strict loopback routing, outbound prompt sanitization), `InferenceScheduler` (concurrency=1, RAM/swap circuit breaker), `IntelligenceRuntime` (citation validation + deterministic fallback), and `vidurai ai-status`.
- **`V-PROJ-01` — Project Intelligence (Developer MVP):** Added macOS dynamic swap calibration (`min_swap_used_gb=4.0`), structured `DecisionRegistry` ADRs on schema v15, unified `ProjectBrief` (`ProjectIntelligenceService`), CLI (`vidurai resume`, `vidurai decide`, `vidurai decisions`), and 3 MCP tools (`get_project_brief`, `list_project_decisions`, `record_project_decision`).
- **`V-VISM-01` — Vismriti 3.0 Lifecycle & Portable Cold Archives:** Added stdlib `PortableArchiver` (`.jsonl.gz` with SHA-256 verification and hard-delete purge propagation), `VismritiLifecycleEngine` (protected pins/`user_confirmed` decisions, duplicate consolidation, deterministic contradiction detection), upgraded `vidurai hygiene [--apply]`, `vidurai restore <archive_id>`, read-only MCP `get_memory_hygiene_report` (**31 total MCP tools**), and `python -m vidurai.eval.vismriti_benchmark` (`91.3%` noise reduction, `100.0%` survival/fidelity, `0` resurrections).
- **`V-PROD-01` — Developer Beta Readiness (`3.0.0b1`):** Added WAL-safe `vidurai/core/backup.py` (excludes credentials by default, TarSlip/ZipSlip defense, SHA-256 verification), developer onboarding/diagnostics CLI (`vidurai init`, `vidurai doctor`, `vidurai backup`, `vidurai backup-restore`), read-only loopback inspector endpoints (`GET /api/v3/project-brief`, `GET /api/v3/memory-hygiene`), deprecation notice on legacy `vidurai/mcp_server.py`, version alignment to `3.0.0b1`, and refreshed `README.md`, `ARCHITECTURE.md`, and `docs/BENCHMARKS.md`.

---

## [2.0.0] — 2025-01-XX
### **The Vidurai Architecture Rewrite (SF-V2 Release)**

Vidurai v2.0.0 is a **major system redesign**.
All major components — SDK, Daemon, Proxy, VS Code Extension, Browser Extension — have been aligned around the **Smart Forgetting V2 (SF-V2)** engine and the new **Shared Event Schema**.

This is the first *unified* Vidurai release where the entire ecosystem works as one coherent memory and context engine.

---

## ✨ **Highlights**

### **• Smart Forgetting Engine (SF-V2)**
A new, research-driven forgetting system that maintains a compact, meaningful memory over time.

Includes:
- Dual‐trace memory (verbatim + gist)
- Salience & retention scoring
- Forgetting ledger (auditable deletions)
- Pins & manual retention
- Entropy reduction instead of unbounded log growth

This shifts the primary focus away from the earlier RL-centric v1.x design and formalizes forgetting as a first-class concern.

---

### **• Shared Event Schema (Unified I/O Model)**
A structured, versioned event format used by:
- VS Code extension
- Browser extension
- Daemon
- Python SDK
- Proxy

Every event now follows the same schema:
- `schema_version`
- `source`, `channel`, `kind`
- `project_root`, `project_id`, `session_id`
- Kind-specific payloads

This eliminates fragmentation, reduces glue code, and enables consistent memory building.

---

### **• Multi-Audience Context Generation**
Vidurai can now produce summaries optimized for different consumers:

- `developer` — code, errors, functions, stack traces
- `ai` — token-efficient distilled context
- `manager` — high-level progress
- `stakeholder` — impact & reasoning

This replaces the old "single generic summary" style and makes the engine explicitly multi-audience.

---

### **• Local-First Project Brain**
Vidurai now stores all memory **locally** by default:

- Project brains
- Forgetting ledger
- Event history
- Session metadata

Stored under:
```
~/.vidurai/
```

No cloud requirement; remote/team features (when added) will be opt-in.

---

### **• Full Toolchain Integration (VS Code + Browser)**

#### VS Code Extension (2.0.0)
- File edit tracking
- Terminal command tracking
- Diagnostics/errors tracking
- Sends normalized events to Daemon
- Status bar + commands

#### Browser Extension (2.0.0)
- Captures ChatGPT / Claude / Gemini conversations
- Normalizes input/output messages
- Can inject Vidurai context into AI chats
- Uses the shared schema for all message types

---

### **• Vidurai Daemon (2.0.0)**
A unified background service responsible for:
- Event ingestion
- Project identification
- Memory write operations
- Forgetting logic execution
- IPC with VS Code / browser / proxy

Published as a Docker image:
- `chandantochandan/vidurai-daemon:2.0.0`

> **Note:**
> The daemon is the *recommended* way to use Vidurai with extensions,
> but the Python SDK itself can still be imported and used directly in Python code where appropriate.

---

### **• Vidurai Proxy (2.0.0)**
Optional LLM API proxy that:
- Wraps providers like OpenAI, Anthropic, etc.
- Injects Vidurai context into outgoing LLM calls
- Records AI prompts/responses into memory

Published as:
- `chandantochandan/vidurai-proxy:2.0.0`

---

## 🔧 **Developer Experience Improvements**

- Repository cleanup: tests moved to `/tests`, implementation docs archived under `docs/archive/implementation/`.
- All core components version-synchronized to `2.0.0`.
- Added `.github/workflows` CI for SDK, VS Code, Browser builds.
- Dockerfiles created for Daemon & Proxy.
- Migrated to `pyproject.toml` (PEP 621) as the canonical build config.
- Removed legacy `setup.py`.
- Introduced canonical `ARCHITECTURE_OVERVIEW.md`.
- Introduced shared `events.py` / `events.ts`.
- Removed the legacy ChatGPT-only extension (logic merged into main browser extension).

---

## 💥 **Breaking Changes**

### **1. Public API reshaping from v1.x**

Vidurai v2.0.0 introduces new abstractions and focuses on SF-V2 and the shared event schema.

As a result:

- Several v1.x classes and helpers have moved, been renamed, or are now considered internal.
- The primary integration path is now:
  - Tools → Daemon → SDK
  rather than direct ad-hoc usage inside application code.

The RL-based components and older kosha-era structures from v1.x may still exist in the codebase for compatibility where appropriate, but they are **no longer the main public surface** and should not be treated as stable APIs going forward.

Consult the updated docs at https://docs.vidurai.ai for the current recommended entrypoints.

---

### **2. New event models**

All new events are expected to follow:

- `vidurai-events-v1` schema
- Updated field names and enums
- Stable `project_id` / `session_id` conventions

Existing integrations using ad-hoc or older event shapes may require updates.

---

## 🚚 **Migration Guide (from v1.5.x – v1.6.x)**

1. Uninstall any old Vidurai install:

```bash
pip uninstall vidurai
```

2. Install Vidurai v2.0.0:

```bash
pip install vidurai
```

3. Existing local data under `~/.vidurai/` can remain;
   any migration or reuse of v1.x data should be done deliberately,
   not assumed, and guided by the updated docs.

4. Update integrations to:

   - Use the shared event schema, and
   - Prefer daemon-mediated flows for tool connections (VS Code, browser, proxies).

5. For direct SDK usage in Python, refer to the latest examples and API docs at:
   https://docs.vidurai.ai

---

## 📁 Repository Structure (v2.0.0)

```
vidurai/                     # Python SDK
vidurai-daemon/              # Daemon service
vidurai-proxy/               # Optional LLM proxy
vidurai-vscode-extension/    # VS Code extension
vidurai-browser-extension/   # Browser extension
tests/                       # All Python tests
docs/                        # Documentation
docs/archive/implementation/ # Historical specs
ARCHITECTURE_OVERVIEW.md     # Canonical architecture doc
```

---

## 🐳 Docker Images (v2.0.0)

**Daemon**

```bash
docker pull chandantochandan/vidurai-daemon:2.0.0
```

**Proxy**

```bash
docker pull chandantochandan/vidurai-proxy:2.0.0
```

---

## 🔜 Planned for 2.1.x / 2.2.x

- Memory inspection dashboard
- Expanded audience profiles
- JetBrains plugin
- CLI improvements
- Optional remote / team memory features

---

## [1.x.x] — Legacy Releases

v1.x.x introduced Vidurai's earlier RL-driven memory experiments and kosha-based designs.
Vidurai v2.0.0 re-centers the architecture around SF-V2, shared events, and multi-tool integration.

Legacy implementation notes and design phases have been preserved under:

```
docs/archive/implementation/
```

for historical reference.
