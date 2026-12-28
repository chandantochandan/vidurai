# Vidurai Architecture (v3.0.0-beta.1)

> **विस्मृति भी विद्या है** — *"Forgetting too is knowledge."*

Vidurai `v3.0.0-beta.1` (`3.0.0b1`) is a **local-first, modular-monolith context intelligence and governance platform** storing all project state in `$VIDURAI_HOME` (`~/.vidurai`) on **SQLite WAL (`TARGET_SCHEMA_VERSION = 15`) + FTS5**.

Core execution requires Python 3.12 and standard core dependencies only—no optional `[ai]`, `[local-embeddings]`, `[archival]`, or `[ingestion]` extras, and no external LLM server or cloud service.

---

## 7-Layer Modular Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│ 1. DEVELOPER & AGENT SURFACES                                           │
│    CLI (`vidurai init/doctor/resume/decide/hygiene/restore/backup`)     │
│    MCP Gateway (`vidurai mcp-gateway`, 31 stdio tools, scoped auth)     │
│    Loopback Human Control Server (`127.0.0.1:7788`, `/api/v3/*` RO)     │
├─────────────────────────────────────────────────────────────────────────┤
│ 2. PROJECT INTELLIGENCE (`vidurai/daemon/project_intelligence/`)        │
│    • `DecisionRegistry` (structured ADRs on schema v15)                 │
│    • `ProjectIntelligenceService` / `ProjectBrief` (unified continuity) │
│    • Drag advisories (`advisory_only=True`) + handoffs + active tasks   │
├─────────────────────────────────────────────────────────────────────────┤
│ 3. CANONICAL CONTEXT COMPILER (`vidurai/daemon/capsules/compiler.py`)   │
│    • Hard scope & supersession filters BEFORE scoring                   │
│    • Hybrid explainable scoring: L (BM25) + S (opt) + T + D + E         │
│    • Token budget tiers: small (1000) / medium (2500) / large (6000)    │
│    • Explicit unresolved contradictions & exclusion reasons             │
├─────────────────────────────────────────────────────────────────────────┤
│ 4. PROVIDER-NEUTRAL LOCAL AI RUNTIME (`vidurai/core/providers/` &       │
│    `vidurai/core/intelligence/runtime.py`)                              │
│    • `OpenAICompatibleLocalProvider` (stdlib `urllib.request`)          │
│    • `LOCAL_ONLY` strict loopback routing (zero silent cloud fallback)  │
│    • `InferenceScheduler` (concurrency=1, calibrated RAM/swap breaker)  │
│    • Strict citation validation + automatic deterministic fallback      │
├─────────────────────────────────────────────────────────────────────────┤
│ 5. VISMRITI 3.0 LIFECYCLE (`vidurai/core/vismriti_lifecycle.py` &       │
│    `vidurai/core/archival/portable_archive.py`)                         │
│    • Policy-driven deduplication & traceable consolidation              │
│    • Deterministic contradiction detection (`memory_contradictions`)      │
│    • Hard immunity for pinned & `user_confirmed` decisions              │
│    • Reversible stdlib `.jsonl.gz` archives (SHA-256) + purge cascade   │
├─────────────────────────────────────────────────────────────────────────┤
│ 6. UNIFIED SECURITY & GOVERNANCE BOUNDARY (`V-SEC-01` + `AI-00`)        │
│    • `PIISanitizer` (ingress, egress, outbound LLM, backup hygiene)     │
│    • `UNTRUSTED_DATA_BOUNDARY` prompt-injection framing & escaping      │
│    • Epistemic promotion firewall (`EpistemicViolationError`)           │
│    • Scoped MCP credentials, audit log, approval hash/expiry checks     │
│    • Safe backup/restore (`vidurai/core/backup.py`, TarSlip/SHA-256)    │
├─────────────────────────────────────────────────────────────────────────┤
│ 7. LOCAL STORAGE (`$VIDURAI_HOME/memory.db`, schema v15)                │
│    • SQLite WAL + FTS5 (`memories`, `memories_fts`, `audience_gists`)   │
│    • `projects`, `project_aliases`, `project_current_states`            │
│    • `memory_contradictions`, `memory_state_history`, `event_receipts`  │
│    • `governed_tasks`, `handoff_capsules`, `agent_sessions`             │
│    • `forgetting_ledger.jsonl` (append-only lifecycle audit log)        │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## Core Architectural Invariants

### 1. Authority & Epistemic Boundaries (`AI-00` + `V-CORE-01`)
- Vidurai separates **Evidence**, **Interpretation**, **Counsel**, and **Human Decision**.
- `ai_inferred` or unconfirmed agent proposals **cannot** overwrite or supersede `observed` or `user_confirmed` records (`EpistemicViolationError` enforced in the storage layer).
- Drag findings (`DRAG-01–03`) are strictly `advisory_only=True`.
- Core domain services (`orchestration.py`, `workflow.py`, `mcp-gateway`) use `assert_core_preflight()` (local `VIDURAI_HOME`, WAL, schema v15) and **never** require external agent CLIs; runner discovery (`assert_runner_preflight()`) lives exclusively at the external runner adapter boundary.

### 2. Security & Trust Framing (`V-SEC-01`)
- **`PIISanitizer`** (`vidurai/core/ingestion/sanitizer.py`) covers OpenAI, Anthropic, AWS, GitHub, Google/Gemini, Slack, Stripe keys, JWT/Bearer tokens, PEM/SSH private keys, credential-bearing URLs, and high-entropy key-value secrets. Inputs `>100 KB` are scanned in overlapping chunks (zero silent bypass).
- Sanitization runs at **ingestion**, **context egress**, **outbound local LLM prompts**, and **cold archive serialization**.
- All retrieved context delivered to AI clients carries explicit `trust_boundary="untrusted_historical_data"` metadata and escaped boundary delimiters so stored evidence cannot break out of framing.
- Default backups (`vidurai backup`) exclude `mcp_credentials.json`, `*token*`, `*secret*`, `*credential*`, `*.key`, and `*.pem`.

### 3. Single Canonical Context Compiler (`V-CORE-01`)
- `CapsuleService`, MCP `get_project_context`, and CLI `vidurai context` / `get-context-json` all delegate retrieval, ranking, contradiction surfacing, and budgeting to `ContextCompiler`.
- Hard scope (`project_uuid`, optional `branch`) and `superseded_by IS NULL` filters run **before** ranking weights.
- Missing optional embeddings (`vector_brain`) automatically re-normalize weights across lexical (`L`), task (`T`), decision/epistemic (`D`), and recency/evidence (`E`) with zero warnings.
- Identical DB state + query + scope + budget produces deterministic ordering and identical `content_hash`.

### 4. Local-Only Optional Intelligence (`V-AI-01`)
- `LocalInferenceConfig` enforces `allow_cloud_fallback=False` and validates strict loopback bindings before every request (preventing spoofed hosts like `127.0.0.1.evil.com`).
- `InferenceScheduler` enforces `max_concurrency=1`, bounded queue depth (`QUEUE_FULL`), and host RAM/swap circuit breaking (including macOS dynamic swap calibration: `swap_percent > max_swap_percent AND swap_used_gb >= min_swap_used_gb`).
- `IntelligenceRuntime` validates every cited `source_id` against `CompiledContext`, strips ungrounded citations, and falls back deterministically when the local LLM is stopped, slow, or paused under pressure.
- Legacy RL/Q-learning modules (`rl_agent_v2.py`, `rl/dreamer.py`) are quarantined outside the default lifecycle path.

### 5. Reversible Archival & Hard Deletion Propagation (`V-VISM-01`)
- `VismritiLifecycleEngine` defaults to `dry_run=True` and protects pinned memories, `user_confirmed` decisions, and unresolved contradictions/blockers before any compaction.
- `PortableArchiver` stores sanitized `.jsonl.gz` bundles under `$VIDURAI_HOME/archive/YYYY/MM/` with SHA-256 verification on restore.
- Explicit deletion (`delete_memory` / `delete_project_memories`) atomically removes rows from `memories`, `memories_fts`, and `audience_gists` **and** purges matching records from local cold archives so deleted content can never resurrect.

---

## Primary Data Directory Layout

```text
~/.vidurai/
├── memory.db                # SQLite WAL hot store (schema v15 + FTS5)
├── forgetting_ledger.jsonl  # Append-only lifecycle audit log
├── mcp_credentials.json     # Scoped MCP tokens (excluded from default backups)
├── archive/YYYY/MM/         # Portable Vismriti 3.0 .jsonl.gz cold bundles
└── backups/                 # WAL-safe SHA-256 .tar.gz snapshots
```

---

## Component Maturity Table

| Subsystem | Path | Status |
| :--- | :--- | :--- |
| Core SDK & Storage v15 | `vidurai/storage/`, `vidurai/core/` | Beta (`3.0.0b1`) |
| Context Compiler & Eval Harness | `vidurai/daemon/capsules/compiler.py`, `vidurai/eval/` | Beta (`3.0.0b1`) |
| Project Intelligence (ADRs & Brief) | `vidurai/daemon/project_intelligence/` | Beta (`3.0.0b1`) |
| Local AI Runtime & Scheduler | `vidurai/core/providers/`, `vidurai/core/intelligence/runtime.py` | Beta (`3.0.0b1`) |
| Vismriti 3.0 Lifecycle & Archive | `vidurai/core/vismriti_lifecycle.py`, `vidurai/core/archival/portable_archive.py` | Beta (`3.0.0b1`) |
| Safe Backup & Restore | `vidurai/core/backup.py` | Beta (`3.0.0b1`) |
| Stdio MCP Gateway (31 tools) | `vidurai/daemon/mcp/gateway.py` | Beta (`3.0.0b1`) |
| Human Control & v3 RO Inspector | `vidurai/human_control_server.py` | Beta (`3.0.0b1`) |
| Legacy HTTP MCP Server | `vidurai/mcp_server.py` | Deprecated |
| Proxy / Browser Extension | `vidurai-proxy/`, `vidurai-browser-extension/` | Frozen / Experimental |
