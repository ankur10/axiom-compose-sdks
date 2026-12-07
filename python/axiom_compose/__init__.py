"""A server-side client for the Axiom Compose run API."""
import json
import os
import platform
import time
from pathlib import Path
from typing import Any, Literal, TypedDict
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener


MAX_FILE_BYTES = 50_000_000
# urllib's default User-Agent (Python-urllib/3.x) is refused as a bot by the hosted API's edge, so the SDK names itself.
USER_AGENT = f"axiom-compose-sdk-python/0.1.0 (Python {platform.python_version()})"


class Run(TypedDict):
    id: str
    status: Literal["PENDING", "RUNNING", "WAITING", "SUCCEEDED", "FAILED", "CANCELLED"]
    output: dict[str, Any] | None
    error: str | None


class ComposeError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status = status
        self.code = code
        super().__init__(f"HTTP {status} ({code}): {message}")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _segment(value: str) -> str:
    if not value or value in (".", ".."):
        raise ValueError("Expected a non-empty key or ID")
    return quote(value, safe="")


class Compose:
    def __init__(self, *, api_url: str, api_key: str, grant_id: str | None = None):
        """`grant_id` picks one of the key's grants (a workspace and stage). Leave it out when the key has one grant;
        a key with several answers HTTP 400 `grant_required` until one is named."""
        url = urlsplit(api_url)
        local = url.hostname in ("localhost", "127.0.0.1", "::1")
        if (not url.hostname or url.username is not None or url.query or url.fragment
                or not (url.scheme == "https" or local and url.scheme == "http")):
            raise ValueError("Use an HTTPS API URL, or HTTP on loopback for local development")
        if not api_key:
            raise ValueError("An API key is required")
        self._base = api_url.rstrip("/")
        self._headers = {"Authorization": f"Bearer {api_key}", "User-Agent": USER_AGENT}
        if grant_id:
            self._headers["X-Axiom-Grant"] = grant_id
        self._opener = build_opener(_NoRedirect())

    @classmethod
    def from_env(cls) -> "Compose":
        """Use the API URL and key configured for this server process, and AXIOM_GRANT_ID when it is set."""
        return cls(api_url=os.environ["AXIOM_API_URL"], api_key=os.environ["AXIOM_API_KEY"],
                   grant_id=os.environ.get("AXIOM_GRANT_ID") or None)

    def _request(self, path: str, body: bytes | None = None, headers: dict | None = None,
                 timeout: float = 30) -> Any:
        request = Request(self._base + path, data=body, headers={**self._headers, **(headers or {})})
        try:
            with self._opener.open(request, timeout=timeout) as response:
                return json.load(response)
        except HTTPError as exc:
            with exc:
                try:
                    detail = json.load(exc).get("detail")
                except (ValueError, AttributeError):
                    detail = None
                error = detail if isinstance(detail, dict) else {}
                raise ComposeError(exc.code, error.get("code", "http_error"),
                                   error.get("message") or exc.reason) from None

    def upload(self, filename: str | Path) -> str:
        file = Path(filename)
        with file.open("rb") as stream:
            content = stream.read(MAX_FILE_BYTES + 1)
        if len(content) > MAX_FILE_BYTES:
            raise ValueError("A file is at most 50 MB (50,000,000 bytes).")
        return self._request("/files?" + urlencode({"filename": file.name}), content,
                             {"Content-Type": "application/octet-stream"})["source"]

    def _start(self, collection: str, key: str, inputs: dict, request_id: str) -> Run:
        if not request_id or len(request_id) > 200:
            raise ValueError("Provide an idempotency key of 1 to 200 characters")
        return self._request(f"/{collection}/{_segment(key)}/runs",
                             json.dumps({"input": inputs}, allow_nan=False).encode(),
                             {"Content-Type": "application/json", "Idempotency-Key": request_id})

    def start_agent(self, key: str, inputs: dict, *, idempotency_key: str) -> Run:
        return self._start("agents", key, inputs, idempotency_key)

    def start_workflow(self, key: str, inputs: dict, *, idempotency_key: str) -> Run:
        return self._start("workflows", key, inputs, idempotency_key)

    def get_run(self, run_id: str) -> Run:
        return self._request("/runs/" + _segment(run_id))

    def find_run(self, idempotency_key: str) -> Run:
        if not idempotency_key:
            raise ValueError("Expected a non-empty idempotency key")
        # A query parameter, not a path segment, so keys such as "invoice/123" or "." can be recovered too.
        return self._request("/runs/by-idempotency-key?" + urlencode({"key": idempotency_key}))

    def wait(self, run_id: str, *, timeout: float = 300) -> Run:
        """Return the terminal run, including failed or cancelled runs."""
        path = "/runs/" + _segment(run_id)
        deadline = time.monotonic() + timeout
        while (remaining := deadline - time.monotonic()) > 0:
            run = self._request(path, timeout=min(30, remaining))
            if run["status"] in ("SUCCEEDED", "FAILED", "CANCELLED"):
                return run
            time.sleep(max(0, min(1, deadline - time.monotonic())))
        raise TimeoutError(f"Run still pending: {run_id}")
