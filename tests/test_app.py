"""Exercise real HTTP responses and explicit startup failures."""

from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
from threading import Thread
import unittest
from unittest.mock import patch

from app.__main__ import HealthHandler, main


ROOT = Path(__file__).resolve().parents[1]


class AppTests(unittest.TestCase):
    def test_health_and_no_file_serving(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), HealthHandler) as server:
            server.contract_version = "1.0.0"
            worker = Thread(target=server.serve_forever, daemon=True)
            worker.start()
            try:
                for path, status in [("/health", 200), ("/.env", 404), ("/", 404)]:
                    with self.subTest(path=path):
                        conn = HTTPConnection(*server.server_address, timeout=3)
                        try:
                            conn.request("GET", path)
                            response = conn.getresponse()
                            self.assertEqual(response.status, status)
                            body = json.loads(response.read())
                            if status == 200:
                                self.assertEqual(
                                    body,
                                    {
                                        "status": "ok",
                                        "service": "nexus-align",
                                        "mode": "skeleton",
                                        "contract_version": "1.0.0",
                                    },
                                )
                            else:
                                self.assertEqual(body, {"error": "NOT_FOUND"})
                        finally:
                            conn.close()
            finally:
                server.shutdown()
                worker.join(timeout=3)

    def test_invalid_port_fails_without_hanging(self):
        for value in ["invalid", "0", "65536"]:
            with self.subTest(value=value):
                result = subprocess.run(
                    [sys.executable, "-m", "app"], cwd=ROOT,
                    env={**os.environ, "NEXUS_PORT": value},
                    capture_output=True, text=True, timeout=5,
                )
                self.assertEqual(result.returncode, 2)
                self.assertIn("error:", result.stderr)

    def test_missing_contract_prevents_listening(self):
        with patch("app.__main__.check_contract", side_effect=FileNotFoundError):
            with self.assertLogs("nexus", level="ERROR") as logs:
                self.assertEqual(main(["--port", "8000"]), 1)
            self.assertIn("CONTRACT_LOAD_FAILED", logs.output[0])

    def test_occupied_port_returns_explicit_failure(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), HealthHandler) as server:
            with self.assertLogs("nexus", level="ERROR") as logs:
                self.assertEqual(main(["--port", str(server.server_port)]), 1)
            self.assertIn("SERVER_START_FAILED", logs.output[0])
