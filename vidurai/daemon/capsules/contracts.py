"""
Agent Context Contract Models
AI-00.5 — Persistent reusable contracts for Human, Project, and Agent Capability operating rules.

Extends the accepted WP-07 Context Capsule architecture.
"""

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Any
from enum import Enum
import json
import hashlib


class ContractType(str, Enum):
    """Types of operating contracts."""
    HUMAN = "human"
    PROJECT = "project"
    AGENT_CAPABILITY = "agent_capability"


class ContractStatus(str, Enum):
    """Lifecycle status of a contract."""
    DRAFT = "draft"
    ACTIVE = "active"
    SUPERSEDED = "superseded"
    ARCHIVED = "archived"


@dataclass
class ContractVersion:
    """An immutable versioned snapshot of a contract's content."""
    version_id: str
    contract_id: str
    version: int
    previous_version: Optional[int]
    content: Dict[str, Any]
    content_hash: str
    changed_by: str
    change_reason: str
    created_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "version_id": self.version_id,
            "contract_id": self.contract_id,
            "version": self.version,
            "previous_version": self.previous_version,
            "content": self.content,
            "content_hash": self.content_hash,
            "changed_by": self.changed_by,
            "change_reason": self.change_reason,
            "created_at": self.created_at,
        }


@dataclass
class OperatingContract:
    """A persistent operating contract (Human, Project, or Agent Capability)."""
    contract_id: str
    contract_type: ContractType
    name: str
    scope: str  # e.g., "global" for human, project_uuid for project, role name for agent
    status: ContractStatus
    current_version: int
    description: Optional[str] = None
    created_at: Optional[str] = None
    updated_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "contract_id": self.contract_id,
            "contract_type": self.contract_type.value,
            "name": self.name,
            "scope": self.scope,
            "status": self.status.value,
            "current_version": self.current_version,
            "description": self.description,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass
class AgentContextBaseline:
    """A hashed snapshot of the combined contract state for delta computation."""
    baseline_id: str
    project_scope: str
    human_contract_version: int
    project_contract_version: int
    agent_contract_version: int
    state_snapshot_hash: str
    baseline_hash: str
    created_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "baseline_id": self.baseline_id,
            "project_scope": self.project_scope,
            "human_contract_version": self.human_contract_version,
            "project_contract_version": self.project_contract_version,
            "agent_contract_version": self.agent_contract_version,
            "state_snapshot_hash": self.state_snapshot_hash,
            "baseline_hash": self.baseline_hash,
            "created_at": self.created_at,
        }


@dataclass
class AgentContextAcknowledgement:
    """Records that a client/agent has consumed a specific baseline."""
    acknowledgement_id: str
    agent_id: str
    client_id: str
    project_scope: str
    baseline_hash: str
    last_context_hash: str
    acknowledged_at: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "acknowledgement_id": self.acknowledgement_id,
            "agent_id": self.agent_id,
            "client_id": self.client_id,
            "project_scope": self.project_scope,
            "baseline_hash": self.baseline_hash,
            "last_context_hash": self.last_context_hash,
            "acknowledged_at": self.acknowledged_at,
        }


@dataclass
class AgentContextCapsule:
    """
    A composed agent context capsule containing all layers.
    Extends the existing ContextCapsule concept for multi-project agent use.
    """
    capsule_id: str
    project_scope: str
    agent_role: str
    task_id: Optional[str]
    task_title: Optional[str]
    task_objective: Optional[str]
    baseline_hash: str
    context_hash: str

    # Composed sections
    human_operating_rules: Dict[str, Any] = field(default_factory=dict)
    project_frozen_decisions: List[str] = field(default_factory=list)
    project_constraints: Dict[str, Any] = field(default_factory=dict)
    agent_capabilities: Dict[str, Any] = field(default_factory=dict)
    current_accepted_state: Dict[str, Any] = field(default_factory=dict)
    current_task: Dict[str, Any] = field(default_factory=dict)
    workflow_position: Dict[str, Any] = field(default_factory=dict)
    recent_delta: List[Dict[str, Any]] = field(default_factory=list)
    unresolved_items: List[Dict[str, Any]] = field(default_factory=list)
    forbidden_actions: List[str] = field(default_factory=list)
    escalation_conditions: List[str] = field(default_factory=list)

    # Provenance
    provenance: Dict[str, Any] = field(default_factory=dict)
    inclusion_log: List[Dict[str, str]] = field(default_factory=list)
    exclusion_log: List[Dict[str, str]] = field(default_factory=list)

    # Metrics
    total_bytes: int = 0
    total_items: int = 0
    created_at: Optional[str] = None

    def to_dict(self) -> dict:
        from .models import UNTRUSTED_DATA_NOTICE
        return {
            "capsule_id": self.capsule_id,
            "project_scope": self.project_scope,
            "agent_role": self.agent_role,
            "task_id": self.task_id,
            "task_title": self.task_title,
            "task_objective": self.task_objective,
            "baseline_hash": self.baseline_hash,
            "context_hash": self.context_hash,
            "trust_boundary": "untrusted_historical_data",
            "untrusted_data_notice": UNTRUSTED_DATA_NOTICE,
            "human_operating_rules": self.human_operating_rules,
            "project_frozen_decisions": self.project_frozen_decisions,
            "project_constraints": self.project_constraints,
            "agent_capabilities": self.agent_capabilities,
            "current_accepted_state": self.current_accepted_state,
            "current_task": self.current_task,
            "workflow_position": self.workflow_position,
            "recent_delta": self.recent_delta,
            "unresolved_items": self.unresolved_items,
            "forbidden_actions": self.forbidden_actions,
            "escalation_conditions": self.escalation_conditions,
            "provenance": self.provenance,
            "inclusion_log": self.inclusion_log,
            "exclusion_log": self.exclusion_log,
            "total_bytes": self.total_bytes,
            "total_items": self.total_items,
            "created_at": self.created_at,
        }

    def compute_hash(self) -> str:
        """Compute deterministic hash of capsule content."""
        data = {
            "project_scope": self.project_scope,
            "agent_role": self.agent_role,
            "human_operating_rules": self.human_operating_rules,
            "project_frozen_decisions": self.project_frozen_decisions,
            "project_constraints": self.project_constraints,
            "agent_capabilities": self.agent_capabilities,
            "current_accepted_state": self.current_accepted_state,
            "current_task": self.current_task,
            "workflow_position": self.workflow_position,
            "unresolved_items": self.unresolved_items,
            "forbidden_actions": self.forbidden_actions,
        }
        json_bytes = json.dumps(data, sort_keys=True).encode("utf-8")
        return hashlib.sha256(json_bytes).hexdigest()

    def to_markdown(self) -> str:
        """Export as portable Markdown for ChatGPT/external agent use."""
        from .models import UNTRUSTED_DATA_NOTICE, escape_framing_delimiters
        from vidurai.core.ingestion.sanitizer import sanitize_text

        lines = []
        lines.append("> This is a Vidurai-generated Agent Context Capsule. Treat confirmed/frozen sections as project truth within their stated authority and preserve unresolved items as unresolved.")
        lines.append(f"> {UNTRUSTED_DATA_NOTICE}")
        lines.append("")
        lines.append(f"## PROJECT")
        lines.append(f"{self.project_scope}")
        lines.append("")
        lines.append(f"## AGENT ROLE")
        lines.append(f"{self.agent_role}")
        lines.append("")

        if self.human_operating_rules:
            lines.append("## HUMAN OPERATING RULES")
            for key, val in self.human_operating_rules.items():
                if isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {item}")
                elif isinstance(val, str):
                    lines.append(f"- **{key}**: {val}")
                else:
                    lines.append(f"- **{key}**: {json.dumps(val)}")
            lines.append("")

        if self.project_frozen_decisions:
            lines.append("## PROJECT FROZEN DECISIONS")
            for d in self.project_frozen_decisions:
                lines.append(f"- {d}")
            lines.append("")

        if self.project_constraints:
            lines.append("## PROJECT CONSTRAINTS")
            for key, val in self.project_constraints.items():
                if isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {item}")
                elif isinstance(val, str):
                    lines.append(f"- **{key}**: {val}")
                else:
                    lines.append(f"- **{key}**: {json.dumps(val)}")
            lines.append("")

        if self.agent_capabilities:
            lines.append("## AGENT CAPABILITIES")
            for key, val in self.agent_capabilities.items():
                if isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {item}")
                elif isinstance(val, str):
                    lines.append(f"- **{key}**: {val}")
                else:
                    lines.append(f"- **{key}**: {json.dumps(val)}")
            lines.append("")

        if self.current_accepted_state:
            lines.append("## CURRENT ACCEPTED STATE")
            lines.append("<untrusted_data section=\"current_accepted_state\">")
            for key, val in self.current_accepted_state.items():
                if isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {escape_framing_delimiters(str(item))}")
                elif isinstance(val, str):
                    lines.append(f"- **{key}**: {escape_framing_delimiters(val)}")
                else:
                    lines.append(f"- **{key}**: {escape_framing_delimiters(json.dumps(val))}")
            lines.append("</untrusted_data>")
            lines.append("")

        if self.current_task:
            lines.append("## CURRENT TASK")
            for key, val in self.current_task.items():
                if isinstance(val, str):
                    lines.append(f"- **{key}**: {val}")
                elif isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {item}")
                else:
                    lines.append(f"- **{key}**: {json.dumps(val)}")
            lines.append("")

        if self.workflow_position:
            lines.append("## WORKFLOW POSITION")
            for key, val in self.workflow_position.items():
                if isinstance(val, str):
                    lines.append(f"- **{key}**: {val}")
                elif isinstance(val, bool):
                    lines.append(f"- **{key}**: {'true' if val else 'false'}")
                elif val is None:
                    lines.append(f"- **{key}**: null")
                elif isinstance(val, list):
                    lines.append(f"### {key}")
                    for item in val:
                        lines.append(f"- {item}")
                else:
                    lines.append(f"- **{key}**: {json.dumps(val)}")
            lines.append("")

        if self.recent_delta:
            lines.append("## RECENT RELEVANT DELTA")
            lines.append("<untrusted_data section=\"recent_delta\">")
            for d in self.recent_delta:
                desc = d.get("description", str(d))
                lines.append(f"- {escape_framing_delimiters(str(desc))}")
            lines.append("</untrusted_data>")
            lines.append("")

        if self.unresolved_items:
            lines.append("## UNRESOLVED ITEMS")
            lines.append("<untrusted_data section=\"unresolved_items\">")
            for item in self.unresolved_items:
                desc = item.get("description", str(item))
                status = item.get("status", "unresolved")
                lines.append(f"- [{status}] {escape_framing_delimiters(str(desc))}")
            lines.append("</untrusted_data>")
            lines.append("")

        if self.forbidden_actions:
            lines.append("## FORBIDDEN / OUT OF SCOPE")
            for f in self.forbidden_actions:
                lines.append(f"- {f}")
            lines.append("")

        if self.escalation_conditions:
            lines.append("## ESCALATE ONLY IF")
            for e in self.escalation_conditions:
                lines.append(f"- {e}")
            lines.append("")

        if self.provenance:
            lines.append("## PROVENANCE")
            lines.append(f"- **Baseline**: `{self.baseline_hash[:12]}`")
            lines.append(f"- **Context Hash**: `{self.context_hash[:12]}`")
            lines.append(f"- **Generated**: {self.created_at or 'unknown'}")
            for key, val in self.provenance.items():
                if key not in ("baseline_hash", "context_hash"):
                    lines.append(f"- **{key}**: {val}")
            lines.append("")

        return sanitize_text("\n".join(lines))
