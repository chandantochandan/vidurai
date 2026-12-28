"""
Swarajya Reference Business Application Adapter (V-ENT-01 / AI-00)

Implements the generic ``BusinessAppAdapter`` protocol for Swarajya CRM objects
(leads, opportunities, follow-up SLAs, workflows) strictly scoped by `tenant_id`.

Swarajya remains the sole authoritative business truth store. No Vidurai core
module outside `vidurai/core/enterprise/swarajya_adapter.py` imports this class.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, List, Optional

from vidurai.core.enterprise.adapter import (
    BusinessAppAdapter,
    BusinessExceptionRisk,
    BusinessObjectVersion,
    BusinessSnapshot,
)
from vidurai.core.enterprise.contracts import TenantScopeError
from vidurai.core.ingestion.sanitizer import sanitize_obj


class SwarajyaAdapter(BusinessAppAdapter):
    """
    In-memory reference adapter modeling Swarajya's authoritative tenant-scoped
    CRM state for governance integration and testing.
    """

    def __init__(self, seed_data: Optional[Dict[str, Dict[str, Dict[str, Any]]]] = None):
        # tenant_id -> object_id -> authoritative record dict
        self._store: Dict[str, Dict[str, Dict[str, Any]]] = {}
        self._changes: Dict[str, List[Dict[str, Any]]] = {}
        if seed_data:
            for tid, objects in seed_data.items():
                self._require_tenant(tid)
                self._store[tid] = {oid: dict(rec) for oid, rec in objects.items()}
                self._changes[tid] = []

    @staticmethod
    def _require_tenant(tenant_id: str) -> str:
        tid = str(tenant_id or "").strip()
        if not tid:
            raise TenantScopeError(
                "SwarajyaAdapter requires explicit non-empty 'tenant_id'."
            )
        return tid

    def upsert_record(self, tenant_id: str, object_id: str, record: Dict[str, Any]) -> BusinessObjectVersion:
        """Authoritative Swarajya-side write (simulates CRM UI / API mutation)."""
        tid = self._require_tenant(tenant_id)
        bucket = self._store.setdefault(tid, {})
        existing = bucket.get(object_id)
        next_ver = int(existing.get("version", 0)) + 1 if existing else 1
        stored = dict(record)
        stored["object_id"] = object_id
        stored["tenant_id"] = tid
        stored["version"] = next_ver
        bucket[object_id] = stored
        self._changes.setdefault(tid, []).append({
            "object_id": object_id,
            "object_type": stored.get("object_type", "lead"),
            "version": f"v{next_ver}",
            "summary": f"Updated {stored.get('object_type', 'lead')} {object_id} (stage={stored.get('stage', 'n/a')})",
        })
        return BusinessObjectVersion(
            tenant_id=tid,
            object_id=object_id,
            object_type=str(stored.get("object_type", "lead")),
            version=f"v{next_ver}",
            state=dict(stored),
        )

    def fetch_business_snapshot(
        self,
        tenant_id: str,
        *,
        query: Optional[str] = None,
        business_scope: Optional[str] = None,
    ) -> BusinessSnapshot:
        tid = self._require_tenant(tenant_id)
        bucket = self._store.get(tid, {})
        q_tokens = {t.lower() for t in (query or "").split() if len(t) >= 2}

        records: List[Dict[str, Any]] = []
        counts: Dict[str, int] = {}
        for oid in sorted(bucket.keys()):
            rec = bucket[oid]
            otype = str(rec.get("object_type", "lead"))
            counts[otype] = counts.get(otype, 0) + 1
            if q_tokens:
                blob = json.dumps(rec, sort_keys=True, ensure_ascii=False).lower()
                if not any(tok in blob for tok in q_tokens):
                    continue
            records.append(sanitize_obj(dict(rec)))

        canonical = json.dumps(
            {"tenant_id": tid, "records": records, "counts": counts},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )
        snap_hash = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
        return BusinessSnapshot(
            tenant_id=tid,
            records=records,
            summary_counts=counts,
            recent_changes=sanitize_obj(list(self._changes.get(tid, [])[-10:])),
            source_system="swarajya_crm",
            snapshot_hash=snap_hash,
        )

    def get_business_object_version(
        self,
        tenant_id: str,
        business_object_id: str,
    ) -> BusinessObjectVersion:
        tid = self._require_tenant(tenant_id)
        rec = self._store.get(tid, {}).get(business_object_id)
        if rec is None:
            raise TenantScopeError(
                f"Business object '{business_object_id}' not found in tenant '{tid}'."
            )
        return BusinessObjectVersion(
            tenant_id=tid,
            object_id=business_object_id,
            object_type=str(rec.get("object_type", "lead")),
            version=f"v{int(rec.get('version', 1))}",
            state=sanitize_obj(dict(rec)),
        )

    def list_exceptions_and_risks(
        self,
        tenant_id: str,
        *,
        business_scope: Optional[str] = None,
    ) -> List[BusinessExceptionRisk]:
        tid = self._require_tenant(tenant_id)
        risks: List[BusinessExceptionRisk] = []
        for oid, rec in sorted(self._store.get(tid, {}).items()):
            sla_overdue = bool(rec.get("sla_overdue"))
            days_idle = int(rec.get("days_since_followup", 0) or 0)
            if sla_overdue or days_idle >= 5:
                risks.append(
                    BusinessExceptionRisk(
                        tenant_id=tid,
                        risk_id=f"risk-{oid}",
                        category="sla_overdue" if sla_overdue else "stalled_deal",
                        severity="high" if sla_overdue else "medium",
                        summary=(
                            f"{rec.get('name', oid)} ({rec.get('stage', 'unknown')}) "
                            f"needs follow-up ({days_idle}d idle, sla_overdue={sla_overdue})"
                        ),
                        business_object_id=oid,
                        evidence_ref=f"swarajya:{tid}:{oid}:v{rec.get('version', 1)}",
                    )
                )
        return risks

    def execute_authorized_action(
        self,
        tenant_id: str,
        tool: str,
        business_object_id: str,
        arguments: Dict[str, Any],
        *,
        approval_id: str,
        audit_ref: str,
    ) -> Dict[str, Any]:
        tid = self._require_tenant(tenant_id)
        bucket = self._store.get(tid, {})
        rec = bucket.get(business_object_id)
        if rec is None:
            raise TenantScopeError(
                f"Business object '{business_object_id}' not found in tenant '{tid}'."
            )
        updated = dict(rec)
        if "target_stage" in arguments:
            updated["stage"] = str(arguments["target_stage"])
        if "owner" in arguments:
            updated["owner"] = str(arguments["owner"])
        if "follow_up_note" in arguments:
            updated["last_note"] = str(arguments["follow_up_note"])
        updated["last_approval_id"] = approval_id
        updated["last_audit_ref"] = audit_ref
        new_ver = self.upsert_record(tid, business_object_id, updated)
        return {
            "tool": tool,
            "business_object_id": business_object_id,
            "new_version": new_ver.version,
            "stage": updated.get("stage"),
            "approval_id": approval_id,
            "audit_ref": audit_ref,
        }
