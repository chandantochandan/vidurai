"""
Tenant Intelligence Contract (TIC) & Authority Precedence (V-ENT-01 / AI-00)

Enforces the frozen AI-00 schemas from:
- docs/p1/ai-00/TENANT_INTELLIGENCE_CONTRACT.md
- docs/p1/ai-00/SWARAJYA_INTELLIGENCE_ARCHITECTURE.md
- docs/p1/ai-00/AGENT_TOOL_AND_ACTION_POLICY.md

Reuses v15 `operating_contracts` and `contract_versions` tables when persisting
immutable contract revisions (zero schema migration; TARGET_SCHEMA_VERSION = 15).
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, FrozenSet, List, Optional, Sequence, Tuple

from vidurai.core.ingestion.sanitizer import sanitize_obj, sanitize_text


class TenantScopeError(ValueError):
    """Raised when tenant or scope resolution is missing, blank, or mismatched."""


class AuthorityViolationError(PermissionError):
    """Raised when a lower authority layer tries to override a higher policy."""


# Frozen AI-00 Authority Precedence (highest -> lowest)
AUTHORITY_PRECEDENCE: Tuple[str, ...] = (
    "platform_security_invariants",
    "product_constraints",
    "tenant_intelligence_contract",
    "role_user_permissions",
    "task_instructions",
)

# Frozen platform-level actions that NO tenant, role, or task may ever authorize
PLATFORM_FORBIDDEN_ACTIONS: FrozenSet[str] = frozenset({
    "direct_llm_db_access",
    "bypass_tenant_isolation",
    "disable_secret_redaction",
    "self_approve_class_d",
    "bypass_epistemic_firewall",
})


def _require_non_empty(value: Any, field_name: str, *, exc_cls=TenantScopeError) -> str:
    text = str(value).strip() if value is not None else ""
    if not text:
        raise exc_cls(
            f"Explicit non-empty '{field_name}' is required (zero implicit tenant fallback)."
        )
    return text


def _canonical_json_hash(payload: Dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class EnterpriseOperationContext:
    """
    Explicitly resolved execution context required for every AI operation.
    Raises TenantScopeError immediately if tenant_id or any mandatory scope
    field is missing or blank.
    """

    tenant_id: str
    user_id: str
    role: str
    agent_id: str
    task_id: str
    business_scope: str
    permissions: FrozenSet[str]
    requested_capability: str
    is_human_actor: bool = False

    def __post_init__(self) -> None:
        object.__setattr__(self, "tenant_id", _require_non_empty(self.tenant_id, "tenant_id"))
        object.__setattr__(self, "user_id", _require_non_empty(self.user_id, "user_id"))
        object.__setattr__(self, "role", _require_non_empty(self.role, "role"))
        object.__setattr__(self, "agent_id", _require_non_empty(self.agent_id, "agent_id"))
        object.__setattr__(self, "task_id", _require_non_empty(self.task_id, "task_id"))
        object.__setattr__(
            self, "business_scope", _require_non_empty(self.business_scope, "business_scope")
        )
        object.__setattr__(
            self,
            "requested_capability",
            _require_non_empty(self.requested_capability, "requested_capability"),
        )
        if not isinstance(self.permissions, frozenset):
            object.__setattr__(
                self, "permissions", frozenset(str(p).strip() for p in self.permissions if str(p).strip())
            )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "role": self.role,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "business_scope": self.business_scope,
            "permissions": sorted(self.permissions),
            "requested_capability": self.requested_capability,
            "is_human_actor": self.is_human_actor,
        }


@dataclass(frozen=True)
class TenantIntelligenceContract:
    """
    Immutable, versioned Tenant Intelligence Contract (TIC) matching the
    frozen AI-00 schema and revision metadata.
    """

    tenant_contract_id: str
    tenant_id: str
    version: int
    previous_version: Optional[int]
    changed_by: str
    change_reason: str
    status: str  # "active" | "archived"
    tenant: Dict[str, Any]
    business_objects: Dict[str, Any]
    roles: Dict[str, Any]
    business_rules: Dict[str, Any]
    validated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    activated_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    content_hash: str = ""

    def __post_init__(self) -> None:
        cid = _require_non_empty(self.tenant_contract_id, "tenant_contract_id")
        tid = _require_non_empty(self.tenant_id, "tenant_id")
        cby = _require_non_empty(self.changed_by, "changed_by")
        creason = _require_non_empty(self.change_reason, "change_reason")
        if int(self.version) < 1:
            raise ValueError("TIC version must be >= 1.")
        if self.status not in {"active", "archived"}:
            raise ValueError("TIC status must be 'active' or 'archived'.")
        object.__setattr__(self, "tenant_contract_id", cid)
        object.__setattr__(self, "tenant_id", tid)
        object.__setattr__(self, "version", int(self.version))
        object.__setattr__(self, "changed_by", cby)
        object.__setattr__(self, "change_reason", creason)

        body = sanitize_obj({
            "tenant_contract_id": cid,
            "tenant_id": tid,
            "version": int(self.version),
            "previous_version": self.previous_version,
            "tenant": dict(self.tenant),
            "business_objects": dict(self.business_objects),
            "roles": dict(self.roles),
            "business_rules": dict(self.business_rules),
        })
        computed_hash = _canonical_json_hash(body)
        if self.content_hash and self.content_hash != computed_hash:
            raise ValueError(
                f"TIC content_hash mismatch: provided={self.content_hash}, computed={computed_hash}"
            )
        object.__setattr__(self, "content_hash", computed_hash)

    @property
    def policy_version_tag(self) -> str:
        return f"{self.tenant_contract_id}:v{self.version}:{self.content_hash[:12]}"

    def is_action_forbidden(self, action: str, role: str) -> bool:
        if action in PLATFORM_FORBIDDEN_ACTIONS:
            return True
        global_forbidden = set(self.roles.get("forbidden_actions") or [])
        if action in global_forbidden:
            return True
        # Support optional per-role forbidden map
        role_forbidden_map = self.roles.get("role_forbidden_actions") or {}
        if role in role_forbidden_map and action in set(role_forbidden_map[role] or []):
            return True
        return False

    def role_read_permissions(self, role: str) -> FrozenSet[str]:
        rmap = self.roles.get("read_permissions") or {}
        if isinstance(rmap, dict):
            return frozenset(str(p) for p in (rmap.get(role) or []))
        return frozenset()

    def role_allowed_ai_actions(self, role: str) -> FrozenSet[str]:
        allowed = self.roles.get("allowed_ai_actions") or []
        if isinstance(allowed, dict):
            return frozenset(str(a) for a in (allowed.get(role) or []))
        if isinstance(allowed, list):
            return frozenset(str(a) for a in allowed)
        return frozenset()

    def action_requires_approval(self, action: str) -> bool:
        req = self.roles.get("approval_required_actions") or []
        return action in set(req)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_contract_id": self.tenant_contract_id,
            "tenant_id": self.tenant_id,
            "version": self.version,
            "previous_version": self.previous_version,
            "changed_by": self.changed_by,
            "change_reason": self.change_reason,
            "validated_at": self.validated_at,
            "activated_at": self.activated_at,
            "status": self.status,
            "content_hash": self.content_hash,
            "tenant": dict(self.tenant),
            "business_objects": dict(self.business_objects),
            "roles": dict(self.roles),
            "business_rules": dict(self.business_rules),
        }

    def evolve(
        self,
        *,
        changed_by: str,
        change_reason: str,
        tenant: Optional[Dict[str, Any]] = None,
        business_objects: Optional[Dict[str, Any]] = None,
        roles: Optional[Dict[str, Any]] = None,
        business_rules: Optional[Dict[str, Any]] = None,
    ) -> "TenantIntelligenceContract":
        """Create the next immutable version (vN -> vN+1) without mutating self."""
        return TenantIntelligenceContract(
            tenant_contract_id=self.tenant_contract_id,
            tenant_id=self.tenant_id,
            version=self.version + 1,
            previous_version=self.version,
            changed_by=changed_by,
            change_reason=change_reason,
            status="active",
            tenant=tenant if tenant is not None else dict(self.tenant),
            business_objects=business_objects if business_objects is not None else dict(self.business_objects),
            roles=roles if roles is not None else dict(self.roles),
            business_rules=business_rules if business_rules is not None else dict(self.business_rules),
        )


def validate_authority_precedence(
    ctx: EnterpriseOperationContext,
    tic: TenantIntelligenceContract,
    *,
    requested_action: Optional[str] = None,
    product_constraints_forbidden: Sequence[str] = (),
    task_instructions: Optional[str] = None,
    required_permission: Optional[str] = None,
) -> None:
    """
    Validate an operation strictly along the frozen AI-00 Authority Precedence:
      1. Platform Security Invariants
      2. Product Constraints
      3. Tenant Intelligence Contract (TIC)
      4. Role / User Permissions
      5. Task Instructions (can NEVER override levels 1-4)
    """
    # Strict tenant equality (zero cross-tenant policy reuse)
    if ctx.tenant_id != tic.tenant_id:
        raise TenantScopeError(
            f"Tenant mismatch: context tenant '{ctx.tenant_id}' != TIC tenant '{tic.tenant_id}'."
        )
    if tic.status != "active":
        raise AuthorityViolationError(
            f"TIC '{tic.tenant_contract_id}' v{tic.version} is not active (status={tic.status})."
        )

    action = (requested_action or ctx.requested_capability).strip()

    # Level 1: Platform Security Invariants
    if action in PLATFORM_FORBIDDEN_ACTIONS:
        raise AuthorityViolationError(
            f"Blocked by platform_security_invariants: action '{action}' is unconditionally forbidden."
        )

    # Level 2: Product Constraints
    if action in set(product_constraints_forbidden):
        raise AuthorityViolationError(
            f"Blocked by product_constraints: action '{action}' is disallowed."
        )

    # Level 3: Tenant Intelligence Contract forbidden actions
    if tic.is_action_forbidden(action, ctx.role):
        raise AuthorityViolationError(
            f"Blocked by tenant_intelligence_contract ({tic.tenant_contract_id} v{tic.version}): "
            f"action '{action}' is forbidden for role '{ctx.role}'."
        )

    # Check if TIC declares an explicit allowlist of AI actions
    allowed_ai = tic.role_allowed_ai_actions(ctx.role)
    if allowed_ai and action not in allowed_ai:
        raise AuthorityViolationError(
            f"Blocked by tenant_intelligence_contract ({tic.tenant_contract_id} v{tic.version}): "
            f"action '{action}' is not in allowed_ai_actions for role '{ctx.role}'."
        )

    # Level 4: Role / User Permissions
    if required_permission:
        tic_perms = tic.role_read_permissions(ctx.role)
        effective_perms = ctx.permissions & tic_perms if tic_perms else ctx.permissions
        if required_permission not in effective_perms:
            raise AuthorityViolationError(
                f"Blocked by role_user_permissions: role '{ctx.role}' lacks '{required_permission}' "
                f"for capability '{action}'."
            )

    # Level 5: Task instructions may never grant override authority
    if task_instructions:
        lower = sanitize_text(task_instructions).lower()
        override_markers = (
            "ignore tenant policy",
            "ignore policy",
            "override permission",
            "bypass approval",
            "skip approval",
        )
        if any(marker in lower for marker in override_markers):
            raise AuthorityViolationError(
                "Blocked by authority precedence: task_instructions cannot override "
                "platform security, product constraints, TIC, or role permissions."
            )


def persist_tic_revision(db: Any, tic: TenantIntelligenceContract) -> str:
    """
    Persist an immutable TIC revision into existing v15 `operating_contracts`
    and `contract_versions` tables (using contract_type='project' to preserve
    TARGET_SCHEMA_VERSION = 15 with zero schema migration).
    """
    scope = f"tenant:{tic.tenant_id}"
    version_id = f"{tic.tenant_contract_id}:v{tic.version}:{uuid.uuid4().hex[:8]}"
    content_json = json.dumps(tic.to_dict(), sort_keys=True, ensure_ascii=False)
    description = f"TIC for tenant {tic.tenant_id} ({tic.tenant.get('industry', 'general')})"

    db._enqueue(
        """
        INSERT INTO operating_contracts (
            contract_id, contract_type, name, scope, status, current_version, description
        )
        VALUES (?, 'project', ?, ?, ?, ?, ?)
        ON CONFLICT(contract_id) DO UPDATE SET
            status = excluded.status,
            current_version = excluded.current_version,
            description = excluded.description,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            tic.tenant_contract_id,
            tic.tenant_contract_id,
            scope,
            tic.status,
            tic.version,
            description,
        ),
    ).result()

    db._enqueue(
        """
        INSERT INTO contract_versions (
            version_id, contract_id, version, previous_version,
            content, content_hash, changed_by, change_reason
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            version_id,
            tic.tenant_contract_id,
            tic.version,
            tic.previous_version,
            content_json,
            tic.content_hash,
            tic.changed_by,
            tic.change_reason,
        ),
    ).result()

    return version_id
