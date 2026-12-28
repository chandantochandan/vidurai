"""
Enterprise Intelligence Service (V-ENT-01 / AI-00)

Combines:
- TenantIntelligenceContract + Authority Precedence
- Generic BusinessAppAdapter (zero concrete app imports)
- ContextCompiler (V-CORE-01, tenant-scoped when DB is attached)
- ApprovalRegistry (Class A-D governance, stale-state checks, idempotency)
- PIISanitizer + UNTRUSTED_DATA_BOUNDARY framing
- Optional IntelligenceRuntime (V-AI-01, deterministic fallback by default)

Delivers the 3 frozen AI-00 capabilities:
1. `ask_business` (Class A — read-only, evidence-cited)
2. `daily_owner_brief` (Class A/B — read-only operational brief)
3. `propose_next_action` (Class B/C/D — state-bound proposal, never auto-executes Class D)
"""

from __future__ import annotations

import hashlib
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from vidurai.core.enterprise.adapter import BusinessAppAdapter
from vidurai.core.enterprise.approvals import (
    ActionProposal,
    ApprovalRegistry,
    RiskClass,
    ToolResponseEnvelope,
)
from vidurai.core.enterprise.contracts import (
    EnterpriseOperationContext,
    TenantIntelligenceContract,
    validate_authority_precedence,
)
from vidurai.core.ingestion.sanitizer import sanitize_obj, sanitize_text
from vidurai.daemon.capsules.models import (
    UNTRUSTED_DATA_NOTICE,
    escape_framing_delimiters,
)


@dataclass(frozen=True)
class EnterpriseAuditEntry:
    audit_id: str
    tenant_id: str
    user_id: str
    role: str
    agent_id: str
    task_id: str
    capability: str
    status: str  # "success" | "denied" | "proposed" | "executed"
    detail: str
    timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> Dict[str, Any]:
        return {
            "audit_id": self.audit_id,
            "tenant_id": self.tenant_id,
            "user_id": self.user_id,
            "role": self.role,
            "agent_id": self.agent_id,
            "task_id": self.task_id,
            "capability": self.capability,
            "status": self.status,
            "detail": sanitize_text(self.detail),
            "timestamp": self.timestamp,
        }


def _compute_context_hash(tenant_id: str, snapshot_hash: str, tic: TenantIntelligenceContract, memory_hash: str = "") -> str:
    payload = f"{tenant_id}|{snapshot_hash}|{tic.content_hash}|{memory_hash}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


class EnterpriseIntelligenceService:
    """
    Application-independent enterprise intelligence and governance facade.
    """

    def __init__(
        self,
        adapter: BusinessAppAdapter,
        approval_registry: Optional[ApprovalRegistry] = None,
        db: Any = None,
    ):
        self.adapter = adapter
        self.approvals = approval_registry or ApprovalRegistry()
        self.db = db
        self.audit_log: List[EnterpriseAuditEntry] = []

    def _audit(self, ctx: EnterpriseOperationContext, capability: str, status: str, detail: str) -> EnterpriseAuditEntry:
        entry = EnterpriseAuditEntry(
            audit_id=f"aud-{uuid.uuid4().hex[:12]}",
            tenant_id=ctx.tenant_id,
            user_id=ctx.user_id,
            role=ctx.role,
            agent_id=ctx.agent_id,
            task_id=ctx.task_id,
            capability=capability,
            status=status,
            detail=sanitize_text(detail),
        )
        self.audit_log.append(entry)
        return entry

    def _compile_tenant_memories(self, tenant_id: str, query: Optional[str]) -> Dict[str, Any]:
        """Optionally pull tenant-scoped Vidurai memories via canonical ContextCompiler."""
        if self.db is None:
            return {"items": [], "content_hash": "no_db"}
        try:
            from vidurai.daemon.capsules.compiler import ContextCompiler

            compiled = ContextCompiler(self.db).compile(
                project_path=f"tenant://{tenant_id}",
                query=query,
                budget="small",
            )
            items = []
            for item in compiled.included_items:
                items.append({
                    "source_id": item.provenance.source_id,
                    "content": escape_framing_delimiters(sanitize_text(item.content)),
                    "epistemic_status": item.epistemic_status,
                })
            return {"items": items, "content_hash": compiled.content_hash}
        except Exception:
            return {"items": [], "content_hash": "unavailable"}

    def ask_business(
        self,
        ctx: EnterpriseOperationContext,
        tic: TenantIntelligenceContract,
        question: str,
        *,
        use_local_ai: bool = False,
        task_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Capability 1: Ask Swarajya (Class A — read-only, evidence-cited)."""
        try:
            validate_authority_precedence(
                ctx,
                tic,
                requested_action="ask_business",
                task_instructions=task_instructions,
            )
        except Exception as exc:
            self._audit(ctx, "ask_business", "denied", str(exc))
            raise

        safe_question = escape_framing_delimiters(sanitize_text(question))
        snapshot = self.adapter.fetch_business_snapshot(
            ctx.tenant_id, query=safe_question, business_scope=ctx.business_scope
        )
        mem = self._compile_tenant_memories(ctx.tenant_id, safe_question)
        risks = self.adapter.list_exceptions_and_risks(
            ctx.tenant_id, business_scope=ctx.business_scope
        )
        ctx_hash = _compute_context_hash(ctx.tenant_id, snapshot.snapshot_hash, tic, mem["content_hash"])

        citations = [
            f"{snapshot.source_system}:{ctx.tenant_id}:{r.get('object_id')}:v{r.get('version', 1)}"
            for r in snapshot.records
        ] + [m["source_id"] for m in mem["items"]]

        sanitized_records = sanitize_obj(snapshot.records)
        # Escape delimiters on string fields inside records
        for rec in sanitized_records:
            for k, v in list(rec.items()):
                if isinstance(v, str):
                    rec[k] = escape_framing_delimiters(sanitize_text(v))

        mode = "deterministic"
        fallback_reason: Optional[str] = None
        if use_local_ai:
            # Deterministic fallback unless caller explicitly wires a live local runtime
            mode = "deterministic"
            fallback_reason = "local_ai_not_required_for_read_only_snapshot"

        answer_lines = [
            f"Tenant '{ctx.tenant_id}' matched {len(sanitized_records)} record(s) "
            f"and {len(risks)} exception/risk item(s) for query: {safe_question}"
        ]
        for rec in sanitized_records[:5]:
            answer_lines.append(
                f"- {rec.get('object_id')}: {rec.get('name', rec.get('object_id'))} "
                f"(stage={rec.get('stage', 'n/a')}, v{rec.get('version', 1)})"
            )

        audit = self._audit(
            ctx,
            "ask_business",
            "success",
            f"Answered read-only query with {len(citations)} citation(s)",
        )
        return {
            "capability": "ask_business",
            "risk_class": RiskClass.A.value,
            "tenant_id": ctx.tenant_id,
            "mode": mode,
            "fallback_reason": fallback_reason,
            "trust_boundary": "untrusted_historical_data",
            "untrusted_data_notice": UNTRUSTED_DATA_NOTICE,
            "answer": "\n".join(answer_lines),
            "records": sanitized_records,
            "memories": mem["items"],
            "risks": [
                {
                    "risk_id": r.risk_id,
                    "category": r.category,
                    "severity": r.severity,
                    "summary": escape_framing_delimiters(sanitize_text(r.summary)),
                    "business_object_id": r.business_object_id,
                    "evidence_ref": r.evidence_ref,
                }
                for r in risks
            ],
            "citations": citations,
            "context_hash": ctx_hash,
            "policy_version": tic.policy_version_tag,
            "audit_id": audit.audit_id,
        }

    def daily_owner_brief(
        self,
        ctx: EnterpriseOperationContext,
        tic: TenantIntelligenceContract,
        *,
        use_local_ai: bool = False,
        task_instructions: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Capability 2: Daily Owner Brief (Class A/B — read-only operational brief)."""
        try:
            validate_authority_precedence(
                ctx,
                tic,
                requested_action="daily_owner_brief",
                task_instructions=task_instructions,
            )
        except Exception as exc:
            self._audit(ctx, "daily_owner_brief", "denied", str(exc))
            raise

        snapshot = self.adapter.fetch_business_snapshot(
            ctx.tenant_id, business_scope=ctx.business_scope
        )
        risks = self.adapter.list_exceptions_and_risks(
            ctx.tenant_id, business_scope=ctx.business_scope
        )
        pending = self.approvals.list_pending(tenant_id=ctx.tenant_id)
        mem = self._compile_tenant_memories(ctx.tenant_id, "owner brief risks blockers")
        ctx_hash = _compute_context_hash(ctx.tenant_id, snapshot.snapshot_hash, tic, mem["content_hash"])

        attention_areas = [r.business_object_id for r in risks] + [p.business_object_id for p in pending]
        audit = self._audit(
            ctx,
            "daily_owner_brief",
            "success",
            f"Generated brief: {len(risks)} risk(s), {len(pending)} pending approval(s)",
        )
        return {
            "capability": "daily_owner_brief",
            "risk_class": RiskClass.B.value,
            "tenant_id": ctx.tenant_id,
            "mode": "deterministic",
            "fallback_reason": "local_ai_optional_deterministic_default" if use_local_ai else None,
            "trust_boundary": "untrusted_historical_data",
            "untrusted_data_notice": UNTRUSTED_DATA_NOTICE,
            "summary_counts": dict(snapshot.summary_counts),
            "recent_changes": sanitize_obj(snapshot.recent_changes),
            "sla_exceptions_and_risks": [
                {
                    "risk_id": r.risk_id,
                    "category": r.category,
                    "severity": r.severity,
                    "summary": escape_framing_delimiters(sanitize_text(r.summary)),
                    "business_object_id": r.business_object_id,
                    "evidence_ref": r.evidence_ref,
                }
                for r in risks
            ],
            "pending_approvals": [p.to_dict() for p in pending],
            "attention_areas": sorted(set(attention_areas)),
            "context_hash": ctx_hash,
            "policy_version": tic.policy_version_tag,
            "audit_id": audit.audit_id,
        }

    def propose_next_action(
        self,
        ctx: EnterpriseOperationContext,
        tic: TenantIntelligenceContract,
        *,
        business_object_id: str,
        tool: str,
        arguments: Dict[str, Any],
        reason: str,
        risk_class: RiskClass,
        evidence_ids: Optional[List[str]] = None,
        task_instructions: Optional[str] = None,
        ttl_seconds: Optional[int] = None,
    ) -> ToolResponseEnvelope:
        """
        Capability 3: Next Action — creates a state-bound ActionProposal.
        NEVER auto-executes Class D actions.
        """
        try:
            validate_authority_precedence(
                ctx,
                tic,
                requested_action=tool,
                task_instructions=task_instructions,
            )
        except Exception as exc:
            self._audit(ctx, f"propose_next_action:{tool}", "denied", str(exc))
            raise

        snapshot = self.adapter.fetch_business_snapshot(
            ctx.tenant_id, business_scope=ctx.business_scope
        )
        obj_ver = self.adapter.get_business_object_version(ctx.tenant_id, business_object_id)
        mem = self._compile_tenant_memories(ctx.tenant_id, business_object_id)
        ctx_hash = _compute_context_hash(ctx.tenant_id, snapshot.snapshot_hash, tic, mem["content_hash"])

        rc = RiskClass(risk_class)
        requires_human = (
            rc == RiskClass.D
            or tic.action_requires_approval(tool)
            or rc == RiskClass.C
        )
        if rc in {RiskClass.A, RiskClass.B} and not tic.action_requires_approval(tool):
            requires_human = False

        proposal: ActionProposal = self.approvals.create_proposal(
            tenant_id=ctx.tenant_id,
            task_id=ctx.task_id,
            tool=tool,
            arguments=arguments,
            risk_class=rc,
            context_hash=ctx_hash,
            business_object_id=business_object_id,
            business_object_version=obj_ver.version,
            approval_policy_version=tic.policy_version_tag,
            reason=reason,
            evidence_ids=evidence_ids or [f"{snapshot.source_system}:{ctx.tenant_id}:{business_object_id}:{obj_ver.version}"],
            requires_human_approval=requires_human,
            ttl_seconds=ttl_seconds,
        )
        audit = self._audit(
            ctx,
            f"propose_next_action:{tool}",
            "proposed",
            f"Created proposal {proposal.proposal_id} (risk={rc.value}, requires_human={requires_human})",
        )
        return ToolResponseEnvelope(
            status="requires_approval" if requires_human else "success",
            business_object_ids=[business_object_id],
            executed=False,
            proposed=True,
            no_op=False,
            provenance=f"proposal:{proposal.proposal_id}|policy:{tic.policy_version_tag}|obj:{business_object_id}:{obj_ver.version}",
            audit_id=audit.audit_id,
            evidence_id=proposal.evidence_ids[0] if proposal.evidence_ids else f"ev:{proposal.proposal_id}",
            data={"proposal": proposal.to_dict()},
        )

    def approve_and_execute(
        self,
        *,
        proposal_id: str,
        approver_ctx: EnterpriseOperationContext,
        tic: TenantIntelligenceContract,
        arguments: Dict[str, Any],
        idempotency_key: str,
        approval_id: Optional[str] = None,
        now: Optional[datetime] = None,
    ) -> ToolResponseEnvelope:
        """
        Revalidate state-bound proposal against live business object state,
        snapshot context_hash, TIC policy version, and expiry before executing.
        """
        proposal = self.approvals.get_proposal(proposal_id, tenant_id=approver_ctx.tenant_id)
        snapshot = self.adapter.fetch_business_snapshot(
            approver_ctx.tenant_id, business_scope=approver_ctx.business_scope
        )
        obj_ver = self.adapter.get_business_object_version(
            approver_ctx.tenant_id, proposal.business_object_id
        )
        mem = self._compile_tenant_memories(approver_ctx.tenant_id, proposal.business_object_id)
        current_ctx_hash = _compute_context_hash(
            approver_ctx.tenant_id, snapshot.snapshot_hash, tic, mem["content_hash"]
        )

        def _exec(prop: ActionProposal, receipt: Any) -> Dict[str, Any]:
            return self.adapter.execute_authorized_action(
                prop.tenant_id,
                prop.tool,
                prop.business_object_id,
                prop.arguments,
                approval_id=receipt.approval_id,
                audit_ref=f"prop:{prop.proposal_id}",
            )

        resp = self.approvals.validate_and_execute_approval(
            proposal_id=proposal_id,
            tenant_id=approver_ctx.tenant_id,
            task_id=proposal.task_id,
            arguments=arguments,
            current_business_object_id=obj_ver.object_id,
            current_business_object_version=obj_ver.version,
            current_context_hash=current_ctx_hash,
            current_approval_policy_version=tic.policy_version_tag,
            executor=_exec,
            approval_id=approval_id,
            idempotency_key=idempotency_key,
            now=now,
        )
        self._audit(
            approver_ctx,
            f"approve_and_execute:{proposal.tool}",
            "executed" if resp.executed else "success",
            f"proposal={proposal_id}, executed={resp.executed}, no_op={resp.no_op}",
        )
        return resp
