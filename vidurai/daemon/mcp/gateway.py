import sys
import json
import logging
import anyio
import uuid
import os
import asyncio
import time
from typing import Optional, Dict, Any, List

from mcp.server import Server
import mcp.types as types
from mcp.server.stdio import stdio_server

from vidurai.daemon.mcp.permissions import PermissionManager, Permission, ClientAuthenticator
from vidurai.storage.database import MemoryDatabase, SalienceLevel
from vidurai.vismriti_memory import VismritiMemory
from vidurai.daemon.ingestion import ingest_class1_evidence

logger = logging.getLogger("vidurai.mcp.gateway")

class MCPGateway:
    """MCP Gateway for Vidurai"""
    
    def __init__(self, client_id: str, token: str, db_path: Optional[str] = None, config_dir: Optional[Any] = None):
        self.server = Server("vidurai-mcp")
        self.permission_manager = PermissionManager(config_dir)
        self.authenticator = ClientAuthenticator(config_dir)
        self.db_path = db_path
        self.client_id = client_id
        self.token = token
        
        # Immediate authentication check
        if not self.authenticator.verify(self.client_id, self.token):
            logger.critical(f"MCP Gateway failed authentication for client '{self.client_id}'")
            raise ValueError("Authentication failed")
            
        # Setup MCP handlers
        self.server.add_request_handler("tools/list", types.PaginatedRequestParams, self.list_tools)
        self.server.add_request_handler("tools/call", types.CallToolRequestParams, self.call_tool_with_safeguards)
        
    def _get_db(self) -> MemoryDatabase:
        return MemoryDatabase(self.db_path)

    def _check_auth_active(self) -> bool:
        """Check if the client's token is still valid (not revoked)."""
        # Force reload to see changes from disk
        self.authenticator._load()
        return self.authenticator.verify(self.client_id, self.token)

    def _verify_permission(self, permission: Permission, project_scope: str, operation: str) -> bool:
        """Verify permission for the authenticated client and record audit."""
        # Force reload permissions
        self.permission_manager._load()
        has_perm = self.permission_manager.has_permission(self.client_id, permission)
        outcome = "granted" if has_perm else "denied"
        self.permission_manager.audit(
            client_id=self.client_id,
            operation=operation,
            project_scope=project_scope,
            permission=permission.value,
            outcome=outcome,
            reason="Verified via PermissionManager" if has_perm else "Lacks permission"
        )
        return has_perm

    def _owned_session(self, session_id: str, project_scope: str, role: Optional[str] = None):
        """Return a caller-owned active session bound to the resolved project."""
        from vidurai.daemon.orchestration import OrchestrationService
        service = OrchestrationService(self._get_db())
        scope = service.resolve_scope(project_scope)
        session = service.get_session(session_id)
        if not session or session["client_id"] != self.client_id:
            return None
        if session["project_scope"] != scope or session["session_state"] == "closed":
            return None
        if role and session["role"] != role:
            return None
        return session

    def _handoff_access(self, project_scope: str, handoff_id: str):
        """Bind operational handoff reads to this client's project/task session."""
        from vidurai.daemon.orchestration import OrchestrationService
        service = OrchestrationService(self._get_db())
        scope = service.resolve_scope(project_scope)
        handoff = service.get_handoff(handoff_id)
        if not handoff or handoff["project_scope"] != scope:
            return None
        with self._get_db().get_connection_for_reading() as conn:
            session = conn.execute(
                """SELECT * FROM agent_sessions
                   WHERE client_id=? AND project_scope=? AND task_id=?
                     AND session_state!='closed'
                   ORDER BY last_seen DESC LIMIT 1""",
                (self.client_id, scope, handoff["task_id"]),
            ).fetchone()
        if not session:
            return None
        session = dict(session)
        if session["role"] != handoff["to_role"] and session["session_id"] != handoff["from_session_id"]:
            return None
        return handoff

    async def list_tools(self, ctx, params: types.PaginatedRequestParams | None = None) -> types.ListToolsResult:
        if not self._check_auth_active():
            raise RuntimeError("Authentication revoked during active session")
            
        tools = [
            types.Tool(
                name="get_project_context",
                description="Get identity and active status for a Vidurai project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string", "description": "Absolute path to the project root"}
                    },
                    "required": ["project_path"]
                }
            ),
            types.Tool(
                name="search_memories",
                description="Search relevant confirmed memory retrieval.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string", "description": "Absolute path to the project root"},
                        "query": {"type": "string", "description": "Search query text"}
                    },
                    "required": ["project_path", "query"]
                }
            ),
            types.Tool(
                name="create_evidence",
                description="Produce evidence for a Vidurai project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string", "description": "Absolute path to the project root"},
                        "content": {"type": "string", "description": "Evidence content string"},
                        "source": {"type": "string"},
                        "event_id": {"type": "string"},
                        "timestamp": {"type": "integer"}
                    },
                    "required": ["project_path", "content", "source"]
                }
            ),
            types.Tool(
                name="request_capsule_preview",
                description="Request a Context Capsule preview for a given task and category list.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "task": {"type": "string"},
                        "requested_categories": {
                            "type": "array",
                            "items": {"type": "string"}
                        },
                        "max_items": {"type": "integer"}
                    },
                    "required": ["project_path", "task", "requested_categories"]
                }
            ),
            types.Tool(
                name="get_capsule_status",
                description="Get the status of a requested Context Capsule.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "capsule_id": {"type": "string"}
                    },
                    "required": ["capsule_id"]
                }
            ),
            types.Tool(
                name="consume_capsule",
                description="Consume an approved Context Capsule.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "capsule_id": {"type": "string"}
                    },
                    "required": ["capsule_id"]
                }
            ),
            types.Tool(
                name="approve_capsule",
                description="Approve a Context Capsule preview for delivery.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "capsule_id": {"type": "string"}
                    },
                    "required": ["capsule_id"]
                }
            ),
            types.Tool(
                name="reject_capsule",
                description="Reject a Context Capsule preview.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "capsule_id": {"type": "string"}
                    },
                    "required": ["capsule_id"]
                }
            ),
            types.Tool(
                name="get_agent_context",
                description="Get a composed Agent Context Capsule for a project, role, and task.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string", "description": "Absolute path or project scope identifier"},
                        "agent_role": {"type": "string", "description": "Agent role (e.g., implementation_executor, research_narrative, senior_engineering_reviewer)"},
                        "task": {"type": "object", "description": "Optional task details with task_id, task_title, objective, etc."},
                        "known_baseline_hash": {"type": "string", "description": "Optional known baseline hash for delta mode"}
                    },
                    "required": ["project_path", "agent_role"]
                }
            ),
            types.Tool(
                name="get_context_delta",
                description="Get only the changes since a known baseline.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "agent_role": {"type": "string"},
                        "known_baseline_hash": {"type": "string"}
                    },
                    "required": ["project_path", "agent_role", "known_baseline_hash"]
                }
            ),
            types.Tool(
                name="acknowledge_context",
                description="Acknowledge that an agent has consumed a context baseline.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "agent_id": {"type": "string"},
                        "baseline_hash": {"type": "string"},
                        "context_hash": {"type": "string"}
                    },
                    "required": ["project_path", "agent_id", "baseline_hash", "context_hash"]
                }
            ),
            types.Tool(
                name="get_project_operating_contract",
                description="Get the active operating contract for a project.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"}
                    },
                    "required": ["project_path"]
                }
            ),
            types.Tool(
                name="get_agent_capability_contract",
                description="Get the active capability contract for an agent role.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "agent_role": {"type": "string"}
                    },
                    "required": ["project_path", "agent_role"]
                }
            ),
            types.Tool(
                name="establish_reviewer_session",
                description="Establish or resume a reviewer session for a ready review handoff.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "task_id": {"type": "string"},
                        "reviewer_role": {"type": "string"},
                        "handoff_id": {"type": "string"},
                        "reviewer_client_id": {"type": "string"},
                        "reviewer_agent_identity": {"type": "string"}
                    },
                    "required": ["project_path", "task_id", "reviewer_role", "handoff_id", "reviewer_client_id", "reviewer_agent_identity"]
                }
            )
        ]
        tools.extend([
            types.Tool(name="get_current_project_state", description="Get the governed Current Accepted State for a project.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="get_current_task", description="Get the explicitly approved current task, or an explicit none result.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="get_agent_session", description="Get a registered agent session.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "session_id": {"type": "string"}}, "required": ["project_path", "session_id"]}),
            types.Tool(name="get_handoff", description="Get a governed handoff capsule with evidence separated from claims.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "handoff_id": {"type": "string"}}, "required": ["project_path", "handoff_id"]}),
            types.Tool(name="get_project_drag_findings", description="Get persisted advisory project-drag findings; read-only.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "task_id": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="get_task_drag_assessment", description="Return a non-persisted deterministic advisory task assessment; read-only.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "task_id": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="get_task_health", description="Get persisted checkpoint-driven advisory task health; read-only.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "task_id": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="get_active_drag_advisories", description="Get unresolved advisory findings for a project/task; read-only.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "task_id": {"type": "string"}}, "required": ["project_path"]}),
            types.Tool(name="submit_work_report", description="Submit an executor completion claim; requires scoped report-work permission.", inputSchema={"type": "object", "properties": {"project_path": {"type":"string"},"session_id":{"type":"string"},"claim":{"type":"object"}}, "required":["project_path","session_id","claim"]}),
            types.Tool(name="get_my_assignment", description="Get this client's governed assignment and bounded delta.", inputSchema={"type":"object","properties":{"project_path":{"type":"string"},"role":{"type":"string"}},"required":["project_path","role"]}),
            types.Tool(name="get_pending_handoffs", description="Get pending handoffs for an assigned role.", inputSchema={"type":"object","properties":{"project_path":{"type":"string"},"role":{"type":"string"}},"required":["project_path","role"]}),
            types.Tool(name="submit_review_report", description="Submit a reviewer result for a ready Work Completion handoff.", inputSchema={"type":"object","properties":{"project_path":{"type":"string"},"session_id":{"type":"string"},"handoff_id":{"type":"string"},"review":{"type":"object"}},"required":["project_path","session_id","handoff_id","review"]}),
            types.Tool(name="acknowledge_handoff", description="Record delivery of an assigned handoff; report-work/report-review may acknowledge only their own role-bound handoff.", inputSchema={"type": "object", "properties": {"project_path": {"type": "string"}, "handoff_id": {"type": "string"}, "session_id": {"type": "string"}}, "required": ["project_path", "handoff_id", "session_id"]}),
            types.Tool(
                name="get_project_brief",
                description="Get the unified Project Continuity Brief (state, tasks, decisions, blockers, contradictions, handoffs, drag advisories, next steps).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "branch": {"type": "string"},
                        "budget": {"type": "string", "enum": ["small", "medium", "large"]},
                        "use_local_ai": {"type": "boolean"},
                    },
                    "required": ["project_path"],
                },
            ),
            types.Tool(
                name="list_project_decisions",
                description="List structured project ADR decisions (active by default).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "include_superseded": {"type": "boolean"},
                        "scope": {"type": "string"},
                    },
                    "required": ["project_path"],
                },
            ),
            types.Tool(
                name="record_project_decision",
                description="Record a governed project ADR decision (enforces epistemic firewall; requires memory-mutation).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                        "statement": {"type": "string"},
                        "rationale": {"type": "string"},
                        "alternatives_rejected": {"type": "array", "items": {"type": "string"}},
                        "scope": {"type": "string"},
                        "reconsider_when": {"type": "string"},
                        "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        "supersedes_id": {"type": "integer"},
                        "human_confirmed": {"type": "boolean"},
                    },
                    "required": ["project_path", "statement", "rationale"],
                },
            ),
            types.Tool(
                name="get_memory_hygiene_report",
                description="Read-only Vismriti 3.0 dry-run hygiene report (active count, protected decisions, duplicate clusters, archival candidates, open contradictions, recent forgetting ledger entries).",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "project_path": {"type": "string"},
                    },
                    "required": ["project_path"],
                },
            ),
        ])
        return types.ListToolsResult(tools=tools)

    async def call_tool_with_safeguards(self, ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        """Wrapper to enforce session auth, size limits, and timeouts."""
        if not self._check_auth_active():
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Authentication revoked.")])
            
        # Size limit check (simulate by checking args length since we can't easily intercept raw stdio bytes here)
        args_str = json.dumps(params.arguments or {})
        if len(args_str) > 1024 * 1024:  # 1MB limit
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Payload exceeds maximum size limit (1MB).")])
            
        try:
            # 30 second timeout for any tool call
            return await asyncio.wait_for(self.call_tool(ctx, params), timeout=30.0)
        except asyncio.TimeoutError:
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Request timed out.")])
        except asyncio.CancelledError:
            logger.info("Request cancelled by client disconnect")
            raise

    async def call_tool(self, ctx, params: types.CallToolRequestParams) -> types.CallToolResult:
        name = params.name
        args = params.arguments or {}
        
        project_path = args.get("project_path")
        
        if not project_path:
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: project_path is required.")])

        if project_path == "." or not project_path.strip():
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Ambiguous project scope. Absolute path or explicit scope required.")])

        contract_tools = {
            "get_agent_context",
            "get_context_delta",
            "acknowledge_context",
            "get_project_operating_contract",
            "get_agent_capability_contract", "get_current_project_state", "get_current_task",
            "get_agent_session", "get_handoff", "get_project_drag_findings", "get_task_drag_assessment", "get_task_health", "get_active_drag_advisories", "submit_work_report", "submit_review_report", "get_my_assignment", "get_pending_handoffs", "acknowledge_handoff", "establish_reviewer_session",
            "get_project_brief", "list_project_decisions", "record_project_decision",
            "get_memory_hygiene_report",
        }

        if name not in contract_tools and not project_path.startswith("/"):
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Ambiguous project scope. Absolute path required for this tool.")])

        try:
            if name == "get_current_project_state":
                from vidurai.daemon.orchestration import OrchestrationService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                state = OrchestrationService(self._get_db()).get_current_state(project_path)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(state or {"status": "no_governed_state"}))])

            elif name == "get_current_task":
                from vidurai.daemon.orchestration import OrchestrationService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                task = OrchestrationService(self._get_db()).get_current_task(project_path)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(task))])

            elif name == "get_agent_session":
                from vidurai.daemon.orchestration import OrchestrationService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                session = self._owned_session(args.get("session_id", ""), project_path)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(session or {"status": "not_found"}))])

            elif name == "get_handoff":
                from vidurai.daemon.orchestration import OrchestrationService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                handoff = self._handoff_access(project_path, args.get("handoff_id", ""))
                if not handoff:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: handoff is not assigned to this client session.")])
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(handoff))])

            elif name == "get_project_drag_findings":
                from vidurai.daemon.project_drag import ProjectDragService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                findings = ProjectDragService(self._get_db()).get_findings(project_path, args.get("task_id"))
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"findings": findings}))])

            elif name == "get_task_drag_assessment":
                from vidurai.daemon.project_drag import ProjectDragService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                assessment = ProjectDragService(self._get_db()).assess(project_path, args.get("task_id"), persist=False)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(assessment))])

            elif name == "get_task_health":
                from vidurai.daemon.drag_live import LiveDragService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                health = LiveDragService(self._get_db()).get_task_health(project_path, args.get("task_id"))
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(health or {"status": "unavailable"}))])

            elif name == "get_active_drag_advisories":
                from vidurai.daemon.drag_live import LiveDragService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                advisories = LiveDragService(self._get_db()).active_advisories(project_path, args.get("task_id"))
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"advisories": advisories}))])

            elif name == "submit_work_report":
                from vidurai.daemon.workflow import WorkLifecycleService
                if not self._verify_permission(Permission.REPORT_WORK, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                session = self._owned_session(args.get("session_id", ""), project_path, "implementation_executor")
                if not session or not session.get("task_id"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: report-work is limited to the caller's own project task session.")])
                report = WorkLifecycleService(self._get_db()).submit_completion(args["session_id"], args["claim"], "MCP report-work: " + self.client_id)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(report))])

            elif name in {'get_my_assignment','get_pending_handoffs'}:
                from vidurai.daemon.workflow import WorkLifecycleService
                if not self._verify_permission(Permission.READ_ONLY, project_path, name): return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: Permission denied.')])
                service=WorkLifecycleService(self._get_db())
                try:
                    result=service.assignment(self.client_id,project_path,args['role']) if name=='get_my_assignment' else service.pending_handoffs(self.client_id,project_path,args['role'])
                except ValueError:
                    return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: no authorised session for project and role.')])
                if isinstance(result, dict) and result.get('status') in {'wrong_role','unauthorized'}:
                    return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: assignment is not authorised for this client, project, and role.')])
                return types.CallToolResult(is_error=False,content=[types.TextContent(type='text',text=json.dumps(result))])
            elif name == 'submit_review_report':
                from vidurai.daemon.workflow import WorkLifecycleService
                from vidurai.daemon.orchestration import OrchestrationService
                if not self._verify_permission(Permission.REPORT_REVIEW, project_path, name): return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: Permission denied.')])
                s=self._owned_session(args['session_id'],project_path,'senior_engineering_reviewer'); h=OrchestrationService(self._get_db()).get_handoff(args['handoff_id'])
                scope=OrchestrationService(self._get_db()).resolve_scope(project_path)
                if not s or not h or h['project_scope'] != scope or h['task_id'] != s.get('task_id') or h['handoff_type'] != 'review' or not h['content'].get('completion_handoff_id') or h['status'] not in {'ready','acknowledged'} or h['to_role'] != 'senior_engineering_reviewer': return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: invalid reviewer session, project, task, or handoff.')])
                if args['review'].get('result') not in {'pass','fail','needs_change'}: return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text='Error: invalid review result.')])
                try:
                    result=WorkLifecycleService(self._get_db()).submit_review(self.client_id, args['session_id'],args['handoff_id'],args['review'],'MCP report-review: '+self.client_id)
                    return types.CallToolResult(is_error=False,content=[types.TextContent(type='text',text=json.dumps(result))])
                except ValueError as e:
                    return types.CallToolResult(is_error=True,content=[types.TextContent(type='text',text=f"Error: {str(e)}")])

            elif name == "establish_reviewer_session":
                from vidurai.daemon.workflow import WorkLifecycleService
                if not self._verify_permission(Permission.ORCHESTRATE, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                try:
                    result = WorkLifecycleService(self._get_db()).establish_reviewer_session(
                        project_path, args['task_id'], args['reviewer_role'], args['handoff_id'], args['reviewer_client_id'], args['reviewer_agent_identity']
                    )
                    return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(result))])
                except ValueError as e:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: {str(e)}")])

            elif name == "acknowledge_handoff":
                from vidurai.daemon.orchestration import OrchestrationService
                session = self._owned_session(args.get("session_id", ""), project_path)
                scoped = bool(session) and (
                    (session["role"] == "implementation_executor" and self._verify_permission(Permission.REPORT_WORK, project_path, name))
                    or (session["role"] == "senior_engineering_reviewer" and self._verify_permission(Permission.REPORT_REVIEW, project_path, name))
                )
                if not scoped and not self._verify_permission(Permission.MEMORY_MUTATION, project_path, name):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                handoff = self._handoff_access(project_path, args.get("handoff_id", ""))
                if not session or not handoff or handoff["task_id"] != session.get("task_id") or handoff["status"] != "ready":
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: handoff is not active and assigned to this session.")])
                result = OrchestrationService(self._get_db()).acknowledge_handoff(args.get("handoff_id", ""), args.get("session_id", ""))
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(result))])

            elif name == "get_project_context":
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_project_context"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                db = self._get_db()
                project_id = db.get_or_create_project(project_path)
                with db.get_connection_for_reading() as conn:
                    row = conn.execute("SELECT project_uuid, path FROM projects WHERE id = ?", (project_id,)).fetchone()

                if not row:
                    return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "Project not found"}))])

                from vidurai.daemon.capsules.compiler import ContextCompiler
                from vidurai.daemon.capsules.models import UNTRUSTED_DATA_NOTICE
                compiled = ContextCompiler(db).compile(
                    project_path=project_path,
                    project_uuid=row[0],
                    query=str(args.get("query") or ""),
                    budget=args.get("budget") or "medium",
                )

                metadata = {
                    "disclosure": "Context supplied via Vidurai MCP Gateway",
                    "trust_boundary": "untrusted_historical_data",
                    "untrusted_data_notice": UNTRUSTED_DATA_NOTICE,
                    "client": self.client_id,
                    "permission": "read-only",
                    "budget_tier": compiled.budget_tier,
                    "content_hash": compiled.content_hash,
                }
                return types.CallToolResult(
                    is_error=False,
                    content=[
                        types.TextContent(
                            type="text",
                            text=json.dumps({
                                "uuid": row[0],
                                "path": row[1],
                                "status": "active",
                                "compiled_context": compiled.to_dict(),
                                "_metadata": metadata,
                            }),
                        )
                    ],
                )

            elif name == "search_memories":
                if not self._verify_permission(Permission.READ_ONLY, project_path, "search_memories"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                
                query = args.get("query")
                if not query:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: query is required.")])
                
                db = self._get_db()
                project_id = db.get_or_create_project(project_path)
                with db.get_connection_for_reading() as conn:
                    row = conn.execute("SELECT project_uuid, path FROM projects WHERE id = ?", (project_id,)).fetchone()
                
                if not row:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Project not found.")])
                
                # Query the gateway's configured database directly.  VismritiMemory
                # returns Memory objects from a separate in-memory cache and caused
                # this endpoint to fail when treated as mapping rows.
                results = db.recall_memories(project_path=project_path, query=query, limit=5)
                from vidurai.core.ingestion.sanitizer import sanitize_text
                from vidurai.daemon.capsules.models import UNTRUSTED_DATA_NOTICE, escape_framing_delimiters
                formatted = [
                    {
                        "id": str(r["id"]),
                        "content": escape_framing_delimiters(sanitize_text(r.get("gist") or r.get("verbatim") or "")),
                        "provenance": r.get("event_type", "unknown"),
                    }
                    for r in results
                ]
                metadata = {
                    "disclosure": "Context supplied via Vidurai MCP Gateway",
                    "trust_boundary": "untrusted_historical_data",
                    "untrusted_data_notice": UNTRUSTED_DATA_NOTICE,
                    "project": project_path,
                    "client": self.client_id,
                    "permission_used": "read-only",
                    "categories_released": ["memory"],
                    "note": "Unresolved or ambiguous memories are labeled with null provenance or low salience."
                }
                
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"results": formatted, "_metadata": metadata}) )])

            elif name == "create_evidence":
                if not self._verify_permission(Permission.EVIDENCE_MUTATION, project_path, "create_evidence"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                
                content = args.get("content")
                source = args.get("source")
                event_id = args.get("event_id") or str(uuid.uuid4())
                msg_ts = args.get("timestamp") or int(time.time() * 1000)
                
                if not content or not source:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: content and source are required.")])
                
                db = self._get_db()
                
                # WP-06 Shared Evidence Ingestion Pipeline
                msg_data = {
                    "project_path": project_path,
                    "content": content,
                    "metadata": {
                        "source": source,
                        "mcp_client": self.client_id
                    }
                }
                
                success, result = await ingest_class1_evidence(
                    memory_db=db,
                    msg_version=1,
                    msg_id=event_id,
                    msg_ts=msg_ts,
                    msg_type="mcp_evidence",
                    msg_data=msg_data
                )
                
                if not success:
                    error_msg = result.get("error", "unknown_error")
                    if error_msg == "event_id_payload_conflict":
                        error_msg = "Duplicate event ID conflict with different payload."
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: {error_msg}")])
                
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": result.get("status", "success"), "receipt_id": result.get("receipt_id"), "event_id": event_id}) )])


            elif name == "request_capsule_preview":
                from vidurai.daemon.capsules.models import CapsuleCategory
                from vidurai.daemon.capsules.service import CapsuleService
                
                task = args.get("task")
                cats = args.get("requested_categories", [])
                max_items = args.get("max_items", 50)
                
                if not task:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: task is required.")])
                    
                requested = []
                sensitive_cats = {CapsuleCategory.DECISION, CapsuleCategory.INTERPRETATION, CapsuleCategory.RECOMMENDATION, CapsuleCategory.CONTRADICTION}
                for c in cats:
                    try:
                        cat = CapsuleCategory(c)
                        if cat in sensitive_cats:
                            if not self._verify_permission(Permission.SENSITIVE_READ, project_path, "request_capsule_preview"):
                                return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: Permission denied. Category {c} requires sensitive-read permission.")])
                        requested.append(cat)
                    except ValueError:
                        return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: Invalid category {c}.")])
                        
                db = self._get_db()
                project_id = db.get_or_create_project(project_path)
                with db.get_connection_for_reading() as conn:
                    row = conn.execute("SELECT project_uuid FROM projects WHERE id = ?", (project_id,)).fetchone()
                
                if not row:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Project not found.")])
                    
                service = CapsuleService(db)
                capsule = service.generate_preview(
                    client_id=self.client_id,
                    project_uuid=row[0],
                    branch=None,
                    task=task,
                    requested_categories=requested,
                    max_items=max_items,
                    project_path=project_path
                )
                
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "preview_ready", "capsule_id": capsule.capsule_id}))])
                
            elif name == "get_capsule_status":
                from vidurai.daemon.capsules.service import CapsuleService
                capsule_id = args.get("capsule_id")
                if not capsule_id:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: capsule_id is required.")])
                    
                db = self._get_db()
                service = CapsuleService(db)
                capsule = service.get_capsule(capsule_id)
                
                if not capsule or capsule.client_id != self.client_id:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Capsule not found.")])
                    
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": capsule.status.value, "capsule": capsule.to_dict()}))])
                
            elif name == "approve_capsule":
                from vidurai.daemon.capsules.service import CapsuleService
                capsule_id = args.get("capsule_id")
                if not capsule_id:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: capsule_id is required.")])

                db = self._get_db()
                service = CapsuleService(db)
                ok = service.approve_capsule(self.client_id, capsule_id, project_path=project_path)

                if not ok:
                    self.permission_manager.audit(self.client_id, "approve_capsule", project_path, Permission.READ_ONLY.value, "denied", f"capsule_id={capsule_id}")
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Cannot approve capsule.")])

                self.permission_manager.audit(self.client_id, "approve_capsule", project_path, Permission.READ_ONLY.value, "granted", f"capsule_id={capsule_id}")
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "approved"}))])

            elif name == "reject_capsule":
                from vidurai.daemon.capsules.service import CapsuleService
                capsule_id = args.get("capsule_id")
                if not capsule_id:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: capsule_id is required.")])

                db = self._get_db()
                service = CapsuleService(db)
                ok = service.reject_capsule(self.client_id, capsule_id)

                if not ok:
                    self.permission_manager.audit(self.client_id, "reject_capsule", project_path, Permission.READ_ONLY.value, "denied", f"capsule_id={capsule_id}")
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Cannot reject capsule.")])

                self.permission_manager.audit(self.client_id, "reject_capsule", project_path, Permission.READ_ONLY.value, "granted", f"capsule_id={capsule_id}")
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "rejected"}))])

            elif name == "consume_capsule":
                from vidurai.daemon.capsules.service import CapsuleService
                from vidurai.daemon.capsules.models import CapsuleCategory
                capsule_id = args.get("capsule_id")
                if not capsule_id:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: capsule_id is required.")])

                db = self._get_db()
                service = CapsuleService(db)
                preview_check = service.get_capsule(capsule_id)
                if not preview_check or preview_check.client_id != self.client_id:
                    self.permission_manager.audit(self.client_id, "consume_capsule", project_path, Permission.READ_ONLY.value, "denied", f"capsule_id={capsule_id}")
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Cannot consume capsule. It may not be approved, belongs to another client, or has expired.")])

                # Re-verify sensitive read BEFORE incrementing delivery_count
                sensitive_cats = {CapsuleCategory.DECISION, CapsuleCategory.INTERPRETATION, CapsuleCategory.RECOMMENDATION, CapsuleCategory.CONTRADICTION}
                for item in preview_check.items:
                    if item.category in sensitive_cats:
                        if not self._verify_permission(Permission.SENSITIVE_READ, project_path, "consume_capsule"):
                            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: Permission denied. Capsule contains sensitive category {item.category.value} but sensitive-read permission is missing.")])

                capsule = service.consume_capsule(self.client_id, capsule_id, project_path=project_path)

                if not capsule:
                    self.permission_manager.audit(self.client_id, "consume_capsule", project_path, Permission.READ_ONLY.value, "denied", f"capsule_id={capsule_id}")
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Cannot consume capsule. It may not be approved, belongs to another client, or has expired.")])

                self.permission_manager.audit(self.client_id, "consume_capsule", project_path, Permission.READ_ONLY.value, "granted", f"capsule_id={capsule_id}")
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(capsule.to_dict()))])

            elif name == "get_agent_context":
                from vidurai.daemon.capsules.contract_service import ContractService
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_agent_context"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                agent_role = args.get("agent_role")
                task = args.get("task")
                known_baseline = args.get("known_baseline_hash")
                if not agent_role:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: agent_role is required.")])

                db = self._get_db()
                service = ContractService(db)
                capsule = service.compose_agent_context(
                    project_scope=project_path,
                    agent_role=agent_role,
                    task=task,
                    known_baseline_hash=known_baseline,
                )
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(capsule.to_dict()))])

            elif name == "get_context_delta":
                from vidurai.daemon.capsules.contract_service import ContractService
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_context_delta"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                agent_role = args.get("agent_role")
                known_baseline = args.get("known_baseline_hash")
                if not agent_role or not known_baseline:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: agent_role and known_baseline_hash are required.")])

                db = self._get_db()
                service = ContractService(db)
                delta = service.compute_delta(known_baseline, project_path, agent_role)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(delta))])

            elif name == "acknowledge_context":
                from vidurai.daemon.capsules.contract_service import ContractService
                if not self._verify_permission(Permission.READ_ONLY, project_path, "acknowledge_context"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                agent_id = args.get("agent_id")
                baseline_hash = args.get("baseline_hash")
                context_hash = args.get("context_hash")
                if not agent_id or not baseline_hash or not context_hash:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: agent_id, baseline_hash, and context_hash are required.")])

                db = self._get_db()
                service = ContractService(db)
                ack = service.acknowledge_context(agent_id, self.client_id, project_path, baseline_hash, context_hash)
                from vidurai.daemon.orchestration import OrchestrationService
                scope = OrchestrationService(db).resolve_scope(project_path)
                with db.get_connection_for_reading() as conn:
                    row = conn.execute(
                        """SELECT session_id FROM agent_sessions
                           WHERE client_id=? AND agent_identity=? AND project_scope=?
                             AND session_state!='closed'
                           ORDER BY last_seen DESC LIMIT 1""",
                        (self.client_id, agent_id, scope),
                    ).fetchone()
                if row:
                    OrchestrationService(db).acknowledge_session(row["session_id"], baseline_hash, context_hash)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(ack.to_dict()))])

            elif name == "get_project_operating_contract":
                from vidurai.daemon.capsules.contract_service import ContractService
                from vidurai.daemon.capsules.contracts import ContractType
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_project_operating_contract"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                db = self._get_db()
                service = ContractService(db)
                # Project callers may use the canonical scope or a registered
                # repository-path alias. Resolve before looking up the contract
                # so both forms have the same governed identity.
                from vidurai.daemon.orchestration import OrchestrationService
                project_scope = OrchestrationService(db).resolve_scope(project_path)
                contract = service.get_active_contract(ContractType.PROJECT, project_scope)
                if not contract:
                    return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "no_contract"}))])
                ver = service.get_contract_version(contract.contract_id)
                result = contract.to_dict()
                if ver:
                    result["content"] = ver.content
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(result))])

            elif name == "get_agent_capability_contract":
                from vidurai.daemon.capsules.contract_service import ContractService
                from vidurai.daemon.capsules.contracts import ContractType
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_agent_capability_contract"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])

                agent_role = args.get("agent_role")
                if not agent_role:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: agent_role is required.")])

                db = self._get_db()
                service = ContractService(db)
                contract = service.get_active_contract(ContractType.AGENT_CAPABILITY, agent_role)
                if not contract:
                    return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"status": "no_contract"}))])
                ver = service.get_contract_version(contract.contract_id)
                result = contract.to_dict()
                if ver:
                    result["content"] = ver.content
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(result))])

            elif name == "get_project_brief":
                from vidurai.daemon.project_intelligence.brief import ProjectIntelligenceService
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_project_brief"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                brief = ProjectIntelligenceService(self._get_db()).get_project_brief(
                    project_path=project_path,
                    branch=args.get("branch"),
                    budget=args.get("budget") or "medium",
                    use_local_ai=bool(args.get("use_local_ai", False)),
                )
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(brief.to_dict()))])

            elif name == "list_project_decisions":
                from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
                if not self._verify_permission(Permission.READ_ONLY, project_path, "list_project_decisions"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                decs = DecisionRegistry(self._get_db()).list_decisions(
                    project_path=project_path,
                    include_superseded=bool(args.get("include_superseded", False)),
                    scope=args.get("scope"),
                )
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps({"decisions": [d.to_dict() for d in decs]}))])

            elif name == "record_project_decision":
                from vidurai.daemon.project_intelligence.decisions import DecisionRegistry
                from vidurai.storage.database import EpistemicViolationError
                if not self._verify_permission(Permission.MEMORY_MUTATION, project_path, "record_project_decision"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                statement = args.get("statement")
                rationale = args.get("rationale", "")
                if not statement:
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: statement is required.")])
                try:
                    dec = DecisionRegistry(self._get_db()).record_decision(
                        project_path=project_path,
                        statement=statement,
                        rationale=rationale,
                        alternatives_rejected=args.get("alternatives_rejected"),
                        scope=args.get("scope") or "architecture",
                        reconsider_when=args.get("reconsider_when"),
                        evidence_ids=args.get("evidence_ids"),
                        supersedes_id=args.get("supersedes_id"),
                        human_confirmed=bool(args.get("human_confirmed", False)),
                        client_id=self.client_id,
                    )
                    self.permission_manager.audit(
                        self.client_id, "record_project_decision", project_path,
                        Permission.MEMORY_MUTATION.value, "granted", f"decision_id={dec.decision_id}"
                    )
                    return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(dec.to_dict()))])
                except (EpistemicViolationError, ValueError) as e:
                    self.permission_manager.audit(
                        self.client_id, "record_project_decision", project_path,
                        Permission.MEMORY_MUTATION.value, "denied", str(e)
                    )
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: {e}")])

            elif name == "get_memory_hygiene_report":
                from vidurai.core.vismriti_lifecycle import VismritiLifecycleEngine
                if not self._verify_permission(Permission.READ_ONLY, project_path, "get_memory_hygiene_report"):
                    return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="Error: Permission denied.")])
                plan = VismritiLifecycleEngine(self._get_db()).evaluate_project(project_path, dry_run=True)
                return types.CallToolResult(is_error=False, content=[types.TextContent(type="text", text=json.dumps(plan.to_dict()))])

            else:
                return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text=f"Error: Unknown tool '{name}'.")])
                
        except Exception as e:
            logger.error(f"Error calling tool {name}: {e}")
            return types.CallToolResult(is_error=True, content=[types.TextContent(type="text", text="An internal error occurred during tool execution.")])

    async def run(self):
        """Run the MCP stdio server"""
        async with stdio_server() as (read_stream, write_stream):
            await self.server.run(read_stream, write_stream, self.server.create_initialization_options())
