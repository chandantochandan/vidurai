---
sidebar_position: 2
---

# LlamaIndex Integration (Optional `[ai]` Extra / Legacy SDK)

> **Note:** In Vidurai `v3.0.0-beta.1`, the **canonical agent integration path** is the 31-tool stdio MCP gateway (`vidurai mcp-gateway`). LlamaIndex packages live under the **optional `[ai]` extra**, not core dependencies.

To install optional packages:

```bash
pip install "vidurai[ai]"
```

For new integrations, prefer:
1. **`vidurai mcp-gateway`** (31-tool stdio MCP server with scoped credentials and audit logging)
2. **CLI JSON piping:** `vidurai resume --json` or `vidurai get-context-json --budget medium`
3. **Read-only loopback inspector:** `GET /api/v3/project-brief?project_path=...&budget=medium` on `127.0.0.1:7788`
