#!/usr/bin/env python3
"""Explicit paid HTTP smoke test using synthetic TEST input and the existing SQL budget."""
import argparse
import json
import os
from pathlib import Path
import sys
import threading
import time
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.evaluate_t006_model import model_inputs, CASES, load_settings
from app.postgres_store import PostgresRunStore, read_budget, export_run
from scripts.audit_semantic_run import audit


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--local-settings', type=Path, required=True)
    parser.add_argument('--config', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--recover-run', help='Retry a saved failed run; preserves the original and uses the same budget')
    args=parser.parse_args()
    if args.output.exists(): parser.error('Use a new evidence directory; preserve previous attempts.')
    settings=json.loads(args.local_settings.read_text())
    os.environ.update(settings)
    os.environ['NEXUS_BUDGET_CNY']='5'
    load_settings(args.config)
    from app import web_demo as web
    case=json.loads(CASES.read_text())['cases'][0]
    # Remove precisely the scripted approval, while retaining confirmed TEST roles.
    def fixture(*_):
        decision, artifacts=model_inputs(case)
        return decision,[a for a in artifacts if not a['content'].get('answers')]
    human=web.human_input
    def scripted(identifier, **kwargs): return human('TEST-'+identifier, **kwargs)
    before=read_budget()
    args.output.mkdir(parents=True)
    from app.semantic_agents import SemanticAgent
    result={'model':SemanticAgent.model_info, 'recovered_from':args.recover_run, 'mode':'LIVE_MODEL_HTTP_SCRIPTED_TEST', 'steps':[], 'passed':False,
            'limitations':['Synthetic scripted human actions are not real acceptance.']}
    server=ThreadingHTTPServer(('127.0.0.1',0),web.Handler)
    worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
    def request(path, payload=None):
        conn=HTTPConnection(*server.server_address,timeout=15)
        try:
            conn.request('POST' if payload else 'GET',path,json.dumps(payload) if payload else None,
                         {'Content-Type':'application/json'})
            response=conn.getresponse();body=json.loads(response.read())
            if response.status not in (200,202): raise RuntimeError('HTTP '+str(response.status))
            return body
        finally: conn.close()
    def action(payload):
        started=time.monotonic()
        job=request('/action',{'mode':'MODEL',**payload})
        while time.monotonic()-started < 600:
            reply=request('/jobs/'+job['job_id'])
            if reply['status'] in ('DONE','ERROR'):
                result['steps'].append({'action':payload['action'],'job_status':reply['status'],
                    'elapsed_seconds':round(time.monotonic()-started,3), 'job_id':job['job_id']})
                if reply['status']=='ERROR': raise RuntimeError(reply.get('error_code','job.error'))
                return reply['result']
            time.sleep(.25)
        raise TimeoutError('HTTP smoke job deadline')
    try:
        with patch.object(web,'browser_inputs',fixture), patch.object(web,'human_input',scripted):
            if args.recover_run:
                second=action({'action':'recover','run_id':args.recover_run})
                rid=second['run_record']['run_id'];result['run_id']=rid
            else:
                first=action({'action':'start','confirm_roles':True})
                rid=first['run_record']['run_id'];result['run_id']=rid
                assert first['run_record']['status']=='WAITING_FOR_INPUT'
                second=action({'action':'answer','run_id':rid,'answers':{
                    'request.orbit.asset-approval':{'response':case['answer'],'evidence_refs':[]}}})
            result['gate']=second['decision']['meeting_gate']['recommendation']
            assert second['run_record']['status']=='AWAITING_HUMAN'
            assert result['gate']=='NO_MEETING'
            final=action({'action':'review','run_id':rid,'actor_role_id':'role.portfolio-director',
                          'review_action':'CONFIRM','reason':'TEST scripted acceptance of synthetic case; not real user acceptance.'})
            assert final['run_record']['status']=='COMPLETED'
            with TemporaryDirectory() as folder, patch.object(web,'JOBS',{}):
                with patch.object(web,'STORE',PostgresRunStore(Path(folder))):
                    assert request('/runs/'+rid)['decision']==final['decision']
                    result['reload_without_local_files']=True
            result['passed']=True
    except Exception as exc:
        result['failure_type']=type(exc).__name__
    finally:
        server.shutdown();server.server_close();worker.join()
        after=read_budget()
        result['task_cumulative_upper_cny']=sum(e['charged_upper_cny'] for e in after['entries'])
        result['additional_upper_cny']=result['task_cumulative_upper_cny']-sum(e['charged_upper_cny'] for e in before['entries'])
        result['additional_calls']=len(after['entries'])-len(before['entries'])
        if result.get('run_id'):
            export_run(web.STORE,result['run_id'],args.output)
            result['audit']=audit(args.output/'runs'/result['run_id'])
            record=web.STORE.load_run(result['run_id'])
            parent=record.get('supersedes_run_id')
            if parent and len(record['calls']) <= 4:
                export_run(web.STORE,parent,args.output)
                result['checkpoint_parent_audit']=audit(args.output/'runs'/parent)
                result['lineage_successful_model_agents']=sorted(set(result['audit']['successful_model_agents']) |
                    set(result['checkpoint_parent_audit']['successful_model_agents']))
                result['recovery_scope']='Validated parent checkpoint plus current tail; not a fresh uninterrupted 12-agent run.'
        (args.output/'http-report.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
        (args.output/'task-budget.json').write_text(json.dumps(after,indent=2)+'\n')
        print(json.dumps({k:v for k,v in result.items() if k!='audit'},ensure_ascii=False,indent=2))
    return int(not result['passed'])


if __name__=='__main__': raise SystemExit(main())
