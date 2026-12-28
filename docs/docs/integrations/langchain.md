---
sidebar_position: 1
---

# LangChain Integration (Optional `[ai]` Extra / Legacy SDK)

> **Note:** In Vidurai `v3.0.0-beta.1`, the **canonical agent integration path** is the 31-tool stdio MCP gateway (`vidurai mcp-gateway`). LangChain integration is an **optional `[ai]` extra / legacy SDK integration**, not a core requirement.

To install optional LangChain dependencies:

```bash
pip install "vidurai[ai]"
```

The legacy retriever bridge lives under `vidurai/integrations/langchain.py` and is not required for `vidurai init`, `doctor`, `decide`, `resume`, `hygiene`, `restore`, `backup`, or `mcp-gateway`.

For new MCP-compatible coding agents and workflows, configure `vidurai mcp-gateway` (see [Quick Start](../quickstart.md)) or consume deterministic compiled context via `vidurai get-context-json --budget medium`.
