---
sidebar_position: 3
title: Context & Governance
---

# Context & Governance

Vidurai separates **evidence**, **interpretation**, **counsel**, and **human decision** across storage, compilation, and agent surfaces:

- **Epistemic Promotion Firewall:** Enforced inside the SQLite storage layer (`EpistemicViolationError`). An `ai_inferred` or unconfirmed memory cannot overwrite or supersede an `observed` or `user_confirmed` record without explicit human confirmation.
- **Advisory Drag Findings:** `DRAG-01–03` findings are strictly `advisory_only=True`.
- **Untrusted-Data Framing:** Every compiled context capsule and `ProjectBrief` carries `trust_boundary="untrusted_historical_data"` with escaped boundary delimiters so stored evidence cannot override system instructions.
- **Unified Secret Redaction:** `PIISanitizer` runs on ingress, egress, outbound local LLM prompts, and cold archives (including chunked scanning for payloads `>100 KB`).
- **Strict Local-Only Routing:** When `allow_cloud_fallback=False`, non-loopback and spoofed loopback URLs are rejected loudly before any HTTP call.

:::info Privacy Boundary
Local-first storage does not mean every connected AI client processes data locally. External provider handling depends on your configured client and integrations.
:::
