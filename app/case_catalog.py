"""Versioned, preloaded synthetic cases. Local SQLite or existing hosted Postgres."""
import base64
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
import zipfile

ROOT = Path(__file__).resolve().parents[1] / 'examples/document-cases'


class CaseCatalog:
    def __init__(self, root):
        self.path = Path(root) / 'cases.sqlite3'
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if os.getenv('DATABASE_URL'):
            from app.postgres_store import initialize
            initialize()
        else:
            with sqlite3.connect(self.path) as db:
                db.execute('CREATE TABLE IF NOT EXISTS cases (id TEXT, version TEXT, payload TEXT, PRIMARY KEY(id,version))')
                db.execute('CREATE TABLE IF NOT EXISTS case_files (digest TEXT PRIMARY KEY, payload BLOB NOT NULL)')
        self.seed()

    def seed(self):
        for path in sorted(ROOT.glob('*/case.json')):
            case = json.loads(path.read_text())
            from app.documents import validate_sources
            from app.document_intake import validate_organization
            validate_sources(case['sources'])
            validate_organization(case['organization'],case['sources'])
            for s in case['sources']:
                data = (path.parent / s['filename']).read_bytes()
                if hashlib.sha256(data).hexdigest() != s['sha256']:
                    raise ValueError('案例文件与版本不一致，请重新整理并发布新版本。')
                if os.getenv('DATABASE_URL'):
                    from app.postgres_store import connection
                    with connection() as db:
                        db.execute('INSERT INTO nexus_documents VALUES (%s,%s::jsonb) ON CONFLICT DO NOTHING',
                                   ('case-files/'+s['sha256'],json.dumps({'data':base64.b64encode(data).decode()})))
                else:
                    with sqlite3.connect(self.path) as db:
                        db.execute('INSERT OR IGNORE INTO case_files VALUES (?,?)',(s['sha256'],data))
            encoded = json.dumps(case, ensure_ascii=False, sort_keys=True)
            if os.getenv('DATABASE_URL'):
                from app.postgres_store import connection
                key = f"cases/{case['case_id']}/{case['version']}"
                with connection() as db:
                    db.execute('INSERT INTO nexus_documents VALUES (%s,%s::jsonb) ON CONFLICT DO NOTHING', (key, encoded))
                    row = db.execute('SELECT payload FROM nexus_documents WHERE key=%s',(key,)).fetchone()[0]
            else:
                with sqlite3.connect(self.path) as db:
                    db.execute('INSERT OR IGNORE INTO cases VALUES (?,?,?)', (case['case_id'],case['version'],encoded))
                    row = json.loads(db.execute('SELECT payload FROM cases WHERE id=? AND version=?',(case['case_id'],case['version'])).fetchone()[0])
            if row != case:
                raise ValueError('已发布案例版本不能覆盖，请增加版本号。')

    def get(self, identifier, version='1.0.0'):
        if os.getenv('DATABASE_URL'):
            from app.postgres_store import connection
            with connection() as db:
                row=db.execute('SELECT payload FROM nexus_documents WHERE key=%s',(f'cases/{identifier}/{version}',)).fetchone()
            if row: return row[0]
        else:
            with sqlite3.connect(self.path) as db:
                row=db.execute('SELECT payload FROM cases WHERE id=? AND version=?',(identifier,version)).fetchone()
            if row: return json.loads(row[0])
        raise ValueError('推荐案例或版本不存在。')

    def listing(self):
        return [{k:c[k] for k in ('case_id','version','title','summary','sources')} for c in
                (self.get(p.parent.name,json.loads(p.read_text())['version']) for p in sorted(ROOT.glob('*/case.json')))]

    def download(self, identifier, version, index=None):
        case=self.get(identifier,version)
        def read(s):
            if os.getenv('DATABASE_URL'):
                from app.postgres_store import connection
                with connection() as db:
                    row=db.execute('SELECT payload FROM nexus_documents WHERE key=%s',('case-files/'+s['sha256'],)).fetchone()
                if row is None:raise ValueError('该版本文件未预加载。')
                data=base64.b64decode(row[0]['data'])
            else:
                with sqlite3.connect(self.path) as db:
                    row=db.execute('SELECT payload FROM case_files WHERE digest=?',(s['sha256'],)).fetchone()
                if row is None:raise ValueError('该版本文件未预加载。')
                data=row[0]
            if hashlib.sha256(data).hexdigest()!=s['sha256']:
                raise ValueError('该版本下载文件不可用。')
            return data
        if index is not None:
            if index < 0 or index >= len(case['sources']): raise ValueError('未知文件。')
            s=case['sources'][index]
            return s['filename'], read(s)
        out=io.BytesIO()
        with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
            for s in case['sources']: z.writestr(s['filename'],read(s))
        return identifier+'-'+version+'.zip',out.getvalue()
