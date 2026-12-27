"""
Agent Context Contract Service
AI-00.5 — Core logic for contract CRUD, versioning, baseline/delta, composition, and export.

Extends the accepted WP-07 CapsuleService architecture.
"""

import uuid
import json
import hashlib
import logging
import re
import time
from typing import List, Dict, Optional, Any, Tuple
from pathlib import Path
from datetime import datetime, timezone

from .contracts import (
    ContractType, ContractStatus,
    OperatingContract, ContractVersion,
    AgentContextBaseline, AgentContextAcknowledgement,
    AgentContextCapsule,
)
from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService

from .models import UNTRUSTED_DATA_NOTICE, escape_framing_delimiters

logger = logging.getLogger("vidurai.capsules.contract_service")


def _redact_secrets(text: str) -> str:
    """Redact secrets & PII using the canonical PIISanitizer (V-SEC-01)."""
    from vidurai.core.ingestion.sanitizer import sanitize_text
    return sanitize_text(text)


def _compute_content_hash(content: Dict[str, Any]) -> str:
    """Compute deterministic hash of contract content."""
    json_bytes = json.dumps(content, sort_keys=True).encode("utf-8")
    return hashlib.sha256(json_bytes).hexdigest()


class ContractService:
    """
    Manages operating contracts: Human, Project, and Agent Capability.
    Provides versioning, baseline generation, delta computation, and context composition.
    """

    def __init__(self, db: MemoryDatabase):
        self.db = db
        self.orchestration = OrchestrationService(db)

    # =========================================================================
    # Contract CRUD
    # =========================================================================

    def create_contract(
        self,
        contract_type: ContractType,
        name: str,
        scope: str,
        content: Dict[str, Any],
        changed_by: str,
        change_reason: str = "Initial creation",
        description: Optional[str] = None,
    ) -> OperatingContract:
        """Create a new contract in DRAFT status with its first version."""
        contract_id = str(uuid.uuid4())
        version_id = str(uuid.uuid4())
        content_hash = _compute_content_hash(content)

        # Insert contract
        future = self.db._enqueue("""
            INSERT INTO operating_contracts
            (contract_id, contract_type, name, scope, status, current_version, description)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            contract_id, contract_type.value, name, scope,
            ContractStatus.DRAFT.value, 1, description
        ))
        future.result()

        # Insert version
        future = self.db._enqueue("""
            INSERT INTO contract_versions
            (version_id, contract_id, version, previous_version, content, content_hash, changed_by, change_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            version_id, contract_id, 1, None,
            json.dumps(content, sort_keys=True), content_hash, changed_by, change_reason
        ))
        future.result()

        return OperatingContract(
            contract_id=contract_id,
            contract_type=contract_type,
            name=name,
            scope=scope,
            status=ContractStatus.DRAFT,
            current_version=1,
            description=description,
        )

    def activate_contract(self, contract_id: str) -> bool:
        """Activate a draft contract. Supersede any existing active contract with same type+scope."""
        contract = self.get_contract(contract_id)
        if not contract or contract.status != ContractStatus.DRAFT:
            return False

        # Supersede any currently active contract with same type+scope
        with self.db.get_connection_for_reading() as conn:
            existing = conn.execute(
                "SELECT contract_id FROM operating_contracts WHERE contract_type = ? AND scope = ? AND status = ? AND contract_id != ?",
                (contract.contract_type.value, contract.scope, ContractStatus.ACTIVE.value, contract_id)
            ).fetchall()

        for row in existing:
            future = self.db._enqueue(
                "UPDATE operating_contracts SET status = ? WHERE contract_id = ?",
                (ContractStatus.SUPERSEDED.value, row["contract_id"])
            )
            future.result()

        future = self.db._enqueue(
            "UPDATE operating_contracts SET status = ? WHERE contract_id = ?",
            (ContractStatus.ACTIVE.value, contract_id)
        )
        future.result()
        return True

    def supersede_contract(
        self,
        contract_id: str,
        new_content: Dict[str, Any],
        changed_by: str,
        change_reason: str,
    ) -> Optional[ContractVersion]:
        """Create a new version of a contract and return the new version."""
        contract = self.get_contract(contract_id)
        if not contract or contract.status not in (ContractStatus.ACTIVE, ContractStatus.DRAFT):
            return None

        new_version = contract.current_version + 1
        version_id = str(uuid.uuid4())
        content_hash = _compute_content_hash(new_content)

        # Insert new version
        future = self.db._enqueue("""
            INSERT INTO contract_versions
            (version_id, contract_id, version, previous_version, content, content_hash, changed_by, change_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            version_id, contract_id, new_version, contract.current_version,
            json.dumps(new_content, sort_keys=True), content_hash, changed_by, change_reason
        ))
        future.result()

        # Update contract version
        future = self.db._enqueue(
            "UPDATE operating_contracts SET current_version = ? WHERE contract_id = ?",
            (new_version, contract_id)
        )
        future.result()

        return ContractVersion(
            version_id=version_id,
            contract_id=contract_id,
            version=new_version,
            previous_version=contract.current_version,
            content=new_content,
            content_hash=content_hash,
            changed_by=changed_by,
            change_reason=change_reason,
        )

    def archive_contract(self, contract_id: str) -> bool:
        """Archive a contract."""
        future = self.db._enqueue(
            "UPDATE operating_contracts SET status = ? WHERE contract_id = ?",
            (ContractStatus.ARCHIVED.value, contract_id)
        )
        future.result()
        return True

    def get_contract(self, contract_id: str) -> Optional[OperatingContract]:
        """Get a contract by ID."""
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                "SELECT * FROM operating_contracts WHERE contract_id = ?", (contract_id,)
            ).fetchone()
        if not row:
            return None
        return OperatingContract(
            contract_id=row["contract_id"],
            contract_type=ContractType(row["contract_type"]),
            name=row["name"],
            scope=row["scope"],
            status=ContractStatus(row["status"]),
            current_version=row["current_version"],
            description=row["description"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_active_contract(self, contract_type: ContractType, scope: str) -> Optional[OperatingContract]:
        """Get the active contract for a given type and scope."""
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                "SELECT * FROM operating_contracts WHERE contract_type = ? AND scope = ? AND status = ?",
                (contract_type.value, scope, ContractStatus.ACTIVE.value)
            ).fetchone()
        if not row:
            return None
        return OperatingContract(
            contract_id=row["contract_id"],
            contract_type=ContractType(row["contract_type"]),
            name=row["name"],
            scope=row["scope"],
            status=ContractStatus(row["status"]),
            current_version=row["current_version"],
            description=row["description"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def get_contract_version(self, contract_id: str, version: Optional[int] = None) -> Optional[ContractVersion]:
        """Get a specific version of a contract. If version is None, get the latest."""
        with self.db.get_connection_for_reading() as conn:
            if version:
                row = conn.execute(
                    "SELECT * FROM contract_versions WHERE contract_id = ? AND version = ?",
                    (contract_id, version)
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT * FROM contract_versions WHERE contract_id = ? ORDER BY version DESC LIMIT 1",
                    (contract_id,)
                ).fetchone()
        if not row:
            return None
        return ContractVersion(
            version_id=row["version_id"],
            contract_id=row["contract_id"],
            version=row["version"],
            previous_version=row["previous_version"],
            content=json.loads(row["content"]),
            content_hash=row["content_hash"],
            changed_by=row["changed_by"],
            change_reason=row["change_reason"],
            created_at=row["created_at"],
        )

    def compare_versions(self, contract_id: str, v1: int, v2: int) -> Dict[str, Any]:
        """Compare two versions of a contract and return differences."""
        ver1 = self.get_contract_version(contract_id, v1)
        ver2 = self.get_contract_version(contract_id, v2)
        if not ver1 or not ver2:
            return {"error": "Version not found"}

        added = {}
        removed = {}
        changed = {}
        for key in set(list(ver1.content.keys()) + list(ver2.content.keys())):
            old_val = ver1.content.get(key)
            new_val = ver2.content.get(key)
            if old_val is None:
                added[key] = new_val
            elif new_val is None:
                removed[key] = old_val
            elif old_val != new_val:
                changed[key] = {"from": old_val, "to": new_val}

        return {
            "contract_id": contract_id,
            "from_version": v1,
            "to_version": v2,
            "added": added,
            "removed": removed,
            "changed": changed,
        }

    # =========================================================================
    # Baseline + Delta
    # =========================================================================

    def generate_baseline(
        self,
        project_scope: str,
        agent_role: str,
    ) -> Optional[AgentContextBaseline]:
        """Generate a baseline hash from the current state of all relevant contracts."""
        project_scope = self.orchestration.resolve_scope(project_scope)
        human = self.get_active_contract(ContractType.HUMAN, "global")
        project = self.get_active_contract(ContractType.PROJECT, project_scope)
        agent = self.get_active_contract(ContractType.AGENT_CAPABILITY, agent_role)

        h_ver = human.current_version if human else 0
        p_ver = project.current_version if project else 0
        a_ver = agent.current_version if agent else 0

        # Build a state snapshot from confirmed memories for this project
        state_hash = self._compute_project_state_hash(project_scope)

        baseline_data = {
            "human_contract_version": h_ver,
            "project_contract_version": p_ver,
            "agent_contract_version": a_ver,
            "state_snapshot_hash": state_hash,
        }
        baseline_hash = hashlib.sha256(
            json.dumps(baseline_data, sort_keys=True).encode("utf-8")
        ).hexdigest()

        baseline_id = str(uuid.uuid4())

        future = self.db._enqueue("""
            INSERT INTO agent_context_baselines
            (baseline_id, project_scope, human_contract_version, project_contract_version,
             agent_contract_version, state_snapshot_hash, baseline_hash)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            baseline_id, project_scope, h_ver, p_ver, a_ver, state_hash, baseline_hash
        ))
        future.result()

        return AgentContextBaseline(
            baseline_id=baseline_id,
            project_scope=project_scope,
            human_contract_version=h_ver,
            project_contract_version=p_ver,
            agent_contract_version=a_ver,
            state_snapshot_hash=state_hash,
            baseline_hash=baseline_hash,
        )

    def get_baseline_by_hash(self, baseline_hash: str) -> Optional[AgentContextBaseline]:
        """Look up a baseline by its hash."""
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                "SELECT * FROM agent_context_baselines WHERE baseline_hash = ? ORDER BY created_at DESC LIMIT 1",
                (baseline_hash,)
            ).fetchone()
        if not row:
            return None
        return AgentContextBaseline(
            baseline_id=row["baseline_id"],
            project_scope=row["project_scope"],
            human_contract_version=row["human_contract_version"],
            project_contract_version=row["project_contract_version"],
            agent_contract_version=row["agent_contract_version"],
            state_snapshot_hash=row["state_snapshot_hash"],
            baseline_hash=row["baseline_hash"],
            created_at=row["created_at"],
        )

    def compute_delta(
        self,
        known_baseline_hash: str,
        project_scope: str,
        agent_role: str,
    ) -> Dict[str, Any]:
        """Compute the delta between a known baseline and the current state."""
        old_baseline = self.get_baseline_by_hash(known_baseline_hash)
        if not old_baseline:
            return {"error": "Unknown baseline", "baseline_hash": known_baseline_hash}

        # Generate current baseline
        current = self.generate_baseline(project_scope, agent_role)
        if not current:
            return {"error": "Cannot generate current baseline"}

        if current.baseline_hash == known_baseline_hash:
            return {
                "status": "unchanged",
                "baseline_hash": known_baseline_hash,
                "current_hash": current.baseline_hash,
                "changes": [],
            }

        changes = []
        if old_baseline.human_contract_version != current.human_contract_version:
            changes.append({
                "type": "human_contract_updated",
                "from_version": old_baseline.human_contract_version,
                "to_version": current.human_contract_version,
            })
        if old_baseline.project_contract_version != current.project_contract_version:
            changes.append({
                "type": "project_contract_updated",
                "from_version": old_baseline.project_contract_version,
                "to_version": current.project_contract_version,
            })
        if old_baseline.agent_contract_version != current.agent_contract_version:
            changes.append({
                "type": "agent_contract_updated",
                "from_version": old_baseline.agent_contract_version,
                "to_version": current.agent_contract_version,
            })
        if old_baseline.state_snapshot_hash != current.state_snapshot_hash:
            changes.append({
                "type": "project_state_changed",
                "description": "Accepted project state has changed since last baseline",
            })

        return {
            "status": "changed",
            "baseline_hash": known_baseline_hash,
            "current_hash": current.baseline_hash,
            "changes": changes,
        }

    def _compute_project_state_hash(self, project_scope: str) -> str:
        """Hash governed state first; retain legacy memory state as migration fallback."""
        governed = self.orchestration.get_current_state(project_scope)
        if governed:
            return governed["content_hash"]
        with self.db.get_connection_for_reading() as conn:
            # Get confirmed/high-salience memories for this project scope
            rows = conn.execute("""
                SELECT m.id, m.gist, m.salience, m.tags, m.confirmation_status
                FROM memories m
                JOIN projects p ON m.project_id = p.id
                WHERE (p.path = ? OR p.project_uuid = ?)
                AND m.salience IN ('CRITICAL', 'HIGH')
                ORDER BY m.id
            """, (project_scope, project_scope)).fetchall()

        state_data = []
        for row in rows:
            state_data.append({
                "id": row["id"],
                "gist": row["gist"],
                "salience": row["salience"],
                "status": row["confirmation_status"],
            })
        return hashlib.sha256(
            json.dumps(state_data, sort_keys=True).encode("utf-8")
        ).hexdigest()

    # =========================================================================
    # Acknowledgement
    # =========================================================================

    def acknowledge_context(
        self,
        agent_id: str,
        client_id: str,
        project_scope: str,
        baseline_hash: str,
        context_hash: str,
    ) -> AgentContextAcknowledgement:
        """Record that an agent has consumed a context baseline."""
        ack_id = str(uuid.uuid4())

        # Upsert: replace existing ack for same agent+client+project
        future = self.db._enqueue("""
            INSERT OR REPLACE INTO agent_context_acknowledgements
            (acknowledgement_id, agent_id, client_id, project_scope, baseline_hash, last_context_hash)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (ack_id, agent_id, client_id, project_scope, baseline_hash, context_hash))
        future.result()

        return AgentContextAcknowledgement(
            acknowledgement_id=ack_id,
            agent_id=agent_id,
            client_id=client_id,
            project_scope=project_scope,
            baseline_hash=baseline_hash,
            last_context_hash=context_hash,
        )

    def get_acknowledgement(
        self, agent_id: str, client_id: str, project_scope: str
    ) -> Optional[AgentContextAcknowledgement]:
        """Get the most recent acknowledgement for an agent."""
        with self.db.get_connection_for_reading() as conn:
            row = conn.execute(
                "SELECT * FROM agent_context_acknowledgements WHERE agent_id = ? AND client_id = ? AND project_scope = ? ORDER BY acknowledged_at DESC LIMIT 1",
                (agent_id, client_id, project_scope)
            ).fetchone()
        if not row:
            return None
        return AgentContextAcknowledgement(
            acknowledgement_id=row["acknowledgement_id"],
            agent_id=row["agent_id"],
            client_id=row["client_id"],
            project_scope=row["project_scope"],
            baseline_hash=row["baseline_hash"],
            last_context_hash=row["last_context_hash"],
            acknowledged_at=row["acknowledged_at"],
        )

    # =========================================================================
    # Agent Context Capsule Composition
    # =========================================================================

    def compose_agent_context(
        self,
        project_scope: str,
        agent_role: str,
        task: Optional[Dict[str, Any]] = None,
        known_baseline_hash: Optional[str] = None,
    ) -> AgentContextCapsule:
        """
        Compose a complete Agent Context Capsule for a given project + role + task.
        If known_baseline_hash is provided, generate a delta capsule.
        """
        project_scope = self.orchestration.resolve_scope(project_scope)
        capsule_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        inclusion_log = []
        exclusion_log = []

        # 1. Gather contracts
        human_contract = self.get_active_contract(ContractType.HUMAN, "global")
        project_contract = self.get_active_contract(ContractType.PROJECT, project_scope)
        agent_contract = self.get_active_contract(ContractType.AGENT_CAPABILITY, agent_role)

        human_content = {}
        project_content = {}
        agent_content = {}

        if human_contract:
            ver = self.get_contract_version(human_contract.contract_id)
            if ver:
                human_content = ver.content
                inclusion_log.append({"section": "human_operating_rules", "reason": f"Active human contract v{ver.version}"})
        else:
            exclusion_log.append({"section": "human_operating_rules", "reason": "No active human contract found"})

        if project_contract:
            ver = self.get_contract_version(project_contract.contract_id)
            if ver:
                project_content = ver.content
                inclusion_log.append({"section": "project_contract", "reason": f"Active project contract v{ver.version} for {project_scope}"})
        else:
            exclusion_log.append({"section": "project_contract", "reason": f"No active project contract for {project_scope}"})

        if agent_contract:
            ver = self.get_contract_version(agent_contract.contract_id)
            if ver:
                agent_content = ver.content
                inclusion_log.append({"section": "agent_capabilities", "reason": f"Active agent contract v{ver.version} for role {agent_role}"})
        else:
            exclusion_log.append({"section": "agent_capabilities", "reason": f"No active agent contract for role {agent_role}"})

        # 2. Extract role-specific content
        human_rules = self._extract_human_rules(human_content, agent_role)
        frozen_decisions = project_content.get("frozen_decisions", [])
        project_constraints = self._extract_project_constraints(project_content, agent_role)
        capabilities = self._extract_capabilities(agent_content, agent_role)
        forbidden = self._extract_forbidden(agent_content, human_content)
        escalation = self._extract_escalation(agent_content)

        # 3. Prefer a governed state; legacy confirmed memories are migration fallback only.
        accepted_state = self.orchestration.get_current_state(project_scope)
        if accepted_state:
            inclusion_log.append({"section": "current_accepted_state", "reason": f"Governed state v{accepted_state['state_version']} confirmed by {accepted_state['confirmed_by']}"})
        else:
            accepted_state = self._build_accepted_state(project_scope)
            inclusion_log.append({"section": "current_accepted_state", "reason": "Legacy confirmed memories with CRITICAL/HIGH salience"})

        # 4. Unresolved items
        unresolved = self._build_unresolved(project_scope)
        if unresolved:
            inclusion_log.append({"section": "unresolved_items", "reason": f"{len(unresolved)} unresolved items found"})

        # 5. Task and Workflow Position
        task_section = self.orchestration.get_current_task(project_scope)
        if task:
            task_section = task
            inclusion_log.append({"section": "current_task", "reason": "Provided by requestor"})
        elif task_section.get("status") == "no_approved_task":
            inclusion_log.append({"section": "current_task", "reason": "No explicitly approved task exists"})
        else:
            inclusion_log.append({"section": "current_task", "reason": "Explicit governed approved task"})

        from vidurai.daemon.workflow import WorkLifecycleService
        workflow_position = WorkLifecycleService(self.db).get_workflow_position(project_scope)
        if workflow_position.get("phase"):
            inclusion_log.append({"section": "workflow_position", "reason": f"Current phase: {workflow_position['phase']}"})

        # 6. Generate baseline
        baseline = self.generate_baseline(project_scope, agent_role)
        baseline_hash = baseline.baseline_hash if baseline else "none"

        # 7. Delta computation if known baseline provided
        recent_delta = []
        if known_baseline_hash:
            delta = self.compute_delta(known_baseline_hash, project_scope, agent_role)
            recent_delta = delta.get("changes", [])

            if delta.get("status") == "changed":
                inclusion_log.append({"section": "recent_delta", "reason": f"Delta from baseline {known_baseline_hash[:12]}"})
            elif delta.get("status") == "unchanged":
                exclusion_log.append({"section": "unchanged_content", "reason": "Baseline unchanged, returning minimal delta"})

            # Omit unchanged arrays since the client holds the baseline
            changed_types = [c["type"] for c in recent_delta]

            if "human_contract_updated" not in changed_types:
                human_rules = {}
                exclusion_log.append({"section": "human_operating_rules", "reason": "Unchanged from baseline"})
            if "project_contract_updated" not in changed_types:
                frozen_decisions = []
                project_constraints = {}
                exclusion_log.append({"section": "project_contract", "reason": "Unchanged from baseline"})
            if "agent_contract_updated" not in changed_types:
                capabilities = {}
                forbidden = []
                escalation = []
                exclusion_log.append({"section": "agent_contract", "reason": "Unchanged from baseline"})
            if "state_snapshot_updated" not in changed_types:
                accepted_state = []
                unresolved = []
                exclusion_log.append({"section": "state_snapshot", "reason": "Unchanged from baseline"})

        # 8. Provenance
        provenance = {
            "human_contract": human_contract.contract_id if human_contract else None,
            "human_version": human_contract.current_version if human_contract else None,
            "project_contract": project_contract.contract_id if project_contract else None,
            "project_version": project_contract.current_version if project_contract else None,
            "agent_contract": agent_contract.contract_id if agent_contract else None,
            "agent_version": agent_contract.current_version if agent_contract else None,
        }

        # 9. Defense-in-depth sanitization of all sections via canonical PIISanitizer
        from vidurai.core.ingestion.sanitizer import sanitize_obj
        human_rules = sanitize_obj(human_rules)
        frozen_decisions = sanitize_obj(frozen_decisions)
        project_constraints = sanitize_obj(project_constraints)
        capabilities = sanitize_obj(capabilities)
        accepted_state = sanitize_obj(accepted_state)
        task_section = sanitize_obj(task_section)
        recent_delta = sanitize_obj(recent_delta)
        unresolved = sanitize_obj(unresolved)
        forbidden = sanitize_obj(forbidden)
        escalation = sanitize_obj(escalation)

        # 10. Build capsule
        capsule = AgentContextCapsule(
            capsule_id=capsule_id,
            project_scope=project_scope,
            agent_role=agent_role,
            task_id=task_section.get("task_id"),
            task_title=task_section.get("task_title", task_section.get("title")),
            task_objective=task_section.get("objective"),
            baseline_hash=baseline_hash,
            context_hash="",  # computed below
            human_operating_rules=human_rules,
            project_frozen_decisions=frozen_decisions,
            project_constraints=project_constraints,
            agent_capabilities=capabilities,
            current_accepted_state=accepted_state,
            current_task=task_section,
            workflow_position=workflow_position,
            recent_delta=recent_delta,
            unresolved_items=unresolved,
            forbidden_actions=forbidden,
            escalation_conditions=escalation,
            provenance=provenance,
            inclusion_log=inclusion_log,
            exclusion_log=exclusion_log,
            created_at=now,
        )

        capsule.context_hash = capsule.compute_hash()
        content_json = json.dumps(capsule.to_dict(), sort_keys=True)
        capsule.total_bytes = len(content_json.encode("utf-8"))
        capsule.total_items = (
            len(human_rules) + len(frozen_decisions) + len(project_constraints) +
            len(capabilities) + len(accepted_state) + len(unresolved) +
            len(forbidden) + len(escalation) + (1 if task_section else 0)
        )

        return capsule

    # =========================================================================
    # Authority Precedence Validation
    # =========================================================================

    def validate_authority_precedence(
        self,
        task_instructions: Dict[str, Any],
        project_scope: str,
        agent_role: str,
    ) -> List[Dict[str, str]]:
        """
        Check for drift: task instructions that conflict with higher-authority rules.
        Returns a list of warnings.
        """
        warnings = []

        human_contract = self.get_active_contract(ContractType.HUMAN, "global")
        project_contract = self.get_active_contract(ContractType.PROJECT, project_scope)
        agent_contract = self.get_active_contract(ContractType.AGENT_CAPABILITY, agent_role)

        # Check forbidden actions from human contract
        if human_contract:
            h_ver = self.get_contract_version(human_contract.contract_id)
            if h_ver:
                human_forbidden = h_ver.content.get("forbidden_actions", [])
                task_actions = task_instructions.get("allowed_scope", [])
                for action in task_actions:
                    action_lower = action.lower()
                    for hf in human_forbidden:
                        if hf.lower() in action_lower:
                            warnings.append({
                                "type": "authority_violation",
                                "severity": "critical",
                                "description": f"Task allows '{action}' but Human Operating Contract forbids '{hf}'",
                                "authority": "human_contract",
                            })

        # Check agent role boundaries
        if agent_contract:
            a_ver = self.get_contract_version(agent_contract.contract_id)
            if a_ver:
                agent_forbidden = a_ver.content.get("must_not", [])
                task_actions = task_instructions.get("allowed_scope", [])
                for action in task_actions:
                    action_lower = action.lower()
                    for af in agent_forbidden:
                        if af.lower() in action_lower:
                            warnings.append({
                                "type": "role_boundary_violation",
                                "severity": "high",
                                "description": f"Task allows '{action}' but agent role '{agent_role}' forbids '{af}'",
                                "authority": "agent_contract",
                            })

        # Check project frozen decisions
        if project_contract:
            p_ver = self.get_contract_version(project_contract.contract_id)
            if p_ver:
                project_forbidden = p_ver.content.get("forbidden_changes", [])
                task_scope = task_instructions.get("objective", "")
                for pf in project_forbidden:
                    if pf.lower() in task_scope.lower():
                        warnings.append({
                            "type": "frozen_decision_conflict",
                            "severity": "high",
                            "description": f"Task objective may conflict with project frozen rule: '{pf}'",
                            "authority": "project_contract",
                        })

        return warnings

    def detect_stale_baseline(
        self, known_baseline_hash: str, project_scope: str, agent_role: str
    ) -> bool:
        """Check if a known baseline is stale (contracts or state have changed)."""
        delta = self.compute_delta(known_baseline_hash, project_scope, agent_role)
        return delta.get("status") == "changed"

    # =========================================================================
    # Internal helpers
    # =========================================================================

    def _extract_human_rules(self, content: Dict[str, Any], role: str) -> Dict[str, Any]:
        """Extract human operating rules relevant to the given role."""
        rules = {}
        # Always include decision authority and approval boundaries
        for key in ["decision_authority", "approval_boundaries", "merge_push_release_policy",
                     "current_truth_policy", "escalation_conditions", "scope_change_policy",
                     "reporting_style"]:
            if key in content:
                rules[key] = content[key]
        # Role-specific inclusions
        if role in ("implementation_executor", "senior_engineering_reviewer"):
            for key in ["implementation_autonomy", "testing_philosophy"]:
                if key in content:
                    rules[key] = content[key]
        if role in ("research_narrative",):
            for key in ["research_validation_policy"]:
                if key in content:
                    rules[key] = content[key]
        return rules

    def _extract_project_constraints(self, content: Dict[str, Any], role: str) -> Dict[str, Any]:
        """Extract project constraints relevant to the role."""
        constraints = {}
        for key in ["architecture_summary", "technology_stack", "naming_and_branding",
                     "development_constraints", "known_limitations", "current_roadmap",
                     "accepted_work_packages"]:
            if key in content:
                constraints[key] = content[key]
        # Reviewer and executor get content/domain rules too
        if role in ["senior_engineering_reviewer", "implementation_executor"]:
            if "content_or_domain_rules" in content:
                constraints["content_or_domain_rules"] = content["content_or_domain_rules"]
        if role == "senior_engineering_reviewer":
            if "mission" in content:
                constraints["mission"] = content["mission"]
        return constraints

    def _extract_capabilities(self, content: Dict[str, Any], role: str) -> Dict[str, Any]:
        """Extract agent capabilities for the role."""
        caps = {}
        for key in ["capabilities", "must_not", "escalate"]:
            if key in content:
                caps[key] = content[key]
        return caps

    def _extract_forbidden(self, agent_content: Dict[str, Any], human_content: Dict[str, Any]) -> List[str]:
        """Combine forbidden actions from agent and human contracts."""
        forbidden = []
        forbidden.extend(agent_content.get("must_not", []))
        forbidden.extend(human_content.get("forbidden_actions", []))
        return sorted(set(forbidden))

    def _extract_escalation(self, agent_content: Dict[str, Any]) -> List[str]:
        """Extract escalation conditions from agent contract."""
        return agent_content.get("escalate", [])

    def _build_accepted_state(self, project_scope: str) -> Dict[str, Any]:
        """Build the current accepted project state from confirmed memories."""
        state = {
            "completed": [],
            "in_progress": [],
            "frozen": [],
            "unresolved": [],
            "recently_changed": [],
        }
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute("""
                SELECT m.gist, m.tags, m.salience, m.confirmation_status, m.created_at
                FROM memories m
                JOIN projects p ON m.project_id = p.id
                WHERE (p.path = ? OR p.project_uuid = ?)
                AND m.salience IN ('CRITICAL', 'HIGH')
                ORDER BY m.created_at DESC
                LIMIT 100
            """, (project_scope, project_scope)).fetchall()

        for row in rows:
            tags = (row["tags"] or "").lower()
            gist = _redact_secrets(row["gist"])
            entry = gist

            if "decision" in tags or "frozen" in tags:
                state["frozen"].append(entry)
            elif "complete" in tags or "accepted" in tags:
                state["completed"].append(entry)
            elif "progress" in tags or "current" in tags:
                state["in_progress"].append(entry)
            elif "unresolved" in tags or "contradict" in tags:
                state["unresolved"].append(entry)
            else:
                state["recently_changed"].append(entry)

        # Remove empty sections
        return {k: v for k, v in state.items() if v}

    def _build_unresolved(self, project_scope: str) -> List[Dict[str, Any]]:
        """Build list of unresolved items for a project."""
        items = []
        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute("""
                SELECT m.id, m.gist, m.tags, m.confirmation_status
                FROM memories m
                JOIN projects p ON m.project_id = p.id
                WHERE (p.path = ? OR p.project_uuid = ?)
                AND (m.tags LIKE '%unresolved%' OR m.tags LIKE '%contradict%'
                     OR m.confirmation_status = 'unconfirmed')
                AND m.salience IN ('CRITICAL', 'HIGH')
                ORDER BY m.created_at DESC
                LIMIT 20
            """, (project_scope, project_scope)).fetchall()

        for row in rows:
            items.append({
                "id": row["id"],
                "description": _redact_secrets(row["gist"]),
                "status": row["confirmation_status"] or "unresolved",
                "tags": row["tags"],
            })
        return items
