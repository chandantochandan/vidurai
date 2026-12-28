"""Loopback-only Founder Human Control server.

This is intentionally separate from the legacy informational daemon dashboard.
It has no CORS middleware and only listens on 127.0.0.1.  Mutations require a
locally generated HttpOnly cookie plus a same-origin CSRF nonce.
"""
from __future__ import annotations

import os
import secrets
import time
import webbrowser
from pathlib import Path
from typing import Any, Dict

import uvicorn
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse

from vidurai.config import VIDURAI_HOME
from vidurai.daemon.human_control import HumanControlService
from vidurai.daemon.human_control_ui import render_human_control_page_v3
from vidurai.storage.database import MemoryDatabase


CONTROL_HOST = "127.0.0.1"
CONTROL_PORT = 7788
CONTROL_PID_FILE = VIDURAI_HOME / "human-control.pid"
COOKIE_NAME = "vidurai_founder_control"
CSRF_HEADER = "x-founder-csrf"
SESSION_MAX_SECONDS = 60 * 60 * 8


class FounderControlSession:
    """A local-only, non-logged capability plus per-page anti-CSRF nonce."""

    def __init__(self, token_path: Path | None = None) -> None:
        self.token_path = token_path or (VIDURAI_HOME / "founder-control.token")
        self.nonces: Dict[str, float] = {}

    def token(self) -> str:
        try:
            token = self.token_path.read_text(encoding="utf-8").strip()
            if token:
                return token
        except OSError:
            pass
        token = secrets.token_urlsafe(48)
        self.token_path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(str(self.token_path), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(token + "\n")
        os.chmod(self.token_path, 0o600)
        return token

    def issue_nonce(self) -> str:
        now = time.monotonic()
        self.nonces = {value: issued for value, issued in self.nonces.items() if now - issued < SESSION_MAX_SECONDS}
        nonce = secrets.token_urlsafe(24)
        self.nonces[nonce] = now
        return nonce

    def verify(self, request: Request) -> None:
        token = request.cookies.get(COOKIE_NAME)
        csrf = request.headers.get(CSRF_HEADER)
        origin = request.headers.get("origin")
        expected_origin = f"http://{CONTROL_HOST}:{CONTROL_PORT}"
        if not token or not secrets.compare_digest(token, self.token()):
            raise HTTPException(status_code=403, detail="Founder-control session required.")
        if not csrf or csrf not in self.nonces or time.monotonic() - self.nonces[csrf] >= SESSION_MAX_SECONDS:
            raise HTTPException(status_code=403, detail="Fresh founder confirmation required.")
        if origin and origin != expected_origin:
            raise HTTPException(status_code=403, detail="Mutation origin is not the local Human Control surface.")


def create_app(db: MemoryDatabase | None = None, session: FounderControlSession | None = None, control_service: HumanControlService | None = None) -> FastAPI:
    """Create a local-only app.  Caller must use :func:`run` to bind it."""
    control = control_service or HumanControlService(db or MemoryDatabase())
    founder_session = session or FounderControlSession()
    app = FastAPI(title="Vidurai Human Control", docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/", response_class=HTMLResponse)
    def home():
        nonce = founder_session.issue_nonce()
        response = HTMLResponse(render_human_control_page_v3(nonce))
        response.set_cookie(COOKIE_NAME, founder_session.token(), httponly=True, samesite="strict", secure=False, max_age=SESSION_MAX_SECONDS, path="/")
        return response

    @app.get("/api/maintainer/projects")
    def projects():
        return control.dashboard()

    @app.get("/api/maintainer/project")
    def project(project: str):
        return control.project_detail(project)

    @app.get("/api/maintainer/preview")
    def preview(project: str, goal: str, mode: str = "auto"):
        return control.task_preview(project, goal, mode)

    @app.get("/api/maintainer/execution")
    def execution(project: str, mode: str = "auto"):
        try:
            return control.execution_configuration(project, mode)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.get("/api/maintainer/context")
    def context(project: str, profile: str | None = None):
        profile = profile or control.default_profile(project)
        return {"profile": profile, "markdown": control.portable_markdown(project, profile), "canonical_context": control.portable_handoff(project, profile)["canonical_context"]}

    @app.post("/api/maintainer/handoff")
    async def handoff(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        project = str(payload.get("project", ""))
        profile = str(payload.get("profile", "coding_implementation"))
        destination = str(payload.get("destination", "manual"))
        prepared = control.prepare_handoff(project, profile, destination, str(payload.get("request_id", "")) or None)
        return {**prepared, "markdown": control.portable_markdown(project, profile)}

    @app.get("/api/maintainer/discovery")
    def discovery(root: str | None = None):
        return control.discover_projects([root] if root else None)

    @app.get("/api/maintainer/onboarding-preview")
    def onboarding_preview(path: str):
        return control.onboarding_preview(path)

    @app.get("/api/maintainer/reconcile-preview")
    def reconcile_preview(project: str):
        return control.maintainer.reconcile(project, confirm=False)

    @app.get("/api/maintainer/workers")
    def workers():
        return {"workers": control.workers()}

    @app.get("/api/maintainer/needs-you")
    def needs_you():
        return {"items": control.needs_you()}

    @app.post("/api/maintainer/start")
    async def start(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        return control.start_work(str(payload.get("project", "")), str(payload.get("goal", "")), str(payload.get("mode", "auto")), payload.get("providers") if isinstance(payload.get("providers"), dict) else {}, bool(payload.get("confirmed")), str(payload.get("request_id", "")) or None)

    @app.post("/api/maintainer/tasks")
    async def create_task(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        try:
            return control.create_draft_task(str(payload.get("project", "")), str(payload.get("title", "")), str(payload.get("objective", "")), str(payload.get("requested_role", "implementation_executor")), payload.get("approved_scope") if isinstance(payload.get("approved_scope"), list) else [], payload.get("acceptance_criteria") if isinstance(payload.get("acceptance_criteria"), list) else [], payload.get("constraints") if isinstance(payload.get("constraints"), list) else [], payload.get("forbidden_scope") if isinstance(payload.get("forbidden_scope"), list) else [])
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/maintainer/tasks/approve")
    async def approve_task(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        try:
            return control.approve_task(str(payload.get("project", "")), str(payload.get("task_id", "")), bool(payload.get("confirmed")))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/maintainer/tasks/activate")
    async def activate_task(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        try:
            return control.activate_task(str(payload.get("project", "")), str(payload.get("task_id", "")), str(payload.get("mode", "auto")), payload.get("providers") if isinstance(payload.get("providers"), dict) else {}, bool(payload.get("confirmed")), str(payload.get("request_id", "")) or None)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/maintainer/claim")
    async def claim(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        try:
            return control.import_external_claim(str(payload.get("project", "")), str(payload.get("result", "")), str(payload.get("evidence", "")), str(payload.get("notes", "")), str(payload.get("task_id", "")) or None, str(payload.get("source", "")), str(payload.get("request_id", "")) or None)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

    @app.post("/api/maintainer/control")
    async def task_control(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        return control.control_task(str(payload.get("project", "")), str(payload.get("action", "")), bool(payload.get("confirmed")))

    @app.post("/api/maintainer/preferences")
    async def preferences(request: Request):
        founder_session.verify(request)
        return control.save_preferences(await request.json())

    @app.post("/api/maintainer/reconcile")
    async def reconcile(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        return control.confirm_reconciliation(str(payload.get("project", "")), bool(payload.get("confirmed")))

    @app.post("/api/maintainer/discovery-roots")
    async def discovery_roots(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        return control.save_discovery_roots(payload.get("roots", []))

    @app.post("/api/maintainer/onboard")
    async def onboard(request: Request):
        founder_session.verify(request)
        payload = await request.json()
        return control.confirm_onboarding(str(payload.get("path", "")), str(payload.get("scope", "")), str(payload.get("display_name", "")), bool(payload.get("confirmed")))

    # --- V-PROD-01 strictly read-only v3 inspector endpoints ---
    @app.get("/api/v3/project-brief")
    def v3_project_brief(project_path: str, budget: str = "medium", branch: str | None = None):
        if budget not in {"small", "medium", "large"}:
            raise HTTPException(status_code=400, detail="budget must be one of: small, medium, large")
        resolved = os.path.abspath(project_path)
        from vidurai.daemon.project_intelligence.brief import ProjectIntelligenceService

        # Deterministic mode only on read-only HTTP inspector (no LLM dispatch)
        brief = ProjectIntelligenceService(control.db).get_project_brief(
            resolved,
            branch=branch,
            budget=budget,
            use_local_ai=False,
        )
        return brief.to_dict()

    @app.get("/api/v3/memory-hygiene")
    def v3_memory_hygiene(project_path: str, archive_age_days: int = 30):
        resolved = os.path.abspath(project_path)
        from vidurai.core.vismriti_lifecycle import VismritiLifecycleEngine, VismritiPolicy

        policy = VismritiPolicy(archive_age_days=max(1, int(archive_age_days)))
        plan = VismritiLifecycleEngine(control.db).evaluate_project(
            resolved,
            policy=policy,
            dry_run=True,
        )
        return plan.to_dict()

    return app


def run(open_browser: bool = True, port: int = CONTROL_PORT) -> None:
    """Run only on loopback; host is intentionally not configurable."""
    url = f"http://{CONTROL_HOST}:{port}/"
    if open_browser:
        webbrowser.open(url)
    CONTROL_PID_FILE.parent.mkdir(parents=True, exist_ok=True)
    CONTROL_PID_FILE.write_text(f"{os.getpid()}\n", encoding="utf-8")
    try:
        uvicorn.run(create_app(), host=CONTROL_HOST, port=port, log_level="warning", access_log=False)
    finally:
        CONTROL_PID_FILE.unlink(missing_ok=True)
