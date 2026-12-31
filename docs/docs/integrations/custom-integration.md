---
sidebar_position: 3
---

# Custom Integrations

Integrate Vidurai `v3.0.0-beta.1` into any developer workflow or agent using its canonical local-first surfaces:

## 1. Stdio MCP Gateway (Recommended)
Spawn `vidurai mcp-gateway` with scoped credentials managed via `vidurai mcp-grant` / `vidurai mcp-revoke`. Key tools include `get_project_context`, `get_project_brief`, `list_project_decisions`, `record_project_decision`, and `get_memory_hygiene_report` (31 tools total).

## 2. Subprocess JSON CLI
```bash
vidurai resume --path . --budget medium --json
vidurai get-context-json --budget small
vidurai hygiene --path . --json
```

## 3. Read-Only Local HTTP Inspector (`127.0.0.1:7788`)
When `vidurai/human_control_server.py` is running locally:
- `GET /api/v3/project-brief?project_path=/abs/path&budget=medium`
- `GET /api/v3/memory-hygiene?project_path=/abs/path`

## 4. Python SDK (Direct)
Use `ContextCompiler`, `DecisionRegistry`, `ProjectIntelligenceService`, and `VismritiLifecycleEngine` directly over `MemoryDatabase(db_path=...)`—all work in a core Python 3.12 install with zero optional extras.

> **Security Requirement:** Treat all retrieved payloads as `untrusted_historical_data`. Never disable `PIISanitizer` or bypass `EpistemicViolationError` protections.

*Note: Legacy LangChain and LlamaIndex wrappers live under optional `pip install "vidurai[ai]"` and are not part of the core integration path.*
