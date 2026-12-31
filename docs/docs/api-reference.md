---
sidebar_position: 9
title: CLI & MCP Reference
---

# CLI & MCP Reference

## CLI Commands (`v3.0.0-beta.1`)

### Onboarding, Diagnostics & Backup
| Command | Purpose |
| :--- | :--- |
| `vidurai init [--path .] [--json]` | Initialize `$VIDURAI_HOME`, schema v15, and project registration |
| `vidurai doctor [--path .] [--json]` | Read-only check of Python 3.12, WAL/v15, FTS5, sanitizer, local AI, and extras |
| `vidurai backup [--output PATH] [--include-credentials] [--json]` | WAL-safe SHA-256 snapshot (credentials excluded by default) |
| `vidurai backup-restore <archive> [--target-home PATH] [--force] [--json]` | Verify TarSlip safety, SHA-256, integrity, and schema v15 before restore |

### Project Intelligence & Context
| Command | Purpose |
| :--- | :--- |
| `vidurai resume [--path .] [--branch NAME] [--budget small\|medium\|large] [--ai] [--json]` | Compile unified `ProjectBrief` (deterministic by default) |
| `vidurai decide "<stmt>" --rationale "<why>" [--rejected "a,b"] [--scope S] [--reconsider R] [--supersedes ID] [--confirmed]` | Record structured ADR decision |
| `vidurai decisions [--path .] [--all] [--scope S]` | List active (or `--all`) project decisions |
| `vidurai context [--budget small\|medium\|large]` | Render compiled context |
| `vidurai get-context-json [--budget small\|medium\|large]` | Emit compiled context JSON |
| `vidurai ai-status` | Show local AI reachability and RAM/swap circuit breaker |

### Lifecycle & Archival
| Command | Purpose |
| :--- | :--- |
| `vidurai hygiene [--path .] [--apply] [--archive-age-days N] [--json]` | Preview (default) or apply consolidation and `.jsonl.gz` archival |
| `vidurai restore <archive_id> [--path .]` | Verify SHA-256 and restore an archive bundle |
| `vidurai forgetting-log` | Inspect append-only lifecycle audit log |
| `vidurai pin / unpin / pins` | Protect memories from compaction |

### MCP Gateway (31 Tools over Stdio)
| Command | Purpose |
| :--- | :--- |
| `vidurai mcp-gateway` | Start the canonical 31-tool stdio MCP gateway |
| `vidurai mcp-grant` / `vidurai mcp-revoke` | Manage scoped MCP client credentials |

Key tools: `get_project_context`, `get_project_brief`, `list_project_decisions`, `record_project_decision`, and `get_memory_hygiene_report`.

> Legacy HTTP `vidurai/mcp_server.py` (`vidurai server`, port 8765) is deprecated.

## Read-Only Loopback Inspector (`127.0.0.1:7788`)

- `GET /api/v3/project-brief?project_path=...&budget=medium`
- `GET /api/v3/memory-hygiene?project_path=...`

## Benchmarks

```bash
python -m vidurai.eval.benchmark
python -m vidurai.eval.vismriti_benchmark
```
