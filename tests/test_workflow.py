import asyncio, json
import mcp.types as types
from vidurai.storage.database import MemoryDatabase
from vidurai.daemon.orchestration import OrchestrationService
from vidurai.daemon.workflow import WorkLifecycleService
from vidurai.daemon.mcp.permissions import ClientAuthenticator, PermissionManager, Permission
from vidurai.daemon.mcp.gateway import MCPGateway

def test_work_capture_completion_review_and_export(tmp_path):
    db=MemoryDatabase(tmp_path/'w.db'); o=OrchestrationService(db); w=WorkLifecycleService(db)
    t=o.create_task('p','work','do work','implementation_executor',['x'],['tests'],[],[],'founder'); o.approve_task(t['task_id'],'founder')
    e=o.start_session('executor','agent','implementation_executor','p',t['task_id']); o.acknowledge_session(e['session_id'],'b','c')
    assert w.capture('p','test','pytest:1',{'test_type':'focused','result':'passed','material_change':True},'pytest',t['task_id'],e['session_id'])['status']=='linked'
    assert w.capture('p','test','unknown',{},'pytest')['status']=='quarantined'
    completion=w.submit_completion(e['session_id'],{'claimed_status':'completed','summary':'done','claimed_tests':['pytest:1'],'claimed_commit':'abc'},'executor')
    assert completion['evidence_gaps']==['Claimed commit has no observed Git evidence.']
    capsule=w.reviewer_capsule(completion['handoff']['handoff_id']); assert capsule['claim_vs_observed']['gaps']
    r=o.start_session('reviewer','review','senior_engineering_reviewer','p',t['task_id']); review=w.submit_review('reviewer',r['session_id'],completion['reviewer_handoff']['handoff_id'],{'result':'pass','evidence_refs':['pytest:1']},'reviewer')
    assert review['handoff_type']=='review' and review['content']['human_acceptance']=='pending'
    assert completion['handoff']['handoff_id'] != completion['reviewer_handoff']['handoff_id']
    assert 'Review' in w.export_latest('p','senior_engineering_reviewer')
    assert w.monitoring_view('p',t['task_id'])['completion_claim']

def test_report_work_permission_is_scoped(tmp_path):
    db=MemoryDatabase(tmp_path/'m.db'); o=OrchestrationService(db); t=o.create_task('p','w','w','implementation_executor',[],[],[],[],'f');o.approve_task(t['task_id'],'founder'); s=o.start_session('executor','a','implementation_executor','p',t['task_id'])
    auth=ClientAuthenticator(tmp_path); token=auth.generate_credential('executor'); PermissionManager(tmp_path).grant('executor',Permission.REPORT_WORK); g=MCPGateway('executor',token,db_path=str(db.db_path),config_dir=tmp_path)
    res=asyncio.run(g.call_tool(None,types.CallToolRequestParams(name='submit_work_report',arguments={'project_path':'p','session_id':s['session_id'],'claim':{'claimed_status':'completed'}})))
    assert not res.is_error and json.loads(res.content[0].text)['report_id']
    auth2=ClientAuthenticator(tmp_path); tok2=auth2.generate_credential('reader'); PermissionManager(tmp_path).grant('reader',Permission.READ_ONLY); denied=MCPGateway('reader',tok2,db_path=str(db.db_path),config_dir=tmp_path)
    assert asyncio.run(denied.call_tool(None,types.CallToolRequestParams(name='submit_work_report',arguments={'project_path':'p','session_id':s['session_id'],'claim':{}}))).is_error
