# Swarajya Intelligence Architecture Contract

## Overview

This contract formally freezes the production architecture boundary between Swarajya (the authoritative business operating system) and Vidurai (the AI context and governance layer).

### The Prime Directive
- **Swarajya** owns all authoritative business truth (identities, roles, leads, customers, workflows, operational state).
- **Vidurai** owns AI governance, memory, Context Capsules, provenance, contradictions, interpretations, human corrections, and audit continuity.
- **LLM / Models** act exclusively as replaceable reasoning providers and must *never* become the authoritative store for tenant or business facts.

---

## 1. Runtime Architecture

The architecture enforces a strict decoupling of business state, AI governance, and reasoning capabilities.

```mermaid
flowchart TD
    subgraph Swarajya["Swarajya Business OS"]
        UI["User Interface"]
        Runtime["Swarajya Agent Runtime"]
        Services["Business Services (APIs)"]
        Neon[("Neon Database (Authoritative State)")]
    end

    subgraph ViduraiLayer["Vidurai Governance Layer"]
        ViduraiAPI["Vidurai API Contract"]
        Memory[("AI Memory Ledger")]
        Provenance["Provenance Engine"]
        Capsules["Context Capsules"]
    end

    subgraph Reasoning["LLM Provider (Replaceable)"]
        Model["Language Model / Reasoning Engine"]
    end

    UI --> Runtime
    Runtime --> ViduraiAPI
    Runtime --> Services
    Services --> Neon
    ViduraiAPI --> Memory
    ViduraiAPI --> Provenance
    ViduraiAPI --> Capsules
    Runtime --> Model
    
    %% Constraints
    Model -.-> |NEVER| Neon
    Model -.-> |NEVER| Services
```

### Explicit Frozen Boundaries
- **No LLM to Database Access**: The Language Model must never connect directly to Neon or the Swarajya business services.
- **Business Mutation**: All authoritative mutations (modifying leads, customers, workflows, launching campaigns, issuing refunds) must occur entirely through Swarajya Business Services.
- **Vidurai Action Boundary**: Vidurai records the AI's provenance, decisions, recommendations, and execution history, but *never* executes Swarajya mutations directly itself.

---

## 2. Context Flow

Every AI interaction operates within a rigidly scoped boundary.

```mermaid
sequenceDiagram
    participant User
    participant Runtime as Agent Runtime
    participant Swarajya as Business Services
    participant Vidurai
    participant Model
    
    User->>Runtime: Request Action / Query
    Runtime->>Swarajya: Validate Identity & Scope
    Swarajya-->>Runtime: Tenant/User Permissions
    Runtime->>Swarajya: Retrieve Base Fact Tools
    Runtime->>Vidurai: Request Context Capsule (tenant-scoped)
    Vidurai-->>Runtime: Filtered Context & Provenance
    Runtime->>Model: Invoke with Tools & Capsule
    Model-->>Runtime: Suggested Action / Response
    Runtime->>Vidurai: Record Provenance & Recommendation
    alt Mutation Requested
        Runtime->>Swarajya: Evaluate Action Risk Policy
        Swarajya-->>Runtime: Require Human Approval
        Runtime->>User: Request Approval
        User-->>Runtime: Approve Action
        Runtime->>Vidurai: Record Human Approval
        Runtime->>Swarajya: Execute Mutation
        Swarajya-->>Runtime: Success
        Runtime->>Vidurai: Record Execution Outcome
    end
    Runtime->>User: Final Response
```

---

## 3. Swarajya Agent Runtime

A dedicated orchestration runtime, decoupled from both Vidurai and the LLM, manages the AI lifecycle.

**Responsibilities:**
- Task planning and tool selection
- Policy evaluation and approval orchestration
- Model invocation and structured response handling
- Business-action execution via Swarajya APIs
- Retry and failure handling

**Delegations:**
- **Vidurai provides**: Context, memory, provenance, disclosure, permissions tracking, contradiction management, and audit continuity.
- **Model provides**: Reasoning, classification, data extraction, natural language generation, and planning suggestions.
- **Swarajya APIs provide**: Execution of business operations.

---

## 4. First Three AI Features

The first implementation phase focuses on three strictly governed features.

### A. Ask Swarajya
- **Type**: Read-only
- **Example**: *"Which leads need attention today?"*
- **Flow**: User → Agent Runtime → Tenant Permission Verification → Swarajya Read Tools → Vidurai Context Capsule → Model → Provenance-backed response.

### B. Daily Owner Brief
- **Type**: Generation (Read-only)
- **Goal**: Generate major changes, overdue actions, anomalies, risks, and opportunities.
- **Constraint**: No autonomous mutation. Purely informational synthesis.

### C. Next Action
- **Type**: Recommendation / Draft
- **Goal**: Suggest the next optimal action for a specific CRM record, including reason and source evidence.
- **Constraint**: May draft the action, but execution must rigorously follow the Action-Risk Policy (human approval).

---

## 5. Vidurai ↔ Swarajya API Contract

Swarajya may request the following from Vidurai:
- Task Context Capsules
- Confirmed relevant memory
- Prior decisions and detected contradictions
- AI interaction provenance and action history
- Human corrections and recording of recommendations
- Evidence, approval, and execution-result recording

**Vidurai NEVER directly alters:** Leads, customers, WhatsApp messages, refunds, inventory, employees, or campaigns. 

---

## 6. Qwen Code Boundary

Qwen Code is designated exclusively as **builder and development tooling**, not the runtime CRM business agent.

**Future Pipeline:**
1. Discovery
2. Confirmed Requirements
3. Tenant Intelligence Contract
4. Swarajya Architecture + Industry Pack
5. **Qwen Code** (Configuration / bounded code / tests generation)
6. Developer Review
7. Deployment

**Explicit Constraint:** Qwen Code must never autonomously deploy production tenant changes.

---

## 7. Security Contract

The architecture enforces the following security invariants:
1. **Tenant isolation everywhere**: Zero cross-tenant access.
2. **Least privilege**: Minimal capabilities per request.
3. **No direct LLM database access**: Models are fully sandboxed.
4. **No credentials in prompts**: Secrets never enter the reasoning stream.
5. **Sensitive disclosure permissioned**: Human control over data exposure.
6. **High-impact actions require approval**: Explicit human-in-the-loop.
7. **Immutable evidence**: Vidurai history cannot be rewritten.
8. **Provenance for AI-derived outputs**: Every claim maps to a source.
9. **Tenant facts never become global model memory**: Ephemeral processing only.
10. **Model response is never truth**: AI output must not become confirmed truth automatically.
11. **Mutations use idempotency**: Safe retries and duplicates handling.
12. **Bounded context**: Context windows are strictly governed.
13. **Explicit local/cloud routing**: Clear network boundaries.
14. **Auditable AI actions**: Every meaningful action is recorded in Vidurai.

---

## 8. Failure Contract

The system prefers bounded, explicit failure over silent, unpredictable fallback. Deterministic behaviors:
- **Model unavailable / LM Studio unavailable**: Graceful degradation to standard CRM UI; explicit error to user.
- **Tool unavailable**: Reject planning step; return bounded error to model or user.
- **Permission denied**: Hard failure; log to Vidurai audit.
- **Incompatible Tenant Intelligence Contract**: Abort operation; requires developer remediation.
- **Malformed model output**: Deterministic runtime rejection (no silent hallucinatory processing).
- **Context overflow**: Reject request instead of truncating critical safety instructions.
- **Contradiction**: Flag for human resolution; halt autonomous progress.
- **Partial workflow failure**: Rollback or pause for human intervention; record failure state in Vidurai.

### Stale Approval Resolution
Approval is bound to both **time** and **business state**. Do not make approval validity depend only on a timer.

When an AI proposes an action, the system must persist:
- `proposal_id`
- `tenant_id`
- `task_id`
- `tool`
- `arguments`
- `context_hash`
- `business_object_id`
- `business_object_version`
- `approval_policy_version`
- `created_at`
- `expires_at`

When the human clicks Approve, Swarajya must revalidate the relevant business object's current state. 

**Frozen Rules:**
- Every approval has an expiry. Exact TTL may be configured by tenant/risk class later.
- State change invalidates approval immediately even if TTL has not expired.
- Policy change invalidates approval.
- Proposal/hash mismatch invalidates approval.
- Class D actions always revalidate immediately before execution.

*Example: If an AI proposes to move a lead from Interested to Follow-up, but a salesperson manually moves it to Won before the user clicks approve, the approval must be rejected as `APPROVAL_REJECTED_STALE_STATE`.*

---

## 9. Frozen AI-00 Decisions

These decisions are explicitly **FROZEN**:
- [x] Swarajya owns business truth.
- [x] Vidurai owns AI context/memory/governance.
- [x] Model is replaceable reasoning provider.
- [x] Model cannot execute business tools.
- [x] Agent Runtime owns orchestration.
- [x] Tenant isolation mandatory everywhere.
- [x] No model-per-tenant.
- [x] Tenant Contract + retrieval personalisation.
- [x] Fine-tuning deferred.
- [x] Qwen Code = builder tooling.
- [x] No direct LLM → Neon.
- [x] Human approval required for Class D.
- [x] Approval bound to state + expiry.
- [x] Canonical TIC lives in Swarajya backend.
- [x] GitOps TIC support optional.
- [x] Task context cannot override policy.
- [x] GLM + LM Studio = reference provider only.
- [x] Initial features: Ask Swarajya / Daily Brief / Next Action.
