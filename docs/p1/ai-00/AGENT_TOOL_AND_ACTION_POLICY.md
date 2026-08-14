# Agent Tool and Action Policy

## 1. Tool Contract

All interactions between the Agent Runtime and Swarajya Business Services occur via a strictly standardized tool envelope.

### Request Envelope

```json
{
  "tenant_id": "string",
  "user_id": "string",
  "role": "string",
  "agent_id": "string",
  "task_id": "string",
  "tool": "string",
  "permission": "string",
  "reason": "string",
  "approval_id": "string | null",
  "idempotency_key": "string | null",
  "arguments": {}
}
```

### Response Envelope

```json
{
  "status": "success | failure | requires_approval",
  "business_object_ids": ["string"],
  "executed": "boolean",
  "proposed": "boolean",
  "no_op": "boolean",
  "provenance": "string",
  "audit_id": "string",
  "evidence_id": "string",
  "bounded_error": "string | null"
}
```

---

## 2. Tool Categories

Tools are rigidly categorized by their impact.

### 1. Read
- **Description**: Safe, non-mutating data retrieval.
- **Examples**: Search leads, customer timeline, bookings, campaign metrics, pending tasks.

### 2. Proposal
- **Description**: Drafting actions without execution. Returns a structured proposal object to the runtime.
- **Examples**: Draft WhatsApp, recommend next action, suggest lead stage.

### 3. Internal Mutation
- **Description**: Modifying internal business state that does not directly impact the external customer.
- **Examples**: Create task, assign lead, change lead stage, schedule follow-up.

### 4. High-Impact (External/Destructive)
- **Description**: Irreversible, external, or financially impactful actions.
- **Examples**: Bulk messaging, campaign launch, refunds, pricing changes, employee/HR actions.

---

## 3. Action-Risk Contract

The execution of any tool category is strictly governed by the Action-Risk Policy.

| Class | Type | Default Policy |
| :--- | :--- | :--- |
| **A** | Read/analyse | Automatic when authorised |
| **B** | Recommend/draft | Generate automatically; no external execution |
| **C** | Internal mutation | Tenant policy controls approval (auto or manual) |
| **D** | High-impact / external | **Explicit human approval required** |

### Execution Constraints
- **Model Output ≠ Approval**: The output of an LLM alone *never* counts as human approval.
- **Vidurai Preservation**: Vidurai must immutably preserve the lifecycle of every mutated action:
  1. The proposal
  2. The reason for the proposal
  3. The source context/evidence that led to the proposal
  4. The human approval receipt
  5. The execution request
  6. The final outcome

---

## 4. Action Flow Diagram

```mermaid
sequenceDiagram
    participant Model
    participant Runtime as Agent Runtime
    participant Policy as Action-Risk Policy
    participant Human
    participant Swarajya as Swarajya API
    participant Vidurai as Vidurai Audit

    Model->>Runtime: Propose Tool Action (e.g., Refund)
    Runtime->>Policy: Evaluate Risk Class (Class D)
    Policy-->>Runtime: Requires Explicit Approval
    
    Runtime->>Human: Present Proposal & Evidence
    Human-->>Runtime: Approved
    
    Runtime->>Vidurai: Record Proposal & Human Approval
    
    Runtime->>Swarajya: Execute Tool Action (with approval_id)
    Swarajya-->>Runtime: Action Successful
    
    Runtime->>Vidurai: Record Execution Outcome
    Runtime->>Model: Return Action Result
```
