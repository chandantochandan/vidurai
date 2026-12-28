"""
State-Bound Action-Risk Governance & Approval Registry (V-ENT-01 / AI-00)

Enforces the frozen AI-00 Action-Risk Contract and stale-approval invariants:
- Class A: Read/analyse (automatic when authorized)
- Class B: Recommend/draft (generate automatically; no external execution)
- Class C: Internal mutation (tenant TIC policy controls approval)
- Class D: High-impact/external (EXPLICIT HUMAN APPROVAL REQUIRED; Model Output != Approval)

Revalidation checks ALL bound fields before executing:
- proposal_id, tenant_id, task_id, tool, arguments, context_hash,
  business_object_id, business_object_version, approval_policy_version, expires_at
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

from vidurai.core.enterprise.contracts import EnterpriseOperationContext, TenantScopeError
from vidurai.core.ingestion.sanitizer import sanitize_obj, sanitize_text

APPROVAL_REJECTED_STALE_STATE = "APPROVAL_REJECTED_STALE_STATE"
APPROVAL_REJECTED_EXPIRED = "APPROVAL_REJECTED_EXPIRED"
APPROVAL_REJECTED_HUMAN_REQUIRED = "APPROVAL_REJECTED_HUMAN_REQUIRED"
APPROVAL_REJECTED_POLICY_DENIED = "APPROVAL_REJECTED_POLICY_DENIED"


class RiskClass(str, Enum):
    A = "A"  # Read / analyse
    B = "B"  # Recommend / draft (no external execution)
    C = "C"  # Internal mutation (TIC-governed)
    D = "D"  # High-impact / external (explicit human approval required)


class ApprovalRejectedError(PermissionError):
    """Structured rejection error carrying frozen AI-00 error codes."""

    def __init__(self, code: str, message: str):
        self.code = code
        super().__init__(f"{code}: {message}")


def _canonical_args_hash(arguments: Dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(arguments, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


@dataclass
class ToolRequestEnvelope:
    tenant_id: str
    user_id: str
    role: str
    agent_id: str
    task_id: str
    tool: str
    permission: str
    reason: str
    approval_id: Optional[str] = None
    idempotency_key: Optional[str] = None
    arguments: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "role": self.role,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "tool": self.tool,
            "permission": self.permission,
            "reason": sanitize_text(self.reason),
            "approval_id": self.approval_id,
            "idempotency_key": self.idempotency_key,
            "arguments": sanitize_obj(self.arguments),
        }


@dataclass
class ToolResponseEnvelope:
    status: str  # "success" | "failure" | "requires_approval"
    business_object_ids: List[str]
    executed: bool
    proposed: bool
    no_op: bool
    provenance: str
    audit_id: str
    evidence_id: str
    bounded_error: Optional[str] = None
    data: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "status": self.status,
            "business_object_ids": list(self.business_object_ids),
            "executed": self.executed,
            "proposed": self.proposed,
            "no_op": self.no_op,
            "provenance": self.provenance,
            "audit_id": self.audit_id,
            "evidence_id": self.evidence_id,
            "bounded_error": self.bounded_error,
            "data": sanitize_obj(self.data) if self.data is not None else None,
        }


@dataclass
class ActionProposal:
    """Frozen AI-00 state-bound action proposal."""

    proposal_id: str
    tenant_id: str
    task_id: str
    tool: str
    arguments: Dict[str, Any]
    risk_class: RiskClass
    context_hash: str
    business_object_id: str
    business_object_version: str
    approval_policy_version: str
    created_at: str
    expires_at: str
    status: str = "pending"  # "pending" | "approved" | "executed" | "rejected" | "expired"
    reason: str = ""
    evidence_ids: List[str] = field(default_factory=list)
    requires_human_approval: bool = True

    def arguments_hash(self) -> str:
        return _canonical_args_hash(self.arguments)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "proposal_id": self.proposal_id,
            "tenant_id": self.tenant_id,
            "task_id": self.task_id,
            "tool": self.tool,
            "arguments": sanitize_obj(self.arguments),
            "risk_class": self.risk_class.value,
            "context_hash": self.context_hash,
            "business_object_id": self.business_object_id,
            "business_object_version": self.business_object_version,
            "approval_policy_version": self.approval_policy_version,
            "created_at": self.created_at,
            "expires_at": self.expires_at,
            "status": self.status,
            "reason": sanitize_text(self.reason),
            "evidence_ids": list(self.evidence_ids),
            "requires_human_approval": self.requires_human_approval,
        }


@dataclass(frozen=True)
class ApprovalReceipt:
    approval_id: str
    proposal_id: str
    tenant_id: str
    approver_id: str
    approver_role: str
    is_human_actor: bool
    approved_at: str
    decision_note: str = ""


class ApprovalRegistry:
    """
    Tracks ActionProposals, human approval receipts, lifecycle history, and
    idempotent execution results.
    """

    def __init__(self, default_ttl_seconds: int = 900):
        self.default_ttl_seconds = int(default_ttl_seconds)
        self._proposals: Dict[str, ActionProposal] = {}
        self._approvals: Dict[str, ApprovalReceipt] = {}
        self._executed_by_idempotency: Dict[str, ToolResponseEnvelope] = {}
        self.lifecycle_log: List[Dict[str, Any]] = []

    def create_proposal(
        self,
        *,
        tenant_id: str,
        task_id: str,
        tool: str,
        arguments: Dict[str, Any],
        risk_class: RiskClass,
        context_hash: str,
        business_object_id: str,
        business_object_version: str,
        approval_policy_version: str,
        reason: str = "",
        evidence_ids: Optional[List[str]] = None,
        requires_human_approval: Optional[bool] = None,
        ttl_seconds: Optional[int] = None,
        now: Optional[datetime] = None,
    ) -> ActionProposal:
        if not str(tenant_id).strip():
            raise TenantScopeError("Explicit non-empty 'tenant_id' required for ActionProposal.")
        ts_now = now or datetime.now(timezone.utc)
        ttl = self.default_ttl_seconds if ttl_seconds is None else int(ttl_seconds)
        expires = ts_now + timedelta(seconds=ttl)

        if requires_human_approval is None:
            requires_human_approval = risk_class == RiskClass.D

        proposal = ActionProposal(
            proposal_id=f"prop-{uuid.uuid4().hex[:12]}",
            tenant_id=str(tenant_id).strip(),
            task_id=str(task_id).strip(),
            tool=str(tool).strip(),
            arguments=sanitize_obj(dict(arguments or {})),
            risk_class=RiskClass(risk_class),
            context_hash=str(context_hash).strip(),
            business_object_id=str(business_object_id).strip(),
            business_object_version=str(business_object_version).strip(),
            approval_policy_version=str(approval_policy_version).strip(),
            created_at=ts_now.isoformat(),
            expires_at=expires.isoformat(),
            status="pending",
            reason=sanitize_text(reason),
            evidence_ids=list(evidence_ids or []),
            requires_human_approval=bool(requires_human_approval),
        )
        self._proposals[proposal.proposal_id] = proposal
        self.lifecycle_log.append({
            "event": "proposal_created",
            "proposal_id": proposal.proposal_id,
            "tenant_id": proposal.tenant_id,
            "risk_class": proposal.risk_class.value,
            "business_object_id": proposal.business_object_id,
            "business_object_version": proposal.business_object_version,
            "reason": proposal.reason,
            "evidence_ids": list(proposal.evidence_ids),
            "timestamp": proposal.created_at,
        })
        return proposal

    def get_proposal(self, proposal_id: str, *, tenant_id: str) -> ActionProposal:
        proposal = self._proposals.get(proposal_id)
        if proposal is None or proposal.tenant_id != tenant_id:
            raise TenantScopeError(
                f"Proposal '{proposal_id}' not found within tenant '{tenant_id}'."
            )
        return proposal

    def list_pending(self, *, tenant_id: str) -> List[ActionProposal]:
        if not str(tenant_id).strip():
            raise TenantScopeError("Explicit non-empty 'tenant_id' required.")
        return [
            p for p in self._proposals.values()
            if p.tenant_id == tenant_id and p.status == "pending"
        ]

    def record_human_approval(
        self,
        *,
        proposal_id: str,
        approver_ctx: EnterpriseOperationContext,
        decision_note: str = "",
        authorized_approver_roles: Optional[List[str]] = None,
        now: Optional[datetime] = None,
    ) -> ApprovalReceipt:
        proposal = self.get_proposal(proposal_id, tenant_id=approver_ctx.tenant_id)

        # Model Output != Approval
        if not approver_ctx.is_human_actor or approver_ctx.role.lower() in {
            "ai", "agent", "model", "llm", "assistant"
        }:
            raise ApprovalRejectedError(
                APPROVAL_REJECTED_HUMAN_REQUIRED,
                "Model output or AI agent actor cannot approve governed actions.",
            )

        if authorized_approver_roles is not None and approver_ctx.role not in authorized_approver_roles:
            raise ApprovalRejectedError(
                APPROVAL_REJECTED_POLICY_DENIED,
                f"Role '{approver_ctx.role}' is not authorized to approve '{proposal.tool}'.",
            )

        ts_now = now or datetime.now(timezone.utc)
        if ts_now > _parse_iso(proposal.expires_at):
            proposal.status = "expired"
            raise ApprovalRejectedError(
                APPROVAL_REJECTED_EXPIRED,
                f"Proposal '{proposal.proposal_id}' expired at {proposal.expires_at}.",
            )

        receipt = ApprovalReceipt(
            approval_id=f"appr-{uuid.uuid4().hex[:12]}",
            proposal_id=proposal.proposal_id,
            tenant_id=approver_ctx.tenant_id,
            approver_id=approver_ctx.user_id,
            approver_role=approver_ctx.role,
            is_human_actor=True,
            approved_at=ts_now.isoformat(),
            decision_note=sanitize_text(decision_note),
        )
        self._approvals[receipt.approval_id] = receipt
        proposal.status = "approved"
        self.lifecycle_log.append({
            "event": "human_approved",
            "approval_id": receipt.approval_id,
            "proposal_id": proposal.proposal_id,
            "tenant_id": receipt.tenant_id,
            "approver_id": receipt.approver_id,
            "approver_role": receipt.approver_role,
            "timestamp": receipt.approved_at,
        })
        return receipt

    def validate_and_execute_approval(
        self,
        *,
        proposal_id: str,
        tenant_id: str,
        task_id: str,
        arguments: Dict[str, Any],
        current_business_object_id: str,
        current_business_object_version: str,
        current_context_hash: str,
        current_approval_policy_version: str,
        executor: Callable[[ActionProposal, ApprovalReceipt], Dict[str, Any]],
        approval_id: Optional[str] = None,
        idempotency_key: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> ToolResponseEnvelope:
        """
        Revalidate ALL state-bound proposal fields before calling `executor`.
        Replaying the same `idempotency_key` returns the original audited result
        with `no_op=True` without re-executing.
        """
        scoped_idem = f"{tenant_id}:{idempotency_key}" if idempotency_key else None
        if scoped_idem and scoped_idem in self._executed_by_idempotency:
            prior = self._executed_by_idempotency[scoped_idem]
            return ToolResponseEnvelope(
                status=prior.status,
                business_object_ids=list(prior.business_object_ids),
                executed=False,
                proposed=False,
                no_op=True,
                provenance=prior.provenance,
                audit_id=prior.audit_id,
                evidence_id=prior.evidence_id,
                bounded_error=prior.bounded_error,
                data=prior.data,
            )

        proposal = self.get_proposal(proposal_id, tenant_id=tenant_id)

        # Verify approval receipt (strictly required for Class D or requires_human_approval)
        receipt: Optional[ApprovalReceipt] = None
        if approval_id:
            receipt = self._approvals.get(approval_id)
        elif proposal.status == "approved":
            for cand in self._approvals.values():
                if cand.proposal_id == proposal.proposal_id:
                    receipt = cand
                    break

        if proposal.risk_class == RiskClass.D or proposal.requires_human_approval:
            if receipt is None or not receipt.is_human_actor:
                raise ApprovalRejectedError(
                    APPROVAL_REJECTED_HUMAN_REQUIRED,
                    f"Explicit human approval required for Class {proposal.risk_class.value} "
                    f"action '{proposal.tool}'.",
                )
            if receipt.proposal_id != proposal.proposal_id or receipt.tenant_id != tenant_id:
                raise ApprovalRejectedError(
                    APPROVAL_REJECTED_STALE_STATE,
                    "Approval receipt does not match proposal_id or tenant_id.",
                )

        # Expiry check
        ts_now = now or datetime.now(timezone.utc)
        if ts_now > _parse_iso(proposal.expires_at):
            proposal.status = "expired"
            raise ApprovalRejectedError(
                APPROVAL_REJECTED_STALE_STATE,
                f"Proposal '{proposal.proposal_id}' expired at {proposal.expires_at} "
                f"({APPROVAL_REJECTED_EXPIRED}).",
            )

        # Full state-binding revalidation
        mismatches: List[str] = []
        if proposal.tenant_id != tenant_id:
            mismatches.append("tenant_id")
        if proposal.task_id != task_id:
            mismatches.append("task_id")
        if proposal.arguments_hash() != _canonical_args_hash(sanitize_obj(dict(arguments or {}))):
            mismatches.append("arguments")
        if proposal.business_object_id != str(current_business_object_id).strip():
            mismatches.append("business_object_id")
        if proposal.business_object_version != str(current_business_object_version).strip():
            mismatches.append("business_object_version")
        if proposal.context_hash != str(current_context_hash).strip():
            mismatches.append("context_hash")
        if proposal.approval_policy_version != str(current_approval_policy_version).strip():
            mismatches.append("approval_policy_version")

        if mismatches:
            proposal.status = "rejected"
            self.lifecycle_log.append({
                "event": "approval_rejected_stale_state",
                "proposal_id": proposal.proposal_id,
                "tenant_id": tenant_id,
                "mismatched_fields": mismatches,
                "timestamp": ts_now.isoformat(),
            })
            raise ApprovalRejectedError(
                APPROVAL_REJECTED_STALE_STATE,
                f"Proposal '{proposal.proposal_id}' invalidated due to changed field(s): "
                f"{', '.join(mismatches)}.",
            )

        # Execute strictly through caller-supplied authoritative service adapter
        synthetic_receipt = receipt or ApprovalReceipt(
            approval_id="policy-auto",
            proposal_id=proposal.proposal_id,
            tenant_id=tenant_id,
            approver_id="policy",
            approver_role="tic_policy",
            is_human_actor=False,
            approved_at=ts_now.isoformat(),
        )
        outcome = executor(proposal, synthetic_receipt)
        proposal.status = "executed"

        audit_id = f"aud-{uuid.uuid4().hex[:12]}"
        evidence_id = f"ev-{uuid.uuid4().hex[:12]}"
        resp = ToolResponseEnvelope(
            status="success",
            business_object_ids=[proposal.business_object_id],
            executed=True,
            proposed=False,
            no_op=False,
            provenance=f"proposal:{proposal.proposal_id}|approval:{synthetic_receipt.approval_id}|policy:{proposal.approval_policy_version}",
            audit_id=audit_id,
            evidence_id=evidence_id,
            data=sanitize_obj(outcome) if isinstance(outcome, dict) else {"result": sanitize_obj(outcome)},
        )
        self.lifecycle_log.append({
            "event": "action_executed",
            "proposal_id": proposal.proposal_id,
            "approval_id": synthetic_receipt.approval_id,
            "tenant_id": tenant_id,
            "audit_id": audit_id,
            "evidence_id": evidence_id,
            "idempotency_key": idempotency_key,
            "timestamp": ts_now.isoformat(),
        })
        if scoped_idem:
            self._executed_by_idempotency[scoped_idem] = resp
        return resp
