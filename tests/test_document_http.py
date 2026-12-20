"""HTTP integration verifies the actual route boundary without paid calls."""
import base64
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from http.server import ThreadingHTTPServer
from urllib.request import Request,urlopen
from urllib.error import HTTPError
import unittest
from unittest.mock import patch
import zipfile
from app import web_demo
from app.case_catalog import CaseCatalog,ROOT
from app.store import JsonRunStore

class DocumentHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory();root=Path(cls.temp.name)
        cls.store_patch=patch.object(web_demo,'STORE',JsonRunStore(root));cls.store_patch.start()
        cls.catalog_patch=patch.object(web_demo,'CATALOG',CaseCatalog(root));cls.catalog_patch.start()
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),web_demo.Handler)
        cls.thread=Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
        cls.url='http://127.0.0.1:'+str(cls.server.server_port)
    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.store_patch.stop();cls.catalog_patch.stop();cls.temp.cleanup()
    def request(self,path,data=None,headers=None):
        request=Request(self.url+path,data=json.dumps(data).encode() if data is not None else None,headers={'Content-Type':'application/json',**(headers or {})})
        try:
            with urlopen(request) as r:return r.status,r.read()
        except HTTPError as e:return e.code,e.read()
    def test_four_cases_direct_load_download_no_model(self):
        with patch.object(web_demo.DeepSeekClient,'call',side_effect=AssertionError('unexpected paid call')) as call:
            status,data=self.request('/cases');self.assertEqual(status,200);self.assertEqual(len(json.loads(data)['cases']),4)
            for cid in ['shared-design','university','recruitment','routine']:
                status,data=self.request('/cases/'+cid);self.assertEqual(status,200);self.assertTrue(json.loads(data)['organization']['nodes'])
                status,data=self.request('/cases/'+cid+'/download');self.assertEqual(status,200)
                with zipfile.ZipFile(io.BytesIO(data)) as z:self.assertFalse(any('参考' in x for x in z.namelist()))
            call.assert_not_called()
    def test_upload_remove_replace_and_server_owned_sources(self):
        p=ROOT/'routine/01_每周盘点任务.docx'
        status,data=self.request('/documents',{'files':[{'name':p.name,'data':base64.b64encode(p.read_bytes()).decode()}]})
        self.assertEqual(status,200);draft=json.loads(data);self.assertEqual(len(draft['sources']),1)
        status,data=self.request('/documents',{'base':{'draft_id':draft['draft_id']},'keep_source_ids':[],'files':[{'name':'replacement.txt','data':base64.b64encode('替换材料'.encode()).decode()}]})
        self.assertEqual(status,200);replacement=json.loads(data);self.assertNotIn('organization',replacement)
        self.assertEqual(replacement['sources'][0]['text'],'替换材料')
        forged={**replacement,'sources':[{'text':'forged'}]}
        self.assertEqual(web_demo.resolve_materials(forged)['sources'][0]['text'],'替换材料')
    def test_cross_origin_and_missing_cases_rejected(self):
        self.assertEqual(self.request('/documents',{'files':[]},{'Origin':'https://untrusted.example'})[0],403)
        self.assertEqual(self.request('/cases/unknown')[0],404)
        self.assertEqual(self.request('/cases/routine/download?file=-1')[0],404)
    def test_organization_edit_keeps_template(self):
        case=web_demo.CATALOG.get('routine');nodes=deepcopy(case['organization']['nodes']);nodes[1]['position']='记录专员'
        status,data=self.request('/organization-edit',{'base':{'case_id':'routine','version':'1.0.0'},'nodes':nodes,'edges':case['organization']['edges'],'reason':'测试用修订依据。'})
        self.assertEqual(status,200);amended=json.loads(data)
        self.assertEqual(amended['organization']['nodes'][1]['position'],'记录专员')
        self.assertNotIn('case_id',amended)
        self.assertEqual(web_demo.CATALOG.get('routine')['organization']['nodes'][1]['position'],'行政专员')
