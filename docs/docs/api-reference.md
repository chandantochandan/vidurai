---
sidebar_position: 9
---

# CLI, MCP & Local Inspector Reference

## Canonical CLI Commands (`v3.0.0-beta.1`)

### Onboarding, Diagnostics & Backup
| Command | Purpose |
| :--- | :--- |
| `vidurai init [--path .] [--json]` | Idempotently initializes `$VIDURAI_HOME`, schema v15, and canonical project registration |
| `vidurai doctor [--path .] [--json]` | Read-only check of Python 3.12, WAL/schema v15, FTS5, `PIISanitizer`, local AI, and optional extras |
| `vidurai backup [--output PATH] [--include-credentials] [--json]` | WAL-safe SHA-256 checksummed `.tar.gz` snapshot (excludes credentials by default) |
| `vidurai backup-restore <archive_path> [--target-home PATH] [--force] [--json]` | Verifies TarSlip path safety, SHA-256, `PRAGMA integrity_check`, and schema v15 before restore |

### Project Intelligence & Decisions
| Command | Purpose |
| :--- | :--- |
| `vidurai resume [--path .] [--branch NAME] [--budget small\|medium\|large] [--ai] [--json]` | Generates a unified `ProjectBrief` (deterministic by default) |
| `vidurai decide "<statement>" --rationale "<why>" [--rejected "a,b"] [--scope S] [--reconsider R] [--supersedes ID] [--confirmed]` | Records a structured ADR decision on schema v15 |
| `vidurai decisions [--path .] [--all] [--scope S]` | Lists active (or `--all` including superseded) decisions |

### Context & Optional Local AI
| Command | Purpose |
| :--- | :--- |
| `vidurai context [--budget small\|medium\|large]` | Renders compiled context via canonical `ContextCompiler` |
| `vidurai get-context-json [--budget small\|medium\|large]` | Emits machine-readable JSON compiled context |
| `vidurai ai-status` | Shows local AI reachability, discovered models, host RAM/swap, and circuit-breaker state |

### Vismriti 3.0 Lifecycle & Archival
| Command | Purpose |
| :--- | :--- |
| `vidurai hygiene [--path .] [--apply] [--archive-age-days N] [--json]` | Previews (default) or executes policy-driven consolidation & reversible `.jsonl.gz` archival |
| `vidurai restore <archive_id> [--path .]` | Verifies SHA-256 and restores an archived bundle back into SQLite + FTS5 |
| `vidurai forgetting-log` | Displays append-only lifecycle audit records |
| `vidurai pin / unpin / pins` | Manage pinned memories protected from compaction |

### MCP Gateway (31 Tools over Stdio)
| Command | Purpose |
| :--- | :--- |
| `vidurai mcp-gateway` | Runs the canonical 31-tool permissioned stdio MCP gateway |
| `vidurai mcp-grant` / `vidurai mcp-revoke` | Manage scoped MCP client credentials |

Key v3.0 MCP tools include:
- `get_project_context` — canonical `ContextCompiler` output with `UNTRUSTED_DATA_BOUNDARY` framing
- `get_project_brief` — unified `ProjectBrief` (`READ_ONLY`, audited)
- `list_project_decisions` — active/superseded ADR history (`READ_ONLY`, audited)
- `record_project_decision` — governed ADR creation enforcing epistemic firewall (`MEMORY_MUTATION`, audited)
- `get_memory_hygiene_report` — strictly read-only dry-run Vismriti 3.0 report (`READ_ONLY`, audited)

> **Deprecated:** Legacy HTTP `vidurai/mcp_server.py` (`vidurai server`, port 8765) is deprecated in favor of `vidurai mcp-gateway`.

## Read-Only Loopback Inspector (`127.0.0.1:7788`)

`vidurai/human_control_server.py` exposes two strictly read-only v3 endpoints (no CORS middleware, session-guarded mutations unchanged):
- `GET /api/v3/project-brief?project_path=...&budget=medium` — deterministic sanitized `ProjectBrief.to_dict()`
- `GET /api/v3/memory-hygiene?project_path=...` — dry-run `VismritiLifecycleEngine.evaluate_project(..., dry_run=True)` summary

## Reproducible Benchmarks

```bash
python -m vidurai.eval.benchmark          # V-CORE-01 3-way ContextCompiler eval
python -m vidurai.eval.vismriti_benchmark # V-VISM-01 high-volume compaction eval
```
