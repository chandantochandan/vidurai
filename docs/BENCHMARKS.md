# Vidurai v3.0.0-beta.1 Benchmarks

All benchmarks run locally, offline, and deterministically against **SQLite WAL schema v15** without requiring optional extras or a live LLM server.

---

## 1. Canonical Context Compiler — 3-Way Evaluation (`V-CORE-01`)

**Command:**
```bash
python -m vidurai.eval.benchmark
```

**Scope:** 12 deterministic multi-session developer scenarios covering architecture decisions, rejected alternatives, pinned constraints, superseded facts, unresolved contradictions, noisy recurring terminal logs, cross-project isolation traps, and secret redaction traps.

**Conditions:**
- `A_no_memory`: Query only (0 context items).
- `B_raw_context`: Unfiltered recent memories / naive dump.
- `C_compiler_small`: `ContextCompiler(budget="small")` (1,000-token ceiling).
- `C_compiler_medium`: `ContextCompiler(budget="medium")` (2,500-token ceiling).

### Verified Results

| Condition | Recall | Precision | Critical Decision Recall | Stale Injection | Contradiction Surfacing | Avg Tokens | Token Reduction vs B | Mean Latency | P95 Latency | Leaks |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `A_no_memory` | 0.0% | 0.0% | 0.0% | 0.0% | 0.0% | 0.0 | 100.0% | 0.00 ms | 0.00 ms | 0 |
| `B_raw_context` | 100.0% | 5.9% | 100.0% | 100.0% | 0.0% | 997.5 | 0.0% | 0.24 ms | 0.27 ms | 0 |
| `C_compiler_small` | **100.0%** | **83.8%** | **100.0%** | **0.0%** | **100.0%** | **107.0** | **89.3%** | 1.57 ms | **2.16 ms** | **0** |
| `C_compiler_medium` | **100.0%** | **83.8%** | **100.0%** | **0.0%** | **100.0%** | **107.0** | **89.3%** | 1.63 ms | **2.65 ms** | **0** |

---

## 2. Vismriti 3.0 High-Volume Compaction & Budget Tiers (`V-VISM-01`)

**Command:**
```bash
python -m vidurai.eval.vismriti_benchmark
```

**Scope:** High-volume synthetic project dataset (**265 active memories**) including 8 pinned / `user_confirmed` architectural decisions (2 superseded older decisions), 3 unresolved contradictions, 4 active unresolved blockers, 200+ repetitive noisy build/test/file-watch logs and stale resolved debugging steps, plus cross-project contamination and embedded secret traps.

### Verified Compaction Results (Before vs. After `--apply`)

| Metric | Value |
| :--- | ---: |
| Active memories before compaction | `265` |
| Active memories after compaction | `23` |
| Noise reduction | **91.3%** |
| Protected confirmed decision survival rate | **100.0%** |
| Unresolved contradiction & blocker survival rate | **100.0%** |
| `ContextCompiler` retrieval recall (before → after) | **100.0% → 100.0%** |
| `ContextCompiler` retrieval precision (before → after) | **15.1% → 88.9%** |
| Archive → restore fidelity (SHA-256 verified) | **100.0%** |
| Post-delete resurrection count | **0** |
| Cross-project & secret leakage count | **0** |

### High-Volume Budget Tier Differentiation (Pre-Compaction, 265 Memories)

| Budget Tier | Ceiling | Estimated Tokens | Confirmed Decision Survival |
| :--- | ---: | ---: | ---: |
| `small` | 1,000 | `946` | **100.0%** |
| `medium` | 2,500 | `2,428` | **100.0%** |
| `large` | 6,000 | `3,676` | **100.0%** |

- **P95 compilation latency:** `12.76 ms` (gate: `< 500 ms`).

---

## Methodology & Honest Caveats

- All numbers above are measured on **synthetic deterministic developer fixtures** running locally on macOS / Python 3.12 against SQLite WAL schema v15.
- Token counts use Vidurai's fast deterministic estimator (no `tiktoken` or external LLM API dependency).
- These benchmarks measure **retrieval accuracy, precision, governance invariants, compaction fidelity, and latency**—they do **not** claim live-LLM downstream answer-quality improvements (which will be evaluated separately once real local/user-opted LLM evaluations run).
