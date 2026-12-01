"""Run with python -m unittest discover -s tests from the SDK checkout (requires Node 20+)."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import subprocess
import sys
from threading import Thread
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from axiom_compose import Compose, ComposeError  # noqa: E402


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        self.server.paths.append(self.path)
        if self.headers.get("Authorization") != "Bearer fixture" or self.headers.get("X-Axiom-Grant") != "grant":
            self.send_error(401)
            return
        if self.path.endswith("/redirect"):
            self.send_response(302)
            self.send_header("Location", "/unexpected")
            self.end_headers()
            return
        found = self.path == "/v1/runs/by-idempotency-key/recover"
        self.send_response(200 if found else 404)
        self.end_headers()
        self.wfile.write(json.dumps({"id": "recovered"} if found else {
            "detail": {"code": "not_found", "message": "Unknown run"}}).encode())


class Clients(unittest.TestCase):
    def test_recovery_errors_and_redirects(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.paths = []
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            url = f"http://127.0.0.1:{server.server_port}/v1"
            try:
                client = Compose(api_url=url, api_key="fixture", grant_id="grant")
                self.assertEqual(client.find_run("recover")["id"], "recovered")
                for key, status, code in [("absent", 404, "not_found"), ("redirect", 302, "http_error")]:
                    with self.assertRaises(ComposeError) as caught:
                        client.get_run(key)
                    self.assertEqual((caught.exception.status, caught.exception.code), (status, code))
                subprocess.run(["node", str(ROOT / "tests/check-client.mjs")], check=True,
                               env={**os.environ, "TEST_URL": url})
                self.assertEqual(server.paths, [
                    "/v1/runs/by-idempotency-key/recover", "/v1/runs/absent", "/v1/runs/redirect"] * 2)
            finally:
                server.shutdown()
                thread.join()
