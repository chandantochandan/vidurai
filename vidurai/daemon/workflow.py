"""ORCH-01 bounded work capture, reconciliation, and handoff orchestration."""
import json, uuid
from typing import Any, Dict, List, Optional
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.drag_live import LiveDragService
from vidurai.storage.database import MemoryDatabase

SOURCE_TYPES = {'file_edit','terminal_command','diagnostic','test','git_branch','git_commit','changed_files','completion_claim','review_result'}

class WorkLifecycleService:
    def __init__(self, db: MemoryDatabase): self.db=db; self.orch=OrchestrationService(db); self.live=LiveDragService(db)
    def capture(self, project: str, source_type: str, source_id: str, metadata: Dict[str,Any], provenance: str, task_id: Optional[str]=None, session_id: Optional[str]=None) -> Dict[str,Any]:
        if source_type not in SOURCE_TYPES: raise ValueError('unsupported work evidence source')
        scope=self.orch.resolve_scope(project); session=self.orch.get_session(session_id) if session_id else None; task_id=task_id or (session.get('task_id') if session else None)
        status='linked'; reason=None
        if not task_id or (session_id and not session) or (task_id and not self.orch.get_task(task_id)): status='quarantined'; reason='ambiguous task/session identity'
        link_id=str(uuid.uuid4()); self.db._enqueue('INSERT INTO work_evidence_links(link_id,project_scope,task_id,session_id,source_type,source_id,metadata,material_change,status,quarantine_reason,provenance) VALUES (?,?,?,?,?,?,?,?,?,?,?)',(link_id,scope,task_id,session_id,source_type,source_id,json.dumps(metadata,sort_keys=True),int(bool(metadata.get('material_change'))),status,reason,provenance)).result()
        if status=='linked' and source_type=='test': self.live.observe(scope,'test_run',provenance,task_id=task_id,session_id=session_id,evidence_refs=[link_id,source_id],material_change=bool(metadata.get('material_change')),risk_tags=metadata.get('risk_tags',[]),details={'scope':metadata.get('test_type','focused'),'code_change':not not metadata.get('material_change'),'result':metadata.get('result')})
        if status=='linked' and source_type in {'file_edit','git_commit','changed_files'}: self.live.observe(scope,'implementation_change',provenance,task_id=task_id,session_id=session_id,evidence_refs=[link_id,source_id],material_change=bool(metadata.get('material_change',True)),details=metadata)
        return {'link_id':link_id,'status':status,'quarantine_reason':reason,'task_id':task_id}
    def _links(self, scope, task_id):
        with self.db.get_connection_for_reading() as c: rows=c.execute("SELECT * FROM work_evidence_links WHERE project_scope=? AND task_id=? AND status='linked' ORDER BY observed_at",(scope,task_id)).fetchall()
        out=[dict(r) for r in rows]
        for x in out:x['metadata']=json.loads(x['metadata'])
        return out
    def submit_completion(self, session_id: str, claim: Dict[str,Any], provenance: str) -> Dict[str,Any]:
        s=self.orch.get_session(session_id)
        if not s or not s.get('task_id'): raise ValueError('reporter needs an assigned approved session')
        task=self.orch.get_task(s['task_id']); scope=s['project_scope']; report_id=str(uuid.uuid4())
        self.db._enqueue('INSERT INTO agent_work_reports(report_id,project_scope,task_id,session_id,claimed_status,content,provenance) VALUES (?,?,?,?,?,?,?)',(report_id,scope,task['task_id'],session_id,claim.get('claimed_status','completed'),json.dumps(claim,sort_keys=True),provenance)).result()
        links=self._links(scope,task['task_id']); tests=[x for x in links if x['source_type']=='test']; git=[x for x in links if x['source_type'] in {'git_commit','git_branch','changed_files'}]
        gaps=[]
        if claim.get('claimed_tests') and not tests:gaps.append('Claimed tests have no observed test evidence.')
        if claim.get('claimed_commit') and not git:gaps.append('Claimed commit has no observed Git evidence.')
        content={'task':{'task_id':task['task_id'],'objective':task['objective'],'acceptance_criteria':task['acceptance_criteria']},'executor_session':session_id,'agent_claim':claim,'observed_evidence_refs':[x['link_id'] for x in links],'test_evidence':[x['metadata'] for x in tests],'git_evidence':[x['metadata'] for x in git],'evidence_gaps':gaps,'task_health':self.live.get_task_health(scope,task['task_id'])}
        handoff=self.orch.create_handoff('work_completion',scope,'senior_engineering_reviewer',content,provenance,task['task_id'],session_id)
        self.live.observe(scope,'completion_claim',provenance,task_id=task['task_id'],session_id=session_id,evidence_refs=[report_id,handoff['handoff_id']],details={'evidence_gap':bool(gaps)})
        return {'report_id':report_id,'handoff':handoff,'evidence_gaps':gaps}
    def reviewer_capsule(self, handoff_id: str, reviewer_session_id: Optional[str]=None) -> Dict[str,Any]:
        h=self.orch.get_handoff(handoff_id)
        if not h or h['handoff_type']!='work_completion': raise ValueError('work completion handoff required')
        c=h['content']; return {'task':c['task'],'implementation_delta':c['observed_evidence_refs'],'claim_vs_observed':{'claim':c['agent_claim'],'gaps':c['evidence_gaps']},'tests':c['test_evidence'],'task_health':c['task_health'],'do_not_reopen_without_evidence':True,'baseline_delta_only':bool(reviewer_session_id and self.orch.get_session(reviewer_session_id))}
    def submit_review(self, session_id: str, completion_handoff_id: str, review: Dict[str,Any], provenance: str) -> Dict[str,Any]:
        s=self.orch.get_session(session_id); h=self.orch.get_handoff(completion_handoff_id)
        if not s or not h: raise ValueError('reviewer session and completion handoff required')
        rid=str(uuid.uuid4()); scope=h['project_scope']; task_id=h['task_id']; result=review.get('result','needs_change')
        self.db._enqueue('INSERT INTO work_review_reports(review_id,project_scope,task_id,session_id,result,content,provenance) VALUES (?,?,?,?,?,?,?)',(rid,scope,task_id,session_id,result,json.dumps(review,sort_keys=True),provenance)).result()
        self.live.observe(scope,'review',provenance,task_id=task_id,session_id=session_id,evidence_refs=[rid,completion_handoff_id],details={'review_key':completion_handoff_id,'new_evidence':bool(review.get('evidence_refs')),'acceptance_criteria_passed':result=='pass'})
        return self.orch.create_handoff('review',scope,'founder',{'completion_handoff_id':completion_handoff_id,'review_result':review,'human_acceptance':'pending'},provenance,task_id,session_id)
    def decision_delta(self, project: str, task_id: str, decision: Dict[str,Any], human_actor: str) -> Dict[str,Any]:
        if not human_actor: raise ValueError('human actor required')
        return self.orch.create_handoff('decision_delta',project,'implementation_executor',{'human_decision':decision,'authority':human_actor},'human decision',task_id)
    def export_latest(self, project: str, audience: str, output_format='markdown') -> str:
        scope=self.orch.resolve_scope(project)
        with self.db.get_connection_for_reading() as c: row=c.execute('SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND to_role=? ORDER BY created_at DESC LIMIT 1',(scope,audience)).fetchone()
        if not row: raise ValueError('no handoff for audience')
        h=self.orch.get_handoff(row['handoff_id']); return self.orch.export_handoff_markdown(row['handoff_id']) if output_format=='markdown' else json.dumps(h,indent=2)
    def monitoring_view(self, project: str, task_id: str) -> Dict[str,Any]:
        scope=self.orch.resolve_scope(project); h=self.live.get_task_health(scope,task_id); links=self._links(scope,task_id)
        with self.db.get_connection_for_reading() as c: report=c.execute('SELECT * FROM agent_work_reports WHERE project_scope=? AND task_id=? ORDER BY created_at DESC LIMIT 1',(scope,task_id)).fetchone(); review=c.execute('SELECT * FROM work_review_reports WHERE project_scope=? AND task_id=? ORDER BY created_at DESC LIMIT 1',(scope,task_id)).fetchone()
        return {'task_id':task_id,'task_health':h,'meaningful_evidence':[x['link_id'] for x in links if x['material_change']],'completion_claim':dict(report) if report else None,'review_state':dict(review) if review else None,'active_drag_advisories':self.live.active_advisories(scope,task_id)}
    def assignment(self, client_id: str, project: str, role: str) -> Dict[str,Any]:
        scope=self.orch.resolve_scope(project); task=self.orch.get_current_task(scope)
        if task.get('status')=='no_approved_task': return {'status':'no_approved_task','project':scope}
        if role != task['requested_role'] and role != 'senior_engineering_reviewer': return {'status':'wrong_role','project':scope}
        with self.db.get_connection_for_reading() as c: row=c.execute("SELECT * FROM agent_sessions WHERE client_id=? AND project_scope=? AND role=? AND session_state!='closed' ORDER BY last_seen DESC LIMIT 1",(client_id,scope,role)).fetchone()
        session=dict(row) if row else None
        return {'status':'assigned','project':scope,'task':task,'role':role,'session':session,'task_health':self.live.get_task_health(scope,task['task_id']),'state_delta':self.orch.get_current_state(scope)}
    def pending_handoffs(self, project: str, role: str) -> List[Dict[str,Any]]:
        scope=self.orch.resolve_scope(project)
        with self.db.get_connection_for_reading() as c: rows=c.execute("SELECT handoff_id,handoff_type,task_id,content_hash,created_at FROM handoff_capsules WHERE project_scope=? AND to_role=? AND status='ready' ORDER BY created_at",(scope,role)).fetchall()
        return [dict(x) for x in rows]
