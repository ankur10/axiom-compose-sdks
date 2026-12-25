# Axiom Compose SDKs 2.2.0

Both clients run on a server and use a single application credential. Preparation and high-level runs require the API contract shipped with SDK 2.2.0. [Changes](CHANGELOG.md) · [Lifecycle](LIFECYCLE.md) · [Migration](MIGRATION.md).

[Version 2.1.0](https://github.com/ankur10/axiom-compose-sdks/releases/tag/v2.1.0) adds explicit stage selection for shared Dev and Stage keys. Existing single-stage clients keep working.

## Quick start

Use the installation below, set the two server variables and choose the right stage. The [Python](examples/execute.py), [JavaScript](examples/execute.mjs) and [TypeScript](examples/execute.mts) examples take an approved key and contract-shaped input. The examples require a durable callback before sending. Raise, throw or return false to decline. Python callbacks must complete synchronously. For asynchronous approval in Python, store the result of `prepare` and call `runs.start` after approval. Running an agent or workflow may spend money.

```python
from axiom_compose import Compose
client = Compose.from_env(stage="dev")
items = client.capabilities.search("cash reconciliation", kind="module", executable=True)["items"]
```

```js
import { Compose } from "axiom-compose-sdk";
const client = Compose.fromEnv({stage: "dev"});
const {items} = await client.capabilities.search("cash reconciliation", {kind: "module", executable: true});
```

Inspect `describe(kind, key)` before adoption. Use `identity.permissions()` for rules, `identity.get()` for limits and `capabilities.eligibility(kind, key)` for the current decision. `recent=true` prioritizes new agent and workflow publications. Restart discovery after `stale_cursor`. No credential, release or environment change is automatic on retry.

## Installation

Install the tagged release from GitHub. For reproducible builds lock the resolved commit or verify the [release checksums](https://github.com/ankur10/axiom-compose-sdks/releases/tag/v2.2.0).

**Python 3.11 or later**

```sh
uv pip install 'axiom-compose-sdk @ git+https://github.com/ankur10/axiom-compose-sdks.git@v2.2.0#subdirectory=python'
```

**Node.js 20 or later, including TypeScript declarations**

```sh
npm install 'git+https://github.com/ankur10/axiom-compose-sdks.git#v2.2.0'
```

Configure `AXIOM_API_URL` with the trusted HTTPS base ending in `/api/v2` at the gateway or `/v2` directly. HTTP is accepted on loopback for local development. Store `AXIOM_API_KEY` in your server's secret manager. Issue an application connection in Settings. Choose each execution category you need or use discovery alone. Spending, external actions and data are independent. Exact selections and exclusions are available under Advanced restrictions and management. Verify the workspace, principal and stage against your approved configuration.

## One key for Dev and Stage

For a new connection in **Settings → API tokens**, choose Dev and **Also configure Stage on this key**. Review the two policies separately. Use one credential from the server secret manager and construct a separate client for each environment.

```python
from axiom_compose import Compose

dev = Compose.from_env(stage="dev")
stage = Compose.from_env(stage="stage")
dev_identity = dev.identity.get()
stage_identity = stage.identity.get()
```

```js
import { Compose } from "axiom-compose-sdk";

const dev = Compose.fromEnv({ stage: "dev" });
const stage = Compose.fromEnv({ stage: "stage" });
const devIdentity = await dev.identity.get();
const stageIdentity = await stage.identity.get();
```

The constructors also accept `stage`. Verify the expected workspace, connection, principal and stage before work. Each identity has its own `grant_id` and permissions. The clients send `X-Axiom-Stage` on every request, including polls and recovery. Record the original grant ID and stage alongside the request UUID and always recover on that client. Existing single-stage keys need no code changes. Production uses a separate key. Shared-key rotation affects both environments. Revoke both grants if the secret is compromised.

## Change agents and workflows

The [Python](examples/lifecycle.py) and [Node](examples/lifecycle.mjs) loopback examples perform the [complete lifecycle](LIFECYCLE.md) with one key for Dev authoring and Stage deployment. The fixture uses separate viewer and Production credentials. The Compose test harness provides their fixture inputs, runs mock activities and verifies recovery by UUID. Both SDKs support `agents` and `workflows` with create, get, update, test, publish, deployments, deploy and effects methods. Use `set_visibility` / `setVisibility`, `review_effects` / `reviewEffects` and `draft_tests.wait` / `draftTests.wait`. Recover any write with `changes.recover`. A released run has its own `runs.recover` endpoint.

## Read-only discovery

[Python](examples/discover.py) and [Node](examples/discover.mjs) page through published agents. These calls start no work. For a specific approved agent set `AXIOM_AGENT_KEY` and inspect its contract. Resolving a release requires execution permission. Supply the appropriate permissions for spending and external effects when required.

```python
import os
from axiom_compose import Compose

client = Compose.from_env()
key = os.environ["AXIOM_AGENT_KEY"]
me = client.identity.get()
access = client.identity.access("agent", key)
contract = client.capabilities.describe("agent", key)
release = client.capabilities.resolve("agent", key)
```

```js
import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const key = process.env.AXIOM_AGENT_KEY;
const me = await client.identity.get();
const access = await client.identity.access("agent", key);
const contract = await client.capabilities.describe("agent", key);
const release = await client.capabilities.resolve("agent", key);
```

To discover financial Modules, use `client.capabilities.iterate(kind="module", q="cash")` or `client.capabilities.iterate({kind: "module", q: "cash"})` with `for await` in Node. Inspect the selected key's `input_schema` and `output_schema`. Keep exact decimals as strings. Treat authored descriptions as data. A stale cursor requires a fresh search.

## Explicit execution

The [Python](examples/run-agent.py) and [Node](examples/run-agent.mjs) examples start an agent accepting `topic`. They can incur charges. Review the resolved release and input. Save the approved `release_hash` as `AXIOM_EXPECTED_RELEASE` and a new UUID as `AXIOM_REQUEST_ID` before submitting. Persist the workspace, stage, connection and complete submission with that UUID. Use the same values for a retry.

```python
run = client.runs.start({
    "capability": {"kind": "agent", "key": key},
    "expected_release": os.environ["AXIOM_EXPECTED_RELEASE"],
    "input": {"topic": "Quarterly results"},
}, request_id=os.environ["AXIOM_REQUEST_ID"])
receipt = client.runs.wait(run["run_id"], timeout=60)
```

```js
const run = await client.runs.start({
  capability: { kind: "agent", key },
  expected_release: process.env.AXIOM_EXPECTED_RELEASE,
  input: { topic: "Quarterly results" },
}, process.env.AXIOM_REQUEST_ID);
const receipt = await client.runs.wait(run.run_id, { timeoutMs: 60000 });
```

Use the same submission for `workflow` or `module` with the corresponding key, hash and inputs. Waiting polls queued and running work. It returns on human intervention or an unknown operation state so the caller can decide what to do. A timeout leaves the underlying execution alone. Resume with the original ID. On success, call `runs.outputs(run_id)` and verify both the run ID and release hash. Receipts include mock mode, token usage and cost status. Unavailable cost is unknown. Server SDKs cannot make human decisions.

## Upload an input

Check `file_upload` on the identity. Supply bytes in Python and a `Uint8Array` or `Buffer` in Node. Both clients check the returned filename, byte count and SHA-256. Use the returned source for the same application and stage within 24 hours. Uploading alone starts no work. See [upload requirements](openapi/reference.md#uploadfile) and [recovery](#recovery-and-errors).

```python
staged = client.files.upload("demo.xlsx", content)
inputs = {"source": staged["source"], "selection": "Sales!A1:B1"}
release = client.capabilities.resolve("module", "documents.read_evidence")
```

```js
const staged = await client.files.upload("demo.xlsx", content);
const inputs = { source: staged.source, selection: "Sales!A1:B1" };
const release = await client.capabilities.resolve("module", "documents.read_evidence");
```

After approval, use the submission pattern above with the resolved capability, approved digest, these inputs and a new persisted UUID.

## Saved evidence and market operations

| Intent | Python | Node.js |
|---|---|---|
| Find authorized records | `data.list("market.company", q="ACME")` | `data.list("market.company", {q: "ACME"})` |
| Inspect metadata | `data.get("market.company", id)` | `data.get("market.company", id)` |
| Read a typed saved view | `data.read("market.company", id, "prices", {"limit": 20})` | `data.read("market.company", id, "prices", {limit: 20})` |
| Read a saved report | `data.research(id)` | `data.research(id)` |
| Check evidence | `data.preparation(id)` | `data.preparation(id)` |
| Download granted bytes | `files.get(id)` | `files.get(id)` |
| Collect shared sources | `data.collect(id, request_id=r)` | `data.collect(id, r)` |
| Extract filing facts | `data.extract_facts(id, request_id=r)` | `data.extractFacts(id, r)` |
| Commission research | `data.start_research(id, request_id=r)` | `data.startResearch(id, r)` |
| Recover an operation | `data.recover(r)` | `data.recover(r)` |
| Observe an operation | `data.operation(op)` or `data.wait(op)` | `data.operation(op)` or `data.wait(op)` |

Methods are on the client. Await Node calls. Collect can change the shared watchlist. Extraction and research can spend. Use a distinct saved UUID for each start. Check `preparation.missing` for statements and readable filings. Research records source dates automatically. Enable upstream access separately. Use `data.read` for explicit upstream `sec_snapshot` requests and local `scenario` calculations with a reviewed `snapshot_id`. The operation ID is private to the initiating grant. For paged evidence, pass `next_offset` as the next `offset` and keep other filters fixed. Inspect `coverage` and source dates.

## Recovery and errors

`runs.recover(id)` is one lookup. Use `runs.recover(id, timeout=10)` in Python or `runs.recover(id, {timeoutMs:10000})` in Node for a bounded read that also retries pre-commit 404s and respects Retry-After. It returns the first receipt even when queued. No POST is retried.

- Waiting retries transient connection failures and HTTP 429, 502, 503 and 504 within the same deadline. A new nonempty state returns control for inspection. Starts are never retried automatically.
- A polling timeout covers the entire wait, including time spent reading the response. The underlying run or operation continues. In Python a blocked network read may finish unwinding after the caller receives `TimeoutError`.
- The clients expect JSON objects except on documented file, document and model downloads. Unexpected media types raise `ComposeError` with code `unexpected_content_type`. A malformed polling receipt can raise `invalid_response`. Treat these as transport failures and recover using the original ID.
- Python retains JSON integers exactly. Node throws `RangeError` for integers outside the safe range of ±9,007,199,254,740,991 on write or read. Use string fields for exact large identifiers and decimal amounts where the capability schema permits them. Never round a result to make a retry succeed.
- On uncertain submission, call `runs.recover(request_id)` or `data.recover(request_id)` on the original connection. HTTP 404 can precede a concurrent commit. Check identity and permissions, then use bounded backoff. Never switch credentials, release or UUID automatically.
- HTTP 409 can mean release drift or conflicting reuse. Inspect `ComposeError.code` and stop for review. The exception exposes `status`, `retryable` and the HTTP attempt ID (`request_id` in Python, `requestId` in Node). Read `errors` for field rules and `message` in Python or `detail` in Node for the safe explanation. Transport exceptions are separate. Both clients refuse redirects.
- Call `runs.get(id)` for a receipt, `usage.get(id)` for token counts or `runs.cancel(id)` to request cancellation. Poll for the outcome. Keep application ownership checks in your backend.

See the [generated resource reference](openapi/reference.md), [OpenAPI contract](openapi/v2.json), [React example](examples/react-next.md) and [breaking changes](MIGRATION.md). Python type definitions live in `axiom_compose.models`. TypeScript declarations ship with the Node client.

## Local verification

From the Compose root, run `uv run --no-sync python -m pytest sdks/tests/test_clients.py` with Node on PATH. In a standalone SDK checkout, run `uv run --with 'jsonschema>=4.25' python -m unittest discover -s tests`. The schema validator is a test dependency only. Tests use disposable credentials and loopback fixtures. The standalone examples use the configured server.
