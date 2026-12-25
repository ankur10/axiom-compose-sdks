"""Replay both installed interfaces against one loopback server. Compare wire requests as well as results."""
import hashlib
import json
import os
import re
import time
import subprocess
import sys
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from urllib.parse import parse_qsl, unquote, urlsplit
from unittest.mock import patch

from jsonschema import Draft202012Validator, FormatChecker
from platform_fixtures import ACCESS, BODY, COMPANY, IDENTITY, OP, OUTPUTS, RECEIPT, RELEASE, REQUEST, RUN, SAVED, SCHEMA, SOURCE, SUBJECT, SUMMARY, operation

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "python"))
from axiom_compose import Compose, ComposeError, models  # noqa: E402

SPEC = json.loads((ROOT / "openapi/v2.json").read_text())
VIEWS = [path.split("/")[-3::2] for path, methods in SPEC["paths"].items() if path.startswith("/v2/data/") and "/{id}/" in path and "get" in methods]


def validate(schema, value):
    Draft202012Validator({"components": SPEC["components"], **schema}, format_checker=FormatChecker()).validate(value)


def check_exchange(call, reply):
    method, path, query, key, body = call
    for template, methods in SPEC["paths"].items():
        pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>[^/]+)", template.replace(".", r"\."))
        match = re.fullmatch("/api" + pattern, path)
        if match and method.lower() in methods: break
    else:
        raise AssertionError(call)
    op = methods[method.lower()]
    values = {"query": query.copy(), "path": {k: unquote(v) for k, v in match.groupdict().items()},
              "header": {"Idempotency-Key": key} if key else {}}
    for param in op.get("parameters", []):
        value = values[param["in"]].pop(param["name"], None)
        if value is None:
            assert not param["required"], param
            continue
        schema = param["schema"]
        if schema.get("type") in ("integer", "number", "boolean"): value = json.loads(value)
        validate(schema, value)
    assert not any(values.values()), values
    if op["operationId"] == "uploadFile":
        assert "application/octet-stream" in op["requestBody"]["content"] and body == [0, 255, 10]
    elif "requestBody" in op:
        validate(op["requestBody"]["content"]["application/json"]["schema"], body)
    else:
        assert body is None
    status, mime, value = reply
    if status == 302: return  # Simulated gateway redirect.
    media = op["responses"][str(status)]["content"]
    schema = media.get(mime, media.get("*/*"))["schema"]
    if schema.get("format") == "binary":
        assert isinstance(value, bytes)
    else:
        validate(schema, value)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def reply(self, status, value, mime="application/json"):
        self.server.replies.append((status, mime, value))
        self.send_response(status)
        self.send_header("Content-Type", mime)
        if isinstance(value, bytes): self.send_header("Content-Disposition", "attachment")
        if status == 302: self.send_header("Location", "/unexpected")
        self.end_headers()
        self.wfile.write(value if isinstance(value, bytes) else json.dumps(value).encode())

    def handle_call(self):
        url = urlsplit(self.path)
        params = dict(parse_qsl(url.query, keep_blank_values=True))
        body = self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.headers.get_all("X-Axiom-Stage") != ["stage"]: return self.reply(422, {})
        key = self.headers.get("Idempotency-Key")
        uploading = self.headers.get("Content-Type") == "application/octet-stream"
        self.server.calls.append((self.command, url.path, params, key, list(body) if uploading else json.loads(body) if body else None))
        if self.headers.get("Authorization") != "Bearer fixture" or "X-Axiom-Grant" in self.headers:
            return self.reply(401, {})
        path = url.path.removeprefix("/api")
        errors = {"denied": (403, "not_granted"), "stale": (409, "release_changed"), "offline": (503, "unavailable")}
        name = path.split("/")[-1]
        if name in errors:
            status, code = errors[name]
            return self.reply(status, {"status": status, "code": code, "title": "Fixture error", "retryable": status == 503,
                                       "request_id": OP, "errors": [], "message": "Fixture error"}, "application/problem+json")
        if name == "redirect": return self.reply(302, {})
        if name == "files":
            return self.reply(200, {"source": "a1_" + "c"*64, "filename": params["filename"], "sha256": hashlib.sha256(body).hexdigest(),
                                    "bytes": len(body), "expires_at": "2026-12-24T12:00:00Z"})
        if name == "identity": return self.reply(200, IDENTITY)
        if name == "access": return self.reply(200, ACCESS)
        if name == "capabilities":
            second = bool(params.get("cursor"))
            item = dict(SUMMARY, key="b" if second else "a")
            return self.reply(200, {"items": [item], "next_cursor": None if second else "opaque+/#"})
        if path.startswith(("/v2/agents", "/v2/workflows", "/v2/draft-tests/", "/v2/changes/")) or name == "effects":
            kind = "workflow" if "/workflows" in path else "agent"
            change = dict(change_id=OP, request_id=key or SOURCE, actor=RUN, connection_id=OP, workspace_id=COMPANY,
                          key="welcome", kind=kind, stage="stage", action="draft.test", at="2026-12-24T00:00:00Z",
                          test_id=RUN, mock=True, release_hash="a"*64)
            if key: return self.reply(200, change)
            if "/draft-tests/" in path: return self.reply(200, dict(test=change,status="succeeded",error=None,output={}))
            if "/changes/" in path: return self.reply(200,change)
            if name == "effects":
                return self.reply(200, dict(release={**RELEASE, "capability": {"kind":kind,"key":"welcome"}}, current=None,
                                            history=[], next_offset=None, dependencies=["model"], classification="read"))
            if name == "deployments":
                return self.reply(200, dict(stage="stage",target={"version":None,"token":"t"},source=None,items=[],next_offset=None))
            return self.reply(200,dict(kind=kind,key="welcome",name="Welcome",description="",owner=RUN,visibility="private",
                                       latest_version=None,revision=1,checks=[]))
        if name == SUBJECT["key"]: return self.reply(200, SCHEMA)
        record = {"kind": "market.company", "id": COMPANY, "name": "Example Ltd"}
        if path == "/v2/data/market.company": return self.reply(200, {"items": [record], "next_offset": None})
        if path == "/v2/data/market.company/" + COMPANY: return self.reply(200, dict(record, version="fixture", members=[]))
        if name == "market.company":
            return self.reply(200, dict(SCHEMA, kind="data", key=name, view="research", effects="read"))
        if name == "validate": return self.reply(200, RELEASE)
        if name == "release": return self.reply(200, RELEASE)
        if name == "outputs": return self.reply(200, OUTPUTS)
        if name == COMPANY and "/runs/" in path:
            return self.reply(200, dict(RECEIPT, run_id=COMPANY, status="running", outputs=None, completed_at=None))
        if path.startswith("/v2/runs"): return self.reply(202 if path == "/v2/runs" else 200, RECEIPT)
        if "/operations" in path: return self.reply(202 if key else 200, operation(key or SOURCE))
        if name in ("content", "document", "model"):
            return self.reply(200, b"\x00\xff\xfe", "application/json" if name == "content" else "application/octet-stream")
        return self.reply(200, SAVED[name])

    do_GET = do_POST = do_PATCH = handle_call


class Faults(BaseHTTPRequestHandler):
    def log_message(self, *args): pass

    def do_POST(self):
        self.rfile.read(int(self.headers["Content-Length"]))
        self.send_response(202)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(dict(RECEIPT, release_hash="b" * 64)).encode())

    def do_GET(self):
        if self.path.endswith("/runs/by-request/"+COMPANY):
            attempt = getattr(self.server,"lookups",0) % 3
            self.server.lookups = getattr(self.server,"lookups",0) + 1
            self.send_response([404,429,200][attempt])
            if attempt == 1: self.send_header("Retry-After","1")
            self.send_header("Content-Type","application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(RECEIPT,request_id=COMPANY,status="queued") if attempt == 2 else {}).encode())
            return
        if self.path.endswith("/runs/" + OP):
            self.server.reads = getattr(self.server, "reads", 0) + 1
            if self.server.reads % 2:
                self.send_response(503)
                self.send_header("Content-Type", "application/problem+json")
                self.end_headers()
                self.wfile.write(b'{"code":"unavailable","retryable":true}')
                return
        self.send_response(200)
        if self.path.endswith(("/release", "/by-request/" + REQUEST, "/" + SOURCE + "/outputs")) and "/operations/" not in self.path:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            bad = dict(OUTPUTS, run_id=SOURCE, output=[]) if self.path.endswith("/outputs") else dict(RECEIPT, release_hash=None)
            self.wfile.write(json.dumps(bad).encode())
        elif self.path.endswith("/outputs"):
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(OUTPUTS, output={"rows": [{"id": 2**53 + 1}]})).encode())
        elif self.path.endswith("/" + COMPANY):
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            try:
                for _ in range(20):
                    self.wfile.write(b" ")
                    time.sleep(.04)
                self.wfile.write(b'{"status":"running"}')
            except (BrokenPipeError, ConnectionResetError):
                pass
        elif "/by-request/" in self.path:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(RECEIPT if "/runs/" in self.path else operation(SOURCE)).encode())
        elif self.path.endswith("/runs/" + OP):
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(dict(RECEIPT, run_id=OP, status="unrecognized")).encode())
        elif "/operations/" in self.path:
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{}')
        elif self.path.endswith("/identity"):
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b"<html>Private error page</html>")
        else:
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(b"<html>Gateway login</html>")


def exercise(c):
    items = list(c.capabilities.iterate(q="cash & debt", limit=1, recent=True))
    results = [c.identity.get(), c.identity.access("module", SUBJECT["key"]), items,
               c.capabilities.describe("module", SUBJECT["key"]), c.capabilities.resolve("module", SUBJECT["key"]),
               c.capabilities.describe("data", "market.company", view="research"),
               c.data.list("market.company", q="A & B", offset=2), c.data.get("market.company", COMPANY)]
    results.append(c.files.upload("a & b.pdf", bytes([0, 255, 10])))
    for kind, view in VIEWS:
        value = c.data.read(kind, COMPANY, view, {"document_id": OP} if view in ("document", "passages") else {"snapshot_id": "a"*64} if view == "scenario" else {})
        results.append(list(value) if isinstance(value, bytes) else value)
    results.extend([c.data.research(COMPANY, {"limit": 2, "news": False}), c.data.preparation(COMPANY), list(c.files.get("a b")),
                    c.runs.start(BODY, request_id=REQUEST), c.runs.recover(REQUEST), c.runs.get(RUN), c.runs.wait(RUN),
                    c.runs.outputs(RUN), c.usage.get(RUN), c.runs.cancel(RUN), c.data.collect(COMPANY, request_id=SOURCE),
                    c.data.extract_facts(COMPANY, request_id=RUN), c.data.start_research(COMPANY, request_id=OP),
                    c.data.operation(OP), c.data.recover(SOURCE), c.data.wait(OP)])
    async def deferred(journal): raise AssertionError("Must not run")
    for callback, expected in [(deferred,TypeError),(lambda _:False,PermissionError)]:
        try: c.modules.run(SUBJECT["key"],input=BODY["input"],request_id=REQUEST,before_start=callback)
        except expected: pass
        else: raise AssertionError("Unapproved submission")
    journal = []
    result = c.modules.run(SUBJECT["key"], input=BODY["input"], request_id=REQUEST, before_start=journal.append)
    assert result.output == OUTPUTS["output"] and journal[0]["submission"] == BODY
    results.extend([journal[0],result.receipt,result.output,result.usage,result.cost])
    for client in (c.agents, c.workflows):
        create = {"name":"Welcome"}
        if client == c.workflows: create["steps"] = [{"agent":"welcome","version":"1"}]
        results.extend([client.create(create, request_id=REQUEST), client.get("welcome"),
            client.update("welcome", {"revision":1,"description":"new"}, request_id=SOURCE),
            client.test("welcome", {"revision":2,"input":{},"mode":"mock"}, request_id=OP),
            client.set_visibility("welcome", {"revision":2,"visibility":"public"}, request_id=RUN),
            client.publish("welcome", {"revision":3,"change_note":"QA"}, request_id=COMPANY),
            client.deployments("welcome"), client.deploy("welcome", {"stage":"stage","expected_target":"t","version":"1"}, request_id=REQUEST)])
    results.extend([c.agents.effects("welcome"), c.agents.review_effects("welcome",
        {"expected_release":"a"*64,"expected_review":None,"effects":"read","note":"QA"},request_id=REQUEST),
        c.changes.recover(SOURCE), c.draft_tests.get(RUN), c.draft_tests.wait(RUN)])
    for name in ("denied", "offline", "redirect", "stale"):
        try: c.capabilities.describe("agent", name)
        except ComposeError as exc: results.append([exc.status, exc.code, exc.request_id, exc.retryable])
    return results


class Clients(unittest.TestCase):
    def test_model_requiredness(self):
        from typing import get_type_hints, is_typeddict
        for name, schema in SPEC["components"]["schemas"].items():
            model = getattr(models, name)
            if is_typeddict(model):
                self.assertEqual(model.__required_keys__, set(schema.get("required", [])), name)
                self.assertEqual(get_type_hints(model).keys(), schema["properties"].keys(), name)

    def test_transport_faults(self):
        error = ComposeError(502, {"code": "private response", "request_id": "private identifier"})
        self.assertEqual((error.code, error.request_id), ("http_error", None))
        with ThreadingHTTPServer(("127.0.0.1", 0), Faults) as server:
            thread = Thread(target=server.serve_forever, args=(.02,), daemon=True)
            thread.start()
            try:
                with patch.dict(os.environ, AXIOM_API_URL=f"http://127.0.0.1:{server.server_port}/api/v2", AXIOM_API_KEY="fixture"):
                    c = Compose.from_env()
                    self.assertEqual(c.runs.outputs(RUN)["output"]["rows"][0]["id"], 2**53 + 1)
                    with self.assertRaisesRegex(ComposeError, "unexpected_content_type"): c.runs.wait(RUN)
                    with self.assertRaisesRegex(ComposeError, "unexpected_content_type"): c.files.get(SOURCE)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.data.wait(OP)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.identity.get()
                    start = time.monotonic()
                    self.assertEqual(c.runs.recover(COMPANY,timeout=5)["status"],"queued")
                    self.assertGreaterEqual(time.monotonic()-start,1)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.runs.recover(OP)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.runs.recover(REQUEST)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.capabilities.resolve("module", SUBJECT["key"])
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.runs.outputs(SOURCE)
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.data.recover(REQUEST)
                    self.assertEqual(c.runs.wait(OP, timeout=3)["status"], "unrecognized")
                    with self.assertRaisesRegex(ComposeError, "invalid_response"): c.runs.start(BODY, request_id=REQUEST)
                    start = time.monotonic()
                    with self.assertRaises(TimeoutError): c.runs.wait(COMPANY, timeout=.12)
                    self.assertLess(time.monotonic() - start, .5)
                    subprocess.run(["node", str(ROOT / "tests/check-client.mjs"), "--faults"],
                                   input=json.dumps([REQUEST, RUN, COMPANY, OP, SOURCE, BODY]), text=True, check=True, timeout=15)
            finally:
                server.shutdown()
                thread.join()

    def test_shared_contract(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.calls = []
            server.replies = []
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with patch.dict(os.environ, AXIOM_API_URL=f"http://127.0.0.1:{server.server_port}/api/v2", AXIOM_API_KEY="fixture",
                                AXIOM_GRANT_ID="must-not-send"):
                    c = Compose.from_env(stage="stage")
                    with self.assertRaises(ValueError): Compose.from_env(stage="Stage")
                    with self.assertRaises(ValueError): c.runs.start(BODY, request_id="")
                    with self.assertRaises(ValueError): c.data.read("file", "..", "content")
                    self.assertFalse(server.calls)
                    results = exercise(c)
                    with self.assertRaises(TimeoutError): c.runs.wait(COMPANY, timeout=.1)
                    self.assertEqual(sum(method == "POST" and path.endswith("/runs") for method,path,*_ in server.calls),2)
                    python = server.calls
                    server.calls = []
                    args = [REQUEST, RUN, COMPANY, OP, SOURCE, BODY, VIEWS]
                    node = subprocess.run(["node", str(ROOT / "tests/check-client.mjs")], input=json.dumps(args), capture_output=True,
                                          text=True, timeout=10, check=True)
                    self.assertEqual(results, json.loads(node.stdout))
                    self.assertEqual(python, server.calls)
            finally:
                server.shutdown()
                thread.join()
        for call, reply in zip(python + server.calls, server.replies, strict=True):
            with self.subTest(path=call[1]): check_exchange(call, reply)
        self.assertEqual(results[2:4], [[dict(SUMMARY, key=k) for k in ("a", "b")], SCHEMA])
        validate(results[3]["input_schema"], BODY["input"])
        validate(results[3]["output_schema"], OUTPUTS["output"])
        self.assertIn(OUTPUTS, results)
        self.assertEqual(results[-4:], [[403, "not_granted", OP, False], [503, "unavailable", OP, True],
                                        [302, "http_error", None, False], [409, "release_changed", OP, False]])
        self.assertEqual(results.count([0, 255, 254]), 4)
        posts = [(path, key, body) for method, path, _, key, body in python if method == "POST" and path != "/api/v2/files"]
        self.assertEqual(posts[:2], [("/api/v2/runs", REQUEST, BODY), (f"/api/v2/runs/{RUN}/cancel", None, None)])
        self.assertEqual([(key, body) for path, key, body in posts[2:] if path.endswith("/operations")], [
            (SOURCE, {"action": "collect"}), (RUN, {"action": "extract_facts"}), (OP, {"action": "research"})])
        self.assertEqual([query.get("cursor") for _, path, query, _, _ in python if path.endswith("/capabilities")], [None, "opaque+/#"])
        # Compare every exported operation to a real SDK call. Browser decisions require an additional human session.
        expected = {(method.upper(), "/api" + path.replace("{id}", RUN if "/runs/" in path else OP if path == "/v2/operations/{id}" else COMPANY)
                     .replace("{request_id}", REQUEST if "/runs/" in path else SOURCE).replace("{test_id}",RUN)
                     .replace("{key}", "welcome" if path.endswith("/effects") or path.startswith(("/v2/agents","/v2/workflows")) else SUBJECT["key"])
                     .replace("{kind}", "agent" if path.endswith("/effects") else "market.company" if "/data/" in path else "module"))
                    for path, methods in SPEC["paths"].items() for method, op in methods.items() if op["operationId"] != "decideRun"}
        self.assertFalse(expected - {(method, path) for method, path, *_ in python})
        self.assertFalse(any(path == "/unexpected" for _, path, *_ in python))

    def test_credentials_require_a_trusted_v2_base(self):
        for url in ("http://example.org/v2", "https://a:b@example.org/v2", "https://example.org/v1", "https://example.org/v2?a=1"):
            with self.assertRaises(ValueError): Compose(api_url=url, api_key="fixture")
