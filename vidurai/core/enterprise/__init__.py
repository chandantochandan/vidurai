"""
Vidurai Enterprise Governance Layer (V-ENT-01 / AI-00)

Application-independent tenant intelligence contracts, state-bound action-risk
approvals, and the generic ``BusinessAppAdapter`` protocol.

Note: Concrete application adapters (such as ``SwarajyaAdapter``) live in their
own module and are intentionally NOT imported here so Vidurai core remains
strictly application-independent.
"""

from vidurai.core.enterprise.adapter import (
    BusinessAppAdapter,
    BusinessExceptionRisk,
    BusinessObjectVersion,
    BusinessSnapshot,
)
from vidurai.core.enterprise.approvals import (
    APPROVAL_REJECTED_EXPIRED,
    APPROVAL_REJECTED_HUMAN_REQUIRED,
    APPROVAL_REJECTED_POLICY_DENIED,
    APPROVAL_REJECTED_STALE_STATE,
    ActionProposal,
    ApprovalReceipt,
    ApprovalRejectedError,
    ApprovalRegistry,
    RiskClass,
    ToolRequestEnvelope,
    ToolResponseEnvelope,
)
from vidurai.core.enterprise.contracts import (
    AUTHORITY_PRECEDENCE,
    AuthorityViolationError,
    EnterpriseOperationContext,
    TenantIntelligenceContract,
    TenantScopeError,
    persist_tic_revision,
    validate_authority_precedence,
)
from vidurai.core.enterprise.service import (
    EnterpriseAuditEntry,
    EnterpriseIntelligenceService,
)

__all__ = [
    "AUTHORITY_PRECEDENCE",
    "APPROVAL_REJECTED_EXPIRED",
    "APPROVAL_REJECTED_HUMAN_REQUIRED",
    "APPROVAL_REJECTED_POLICY_DENIED",
    "APPROVAL_REJECTED_STALE_STATE",
    "ActionProposal",
    "ApprovalReceipt",
    "ApprovalRejectedError",
    "ApprovalRegistry",
    "AuthorityViolationError",
    "BusinessAppAdapter",
    "BusinessExceptionRisk",
    "BusinessObjectVersion",
    "BusinessSnapshot",
    "EnterpriseAuditEntry",
    "EnterpriseIntelligenceService",
    "EnterpriseOperationContext",
    "RiskClass",
    "TenantIntelligenceContract",
    "TenantScopeError",
    "ToolRequestEnvelope",
    "ToolResponseEnvelope",
    "persist_tic_revision",
    "validate_authority_precedence",
]
