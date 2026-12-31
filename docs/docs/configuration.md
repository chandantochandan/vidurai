---
sidebar_position: 6
title: Configuration
---

# Configuration

Vidurai is configured via local environment variables—no cloud credentials required.

## Storage Location

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VIDURAI_HOME` | `~/.vidurai` | Data directory for `memory.db`, `forgetting_ledger.jsonl`, `mcp_credentials.json`, `archive/`, and `backups/`. |

## Optional Local AI Runtime

Core Vidurai runs deterministically without an LLM. To optionally enrich briefs via an OpenAI-compatible local server:

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VIDURAI_LLM_ENABLED` | `true` | Enable/disable local AI dispatch checks |
| `VIDURAI_LLM_BASE_URL` | `http://127.0.0.1:1234/v1` | Must pass strict loopback validation |
| `VIDURAI_LLM_MODEL` | `auto` | Auto-discovers from `/v1/models` or honors explicit ID |
| `VIDURAI_LLM_MAX_MEMORY_PERCENT` | `85.0` | Host RAM circuit-breaker threshold |
| `VIDURAI_LLM_MAX_SWAP_PERCENT` | `75.0` | Host swap percentage threshold |
| `VIDURAI_LLM_MIN_SWAP_USED_GB` | `4.0` | macOS swap calibration (`% > limit` and `used GB >= min`) |

Check live status with `vidurai ai-status`.

## Security & Budget Defaults

- **Routing:** `allow_cloud_fallback=False` (`LOCAL_ONLY`). Non-loopback or spoofed loopback hosts are rejected before HTTP dispatch.
- **Redaction:** `PIISanitizer` runs automatically on ingress, egress, outbound prompts, and cold archives (including chunked scanning for `>100 KB` payloads).
- **Backups:** `vidurai backup` excludes `mcp_credentials.json`, `*token*`, `*secret*`, `*credential*`, `*.key`, and `*.pem` by default.
- **Token Budgets:** `small` (`1,000`), `medium` (`2,500`, default), `large` (`6,000`).
- **Lifecycle Policy:** `dry_run=True` default, `archive_age_days=30`, pinned and `user_confirmed` decisions protected.
