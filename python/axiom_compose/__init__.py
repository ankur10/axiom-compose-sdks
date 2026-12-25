"""Server-side Platform API 2.0. No implicit starts, start retries, redirects or credential selection."""
from dataclasses import dataclass
from copy import deepcopy
from email.utils import parsedate_to_datetime
import hashlib
import inspect
import json
import math
import os
import re
import time
import uuid
from collections.abc import Iterator
from concurrent.futures import Future
from threading import Thread
from typing import Any, Literal
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from . import models as m


class ComposeError(Exception):
    def __init__(self, status: int, problem: dict):
        self.retry_after: float | None = None
        self.status = status
        code = problem.get("code")
        self.code = code if isinstance(code, str) and re.fullmatch("[a-z][a-z0-9_]{0,63}", code) and not code.startswith("axk_") else "http_error"
        try:
            self.request_id = _uuid(problem.get("request_id"))
        except ValueError:
            self.request_id = None
        self.retryable = problem.get("retryable") is True
        self.message = problem.get("message") if isinstance(problem.get("message"), str) else None
        self.errors = problem.get("errors") if isinstance(problem.get("errors"), list) else []
        super().__init__(f"HTTP {status} ({self.code})")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _segment(value: str) -> str:
    if not isinstance(value, str) or value in ("", ".", "..") or any(c in value for c in "/\\\0"):
        raise ValueError("Expected a key or ID")
    return quote(value, safe="")


def _uuid(value: str) -> str:
    if not isinstance(value, str) or str(uuid.UUID(value)) != value.lower():
        raise ValueError("Expected a UUID")
    return value.lower()


class _Resource:
    def __init__(self, client: "Compose"):
        self._request = client._request


class Identity(_Resource):
    def get(self) -> m.ApplicationIdentity:
        return self._request("/identity")

    def permissions(self) -> dict:
        return self.get()["permissions"]

    def access(self, kind: str, id: str | None = None) -> m.Access:
        return self._request("/identity/access", params={"kind": kind, "id": id})


class Capabilities(_Resource):
    def search(self, intent: str, **options) -> m.Page:
        return self.list(q=intent, **options)

    def eligibility(self, kind: str, key: str):
        return self.describe(kind,key)["execution"]

    def validate(self, kind: str, key: str, input: dict, *, expected_release: str | None = None) -> m.Release:
        expected = {"capability":{"kind":kind, "key":key}}
        if expected_release is not None: expected["release_hash"] = expected_release
        return self._request(f"/capabilities/{_segment(kind)}/{_segment(key)}/validate",
            body={"input":input, "expected_release":expected_release}, expected=expected)

    def list(self, *, kind: str | None = None, q: str = "", limit: int = 25, cursor: str | None = None, executable: bool | None = None, recent: bool | None = None) -> m.Page:
        return self._request("/capabilities", params={"kind": kind, "q": q, "limit": limit, "cursor": cursor, "executable": executable,"recent":recent})

    def iterate(self, *, kind: str | None = None, q: str = "", limit: int = 25, executable: bool | None = None, recent: bool | None = None) -> Iterator[m.Summary]:
        cursor = None
        while True:
            page = self.list(kind=kind, q=q, limit=limit, cursor=cursor, executable=executable,recent=recent)
            yield from page["items"]
            cursor = page["next_cursor"]
            if not cursor: return

    def describe(self, kind: str, key: str, *, view: str | None = None) -> m.Contract:
        return self._request(f"/capabilities/{_segment(kind)}/{_segment(key)}", params={"view": view})

    def resolve(self, kind: str, key: str) -> m.Release:
        return self._request(f"/capabilities/{_segment(kind)}/{_segment(key)}/release", expected={"capability": {"kind": kind, "key": key}})


def _poll(read, deadline):
    # urllib's socket timeout only limits inactivity. Bound the caller's wait even during DNS or slow headers.
    result = Future()

    def fetch():
        try:
            result.set_result(read(deadline))
        except Exception as error:
            result.set_exception(error)

    Thread(target=fetch, daemon=True).start()
    try:
        return result.result(timeout=max(0, deadline - time.monotonic()))
    except TimeoutError:
        raise TimeoutError("Polling deadline reached. Resume with the same ID.") from None


def _wait(read, field, pending, timeout, *, recovering=False):
    if not math.isfinite(timeout) or timeout <= 0: raise ValueError("Expected a positive timeout in seconds")
    deadline = time.monotonic() + timeout
    backoff = 0.25
    while time.monotonic() < deadline:
        try:
            receipt = _poll(read, deadline)
        except (URLError, ConnectionError, TimeoutError, ComposeError) as exc:
            if isinstance(exc, ComposeError) and exc.status not in (429, 502, 503, 504) and not (recovering and exc.status == 404): raise
            time.sleep(max(0, min(max(backoff,getattr(exc,"retry_after",None) or 0), deadline - time.monotonic())))
            backoff = min(5, backoff * 2)
            continue
        backoff = 0.25
        if time.monotonic() >= deadline: break
        if not isinstance(receipt.get(field), str): raise ComposeError(200, {"code": "invalid_response"})
        if receipt[field] not in pending: return receipt
        time.sleep(max(0, min(1, deadline - time.monotonic())))
    raise TimeoutError("Polling deadline reached. Resume with the same ID.")


class Runs(_Resource):
    def start(self, submission: m.Submission, *, request_id: str) -> m.Receipt:
        return self._request("/runs", body=submission, request_id=_uuid(request_id),
            expected={"capability": submission["capability"], "release_hash": submission["expected_release"]})

    def recover(self, request_id: str, *, timeout: float | None = None) -> m.Receipt:
        """Optionally retry a missing acknowledgement. Return the first receipt, even if queued."""
        rid = _uuid(request_id)
        def lookup(deadline):
            return self._request("/runs/by-request/" + rid, expected={"request_id":rid},deadline=deadline)
        if timeout is None: return lookup(None)
        return _wait(lookup,"status",set(),timeout,recovering=True)

    def get(self, run_id: str) -> m.Receipt:
        return self._request("/runs/" + _uuid(run_id), expected={"run_id": _uuid(run_id)})

    def wait(self, run_id: str, *, timeout: float = 300) -> m.Receipt:
        path = "/runs/" + _uuid(run_id)
        return _wait(lambda deadline: self._request(path, deadline=deadline, expected={"run_id": _uuid(run_id)}), "status", {"queued", "running"}, timeout)

    def cancel(self, run_id: str) -> m.Receipt:
        return self._request("/runs/" + _uuid(run_id) + "/cancel", method="POST", expected={"run_id": _uuid(run_id)})

    def outputs(self, run_id: str) -> m.Outputs:
        return self._request("/runs/" + _uuid(run_id) + "/outputs", expected={"run_id": _uuid(run_id)})


class Usage(_Resource):
    def get(self, run_id: str) -> m.Usage | None:
        return self._request("/runs/" + _uuid(run_id), expected={"run_id": _uuid(run_id)})["usage"]


class Files(_Resource):
    def upload(self, filename: str, content: bytes) -> m.StagedSource:
        if not isinstance(content, bytes): raise TypeError("Expected file bytes")
        staged = self._request("/files", params={"filename": filename}, body=content,
            expected={"filename": filename.strip(), "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        if not isinstance(staged.get("source"), str) or not re.fullmatch("a1_[0-9a-f]{64}", staged["source"]) or not staged.get("expires_at"):
            raise ComposeError(200, {"code": "invalid_response"})
        return staged

    def get(self, id: str) -> bytes:
        return self._request(f"/data/file/{_segment(id)}/content", binary=m.BINARY_VIEWS["file/content"])


class Data(_Resource):
    def list(self, kind: str, *, q: str = "", limit: int = 25, offset: int = 0) -> m.RecordPage:
        return self._request("/data/" + _segment(kind), params={"q": q, "limit": limit, "offset": offset})

    def get(self, kind: str, id: str) -> m.RecordDetail:
        return self._request(f"/data/{_segment(kind)}/{_segment(id)}", expected={"kind": kind, "id": id})

    def read(self, kind: str, id: str, view: str, params: dict | None = None) -> dict[str, Any] | bytes:
        return self._request(f"/data/{_segment(kind)}/{_segment(id)}/{_segment(view)}", params=params,
                             binary=m.BINARY_VIEWS.get(f"{kind}/{view}"))

    def research(self, company: str, params: dict | None = None) -> m.SavedResearch:
        return self._request(f"/data/market.company/{_uuid(company)}/research", params=params)

    def preparation(self, company: str) -> m.Preparation:
        return self._request(f"/data/market.company/{_uuid(company)}/preparation")

    def _start(self, company: str, request_id: str, body: dict) -> m.Progress:
        return self._request(f"/data/market.company/{_uuid(company)}/operations", body=body, request_id=_uuid(request_id),
                             expected={"company": _uuid(company), **body})

    def collect(self, company: str, *, request_id: str) -> m.Progress:
        return self._start(company, request_id, {"action": "collect"})

    def extract_facts(self, company: str, *, request_id: str) -> m.Progress:
        return self._start(company, request_id, {"action": "extract_facts"})

    def start_research(self, company: str, *, request_id: str) -> m.Progress:
        return self._start(company, request_id, {"action": "research"})

    def recover(self, request_id: str) -> m.Progress:
        return self._request("/operations/by-request/" + _uuid(request_id), expected={"request_id": _uuid(request_id)})

    def operation(self, operation_id: str) -> m.Progress:
        return self._request("/operations/" + _uuid(operation_id), expected={"operation_id": _uuid(operation_id)})

    def wait(self, operation_id: str, *, timeout: float = 300) -> m.Progress:
        path = "/operations/" + _uuid(operation_id)
        return _wait(lambda deadline: self._request(path, deadline=deadline, expected={"operation_id": _uuid(operation_id)}), "state", {"queued", "running"}, timeout)


@dataclass(frozen=True, repr=False)
class RunResult:
    receipt: m.Receipt
    output: dict | None

    @property
    def usage(self):
        return self.receipt["usage"]

    @property
    def cost(self):
        return self.receipt["cost"]


class Executable(_Resource):
    def __init__(self, client: "Compose", kind: str):
        super().__init__(client)
        self.kind = kind
        self._client = client

    def prepare(self, key: str, *, input: dict, request_id: str | None = None, expected_release: str | None = None) -> dict:
        """Check a proposed submission without dispatching. Store the returned journal securely."""
        rid = str(uuid.uuid4()) if request_id is None else _uuid(request_id)
        value = deepcopy(input)
        identity = self._client.identity.get()
        release = self._client.capabilities.validate(self.kind,key,value,expected_release=expected_release)
        try: _uuid(identity.get("grant_id"))
        except ValueError: raise ComposeError(200,{"code":"invalid_response"}) from None
        if not isinstance(release.get("components"),list) or not release["components"] or any(release[k] != identity.get(k) for k in ("workspace_id","stage")): raise ComposeError(200,{"code":"invalid_response"})
        return {"request_id":rid,"grant_id":identity["grant_id"],"release":release,
                "submission":{"capability":release["capability"],"input":value,"expected_release":release["release_hash"]}}

    def run(self, key: str, *, input: dict, request_id: str | None = None, expected_release: str | None = None,
            before_start=None, wait: bool = True, timeout: float = 300) -> RunResult:
        """May incur charges. Persist the prepared submission in before_start. Only reads are retried."""
        if not math.isfinite(timeout) or timeout <= 0: raise ValueError("Expected a positive timeout in seconds")
        prepared = self.prepare(key,input=input,request_id=request_id,expected_release=expected_release)
        if before_start is not None:
            decision = before_start(deepcopy(prepared))
            # A deferred callback has not persisted or approved anything yet.
            if inspect.isawaitable(decision) or inspect.isgenerator(decision) or inspect.isasyncgen(decision):
                if inspect.iscoroutine(decision): decision.close()
                raise TypeError("before_start must be synchronous. Use prepare and runs.start for asynchronous approval.")
            if decision is False: raise PermissionError("Submission declined by before_start.")
        rid, release = prepared["request_id"], prepared["release"]
        runs = self._client.runs
        try:
            receipt = runs.start(prepared["submission"],request_id=rid)
            first = receipt["run_id"]
            if wait and receipt["status"] in ("queued","running"):
                receipt = runs.wait(first,timeout=timeout)
            if (any(receipt.get(k) != release[k] for k in ("workspace_id","stage","capability","version","release_hash","components"))
                or receipt["request_id"] != rid or receipt["run_id"] != first or receipt["status"] not in ("queued","running","waiting","failed","cancelled","succeeded")):
                raise ComposeError(200,{"code":"invalid_response"})
            output = None
            if wait and receipt["status"] == "succeeded" and receipt["outputs"]:
                result = runs.outputs(first)
                if result["release_hash"] != release["release_hash"]: raise ComposeError(200,{"code":"invalid_response"})
                output = result["output"]
            return RunResult(receipt,output)
        except Exception as error:
            error.recovery = {"request_id":rid,"grant_id":prepared["grant_id"],"stage":release["stage"],"release_hash":release["release_hash"]}
            raise


class Lifecycle(Executable):
    """All writes require a caller-persisted UUID. Only GET requests are polled."""

    def __init__(self, client: "Compose", kind: str):
        super().__init__(client,kind)
        self.path = "/" + kind + "s"

    def _write(self, key, suffix, body, request_id, method="POST"):
        path = self.path + ("/" + _segment(key) if key is not None else "") + suffix
        expected = {"kind": self.kind}
        if key is not None: expected["key"] = key
        return self._request(path, body=body, method=method, request_id=_uuid(request_id), expected=expected)

    def create(self, body: m.CreateAgent | m.CreateWorkflow, *, request_id: str) -> m.ChangeReceipt:
        return self._write(None, "", body, request_id)

    def get(self, key: str) -> m.Draft:
        return self._request(self.path + "/" + _segment(key), expected={"kind": self.kind, "key": key})

    def update(self, key: str, body: m.PatchAgent | m.PatchWorkflow, *, request_id: str) -> m.ChangeReceipt:
        return self._write(key, "", body, request_id, "PATCH")

    def test(self, key: str, body: m.TestDraft, *, request_id: str) -> m.ChangeReceipt:
        return self._write(key, "/test", body, request_id)

    def set_visibility(self, key: str, body: m.VisibilityChange, *, request_id: str) -> m.ChangeReceipt:
        return self._write(key, "/visibility", body, request_id, "PATCH")

    def publish(self, key: str, body: m.Publication, *, request_id: str) -> m.ChangeReceipt:
        return self._write(key, "/publish", body, request_id)

    def deployments(self, key: str, *, offset: int = 0, limit: int = 25) -> m.DeploymentHistory:
        return self._request(self.path + "/" + _segment(key) + "/deployments", params={"offset": offset, "limit": limit})

    def deploy(self, key: str, body: m.DeploymentChange, *, request_id: str) -> m.ChangeReceipt:
        return self._write(key, "/deployments", body, request_id)

    def effects(self, key: str, *, offset: int = 0, limit: int = 25) -> m.ReviewState:
        return self._request("/capabilities/" + self.kind + "/" + _segment(key) + "/effects", params={"offset": offset, "limit": limit})

    def review_effects(self, key: str, body: m.EffectDecision, *, request_id: str) -> m.ChangeReceipt:
        return self._request("/capabilities/" + self.kind + "/" + _segment(key) + "/effects", body=body,
            request_id=_uuid(request_id), expected={"kind": self.kind, "key": key, "release_hash": body["expected_release"]})


class Changes(_Resource):
    def recover(self, request_id: str) -> m.ChangeReceipt:
        return self._request("/changes/by-request/" + _uuid(request_id), expected={"request_id": _uuid(request_id)})


class DraftTests(_Resource):
    def _get(self, test_id, deadline=None):
        value = self._request("/draft-tests/" + _uuid(test_id), deadline=deadline)
        if not isinstance(value.get("test"), dict) or value["test"].get("test_id") != _uuid(test_id) or not value.get("status"):
            raise ComposeError(200, {"code": "invalid_response"})
        return value

    def get(self, test_id: str) -> m.DraftResult:
        return self._get(test_id)

    def wait(self, test_id: str, *, timeout: float = 300) -> m.DraftResult:
        return _wait(lambda deadline: self._get(test_id, deadline), "status", {"queued", "running"}, timeout)


class Compose:
    def __init__(self, *, api_url: str, api_key: str, stage: Literal["dev", "stage", "production"] | None = None):
        if stage is not None and stage not in ("dev", "stage", "production"):
            raise ValueError("Invalid application stage.")
        url = urlsplit(api_url)
        local = url.hostname in ("localhost", "127.0.0.1", "::1")
        if (not url.hostname or url.username is not None or url.query or url.fragment or "\\" in api_url
                or not url.path.rstrip("/").endswith("/v2") or not (url.scheme == "https" or local and url.scheme == "http")):
            raise ValueError("Expected an HTTPS v2 base URL, or HTTP on loopback")
        if not api_key or any(c.isspace() for c in api_key): raise ValueError("Expected an application credential")
        self._base = api_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {api_key}", "User-Agent": "axiom-compose-sdk-python/2.2.0"}
        if stage is not None: self._headers["X-Axiom-Stage"] = stage
        self._opener = build_opener(_NoRedirect())
        self.modules = Executable(self, "module")
        self.agents = Lifecycle(self, "agent")
        self.workflows = Lifecycle(self, "workflow")
        self.changes = Changes(self)
        self.draft_tests = DraftTests(self)
        self.identity = Identity(self)
        self.capabilities = Capabilities(self)
        self.runs = Runs(self)
        self.files = Files(self)
        self.usage = Usage(self)
        self.data = Data(self)

    @classmethod
    def from_env(cls, *, stage: Literal["dev", "stage", "production"] | None = None) -> "Compose":
        return cls(api_url=os.environ["AXIOM_API_URL"], api_key=os.environ["AXIOM_API_KEY"], stage=stage)

    def _request(self, path: str, *, params=None, body=None, request_id=None, deadline=None, binary=None, method=None, expected=None) -> Any:
        query = urlencode({k: str(v).lower() if isinstance(v, bool) else v for k, v in (params or {}).items() if v is not None})
        headers = self._headers.copy()
        payload = None
        if isinstance(body, bytes):
            headers["Content-Type"] = "application/octet-stream"
            payload = body
        elif body is not None:
            payload = json.dumps(body, allow_nan=False).encode()
            headers["Content-Type"] = "application/json"
        if request_id is not None: headers["Idempotency-Key"] = request_id
        request = Request(self._base + path + ("?" + query if query else ""), data=payload, headers=headers, method=method)
        timeout = min(30, deadline - time.monotonic()) if deadline is not None else 30
        if timeout <= 0: raise TimeoutError
        try:
            with self._opener.open(request, timeout=timeout) as response:
                media = response.headers.get_content_type()
                attachment = response.headers.get_content_disposition() == "attachment"
                if binary and (media in binary or ("*/*" in binary and attachment)):
                    return response.read()
                if binary or media != "application/json" or attachment:
                    raise ComposeError(response.status, {"code": "unexpected_content_type"})
                try:
                    data = _json(response, deadline)
                except ValueError:
                    raise ComposeError(response.status, {"code": "invalid_response"}) from None
                if not isinstance(data, dict): raise ComposeError(response.status, {"code": "invalid_response"})
                stage = headers.get("X-Axiom-Stage")
                if stage and (path == "/identity" or "stage" in data) and data.get("stage") != stage:
                    raise ComposeError(response.status, {"code": "invalid_response"})
                if expected is not None:
                    if request_id: expected["request_id"] = request_id
                    if any(data.get(k) != v for k, v in expected.items()):
                        raise ComposeError(response.status, {"code": "invalid_response"})
                    if path.startswith("/changes/") or (request_id and (path.startswith(("/agents", "/workflows")) or path.endswith("/effects"))):
                        try: _uuid(data.get("change_id"))
                        except ValueError: raise ComposeError(response.status, {"code": "invalid_response"}) from None
                    elif path.startswith(("/runs", "/capabilities/")):
                        _release(data, outputs=path.endswith("/outputs"))
                        if path.startswith("/runs") and not path.endswith("/outputs"):
                            _receipt(data, "run_id", "status")
                    elif path.startswith("/operations/") or request_id:
                        _receipt(data, "operation_id", "state")
                return data
        except HTTPError as exc:
            with exc:
                try:
                    problem = _json(exc, deadline)
                except ValueError:
                    problem = {}
                error = ComposeError(exc.code, problem if isinstance(problem, dict) else {})
                if delay := (exc.headers or {}).get("Retry-After"):
                    try: error.retry_after = max(0, int(delay) if delay.isdigit() else parsedate_to_datetime(delay).timestamp()-time.time())
                    except (ValueError, TypeError, OverflowError): pass
                raise error from None


def _release(data, *, outputs):
    digest = data.get("release_hash")
    try:
        if not isinstance(digest, str) or not re.fullmatch("[0-9a-f]{64}", digest): raise ValueError
        if outputs:
            if not isinstance(data.get("output"), dict): raise ValueError
            return
        _uuid(data.get("workspace_id"))
        subject = data.get("capability")
        if (data.get("stage") not in ("dev", "stage", "production") or not isinstance(data.get("version"), str) or not data["version"]
            or not isinstance(subject, dict) or subject.get("kind") not in ("agent", "workflow", "module")
            or not isinstance(subject.get("key"), str) or not subject["key"]): raise ValueError
    except ValueError:
        raise ComposeError(200, {"code": "invalid_response"}) from None


def _receipt(data, identifier, field):
    try:
        _uuid(data.get(identifier))
        _uuid(data.get("request_id"))
        if not isinstance(data.get(field), str) or not data[field]: raise ValueError
    except ValueError:
        raise ComposeError(200, {"code": "invalid_response"}) from None


def _json(response, deadline):
    if deadline is None: return json.load(response)
    # Stop consuming a trickling body when the poll expires, including problem responses.
    data = bytearray()
    while time.monotonic() < deadline:
        chunk = response.read1(65536)
        if not chunk: return json.loads(data)
        data.extend(chunk)
    raise TimeoutError
