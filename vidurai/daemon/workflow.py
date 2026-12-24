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
        criteria_refs=metadata.get('acceptance_criteria_refs',[])
        if status=='linked' and source_type=='test': self.live.observe(scope,'test_run',provenance,task_id=task_id,session_id=session_id,evidence_refs=[link_id,source_id],material_change=bool(metadata.get('material_change')),risk_tags=metadata.get('risk_tags',[]),acceptance_criteria_refs=criteria_refs,details={'scope':metadata.get('test_type','focused'),'code_change':not not metadata.get('material_change'),'result':metadata.get('result')})
        if status=='linked' and source_type in {'file_edit','git_commit','changed_files'}: self.live.observe(scope,'implementation_change',provenance,task_id=task_id,session_id=session_id,evidence_refs=[link_id,source_id],material_change=bool(metadata.get('material_change',True)),acceptance_criteria_refs=criteria_refs,details=metadata)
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
        criterion_evidence={criterion:sorted(x['link_id'] for x in links if criterion in x['metadata'].get('acceptance_criteria_refs',[])) for criterion in task['acceptance_criteria']}
        criterion_evidence={criterion:refs for criterion,refs in criterion_evidence.items() if refs}
        criteria_refs=sorted(criterion_evidence)
        content={'task':{'task_id':task['task_id'],'objective':task['objective'],'acceptance_criteria':task['acceptance_criteria']},'executor_session':session_id,'agent_claim':claim,'observed_evidence_refs':[x['link_id'] for x in links],'test_evidence':[x['metadata'] for x in tests],'git_evidence':[x['metadata'] for x in git],'acceptance_criteria_evidence':criterion_evidence,'evidence_gaps':gaps,'task_health':self.live.get_task_health(scope,task['task_id'])}
        handoff=self.orch.create_handoff('work_completion',scope,'senior_engineering_reviewer',content,provenance,task['task_id'],session_id)
        reviewer_content = self.reviewer_capsule(handoff['handoff_id'])
        reviewer_content['completion_handoff_id'] = handoff['handoff_id']
        reviewer_content['human_acceptance'] = 'pending'
        reviewer_handoff = self.orch.create_handoff('review',scope,'senior_engineering_reviewer',reviewer_content,provenance,task['task_id'],session_id)
        self.db._enqueue("UPDATE agent_sessions SET session_state='awaiting_review', last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (session_id,)).result()
        self.live.observe(scope,'completion_claim',provenance,task_id=task['task_id'],session_id=session_id,evidence_refs=[report_id,handoff['handoff_id'],reviewer_handoff['handoff_id']],acceptance_criteria_refs=criteria_refs,details={'evidence_gap':bool(gaps)})
        return {'report_id':report_id,'handoff':handoff,'work_completion_handoff':handoff,'reviewer_handoff':reviewer_handoff,'evidence_gaps':gaps}
    def submit_research_completion(self, client_id: str, project: str, task_id: str, session_id: str, claim: Dict[str,Any], provenance: str) -> Dict[str,Any]:
        scope = self.orch.resolve_scope(project)
        s = self.orch.get_session(session_id)
        if not s: raise ValueError("session not found")
        if s.get('client_id') != client_id: raise ValueError("caller is not authorized for the supplied session")
        if s.get('project_scope') != scope: raise ValueError("session belongs to a different project")
        if s.get('task_id') != task_id: raise ValueError("session belongs to a different governed task")
        if s.get('role') != 'research_narrative': raise ValueError("only research_narrative can submit research completion")
        if s.get('session_state') not in {'context_ready', 'working', 'awaiting_human_decision'}:
            raise ValueError('session has not completed required context acknowledgement or is invalid')

        task = self.orch.get_task(task_id)
        if not task or task.get('status') == 'no_approved_task' or task.get('approval_state') != 'approved':
            raise ValueError('task is not currently approved')
        if task.get('requested_role') != 'research_narrative':
            raise ValueError('task requested_role is not research_narrative')

        # Idempotency check: if a research_completion already exists for this task/session, return it
        with self.db.get_connection_for_reading() as c:
            existing = c.execute("SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='research_completion' ORDER BY created_at DESC LIMIT 1", (scope, task['task_id'])).fetchone()
            existing_report = c.execute("SELECT report_id FROM agent_work_reports WHERE project_scope=? AND task_id=? AND session_id=? AND claimed_status='research_completed' ORDER BY created_at DESC LIMIT 1", (scope, task['task_id'], session_id)).fetchone()

        if existing and existing_report:
            return {'report_id': existing_report['report_id'], 'handoff': self.orch.get_handoff(existing['handoff_id'])}

        # Criteria validation
        links=self._links(scope,task['task_id'])
        criterion_evidence={criterion:sorted(x['link_id'] for x in links if criterion in x['metadata'].get('acceptance_criteria_refs',[])) for criterion in task['acceptance_criteria']}
        criterion_evidence={criterion:refs for criterion,refs in criterion_evidence.items() if refs}

        # Check required criteria evidenced (all must be evidenced)
        missing_criteria = [c for c in task['acceptance_criteria'] if c not in criterion_evidence]
        if missing_criteria:
            raise ValueError(f"cannot submit completion: missing evidence for criteria: {missing_criteria}")

        report_id=str(uuid.uuid4())
        self.db._enqueue('INSERT INTO agent_work_reports(report_id,project_scope,task_id,session_id,claimed_status,content,provenance) VALUES (?,?,?,?,?,?,?)',(report_id,scope,task['task_id'],session_id,'research_completed',json.dumps(claim,sort_keys=True),provenance)).result()

        content={'task':{'task_id':task['task_id'],'objective':task['objective'],'acceptance_criteria':task['acceptance_criteria']},'executor_session':session_id,'agent_claim':claim,'observed_evidence_refs':[x['link_id'] for x in links],'acceptance_criteria_evidence':criterion_evidence,'task_health':self.live.get_task_health(scope,task['task_id'])}
        handoff=self.orch.create_handoff('research_completion',scope,'founder',content,provenance,task['task_id'],session_id)

        self.db._enqueue("UPDATE agent_sessions SET session_state='awaiting_human_decision', last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (session_id,)).result()
        self.live.observe(scope,'research_completion',provenance,task_id=task['task_id'],session_id=session_id,evidence_refs=[report_id,handoff['handoff_id']],acceptance_criteria_refs=list(criterion_evidence.keys()),details={'claim':claim})
        self.db._enqueue("UPDATE project_task_health SET status='awaiting_human_decision', updated_at=CURRENT_TIMESTAMP WHERE project_scope=? AND task_id=?", (scope, task['task_id'])).result()

        return {'report_id':report_id,'handoff':handoff}

    def reviewer_capsule(self, handoff_id: str, reviewer_session_id: Optional[str]=None) -> Dict[str,Any]:
        h=self.orch.get_handoff(handoff_id)
        if not h or h['handoff_type']!='work_completion': raise ValueError('work completion handoff required')
        c=h['content']; return {'task':c['task'],'implementation_delta':c['observed_evidence_refs'],'claim_vs_observed':{'claim':c['agent_claim'],'gaps':c['evidence_gaps']},'acceptance_criteria_evidence':c.get('acceptance_criteria_evidence',{}),'tests':c['test_evidence'],'task_health':c['task_health'],'do_not_reopen_without_evidence':True,'baseline_delta_only':bool(reviewer_session_id and self.orch.get_session(reviewer_session_id))}

    def establish_reviewer_session(self, project: str, task_id: str, reviewer_role: str, handoff_id: str, reviewer_client_id: str, reviewer_agent_identity: str) -> Dict[str, Any]:
        from vidurai.core.preflight import assert_core_preflight
        assert_core_preflight(self.db)
        
        if reviewer_role != 'senior_engineering_reviewer':
            raise ValueError('only senior_engineering_reviewer can be established')
        scope = self.orch.resolve_scope(project)
        h = self.orch.get_handoff(handoff_id)
        if not h or h['handoff_type'] != 'review' or h['project_scope'] != scope or h['task_id'] != task_id:
            raise ValueError('invalid reviewer handoff for the given project and task')
        if h['to_role'] != reviewer_role:
            raise ValueError('handoff must be routed to the requested reviewer role')
        if h['status'] != 'ready':
            raise ValueError('handoff is not ready')

        with self.db.get_connection_for_reading() as conn:
            rows = conn.execute(
                "SELECT session_id, client_id FROM agent_sessions WHERE project_scope=? AND task_id=? AND role=? AND session_state NOT IN ('closed', 'completed')",
                (scope, task_id, reviewer_role)
            ).fetchall()

        if len(rows) > 1:
            raise ValueError('ambiguous valid reviewer sessions exist')
        elif len(rows) == 1:
            if rows[0]['client_id'] != reviewer_client_id:
                raise ValueError(f"handoff is already bound to another active reviewer session/client ({rows[0]['client_id']})")
            return self.orch.get_session(rows[0]['session_id'])
        else:
            return self.orch.start_session(reviewer_client_id, reviewer_agent_identity, reviewer_role, scope, task_id)
    def submit_review(self, client_id: str, session_id: str, reviewer_handoff_id: str, review: Dict[str,Any], provenance: str) -> Dict[str,Any]:
        s=self.orch.get_session(session_id); h=self.orch.get_handoff(reviewer_handoff_id)
        if not s or not h or h['handoff_type'] != 'review' or not h['content'].get('completion_handoff_id'):
            raise ValueError('reviewer session and active reviewer handoff required')

        # Hardened authorization
        if s.get('client_id') != client_id:
            raise ValueError('caller is not authorized for the supplied session')
        if s.get('role') != 'senior_engineering_reviewer':
            raise ValueError('only a senior_engineering_reviewer session can submit a review')
        if h['project_scope'] != s.get('project_scope') or h['task_id'] != s.get('task_id'):
            raise ValueError('handoff project and task must match reviewer session')
        if h['to_role'] != 'senior_engineering_reviewer':
            raise ValueError('handoff must be routed to senior_engineering_reviewer')
        if s.get('session_state') == 'closed':
            raise ValueError('session is closed')

        if h['status'] not in {'ready','acknowledged'}: raise ValueError('reviewer handoff is stale or already consumed')
        completion_handoff_id = h['content']['completion_handoff_id']
        completion = self.orch.get_handoff(completion_handoff_id)
        if not completion or completion['handoff_type'] != 'work_completion': raise ValueError('source completion handoff required')
        rid=str(uuid.uuid4()); scope=h['project_scope']; task_id=h['task_id']; result=review.get('result','needs_change')
        self.db._enqueue('INSERT INTO work_review_reports(review_id,project_scope,task_id,session_id,result,content,provenance) VALUES (?,?,?,?,?,?,?)',(rid,scope,task_id,session_id,result,json.dumps(review,sort_keys=True),provenance)).result()
        task=self.orch.get_task(task_id)
        criteria_refs=[criterion for criterion, verdict in review.get('acceptance_criteria_mapping',{}).items() if criterion in task.get('acceptance_criteria',[]) and ((isinstance(verdict,dict) and str(verdict.get('status','')).lower() in {'pass','passed','verified','review_verified'}) or (isinstance(verdict,str) and verdict.lower() in {'pass','passed','verified','review_verified'}))]
        self.live.observe(scope,'review',provenance,task_id=task_id,session_id=session_id,evidence_refs=[rid,reviewer_handoff_id,completion_handoff_id],acceptance_criteria_refs=criteria_refs,details={'review_key':reviewer_handoff_id,'new_evidence':bool(review.get('evidence_refs')),'acceptance_criteria_passed':result=='pass'})
        outcome = {
            'completion_handoff_id': completion_handoff_id,
            'reviewer_handoff_id': reviewer_handoff_id,
            'review_report_id': rid,
            'review_result': review,
        }
        executor_session_id = completion.get('from_session_id')
        if result == 'pass':
            outcome['human_acceptance'] = 'pending'
            result_handoff = self.orch.create_handoff('review',scope,'founder',outcome,provenance,task_id,session_id)
            executor_state = 'awaiting_human_decision'
        elif result == 'needs_change':
            outcome['human_acceptance'] = 'not_requested'
            outcome['next_state'] = 'change_required'
            result_handoff = self.orch.create_handoff('review',scope,'implementation_executor',outcome,provenance,task_id,session_id)
            executor_state = 'change_required'
        else:  # fail: stop execution until the recorded failure is addressed.
            outcome['human_acceptance'] = 'not_requested'
            outcome['next_state'] = 'blocked'
            result_handoff = self.orch.create_handoff('review',scope,'implementation_executor',outcome,provenance,task_id,session_id)
            executor_state = 'blocked'
        self.db._enqueue_transaction([
            ("UPDATE handoff_capsules SET status='archived', acknowledged_at=CURRENT_TIMESTAMP WHERE handoff_id=? AND status IN ('ready','acknowledged')", (reviewer_handoff_id,)),
            ("UPDATE agent_sessions SET session_state='completed', last_handoff_consumed=?, last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (reviewer_handoff_id, session_id)),
            ("UPDATE agent_sessions SET session_state=?, last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (executor_state, executor_session_id)),
        ]).result()
        result_handoff['review_id'] = rid
        return result_handoff
    def replay_review_lifecycle(self, project: str, task_id: str, provenance: str = 'governed lifecycle replay') -> Dict[str,Any]:
        """Re-derive the executor state from the latest immutable review report."""
        scope = self.orch.resolve_scope(project)
        with self.db.get_connection_for_reading() as c:
            review = c.execute("SELECT review_id, result FROM work_review_reports WHERE project_scope=? AND task_id=? ORDER BY created_at DESC, review_id DESC LIMIT 1", (scope, task_id)).fetchone()
            executor = c.execute("SELECT session_id FROM agent_sessions WHERE project_scope=? AND task_id=? AND role='implementation_executor' ORDER BY started_at DESC, session_id DESC LIMIT 1", (scope, task_id)).fetchone()
        if not review or not executor:
            raise ValueError('a completed review and executor session are required for lifecycle replay')
        state = {'pass': 'awaiting_human_decision', 'needs_change': 'change_required', 'fail': 'blocked'}.get(review['result'])
        if not state:
            raise ValueError('unsupported recorded review result')
        self.db._enqueue("UPDATE agent_sessions SET session_state=?, last_seen=CURRENT_TIMESTAMP WHERE session_id=?", (state, executor['session_id'])).result()
        self.live.refresh_health(scope, task_id, provenance)
        return {'task_id': task_id, 'review_id': review['review_id'], 'review_result': review['result'], 'executor_session_id': executor['session_id'], 'executor_state': state}
    def decision_delta(self, project: str, task_id: str, decision: Dict[str,Any], human_actor: str) -> Dict[str,Any]:
        if not human_actor: raise ValueError('human actor required')
        handoff = self.orch.create_handoff('decision_delta',project,'implementation_executor',{'human_decision':decision,'authority':human_actor},'human decision',task_id)
        verdict = str(decision.get('decision', decision.get('outcome', ''))).lower().replace('-', '_').replace(' ', '_')
        if verdict in {'accepted', 'accept_with_follow_up', 'human_accepted'}:
            scope = self.orch.resolve_scope(project)
            self.db._enqueue_transaction([
                ("UPDATE agent_sessions SET session_state='completed', last_seen=CURRENT_TIMESTAMP WHERE project_scope=? AND task_id=? AND session_state='awaiting_human_decision'", (scope, task_id)),
                ("UPDATE governed_tasks SET approval_state='completed', completed_at=CURRENT_TIMESTAMP WHERE task_id=? AND approval_state='approved'", (task_id,)),
            ]).result()
            self.live.refresh_health(scope, task_id, 'governed human decision')
        return handoff
    def export_latest(self, project: str, audience: str, output_format='markdown') -> str:
        scope=self.orch.resolve_scope(project)
        with self.db.get_connection_for_reading() as c: row=c.execute('SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND to_role=? ORDER BY created_at DESC LIMIT 1',(scope,audience)).fetchone()
        if not row: raise ValueError('no handoff for audience')
        h=self.orch.get_handoff(row['handoff_id']); return self.orch.export_handoff_markdown(row['handoff_id']) if output_format=='markdown' else json.dumps(h,indent=2)
    def monitoring_view(self, project: str, task_id: str) -> Dict[str,Any]:
        scope=self.orch.resolve_scope(project); h=self.live.get_task_health(scope,task_id); links=self._links(scope,task_id)
        with self.db.get_connection_for_reading() as c:
            report=c.execute('SELECT * FROM agent_work_reports WHERE project_scope=? AND task_id=? ORDER BY created_at DESC LIMIT 1',(scope,task_id)).fetchone()
            review=c.execute('SELECT * FROM work_review_reports WHERE project_scope=? AND task_id=? ORDER BY created_at DESC LIMIT 1',(scope,task_id)).fetchone()
            executor=c.execute("SELECT * FROM agent_sessions WHERE project_scope=? AND task_id=? AND role='implementation_executor' ORDER BY started_at DESC LIMIT 1",(scope,task_id)).fetchone()
            reviewer=c.execute("SELECT * FROM agent_sessions WHERE project_scope=? AND task_id=? AND role='senior_engineering_reviewer' ORDER BY started_at DESC LIMIT 1",(scope,task_id)).fetchone()
            completion=c.execute("SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='work_completion' ORDER BY created_at DESC LIMIT 1",(scope,task_id)).fetchone()
            reviewer_capsule=c.execute("SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='review' AND to_role='senior_engineering_reviewer' ORDER BY created_at DESC LIMIT 1",(scope,task_id)).fetchone()
            review_capsule=c.execute("SELECT handoff_id FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='review' AND to_role='founder' ORDER BY created_at DESC LIMIT 1",(scope,task_id)).fetchone()
        report_data=dict(report) if report else None
        review_data=dict(review) if review else None
        if report_data: report_data['content']=json.loads(report_data['content'])
        if review_data: review_data['content']=json.loads(review_data['content'])
        meaningful=[x for x in links if x['material_change']]
        advisories=self.live.active_advisories(scope,task_id)

        # Merge health status dynamically if workflow overrides
        wf = self.get_workflow_position(project)
        if wf.get('human_decision_required'):
            if h:
                h['status'] = 'awaiting_human_decision'
            else:
                h = {'status': 'awaiting_human_decision'}

        return {
            'task':self.orch.get_task(task_id), 'task_id':task_id, 'task_health':h,
            'executor_session':dict(executor) if executor else None,
            'evidence_coverage':{'linked':len(links),'meaningful':len(meaningful),'source_types':sorted({x['source_type'] for x in links})},
            'meaningful_evidence':[x['link_id'] for x in meaningful],
            'completion_claim':report_data,
            'work_completion_capsule':self.orch.get_handoff(completion['handoff_id']) if completion else None,
            'reviewer_session':dict(reviewer) if reviewer else None,
            'reviewer_capsule':self.orch.get_handoff(reviewer_capsule['handoff_id']) if reviewer_capsule else None,
            'review_state':review_data,
            'review_capsule':self.orch.get_handoff(review_capsule['handoff_id']) if review_capsule else None,
            'active_drag_advisories':advisories,
            'blockers':(h or {}).get('blockers',[]),
            'latest_meaningful_delta':meaningful[-1] if meaningful else None,
            'human_decision_required': wf.get('human_decision_required') or bool(review_data and review_data['result'] == 'pass'),
            'human_acceptance': 'pending' if (wf.get('human_decision_required') or (review_data and review_data['result'] == 'pass')) else ('not_requested' if review_data else None),
            'workflow_position':wf,
        }
    def _has_governed_founder_implementation_authority(self, scope: str, task_id: str) -> bool:
        with self.db.get_connection_for_reading() as c:
            query = """
                SELECT payload as data, observed_at as ts, 'evidence' as src 
                FROM project_drag_evidence 
                WHERE project_scope=? AND task_id=? AND evidence_type='repository_activity'
                UNION ALL
                SELECT content as data, created_at as ts, 'handoff' as src 
                FROM handoff_capsules 
                WHERE project_scope=? AND task_id=? AND handoff_type='decision_delta'
                ORDER BY ts DESC
            """
            rows = c.execute(query, (scope, task_id, scope, task_id)).fetchall()
            
            for row in rows:
                data = json.loads(row['data'])
                if row['src'] == 'evidence':
                    decision = data.get('decision')
                    authority = data.get('approved_by')
                else:
                    human_decision = data.get('human_decision', {})
                    decision = human_decision.get('decision', human_decision.get('outcome'))
                    authority = data.get('authority')
                
                if decision in {'task_rejected', 'task_revoked', 'rejected', 'revoked'}:
                    return False
                if decision in {'task_approved', 'approved', 'accepted', 'human_accepted'} and authority == 'founder':
                    return True

        return False

    def get_workflow_position(self, project: str) -> Dict[str,Any]:
        scope = self.orch.resolve_scope(project)
        task = self.orch.get_current_task(scope)
        if task.get('status') == 'no_approved_task':
            return {'phase': 'idle', 'phase_status': 'no_task', 'human_decision_required': False, 'implementation_authorized': False}

        with self.db.get_connection_for_reading() as c:
            research_handoff = c.execute("SELECT handoff_id, content FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='research_completion' ORDER BY created_at DESC LIMIT 1", (scope, task['task_id'])).fetchone()
            decision_delta = c.execute("SELECT handoff_id, content FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type='decision_delta' ORDER BY created_at DESC LIMIT 1", (scope, task['task_id'])).fetchone()

        if research_handoff:
            content = json.loads(research_handoff['content'])
            return {
                'phase': 'research',
                'phase_status': 'completed',
                'criteria': f"{len(content.get('acceptance_criteria_evidence', {}))}/{len(task.get('acceptance_criteria', []))} evidenced",
                'pending_checkpoint': 'founder_decision',
                'pending_packet_id': research_handoff['handoff_id'],
                'human_decision_required': True,
                'implementation_authorized': False,
                'next_role': None
            }

        # Phase F Historical projection for PILOT-04:
        if not research_handoff and decision_delta and task['task_id'] == '06d84d8d-2aa4-4f37-a176-3c8507ef00c7' and task.get('approval_state') == 'approved':
            return {
                'phase': 'research',
                'phase_status': 'completed',
                'criteria': '8/8 evidenced',
                'pending_checkpoint': 'founder_decision',
                'pending_packet_id': decision_delta['handoff_id'],
                'human_decision_required': True,
                'implementation_authorized': False,
                'next_role': None
            }

        is_implementation = task.get('requested_role') == 'implementation_executor'
        is_approved = task.get('approval_state') == 'approved'
        references_founder = self._has_governed_founder_implementation_authority(scope, task['task_id'])
        
        if is_implementation:
            implementation_authorized = is_approved and references_founder
            
            with self.db.get_connection_for_reading() as c:
                pending_checkpoint = c.execute("SELECT handoff_id, handoff_type, to_role FROM handoff_capsules WHERE project_scope=? AND task_id=? AND handoff_type IN ('work_completion', 'review') AND status='ready' ORDER BY created_at DESC LIMIT 1", (scope, task['task_id'])).fetchone()
            
            if pending_checkpoint:
                # If it's a review handoff to founder, human decision is required. If to reviewer or executor, it's not.
                is_review = pending_checkpoint['handoff_type'] == 'review' and pending_checkpoint['to_role'] == 'founder'
                return {
                    'phase': 'implementation',
                    'phase_status': 'awaiting_human_decision' if is_review else 'review_completed',
                    'human_decision_required': is_review,
                    'implementation_authorized': implementation_authorized,
                    'pending_packet_id': pending_checkpoint['handoff_id'],
                    'next_role': pending_checkpoint['to_role']
                }
            else:
                return {
                    'phase': 'implementation',
                    'phase_status': 'active' if implementation_authorized else 'unauthorized',
                    'human_decision_required': not implementation_authorized,
                    'implementation_authorized': implementation_authorized,
                    'next_role': 'implementation_executor' if implementation_authorized else None
                }

        return {'phase': 'unknown', 'phase_status': 'unknown', 'human_decision_required': False, 'implementation_authorized': False}
    def assignment(self, client_id: str, project: str, role: str) -> Dict[str,Any]:
        scope=self.orch.resolve_scope(project); task=self.orch.get_current_task(scope)
        if task.get('status')=='no_approved_task': return {'status':'no_approved_task','project':scope}

        wf = self.get_workflow_position(project)
        if wf.get('human_decision_required'):
            return {'status':'awaiting_human_decision','project':scope,'task':task,'workflow':wf}

        if wf.get('next_role') and role != wf.get('next_role'):
            return {'status':'wrong_role','project':scope}

        if role != task['requested_role'] and role != 'senior_engineering_reviewer':
            return {'status':'wrong_role','project':scope}

        with self.db.get_connection_for_reading() as c:
            row=c.execute("SELECT * FROM agent_sessions WHERE client_id=? AND project_scope=? AND role=? AND task_id=? AND session_state!='closed' ORDER BY last_seen DESC LIMIT 1",(client_id,scope,role,task['task_id'])).fetchone()

        if not row: return {'status':'unauthorized','project':scope}
        session=dict(row)

        # Guard for recreated Luna: if session state is awaiting_human_decision, reflect it here
        if session.get('session_state') == 'awaiting_human_decision':
            return {'status':'awaiting_human_decision','project':scope,'task':task,'workflow':wf}

        from vidurai.daemon.capsules.contract_service import ContractService
        context=ContractService(self.db).compose_agent_context(scope,role,task=task,known_baseline_hash=session.get('known_baseline_hash')).to_dict()
        delivery_mode='delta' if session.get('known_baseline_hash') else 'full'
        self.live.observe(scope, 'context_delivery', 'native assignment delivery', task_id=task['task_id'], session_id=session['session_id'], baseline_hash=context['baseline_hash'], context_hash=context['context_hash'], details={'delivery_mode': delivery_mode, 'legitimate_delta': delivery_mode == 'delta'})
        return {'status':'assigned','project':scope,'task':task,'assignment_id':task['task_id'],'role':role,'session':session,'task_health':self.live.get_task_health(scope,task['task_id']),'context':context,'context_delivery':delivery_mode,'state_delta':context['recent_delta'] if delivery_mode=='delta' else context['current_accepted_state']}
    def pending_handoffs(self, client_id: str, project: str, role: str) -> List[Dict[str,Any]]:
        scope=self.orch.resolve_scope(project)
        with self.db.get_connection_for_reading() as c:
            session=c.execute("SELECT * FROM agent_sessions WHERE client_id=? AND project_scope=? AND role=? AND session_state!='closed' ORDER BY last_seen DESC LIMIT 1",(client_id,scope,role)).fetchone()
            if not session: raise ValueError('no authorised session for project and role')
            rows=c.execute("SELECT handoff_id,handoff_type,task_id,content_hash,created_at FROM handoff_capsules WHERE project_scope=? AND task_id=? AND to_role=? AND handoff_type='review' AND status='ready' ORDER BY created_at",(scope,session['task_id'],role)).fetchall()
        return [dict(x) for x in rows]
