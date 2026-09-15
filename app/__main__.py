"""Run the local health service with ``python -m app``."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import logging
import os
from pathlib import Path

from jsonschema import Draft202012Validator

from scripts.validate_decision_objects import DEFAULT_SCHEMA, load_json


LOGGER = logging.getLogger("nexus")


def check_contract(path: Path = DEFAULT_SCHEMA) -> str:
    schema = load_json(path)
    Draft202012Validator.check_schema(schema)
    return schema["$id"].rsplit(":", 1)[-1]


class HealthHandler(BaseHTTPRequestHandler):
    # Local development only. No file serving or application data endpoints.
    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(5)

    def do_GET(self) -> None:
        if self.path == "/health":
            self.reply(
                200,
                {
                    "status": "ok",
                    "service": "nexus-align",
                    "mode": "skeleton",
                    "contract_version": self.server.contract_version,
                },
            )
        else:
            self.reply(404, {"error": "NOT_FOUND"})

    def reply(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def log_request(self, code="-", size="-") -> None:
        # Do not log user-supplied URLs, headers or request bodies.
        LOGGER.info("http_response status=%s", code)

    def log_message(self, format, *args) -> None:
        LOGGER.warning("http_protocol_event")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=os.getenv("NEXUS_PORT", "8000"))
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("port must be between 1 and 65535")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    try:
        contract_version = check_contract()
    except Exception as error:
        # Fail closed before listening. Log the class, not document contents.
        LOGGER.error("CONTRACT_LOAD_FAILED (%s): check the bundled schema", type(error).__name__)
        return 1
    try:
        with ThreadingHTTPServer(("127.0.0.1", args.port), HealthHandler) as server:
            server.contract_version = contract_version
            LOGGER.info("ready http://127.0.0.1:%s/health (local skeleton)", args.port)
            server.serve_forever()
    except OSError:
        LOGGER.error("SERVER_START_FAILED: check whether the port is already in use")
        return 1
    except KeyboardInterrupt:
        LOGGER.info("stopped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
