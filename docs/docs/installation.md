---
sidebar_position: 2
---

# Installation

Vidurai `v3.0.0-beta.1` (`3.0.0b1`) requires **Python 3.12** (`>=3.12,<3.13`) and works with **zero optional extras**.

## Recommended Install (`pipx`)

```bash
pipx install vidurai
vidurai --version
```

## Standard `pip` or Source Install

```bash
# From PyPI
pip install vidurai

# Or editable install from source
git clone https://github.com/chandantochandan/vidurai.git
cd vidurai
pip install -e .
```

## Optional Extras

Install optional extras only if you need them:

| Extra | Command | Purpose |
| :--- | :--- | :--- |
| `local-embeddings` | `pip install "vidurai[local-embeddings]"` | Optional `sentence-transformers` + `sqlite-vec` semantic boost for `ContextCompiler` |
| `archival` | `pip install "vidurai[archival]"` | Optional Parquet / DuckDB archival dependencies |
| `ingestion` | `pip install "vidurai[ingestion]"` | Optional `ijson` streaming ingestion parser |
| `ai` | `pip install "vidurai[ai]"` | Optional cloud SDK / tokenizer packages (not used in default `LOCAL_ONLY` mode) |

## Verify Installation

```bash
vidurai init --path .
vidurai doctor --path .
```

`vidurai doctor` checks Python 3.12, `$VIDURAI_HOME`, core preflight (SQLite WAL + schema v15), FTS5 health, `PIISanitizer`, optional local AI runtime reachability + RAM/swap breaker, and installed extras. It exits `0` when all core checks pass—even if no local LLM server is running.
