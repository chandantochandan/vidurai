import json
import logging
from typing import Dict, Any, List, Optional
import time
from vidurai.storage.database import MemoryDatabase, SalienceLevel
from vidurai.daemon.mcp.permissions import PermissionManager, ClientAuthenticator

logger = logging.getLogger("vidurai.inspector.service")

class InspectorService:
    def __init__(self, db: MemoryDatabase, auth: ClientAuthenticator, perms: PermissionManager):
        self.db = db
        self.auth = auth
        self.perms = perms

    def log_audit(self, action: str, target_id: str, project_uuid: str, client_id: str, outcome: str, reason: str = ""):
        """Log an administrative action to the database."""
        query = """
            INSERT INTO inspector_audit_events (action, target_id, project_uuid, client_id, outcome, reason)
            VALUES (?, ?, ?, ?, ?, ?)
        """
        self.db._enqueue(query, (action, target_id, project_uuid, client_id, outcome, reason))

    def get_memories(self, project_path: str, offset: int = 0, limit: int = 50, filters: Dict[str, Any] = None) -> Dict[str, Any]:
        """Fetch paginated memories with optional filters."""
        if not filters:
            filters = {}

        conn = self.db.get_connection_for_reading()
        try:
            # Resolve project ID
            cursor = conn.execute("SELECT id FROM projects WHERE path = ?", (project_path,))
            row = cursor.fetchone()
            if not row:
                return {"items": [], "total": 0}
            project_id = row['id']

            query = "SELECT m.*, (SELECT COUNT(*) FROM human_annotations a WHERE a.memory_id = m.id) as annotation_count FROM memories m WHERE m.project_id = ?"
            params = [project_id]

            if filters.get("category"):
                query += " AND m.category = ?"
                params.append(filters["category"])
            if filters.get("confirmation_status"):
                query += " AND m.confirmation_status = ?"
                params.append(filters["confirmation_status"])

            # Free-text search
            if filters.get("q"):
                # Use FTS
                query = """
                    SELECT m.*, (SELECT COUNT(*) FROM human_annotations a WHERE a.memory_id = m.id) as annotation_count 
                    FROM memories m 
                    JOIN memories_fts f ON m.id = f.memory_id 
                    WHERE m.project_id = ? AND memories_fts MATCH ?
                """
                params = [project_id, filters["q"]]
                if filters.get("category"):
                    query += " AND m.category = ?"
                    params.append(filters["category"])
                if filters.get("confirmation_status"):
                    query += " AND m.confirmation_status = ?"
                    params.append(filters["confirmation_status"])
            
            # Count total
            count_query = query.replace("SELECT m.*, (SELECT COUNT(*) FROM human_annotations a WHERE a.memory_id = m.id) as annotation_count", "SELECT COUNT(*)")
            count_cursor = conn.execute(count_query, params)
            total = count_cursor.fetchone()[0]

            query += " ORDER BY m.created_at DESC LIMIT ? OFFSET ?"
            params.extend([limit, offset])

            cursor = conn.execute(query, params)
            items = [dict(row) for row in cursor.fetchall()]

            # Also fetch annotations if requested, or just include counts
            return {"items": items, "total": total}
        finally:
            conn.close()

    def update_memory_status(self, memory_id: int, new_status: str, reason: str, client_id: str, project_uuid: str) -> bool:
        """Update a memory's confirmation status and record state history."""
        conn = self.db.get_connection_for_reading()
        try:
            cursor = conn.execute("SELECT category, confirmation_status FROM memories WHERE id = ?", (memory_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Memory not found.")
            if row['category'] == 'evidence':
                raise ValueError("Cannot edit evidence.")
            previous_state = row['confirmation_status']
        finally:
            conn.close()

        queries = [
            ("UPDATE memories SET confirmation_status = ? WHERE id = ?", (new_status, memory_id)),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (memory_id, "update_status", client_id, reason, previous_state, new_status))
        ]
        future = self.db._enqueue_transaction(queries)
        success = future.result()
        if success:
            self.log_audit("update_memory_status", str(memory_id), project_uuid, client_id, "success", f"Changed from {previous_state} to {new_status}")
        else:
            self.log_audit("update_memory_status", str(memory_id), project_uuid, client_id, "failed", "Transaction failed")
        return success

    def add_annotation(self, memory_id: int, text: str, client_id: str, project_uuid: str) -> bool:
        """Add a human annotation to a memory."""
        queries = [
            ("INSERT INTO human_annotations (memory_id, client_id, annotation_text) VALUES (?, ?, ?)", (memory_id, client_id, text))
        ]
        future = self.db._enqueue_transaction(queries)
        success = future.result()
        if success:
            self.log_audit("add_annotation", str(memory_id), project_uuid, client_id, "success", "")
        return success

    def mark_contradictory(self, memory_id_1: int, memory_id_2: int, reason: str, client_id: str, project_uuid: str) -> bool:
        """Explicitly link two memories as contradictory."""
        queries = [
            ("INSERT INTO memory_contradictions (memory_id_1, memory_id_2, client_id, reason, status) VALUES (?, ?, ?, ?, 'unresolved')",
             (memory_id_1, memory_id_2, client_id, reason)),
            ("UPDATE memories SET confirmation_status = 'contradictory' WHERE id IN (?, ?)", (memory_id_1, memory_id_2)),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (memory_id_1, "mark_contradictory", client_id, f"Conflicts with {memory_id_2}: {reason}", "unknown", "contradictory")),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (memory_id_2, "mark_contradictory", client_id, f"Conflicts with {memory_id_1}: {reason}", "unknown", "contradictory"))
        ]
        future = self.db._enqueue_transaction(queries)
        success = future.result()
        if success:
            self.log_audit("mark_contradictory", f"{memory_id_1},{memory_id_2}", project_uuid, client_id, "success", reason)
        return success

    def resolve_contradiction(self, contradiction_id: int, accepted_memory_id: int, reason: str, client_id: str, project_uuid: str) -> bool:
        """Resolve a contradiction by choosing one memory."""
        conn = self.db.get_connection_for_reading()
        try:
            cursor = conn.execute("SELECT memory_id_1, memory_id_2 FROM memory_contradictions WHERE id = ?", (contradiction_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Contradiction not found.")
            if accepted_memory_id not in (row['memory_id_1'], row['memory_id_2']):
                raise ValueError("Accepted memory must be one of the contradictory records.")
            rejected_memory_id = row['memory_id_2'] if accepted_memory_id == row['memory_id_1'] else row['memory_id_1']
        finally:
            conn.close()

        queries = [
            ("UPDATE memory_contradictions SET status = 'resolved', accepted_memory_id = ? WHERE id = ?", (accepted_memory_id, contradiction_id)),
            ("UPDATE memories SET confirmation_status = 'confirmed' WHERE id = ?", (accepted_memory_id,)),
            ("UPDATE memories SET confirmation_status = 'rejected' WHERE id = ?", (rejected_memory_id,)),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (accepted_memory_id, "resolve_contradiction", client_id, reason, "contradictory", "confirmed")),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (rejected_memory_id, "resolve_contradiction", client_id, reason, "contradictory", "rejected"))
        ]
        future = self.db._enqueue_transaction(queries)
        success = future.result()
        if success:
            self.log_audit("resolve_contradiction", str(contradiction_id), project_uuid, client_id, "success", f"Accepted {accepted_memory_id}")
        return success

    def supersede_memory(self, memory_id: int, new_gist: str, new_category: str, client_id: str, project_path: str, project_uuid: str, *, source_status: str = "user_confirmed", human_confirmed: bool = True) -> bool:
        """Supersede a memory with a new interpretation (enforces V-CORE-01 epistemic firewall)."""
        from vidurai.storage.database import EpistemicViolationError, normalize_epistemic_status
        conn = self.db.get_connection_for_reading()
        try:
            cursor = conn.execute("SELECT project_id, verbatim, event_type, file_path, line_number, tags, category, confirmation_status FROM memories WHERE id = ?", (memory_id,))
            row = cursor.fetchone()
            if not row:
                raise ValueError("Memory not found.")
            if row['category'] == 'evidence':
                raise ValueError("Cannot supersede evidence.")
            target_norm = normalize_epistemic_status(row['confirmation_status'])
            src_norm = normalize_epistemic_status(source_status)
            if target_norm in {"observed", "user_confirmed"} and src_norm == "ai_inferred" and not human_confirmed:
                raise EpistemicViolationError(
                    f"Cannot supersede '{target_norm}' memory {memory_id} with unconfirmed 'ai_inferred' interpretation."
                )
        finally:
            conn.close()

        # 1. Insert new memory
        new_memory_id = self.db.store_memory(
            project_path=project_path,
            verbatim=row['verbatim'],
            gist=new_gist,
            salience=SalienceLevel.HIGH,
            event_type=row['event_type'],
            file_path=row['file_path'],
            line_number=row['line_number'],
            tags=json.loads(row['tags']) if row['tags'] else None
        )
        
        # 2. Update category of the new memory (store_memory uses default 'evidence')
        # 3. Mark old memory as superseded
        queries = [
            ("UPDATE memories SET category = ?, confirmation_status = 'confirmed' WHERE id = ?", (new_category, new_memory_id)),
            ("UPDATE memories SET confirmation_status = 'superseded', superseded_by = ? WHERE id = ?", (new_memory_id, memory_id)),
            ("INSERT INTO memory_state_history (memory_id, action, client_id, reason, previous_state, new_state) VALUES (?, ?, ?, ?, ?, ?)",
             (memory_id, "supersede", client_id, f"Superseded by {new_memory_id}", "confirmed", "superseded"))
        ]
        future = self.db._enqueue_transaction(queries)
        success = future.result()
        if success:
            self.log_audit("supersede_memory", str(memory_id), project_uuid, client_id, "success", f"Superseded by {new_memory_id}")
        return success

    def get_capsules(self, project_path: str, branch: str) -> List[Dict[str, Any]]:
        conn = self.db.get_connection_for_reading()
        try:
            cursor = conn.execute("SELECT id FROM projects WHERE path = ?", (project_path,))
            row = cursor.fetchone()
            if not row:
                return []
            project_id = row['id']
            # Actually capsules are keyed by project_uuid. We need to get project_uuid.
            cursor = conn.execute("SELECT project_uuid FROM projects WHERE id = ?", (project_id,))
            uuid_row = cursor.fetchone()
            if not uuid_row or not uuid_row['project_uuid']:
                return []
            
            p_uuid = uuid_row['project_uuid']
            cursor = conn.execute("SELECT * FROM context_capsules WHERE project_uuid = ? AND branch = ? ORDER BY created_at DESC LIMIT 100", (p_uuid, branch))
            return [dict(r) for r in cursor.fetchall()]
        finally:
            conn.close()

    def list_clients(self) -> List[Dict[str, Any]]:
        """Return list of clients and their permissions."""
        clients = self.auth.list_clients()
        permissions = self.perms.list_clients()
        
        result = []
        for client in clients:
            result.append({
                "client_id": client,
                "permissions": permissions.get(client, []),
                "active": True
            })
        return result

    def revoke_client(self, client_id: str, admin_client_id: str) -> bool:
        """Revoke a client's credential entirely."""
        if self.auth.revoke(client_id):
            self.perms.revoke(client_id)
            self.log_audit("revoke_client", client_id, "global", admin_client_id, "success", "Credential revoked")
            return True
        return False

    def get_project_drag_findings(self, project_scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Inspector read path for advisory DRAG-01 findings."""
        from vidurai.daemon.project_drag import ProjectDragService
        return ProjectDragService(self.db).get_findings(project_scope, task_id)

    def resolve_project_drag_finding(self, finding_id: str, resolution: str, actor: str, reason: str, provenance: str) -> Dict[str, Any]:
        """Persist human resolution without changing a task or agent state."""
        from vidurai.daemon.project_drag import ProjectDragService
        result = ProjectDragService(self.db).resolve_finding(finding_id, resolution, actor, reason, provenance)
        self.log_audit("resolve_project_drag_finding", finding_id, result["project"], actor, "success", reason)
        return result

    def get_task_health(self, project_scope: str, task_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """Inspector readiness for DRAG-02 health without UI redesign."""
        from vidurai.daemon.drag_live import LiveDragService
        return LiveDragService(self.db).get_task_health(project_scope, task_id)

    def get_active_drag_advisories(self, project_scope: str, task_id: Optional[str] = None) -> List[Dict[str, Any]]:
        from vidurai.daemon.drag_live import LiveDragService
        return LiveDragService(self.db).active_advisories(project_scope, task_id)

    def get_task_work_monitoring(self, project_scope: str, task_id: str) -> Dict[str, Any]:
        """ORCH-01 backend monitoring view; UI remains out of scope."""
        from vidurai.daemon.workflow import WorkLifecycleService
        return WorkLifecycleService(self.db).monitoring_view(project_scope, task_id)
