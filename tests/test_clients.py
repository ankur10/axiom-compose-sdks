"""Exercise both server SDKs against the same local HTTP contract."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from axiom_compose import Compose, ComposeError  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body):
        self.send_response(status)
        self.end_headers()
        self.wfile.write(json.dumps(body).encode())

    def authenticated(self):
        if self.headers.get("Authorization") == "Bearer fixture" and self.headers.get("X-Axiom-Grant") == "grant":
            return True
        self.send_error(401)
        return False

    def do_GET(self):
        if not self.authenticated():
            return
        if self.path == "/v1/runs/redirect":
            self.send_response(302)
            self.send_header("Location", "/unexpected")
            self.end_headers()
        elif self.path == "/v1/runs/by-idempotency-key?key=invoice%2F123":
            self.reply(200, {"id": "recovered"})
        else:
            self.reply(404, {"detail": {"code": "not_found", "message": "Unknown run"}})

    def do_POST(self):
        if not self.authenticated():
            return
        size = len(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/v1/files?filename=limit.pdf" and size == 50_000_000:
            self.reply(201, {"source": "stored"})
        else:
            self.reply(422, {"detail": {"code": "unexpected_request"}})


class Clients(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        env = patch.dict(os.environ, AXIOM_API_URL=f"http://127.0.0.1:{server.server_port}/v1",
                         AXIOM_API_KEY="fixture", AXIOM_GRANT_ID="grant")
        env.start()
        self.addCleanup(env.stop)
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.limit = Path(directory.name, "limit.pdf")
        self.large = Path(directory.name, "large.pdf")
        for path, size in [(self.limit, 50_000_000), (self.large, 50_000_001)]:
            with path.open("wb") as file:
                file.truncate(size)

    def test_python(self):
        client = Compose.from_env()
        self.assertEqual(client.find_run("invoice/123")["id"], "recovered")
        for key, status, code in [("absent", 404, "not_found"), ("redirect", 302, "http_error")]:
            with self.subTest(key=key):
                with self.assertRaises(ComposeError) as caught:
                    client.get_run(key)
                self.assertEqual((caught.exception.status, caught.exception.code), (status, code))
        self.assertEqual(client.upload(self.limit), "stored")
        with self.assertRaisesRegex(ValueError, "50 MB"):
            client.upload(self.large)

    def test_node(self):
        subprocess.run(["node", ROOT / "tests/check-client.mjs", self.limit, self.large], check=True)
