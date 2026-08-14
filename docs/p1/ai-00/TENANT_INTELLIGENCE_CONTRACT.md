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

To prevent models from hallucinating generic advice, Swarajya enforces a strict knowledge retrieval hierarchy.

### The Hierarchy Levels

- **L1 - Swarajya Product Knowledge**: System capabilities, platform limits, structural invariants.
- **L2 - Industry Pack**: Vertical-specific vernacular, standardized workflows (e.g., Real Estate vs. SaaS).
- **L3 - Tenant Knowledge**: The Tenant Intelligence Contract (custom stages, policies, communication rules).
- **L4 - User / Role Context**: Individual preferences, current workload, specific permissions.
- **L5 - Task Context**: Ephemeral working memory, recent tool responses, immediate user request.

### Rules of Engagement
- **Authority**: Lower levels (e.g., L3) override higher levels (e.g., L2). Tenant rules supersede generic industry rules.
- **Conflict Precedence**: In the event of a conflict, the deepest contextual layer (L5) informs the immediate action, bounded strictly by the permissions of L4 and L3.
- **Provenance Requirements**: Every AI response must explicitly cite the level and specific document/rule it relied upon.
- **Vidurai Persistence**: Vidurai persists the Context Capsule (a snapshot of the hierarchy used) and the resulting generated memory/evidence.
- **Dynamic Retrieval**: Authoritative operational state (e.g., "how many leads are in stage X") is never persisted in Vidurai; it is dynamically retrieved from Swarajya during execution.
- **No Weights Storage**: Tenant transactional facts must *not* be placed in model weights. All knowledge injection happens at runtime via RAG or Context Capsules.

### Personalization Hierarchy Diagram

```mermaid
classDiagram
    class Hierarchy {
        <<Resolution Priority>>
    }
    class L1_SwarajyaProduct {
        Platform Limits
        System Capabilities
    }
    class L2_IndustryPack {
        Vertical Workflows
        Domain Vernacular
    }
    class L3_TenantKnowledge {
        Tenant Intelligence Contract
        Custom Policies
    }
    class L4_UserRoleContext {
        Permissions
        Preferences
    }
    class L5_TaskContext {
        Immediate Request
        Ephemeral Memory
    }
    
    Hierarchy --> L5_TaskContext
    L5_TaskContext --> L4_UserRoleContext
    L4_UserRoleContext --> L3_TenantKnowledge
    L3_TenantKnowledge --> L2_IndustryPack
    L2_IndustryPack --> L1_SwarajyaProduct
```
