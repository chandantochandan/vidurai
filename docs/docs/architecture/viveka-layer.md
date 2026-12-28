---
sidebar_position: 4
---

# Viveka & Epistemic Governance Layer

Vidurai's governance layer enforces strict authority and epistemic boundaries across storage, compilation, and agent surfaces (`AI-00` + `V-SEC-01` + `V-CORE-01`):

- **Separation of Concerns:** Evidence, Interpretation, Counsel, and Human Decision are kept strictly distinct.
- **Epistemic Promotion Firewall:** Enforced inside the storage layer (`EpistemicViolationError`). An `ai_inferred` or unconfirmed memory **cannot** supersede or overwrite an `observed` or `user_confirmed` record without explicit human confirmation.
- **Advisory Drag Findings:** `DRAG-01–03` findings are always labeled `advisory_only=True`.
- **Untrusted-Data Framing:** Every context capsule and `ProjectBrief` carries `trust_boundary="untrusted_historical_data"` with escaped framing delimiters so stored evidence cannot override system instructions.
- **Strict Local-Only AI Routing:** Optional local inference validates loopback bindings before every request and fails cleanly with deterministic fallback rather than falling back to cloud services.
