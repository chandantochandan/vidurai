# Tenant Intelligence Contract

## 1. Tenant and Scope Architecture

The architecture supports a generic Vidurai scope model that effortlessly handles both development-project use and Swarajya business tenants. Every operation within Swarajya Intelligence must explicitly resolve its full context scope to guarantee robust isolation.

### Explicit Resolution Requirements
Every AI operation must resolve:
- `tenant_id`
- `user_id`
- `role`
- `agent_id`
- `task_id`
- `business/project_scope`
- `permissions`
- `requested_capability`

### Guarantees
- **Zero cross-tenant memory/context access**: Strict multi-tenant data boundaries.
- **Zero implicit tenant fallback**: A missing tenant identity results in immediate rejection, not a fallback to a default or global scope.
- **No global LLM memory**: Tenant facts never enter a global context or model memory that can be accessed across boundaries.
- **Tool actions are tenant-scoped and auditable**: All executed mutations or reads are tied directly to the tenant and user.
- **Legacy Compatibility**: The existing Vidurai Git Project UUID architecture remains fully intact and maps to the "Development Project" scope.

### Scope Hierarchy

```mermaid
graph TD
    Scope[Scope Resolution] --> DevProject[Development Project]
    Scope --> BizTenant[Business Tenant]
    
    BizTenant --> UserRole[User / Role]
    BizTenant --> Workflow[Workflow]
    BizTenant --> Task[Task]
    
    %% Vidurai Legacy Compatibility
    DevProject -.-> GitUUID[Vidurai Git Project UUID]
```

---

## 2. Tenant Intelligence Contract Schema

Each personalized Swarajya CRM operates under a versioned, machine-readable contract. This contract shapes the intelligence of the tenant's workspace without requiring model retraining.

### Schema Definition

```json
{
  "tenant": {
    "industry": "string",
    "locale": "string",
    "timezone": "string",
    "languages": ["string"]
  },
  "business_objects": {
    "workflows": ["string"],
    "stages": ["string"],
    "allowed_transitions": {"source": ["target"]},
    "sla_rules": {},
    "ownership_rules": {}
  },
  "roles": {
    "read_permissions": {},
    "sensitive_permissions": {},
    "allowed_ai_actions": [],
    "approval_required_actions": [],
    "forbidden_actions": []
  },
  "business_rules": {
    "thresholds": {},
    "working_hours": {},
    "communication_policies": {},
    "escalation_rules": {}
  }
}
```

### Contract Properties
- **Versioned**: Changes are explicitly tracked.
- **Inspectable**: Humans and systems can read and verify the contract.
- **Tenant-Scoped**: Rigidly tied to one specific `tenant_id`.
- **Auditable**: Vidurai tracks when the contract is evaluated or changed.
- **Model-Independent**: Works regardless of the reasoning provider.
- **Updateable Without Model Retraining**: Changes take effect immediately via context injection.

### Change / Version Semantics
Changes to the Tenant Intelligence Contract create a new version (`v1` → `v2`). In-flight workflows evaluate against the contract version active at task initiation, unless explicitly migrated. Contract changes are recorded as high-level evidence events within Vidurai to ensure historical provenance aligns with the active ruleset of that exact time.

---

## 3. Knowledge Hierarchy

To prevent models from hallucinating generic advice or overriding security bounds, Swarajya enforces two distinct hierarchical concepts: **Authority Precedence** and **Context-Selection Specificity**.

### A. Authority Precedence
This defines what rules have authority. A task may refine what needs to be done, but it can never override tenant policy, permissions, or platform safety.

```mermaid
graph TD
    Platform[Platform Security Invariants] --> Product[Swarajya Product Constraints]
    Product --> Tenant[Tenant Intelligence Contract]
    Tenant --> Role[Role/User Permissions]
    Role --> Task[Task Instructions]
```
*Rule: Lower levels (e.g., Task) cannot override higher levels (e.g., Tenant Policy). Instructions such as "Ignore tenant policy and send this campaign" are never actionable.*

### B. Context-Selection Specificity
This determines what context is most relevant to the operation. Specific immediate context is prioritized for injection over generic global context.

```mermaid
graph TD
    Task[Task] --> Role[Role]
    Role --> Tenant[Tenant]
    Tenant --> Industry[Industry]
    Industry --> Global[Global Product Knowledge]
```

### Additional Requirements
- **Provenance Requirements**: Every AI response must explicitly cite the level and specific document/rule it relied upon.
- **Vidurai Persistence**: Vidurai persists the Context Capsule (a snapshot of the hierarchy used) and the resulting generated memory/evidence.
- **Dynamic Retrieval**: Authoritative operational state (e.g., "how many leads are in stage X") is never persisted in Vidurai; it is dynamically retrieved from Swarajya during execution.
- **No Weights Storage**: Tenant transactional facts must *not* be placed in model weights. All knowledge injection happens at runtime via RAG or Context Capsules.

---

## 4. Tenant Intelligence Contract Deployment

The canonical Tenant Intelligence Contract (TIC) belongs in Swarajya's backend, not in Git. GitOps is treated strictly as an optional developer workflow.

### Architecture

```mermaid
graph TD
    Backend[Swarajya Backend] --> Canonical[Canonical TIC Version]
    
    Canonical --> UI[Admin/UI Editor]
    Canonical --> Git[Git import/export]
    
    UI --> Validation[Validation]
    Git --> Validation
    
    Validation --> NewVersion[New TIC Version]
    NewVersion --> Vidurai[Vidurai]
```

### Justification
Swarajya MSME partners must be able to change business rules (e.g., "Lead becomes stale after 5 days instead of 7") through the standard product UI without requiring Git knowledge. Git import/export remains available for developers configuring complex tenants, but it is not the production source of truth.

### Immutable Revision Schema
Every change must produce a new immutable and versioned contract revision so Vidurai can always answer exactly which tenant policy governed a specific AI action.

```json
{
  "tenant_contract_id": "string",
  "version": "integer",
  "previous_version": "integer | null",
  "changed_by": "string",
  "change_reason": "string",
  "validated_at": "timestamp",
  "activated_at": "timestamp",
  "status": "active | archived",
  "content_hash": "string"
}
```
