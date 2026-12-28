---
sidebar_position: 10
---

# Frequently Asked Questions

## Does Vidurai send my code or memories to the cloud?
No. All storage (`~/.vidurai/memory.db`), FTS5 search, cold archives, and backups stay local on your machine. Optional AI enrichment enforces strict `LOCAL_ONLY` loopback validation (`allow_cloud_fallback=False`) with zero silent cloud fallback.

## Do I need an LLM server or optional extras installed?
No. Core Vidurai `v3.0.0-beta.1` runs on Python 3.12 with core dependencies only. `vidurai init`, `doctor`, `decide`, `resume`, `hygiene`, `restore`, `backup`, and `mcp-gateway` all operate deterministically without any LLM server or optional extras (`[ai]`, `[local-embeddings]`, `[archival]`, `[ingestion]`).

## Are Vidurai's benchmark numbers from real LLM conversations?
No. The verified benchmarks in `docs/BENCHMARKS.md` (`91.3%` noise reduction, `100%` confirmed decision survival, `15.1% → 88.9%` retrieval precision, `12.76 ms` p95 latency, `0` leaks) come from Vidurai's offline reproducible synthetic fixture suite (`python -m vidurai.eval.benchmark` and `python -m vidurai.eval.vismriti_benchmark`). They verify retrieval, compaction, governance, and latency—not live-LLM downstream answer quality.

## Can an AI agent silently overwrite my confirmed decisions?
No. The storage layer enforces an epistemic promotion firewall (`EpistemicViolationError`): `ai_inferred` or unconfirmed records cannot overwrite or supersede `observed` or `user_confirmed` facts.

## What happens when I delete a memory?
Explicit deletion removes the record atomically from `memories`, `memories_fts`, and `audience_gists`, **and** purges matching records from local cold archives so deleted content cannot resurrect via `vidurai restore`.

## Are secrets protected in context and backups?
Yes. `PIISanitizer` redacts OpenAI, Anthropic, AWS, GitHub, Google/Gemini, Slack, Stripe keys, JWT/Bearer tokens, PEM/SSH keys, credentialed URLs, and high-entropy secrets across ingestion, egress, outbound LLM prompts, and cold archives (including chunked scanning for payloads `>100 KB`). `vidurai backup` excludes `mcp_credentials.json`, `*token*`, `*secret*`, `*credential*`, `*.key`, and `*.pem` by default.

## What is the status of `vidurai-proxy` and `vidurai-browser-extension`?
Both are currently **frozen / experimental prototypes** outside the `v3.0.0-beta.1` core release.

## Should I use `vidurai server` or `vidurai mcp-gateway`?
Use `vidurai mcp-gateway` (the canonical 31-tool stdio MCP gateway). The legacy HTTP server (`vidurai/mcp_server.py`) is deprecated.
