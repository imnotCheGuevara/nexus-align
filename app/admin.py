"""Separate loopback-only, read-only administration server. No demo route."""
import hmac
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from app.model_budget import budget_limits
from app.postgres_store import connection, initialize, read_budget


def overview():
    limit, max_calls = budget_limits()
    ledger = read_budget()
    entries = ledger['entries']
    spent = sum(e['charged_upper_cny'] for e in entries)
    with connection() as db:
        version = db.execute('SHOW server_version').fetchone()[0]
        count = db.execute('SELECT count(*) FROM nexus_documents').fetchone()[0]
        # ponytail: latest 100 runs; add pagination when the competition demo exceeds this.
        runs = [row[0] for row in db.execute(
            "SELECT payload FROM nexus_documents WHERE key LIKE 'runs/%/run.json' "
            "ORDER BY payload->>'started_at' DESC LIMIT 100").fetchall()]
    fields = ('run_id', 'status', 'started_at', 'updated_at', 'errors')
    report_path = os.getenv('NEXUS_EVALUATION_REPORT')
    report = json.loads(Path(report_path).read_text()) if report_path and Path(report_path).is_file() else None
    continuation_path = os.getenv('NEXUS_EVALUATION_CONTINUATION')
    continuation = json.loads(Path(continuation_path).read_text()) if continuation_path and Path(continuation_path).is_file() else None
    return {'continuation': continuation, 'database': {'engine': 'PostgreSQL', 'version': version, 'documents': count},
            'budget': {'limit_cny': limit, 'charged_upper_cny': round(spent, 6),
                       'remaining_cny': round(max(0, limit-spent), 6),
                       'calls': sum(e.get('status') != 'IMPORTED' for e in entries),
                       'blocked': bool(ledger.get('blocked') or spent >= limit or sum(e.get('status') != 'IMPORTED' for e in entries) >= max_calls)},
            'runs': [{key: run[key] for key in fields if key in run} for run in runs],
            'evaluation': report}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Never log credentials, query strings or run contents.

    def send(self, code, value, content_type='application/json'):
        body = (json.dumps(value, ensure_ascii=False) if content_type == 'application/json' else value).encode()
        self.send_response(code)
        for name, value in {'Content-Type': content_type+'; charset=utf-8', 'Content-Length': str(len(body)),
                            'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff',
                            'Content-Security-Policy': "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"}.items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if (self.client_address[0] != '127.0.0.1' or
            self.headers.get('Host') not in {f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'} or
            self.headers.get('Forwarded') or self.headers.get('X-Forwarded-For') or
            self.headers.get('CF-Connecting-IP')):
            return self.send(403, {'error': 'Local administration only'})
        path = urlsplit(self.path).path
        static = {'/': ('admin.html', 'text/html'), '/admin.js': ('admin.js', 'text/javascript'),
                  '/admin.css': ('admin.css', 'text/css')}
        if path in static:
            name, mime = static[path]
            return self.send(200, Path(__file__).with_name(name).read_text(), mime)
        token = os.getenv('NEXUS_ADMIN_TOKEN', '')
        if len(token) < 32 or not hmac.compare_digest(self.headers.get('Authorization', '').encode(), ('Bearer '+token).encode()):
            return self.send(401, {'error': 'Administrator token required'})
        if path != '/api/overview':
            return self.send(404, {'error': 'Not found'})
        try:
            return self.send(200, overview())
        except Exception:
            return self.send(503, {'error': 'Database or evaluation report unavailable'})


def main():
    if len(os.getenv('NEXUS_ADMIN_TOKEN', '')) < 32:
        raise SystemExit('Set NEXUS_ADMIN_TOKEN to a random token of at least 32 characters')
    initialize()
    ThreadingHTTPServer(('127.0.0.1', int(os.getenv('NEXUS_ADMIN_PORT', '8766'))), Handler).serve_forever()


if __name__ == '__main__':
    main()
