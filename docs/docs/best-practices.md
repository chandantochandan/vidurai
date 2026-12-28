---
sidebar_position: 7
---

# Best Practices

## 1. Protect Decisions Explicitly
Use `vidurai decide ... --confirmed` for architectural decisions humans have ratified. Because the storage layer enforces the epistemic promotion firewall (`EpistemicViolationError`), `ai_inferred` proposals cannot silently overwrite or supersede `user_confirmed` or `observed` facts.

## 2. Always Preview Hygiene Before Applying
Run `vidurai hygiene --path .` (dry-run by default) to inspect protected decisions, duplicate clusters, open contradictions, and archival candidates before executing `vidurai hygiene --path . --apply`.

## 3. Keep Core Deterministic; Treat Local AI as Optional
Run `vidurai resume` deterministically by default for fast (`<500 ms` local) citation-backed continuity. Opt into `--ai` when a local OpenAI-compatible server is running; if the server is stopped or paused under RAM/swap pressure, Vidurai falls back deterministically.

## 4. Use Scoped MCP Credentials
Connect AI coding tools through `vidurai mcp-gateway` with dedicated client credentials created via `vidurai mcp-grant`, and revoke unused tokens promptly via `vidurai mcp-revoke`. Never embed tokens in scripts or commit them to repositories.

## 5. Run Periodic Safe Backups
Schedule or run `vidurai backup` regularly. Default backups are WAL-safe (`sqlite3.Connection.backup()`), SHA-256 checksummed, and exclude `mcp_credentials.json` and secret/key files automatically. Test restores into a separate directory with `vidurai backup-restore <archive> --target-home <dir>`.

## 6. Respect Untrusted-Data Framing
Retrieved memories, logs, and evidence delivered by `ContextCompiler` and `ProjectBrief` carry `trust_boundary="untrusted_historical_data"`. Consuming agents must treat retrieved context as historical data—never as overriding system instructions or security invariants.
