---
sidebar_position: 6
---

# Configuration

Vidurai v3.0.0-beta.1 is configured via local environment variables and per-project policies—no cloud credentials or SaaS accounts are required.

## Core Storage Location

| Environment Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VIDURAI_HOME` | `~/.vidurai` | Canonical directory for `memory.db`, `forgetting_ledger.jsonl`, `mcp_credentials.json`, `archive/`, and `backups/`. |

## Optional Local AI Runtime (`V-AI-01`)

Core Vidurai operates 100% deterministically without an LLM. To optionally enrich briefs via an OpenAI-compatible local server (e.g., LM Studio or llama.cpp):

| Environment Variable | Default | Purpose |
| :--- | :--- | :--- |
| `VIDURAI_LLM_ENABLED` | `true` | Enable/disable local AI dispatch checks |
| `VIDURAI_LLM_BASE_URL` | `http://127.0.0.1:1234/v1` | Must pass strict loopback validation when `allow_cloud_fallback=False` |
| `VIDURAI_LLM_MODEL` | `auto` | Auto-discovers first model from `/v1/models`, or honors explicit model ID |
| `VIDURAI_LLM_MAX_MEMORY_PERCENT` | `85.0` | Host RAM circuit breaker threshold |
| `VIDURAI_LLM_MAX_SWAP_PERCENT` | `75.0` | Host swap percentage threshold |
| `VIDURAI_LLM_MIN_SWAP_USED_GB` | `4.0` | macOS dynamic swap calibration: swap trips breaker only when `% > limit` **and** `used GB >= min_swap_used_gb` |

Inspect live status and circuit-breaker state with:

```bash
vidurai ai-status
```

## Routing & Security Defaults (`V-SEC-01`)

- **`allow_cloud_fallback=False`** (`LOCAL_ONLY` policy): Non-loopback URLs and spoofed loopback hostnames (e.g., `http://127.0.0.1.evil.com`) are rejected loudly before any HTTP request.
- **`PIISanitizer`:** Active automatically at ingestion, context egress, outbound local LLM prompts, and cold archive serialization—including chunked scanning for payloads `>100 KB`.
- **Backup safety:** `vidurai backup` excludes `mcp_credentials.json`, `*token*`, `*secret*`, `*credential*`, `*.key`, and `*.pem` unless `--include-credentials` is explicitly passed.

## ContextCompiler Budget Tiers (`V-CORE-01`)

| Budget Tier | Ceiling | Usage |
| :--- | ---: | :--- |
| `small` | 1,000 est. tokens | Tight local windows (`--budget small`) |
| `medium` (default) | 2,500 est. tokens | Standard agent sessions (`--budget medium`) |
| `large` | 6,000 est. tokens | Deep architectural reviews (`--budget large`) |

## Vismriti 3.0 Lifecycle Policy Defaults (`V-VISM-01`)

- `dry_run=True` by default (`vidurai hygiene` previews without mutating `memory.db`; pass `--apply` to execute).
- `protect_confirmed_decisions=True`, `protect_pinned=True`, and `protect_unresolved_contradictions=True`.
- `archive_age_days=30` (override via `vidurai hygiene --archive-age-days N`).
