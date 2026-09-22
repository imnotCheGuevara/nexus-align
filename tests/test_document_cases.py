"""Office input boundaries and general-case safety; replay is not real model validation."""
import base64
from copy import deepcopy
import io
import json
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
import zipfile

from app.case_catalog import CaseCatalog, ROOT
from app.document_intake import build_document_inputs, validate_organization, correct_organization
from app.documents import extract_document, extract_uploads
from app.orchestrator import Orchestrator, OrchestratorConfig
from app.semantic_agents import semantic_agents
from app.store import JsonRunStore
from app.demo import human_input

START=('A01','A02','A03','A04','A05','A06','A07','A09','A10','A08','A11','A12')

class GeneralReplay:
    def __init__(self,conflict=False, gap=False):
        self.calls=[];self.conflict=conflict;self.gap=gap
    def call(self,aid,task,data,schema,**kwargs):
        self.calls.append(aid)
        inputs=data['inputs'];issue=inputs['ISSUE_INPUT'];nodes=issue['organization']['nodes']
        if aid=='A01':
            a={'summary':issue['summary'],'decision':issue['decision_needed'],'missing_fields':[],'source_ids':[s['source_id'] for s in inputs['SOURCE_MATERIAL']]}
        elif aid=='A02':
            a={'selections':[{'ref':r,'relevance':'测试来源','classification':'VERIFIED_FACT'} for r in data['allowed_refs']], 'missing_evidence':[{'question':'请提供本次确认依据。','blocking':True,'owner_role_id':nodes[-1]['role_id'],'check':'OTHER'}] if self.gap else []}
        elif aid=='A03':a={'questions':[],'dependencies':[]}
        elif aid=='A05':
            refs=[i['source_refs'][0] for i in inputs['EVIDENCE_CANDIDATES']['items']]
            a={'profiles':[{'role_id':n['role_id'],'focus':'本职任务','explanation_depth':'简洁','rationale':'按职责','refs':[refs[i%len(refs)]]} for i,n in enumerate(nodes)]}
        elif aid=='A06':
            refs=[i['source_refs'][0] for i in inputs['EVIDENCE_CANDIDATES']['items']]
            a={'routes':[{'role_id':n['role_id'],'evidence_refs':[refs[i%len(refs)]],'reason':'本职事项','need_to_answer':[],'need_to_provide':[],'excluded_reason':'无关来源不发送'} for i,n in enumerate(nodes)]}
        elif aid=='A07':a={'packets':[{'role_id':r['role_id'],'explanation':'核对本职任务','impact':'按约定推进','questions':[],'refs':r['evidence_refs']} for r in inputs['ROUTING_PLAN']['routes']]}
        elif aid=='A08':
            supplied={k:v for h in inputs['HUMAN_INPUT'] for k,v in h.get('answers',{}).items()}
            a={'answers':[{'request_id':rid,'interpretation':v['response'],'stance':'UNKNOWN' if '未知' in v['response'] else 'CONFIRMED'} for rid,v in supplied.items()],'next_questions':[]}
        elif aid=='A09':
            refs=[i['source_refs'][0] for i in inputs['EVIDENCE_CANDIDATES']['items']]
            a={'candidates':[{'kind':'RESOURCE','summary':'测试资源冲突','opposing_conditions':['需求','容量不足'],'role_ids':[nodes[0]['role_id']],'refs':refs[:2]}] if self.conflict else []}
        elif aid=='A10':a={'classifications':[{'conflict_id':c['conflict_id'],'kind':c['type'],'valid_conflict':True,'root_cause':'测试原因','blocking':True,'needs_human':True,'clarification':'请核对本次资源。'} for c in data['decision']['conflicts']]}
        elif aid=='A11':a={'score':.9,'reasons':['测试评分'],'unresolved':[]}
        elif aid=='A12':a={'recommendation':data['safe_gate']['recommendation'],'reason':'测试建议','attendee_role_ids':data['safe_gate']['attendee_role_ids'],'agenda':data['safe_gate']['agenda'],'timebox_minutes':data['safe_gate']['timebox_minutes']}
        else:raise AssertionError('Preloaded A04 must never call model')
        return a,{'status':'OFFLINE_REPLAY','charged_upper_cny':0}

class DocumentCaseTests(unittest.TestCase):
    def setUp(self):
        self.temp=TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.catalog=CaseCatalog(self.root)
    def run_case(self,confirmed=True,conflict=False,gap=False):
        client=GeneralReplay(conflict,gap);agents=semantic_agents(client)
        for a in agents.values():a.mode='MOCK'
        o=Orchestrator(agents,JsonRunStore(self.root/'runs'),OrchestratorConfig(max_attempts=1))
        d,a=build_document_inputs(self.catalog.get('routine'),confirmed,'MODEL')
        result=o.start(d,a,plan=START)
        self.assertNotEqual(result['run_record']['status'],'FAILED',result['decision']['errors'])
        return result,client,o
    def test_correction_is_attributed_and_does_not_mutate_template(self):
        case=self.catalog.get('routine');nodes=deepcopy(case['organization']['nodes'])
        nodes[1]['position']='行政专员兼记录人'
        updated=correct_organization(case,nodes,case['organization']['edges'],'测试输入：主管确认记录职责。')
        self.assertNotIn('case_id',updated)
        self.assertEqual(updated['risk_level'],'UNKNOWN')
        self.assertEqual(updated['organization']['origin'],'HUMAN_AMENDED')
        self.assertEqual(updated['sources'][-1]['classification'],'TO_CONFIRM')
        self.assertEqual(self.catalog.get('routine')['organization']['nodes'][1]['position'],'行政专员')
        build_document_inputs(updated,False,'MODEL')

    def test_download_survives_source_tree_change(self):
        with patch('app.case_catalog.ROOT', self.root/'missing'):
            name,data=self.catalog.download('routine','1.0.0',0)
        self.assertTrue(name.endswith('.docx'));self.assertTrue(data.startswith(b'PK'))

    def test_four_cases_seed_idempotent_and_isolated(self):
        self.catalog.seed()
        with sqlite3.connect(self.catalog.path) as db:self.assertEqual(db.execute('select count(*) from cases').fetchone()[0],4)
        case=self.catalog.get('routine');case['organization']['nodes'][0]['name']='mutated'
        self.assertEqual(self.catalog.get('routine')['organization']['nodes'][0]['name'],'许岚')
    def test_four_cases_define_case_scoped_decision_authority(self):
        for listed in self.catalog.listing():
            case=self.catalog.get(listed['case_id'],listed['version'])
            case_role_ids={n['role_id'] for n in case['organization']['nodes']}
            decision,_=build_document_inputs(case,False,'MODEL')
            reviewers=[r for r in decision['roles'] if 'DECISION_AUTHORITY' in r['responsibilities']]
            self.assertTrue(reviewers,listed['case_id'])
            self.assertTrue({r['role_id'] for r in reviewers} <= case_role_ids,listed['case_id'])
    def test_download_whitelist(self):
        for cid,count in [('shared-design',4),('university',3),('recruitment',5),('routine',3)]:
            _,data=self.catalog.download(cid,'1.0.0')
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                self.assertEqual(len(z.namelist()),count)
                self.assertFalse(any(n.endswith('.md') or '参考' in n for n in z.namelist()))
    def test_all_materials_parse_with_locations(self):
        for case in self.catalog.listing():
            for s in case['sources']:
                got=extract_document(s['filename'],(ROOT/case['case_id']/s['filename']).read_bytes())
                self.assertTrue(got['excerpts'])
                self.assertTrue(all(e['quote_span'] and e['text'] for e in got['excerpts']))
    def test_reject_bad_duplicate_encrypted_and_formula_without_cache(self):
        for name,data in [('bad.doc',b'old'),('bad.pdf',b'bad'),('bad.docx',b'bad'),('empty.txt',b' '),('large.txt',b'a'*18001)]:
            with self.assertRaises(ValueError):extract_document(name,data)
        file={'name':'one.txt','data':base64.b64encode(b'hello').decode()}
        with self.assertRaises(ValueError):extract_uploads([file,file])
        from openpyxl import Workbook
        w=Workbook();w.active['A1']='=1+1';b=io.BytesIO();w.save(b)
        with self.assertRaisesRegex(ValueError,'公式无缓存'):extract_document('formula.xlsx',b.getvalue())
        from pypdf import PdfWriter
        w=PdfWriter();w.add_blank_page(width=100,height=100);w.encrypt('secret');b=io.BytesIO();w.write(b)
        with self.assertRaisesRegex(ValueError,'加密'):extract_document('encrypted.pdf',b.getvalue())
    def test_generic_sources_do_not_inherit_old_roles(self):
        for cid,count in [('university',5),('recruitment',8),('routine',3)]:
            d,a=build_document_inputs(self.catalog.get(cid),False,'MODEL')
            self.assertEqual(len(d['roles']),count)
            self.assertFalse(any('orbit' in r['role_id'] for r in d['roles']))
            self.assertIn('REQUIRED_ROLE_UNCERTAIN',d['workflow']['flags'])
    def test_organization_rejects_unknown_refs_and_cycles(self):
        c=self.catalog.get('routine');o=deepcopy(c['organization']);o['nodes'][0]['refs']=['src.fake#p1']
        with self.assertRaises(ValueError):validate_organization(o,c['sources'])
        o=deepcopy(c['organization']);o['edges'].append({**o['edges'][0],'from':o['edges'][0]['to'],'to':o['edges'][0]['from']})
        with self.assertRaises(ValueError):validate_organization(o,c['sources'])
    def test_routine_no_conflict_no_meeting_still_pending_human(self):
        r,c,_=self.run_case()
        self.assertEqual(r['decision']['conflicts'],[])
        self.assertEqual(r['decision']['requests'],[])
        self.assertEqual(r['decision']['meeting_gate']['recommendation'],'NO_MEETING')
        self.assertEqual(r['decision']['human_review']['status'],'PENDING')
        self.assertNotIn('A04',c.calls)
        self.assertEqual(len(c.calls),11)
    def test_unconfirmed_roles_force_human_review(self):
        r,_,_=self.run_case(confirmed=False)
        self.assertEqual(r['decision']['meeting_gate']['recommendation'],'HUMAN_REVIEW')
    def test_generic_resource_conflict_is_not_dropped(self):
        r,_,_=self.run_case(conflict=True)
        self.assertEqual(r['decision']['conflicts'][0]['type'],'RESOURCE')
        self.assertTrue(r['decision']['requests'])
        self.assertFalse(any('orbit' in x['request_id'] for x in r['decision']['requests']))
        self.assertNotEqual(r['decision']['meeting_gate']['recommendation'],'NO_MEETING')
    def test_missing_evidence_targets_actual_information_holder(self):
        r,_,o=self.run_case(gap=True)
        request=r['decision']['requests'][0]
        self.assertEqual(request['to_role_id'],'role.routine.du')
        reply=human_input('unknown',answers={request['request_id']:{'response':'未知','evidence_refs':[]}})
        updated=o.resume(r['run_record']['run_id'],[reply],plan=('A08','A11','A12'))
        self.assertNotEqual(updated['run_record']['status'], 'FAILED', updated['decision']['errors'])
        self.assertEqual(updated['decision']['requests'][0]['status'],'OPEN')
        self.assertNotEqual(updated['decision']['meeting_gate']['recommendation'],'NO_MEETING')

    def test_a08_contract_covers_all_replies_across_rounds(self):
        client=GeneralReplay(conflict=True,gap=True);agents=semantic_agents(client)
        for a in agents.values():a.mode='MOCK'
        o=Orchestrator(agents,JsonRunStore(self.root/'multiround'),OrchestratorConfig(max_attempts=1))
        decision,artifacts=build_document_inputs(self.catalog.get('routine'),True,'MODEL')
        result=o.start(decision,artifacts,plan=START);requests=result['decision']['requests']
        first=human_input('round-one',answers={requests[0]['request_id']:{'response':'第一项已确认','evidence_refs':[]}})
        result=o.resume(result['run_record']['run_id'],[first],plan=('A08',))
        second=human_input('round-two',answers={requests[1]['request_id']:{'response':'第二项已确认','evidence_refs':[]}})
        captured=[];original=client.call
        def call(aid,task,data,schema,**kwargs):
            if aid=='A08':captured.append(deepcopy(data))
            return original(aid,task,data,schema,**kwargs)
        with patch.object(client,'call',side_effect=call):
            result=o.resume(result['run_record']['run_id'],[second],plan=('A08',))
        self.assertNotEqual(result['run_record']['status'],'FAILED')
        self.assertEqual(set(captured[-1]['required_reply_ids']),{r['request_id'] for r in requests})
        self.assertIn('exactly once',captured[-1]['reply_coverage_rule'])

    def test_a08_extra_unanswered_id_retries_with_safe_feedback(self):
        client=GeneralReplay(conflict=True,gap=True);agents=semantic_agents(client)
        for a in agents.values():a.mode='MOCK'
        o=Orchestrator(agents,JsonRunStore(self.root/'retry'),OrchestratorConfig(max_attempts=2,retry_delay_seconds=0))
        decision,artifacts=build_document_inputs(self.catalog.get('routine'),True,'MODEL')
        result=o.start(decision,artifacts,plan=START);requests=result['decision']['requests']
        reply=human_input('one-only',answers={requests[0]['request_id']:{'response':'已确认','evidence_refs':[]}})
        attempts=[];original=client.call
        def call(aid,task,data,schema,**kwargs):
            candidate,receipt=original(aid,task,data,schema,**kwargs)
            if aid=='A08' and data['required_reply_ids']:
                attempts.append(deepcopy(data))
                if len(attempts)==1:
                    candidate['answers'].append({'request_id':requests[1]['request_id'],
                                                 'interpretation':'未收到回复','stance':'UNKNOWN'})
            return candidate,receipt
        with patch.object(client,'call',side_effect=call):
            result=o.resume(result['run_record']['run_id'],[reply],plan=('A08',))
        a08_calls=[c for c in result['run_record']['calls'] if c['agent_id']=='A08'][-2:]
        self.assertEqual([c['status'] for c in a08_calls],['FAILED','NEEDS_INPUT'])
        self.assertEqual(a08_calls[0]['error']['code'],'agent.reply-coverage')
        self.assertIn('retry_validation_feedback',attempts[1])

    def test_a08_cannot_omit_reply_from_earlier_round(self):
        client=GeneralReplay(conflict=True,gap=True);agents=semantic_agents(client)
        for a in agents.values():a.mode='MOCK'
        o=Orchestrator(agents,JsonRunStore(self.root/'omission'),OrchestratorConfig(max_attempts=1))
        decision,artifacts=build_document_inputs(self.catalog.get('routine'),True,'MODEL')
        result=o.start(decision,artifacts,plan=START);requests=result['decision']['requests']
        first=human_input('round-one',answers={requests[0]['request_id']:{'response':'第一项已确认','evidence_refs':[]}})
        result=o.resume(result['run_record']['run_id'],[first],plan=('A08',))
        second=human_input('round-two',answers={requests[1]['request_id']:{'response':'第二项已确认','evidence_refs':[]}})
        original=client.call
        def omit_old(aid,task,data,schema,**kwargs):
            candidate,receipt=original(aid,task,data,schema,**kwargs)
            if aid=='A08':
                latest_ids=set(data['inputs']['HUMAN_INPUT'][-1].get('answers',{}))
                candidate['answers']=[a for a in candidate['answers'] if a['request_id'] in latest_ids]
            return candidate,receipt
        with patch.object(client,'call',side_effect=omit_old):
            result=o.resume(result['run_record']['run_id'],[second],plan=('A08',))
        call=result['run_record']['calls'][-1]
        self.assertEqual(call['status'],'FAILED')
        self.assertEqual(call['error']['code'],'agent.reply-coverage')

if __name__=='__main__':unittest.main()
