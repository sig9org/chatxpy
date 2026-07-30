"""A minimal local HTTP test server, used the same way the Go test suite
uses httptest.Server: point a sender's dest/api_base at fake_server.url and
inspect fake_server.requests instead of mocking urllib internals.
"""
from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest


class _RecordingHandler(BaseHTTPRequestHandler):
    def _handle(self) -> None:
        length = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(length) if length else b""
        self.server.requests.append(
            {
                "method": self.command,
                "path": self.path,
                "headers": dict(self.headers.items()),
                "body": body,
            }
        )
        status, payload = self.server.responder(self)
        if isinstance(payload, (dict, list)):
            payload = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self) -> None:
        self._handle()

    def do_POST(self) -> None:
        self._handle()

    def log_message(self, *args, **kwargs) -> None:  # silence default access log
        pass


class FakeServer:
    def __init__(self):
        self.requests: list[dict] = []
        self._responder = lambda handler: (200, b"{}")
        self._httpd = HTTPServer(("127.0.0.1", 0), _RecordingHandler)
        self._httpd.requests = self.requests
        self._httpd.responder = lambda handler: self._responder(handler)
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self._httpd.server_port}"

    def set_response(self, status: int, payload=b"{}") -> None:
        """Every request gets the same (status, payload)."""
        self._responder = lambda handler: (status, payload)

    def set_responder(self, fn) -> None:
        """fn(handler) -> (status, payload), called once per request."""
        self._responder = fn

    def shutdown(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


@pytest.fixture
def fake_server():
    srv = FakeServer()
    yield srv
    srv.shutdown()
