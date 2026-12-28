---
sidebar_position: 3
---

# RL / Q-Learning Modules (Quarantined)

> **Status in `v3.0.0-beta.1`:** Legacy RL / Q-learning modules (`vidurai/core/rl_agent_v2.py` and `vidurai/core/rl/dreamer.py`) are **quarantined outside the default lifecycle path**.

Vidurai v3.0.0-beta.1 uses **deterministic, explainable, auditable policies** instead of autonomous RL pruning:
- **`ContextCompiler` (`V-CORE-01`):** Hard scope and supersession filters followed by deterministic hybrid scoring (`L + S(opt) + T + D + E`).
- **`VismritiLifecycleEngine` (`V-VISM-01`):** Explicit `VismritiPolicy` thresholds, hard immunity for pinned and confirmed decisions, reversible `.jsonl.gz` archival, and append-only `forgetting_ledger.jsonl` audit records.

This ensures identical database state and queries always produce reproducible results and zero silent loss of critical project decisions.
