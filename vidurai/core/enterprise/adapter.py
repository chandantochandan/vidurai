"""
Generic Business Application Adapter Protocol (V-ENT-01 / AI-00)

Defines the application-independent boundary between Vidurai (context, memory,
governance, audit) and any authoritative business operating system.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class BusinessObjectVersion:
    tenant_id: str
    object_id: str
    object_type: str
    version: str
    state: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class BusinessExceptionRisk:
    tenant_id: str
    risk_id: str
    category: str  # e.g., "sla_overdue", "stalled_deal", "anomaly"
    severity: str  # "low" | "medium" | "high" | "critical"
    summary: str
    business_object_id: str
    evidence_ref: str


@dataclass(frozen=True)
class BusinessSnapshot:
    tenant_id: str
    records: List[Dict[str, Any]]
    summary_counts: Dict[str, int]
    recent_changes: List[Dict[str, Any]]
    source_system: str
    snapshot_hash: str


class BusinessAppAdapter(ABC):
    """
    Application-independent read/propose/execute contract.
    The host business application remains the sole authoritative truth store.
    """

    @abstractmethod
    def fetch_business_snapshot(
        self,
        tenant_id: str,
        *,
        query: Optional[str] = None,
        business_scope: Optional[str] = None,
    ) -> BusinessSnapshot:
        """Return a tenant-scoped snapshot of authoritative business records."""

    @abstractmethod
    def get_business_object_version(
        self,
        tenant_id: str,
        business_object_id: str,
    ) -> BusinessObjectVersion:
        """Return the current authoritative version and state of a business object."""

    @abstractmethod
    def list_exceptions_and_risks(
        self,
        tenant_id: str,
        *,
        business_scope: Optional[str] = None,
    ) -> List[BusinessExceptionRisk]:
        """Return tenant-scoped SLA exceptions, overdue actions, and risks."""

    @abstractmethod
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
        """Execute a pre-authorized action in the authoritative host system."""
