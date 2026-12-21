"""Admin boundary and safe rendering checks; no provider calls."""
import json
import os
from pathlib import Path
import threading
import unittest
from http.server import ThreadingHTTPServer
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from tempfile import TemporaryDirectory

from app.admin import Handler
from app.model_budget import DeepSeekClient, ModelInputLimit


class AdminTests(unittest.TestCase):
    def test_private_api_requires_token_and_rejects_forwarding_and_foreign_host(self):
        with patch.dict(os.environ, {'NEXUS_ADMIN_TOKEN': 'x'*32}), patch('app.admin.overview', return_value={'runs': []}) as read:
            server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
            thread = threading.Thread(target=server.serve_forever, daemon=True); thread.start()
            try:
                url = f'http://127.0.0.1:{server.server_port}/api/overview'
                for headers, status in [({}, 401), ({'Authorization': 'Bearer wrong'}, 401),
                    ({'Authorization': 'Bearer '+'x'*32, 'Forwarded': 'for=203.0.113.1'}, 403),
                    ({'Authorization': 'Bearer '+'x'*32, 'X-Forwarded-For': '127.0.0.1'}, 403),
                    ({'Authorization': 'Bearer '+'x'*32, 'Host': 'attacker.invalid'}, 403)]:
                    with self.assertRaises(HTTPError) as caught: urlopen(Request(url, headers=headers))
                    self.assertEqual(caught.exception.code, status)
                read.assert_not_called()
                with urlopen(Request(url, headers={'Authorization': 'Bearer '+'x'*32})) as response:
                    self.assertEqual(json.load(response), {'runs': []})
                    self.assertEqual(response.headers['Cache-Control'], 'no-store')
            finally:
                server.shutdown(); server.server_close(); thread.join()

    def test_demo_has_no_admin_entry_and_admin_avoids_html_injection(self):
        root = Path(__file__).resolve().parents[1]/'app'
        for name in ('demo.html', 'demo.js'):
            self.assertNotIn('/admin', (root/name).read_text())
        script = (root/'admin.js').read_text()
        self.assertNotIn('innerHTML', script)
        self.assertNotIn('localStorage', script)

    def test_oversized_request_is_not_a_monetary_budget_failure(self):
        with TemporaryDirectory() as directory:
            client = DeepSeekClient(Path(directory)/'budget.json', api_key='test')
            with patch.object(client, '_transaction') as ledger, patch('app.model_budget.urlopen') as network:
                with self.assertRaises(ModelInputLimit):
                    client.call('A01', 'task', {'material': '长'*20000}, {})
                ledger.assert_not_called(); network.assert_not_called()
