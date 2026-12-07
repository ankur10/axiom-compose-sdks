<p align="center">
  <img src="assets/banner.svg" alt="Axiom Compose SDKs: run governed agents and workflows from Python and Node.js" width="100%">
</p>

<p align="center">
  <img alt="Python 3.10+" src="https://img.shields.io/badge/python-3.10%2B-1b4cd6?style=flat-square&logo=python&logoColor=white">
  <img alt="Node.js 20+" src="https://img.shields.io/badge/node.js-20%2B-1b4cd6?style=flat-square&logo=nodedotjs&logoColor=white">
  <img alt="TypeScript declarations included" src="https://img.shields.io/badge/types-included-1b4cd6?style=flat-square&logo=typescript&logoColor=white">
  <img alt="No runtime dependencies" src="https://img.shields.io/badge/dependencies-none-1f6b45?style=flat-square">
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> ·
  <a href="#installation">Installation</a> ·
  <a href="#how-a-run-works">How a run works</a> ·
  <a href="#upload-a-document">Uploads</a> ·
  <a href="#recover-or-retry-a-run">Recovery</a> ·
  <a href="#react-and-api-reference">Reference</a>
</p>

Start a published Axiom Compose agent or workflow from your backend, hand it a document, and get back an answer you
can trust. Compose runs it as a governed, durable run: the version deployed to your stage, checked against your
key's grant, with its trail kept.

- **Safe to retry.** Every start carries your request ID. Sending the same one again can never start a second run.
- **Recoverable.** Lost the response mid-flight? `find_run(request_id)` finds the run that was committed.
- **Durable.** Runs execute on Temporal, so a worker restart doesn't lose them. `wait` picks up wherever you left off.
- **Documents up to 50 MB.** Upload a file, pass the returned source as input.
- **No dependencies.** The Python client uses only the standard library; the Node client only Node's built-ins.

## Quick start

```python
from uuid import uuid4
from axiom_compose import Compose

client = Compose.from_env()                      # AXIOM_API_URL, AXIOM_API_KEY (+ AXIOM_GRANT_ID if needed)
run = client.start_agent("summarise_call", {"topic": "Quarterly results"},
                         idempotency_key=str(uuid4()))
result = client.wait(run["id"])                  # SUCCEEDED, FAILED or CANCELLED
print(result["output"] if result["status"] == "SUCCEEDED" else result["error"])
```

```js
import { randomUUID } from "node:crypto";
import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const run = await client.startAgent("summarise_call", { topic: "Quarterly results" }, randomUUID());
const result = await client.wait(run.id);
console.log(result.status === "SUCCEEDED" ? result.output : result.error);
```

Swap `start_agent` for `start_workflow` (`startWorkflow` in Node) to run a workflow; the call is the same. The agent
key and input above are placeholders: use your own published item's key and input schema.

## Installation

Install straight from this repository's `main` branch. For a reproducible build, replace `main` with a full commit SHA.

**Python** (in your application's virtual environment)

```sh
python -m pip install 'git+https://github.com/ankur10/axiom-compose-sdks.git@main#subdirectory=python'
```

**Node.js and TypeScript** (in your application's project directory)

```sh
npm install 'git+https://github.com/ankur10/axiom-compose-sdks.git#main'
```

From a local checkout, use `python -m pip install /path/to/axiom-compose-sdks/python` or
`npm install /path/to/axiom-compose-sdks`.

## How a run works

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/run-dark.svg">
  <img src="assets/run-light.svg" alt="Your backend uploads a file, starts a workflow with a request ID and waits. Compose checks the grant, runs the version deployed to the stage durably on Temporal and keeps the trail. The run comes back with a status and its output." width="100%">
</picture>

1. **Connect.** Open the item's **Integration** tab in Compose and pick a key with the **runs** scope for the
   workspace and stage you want. Dev runs the latest published version; Stage and Production run the version
   deployed there.
2. **Configure.** Choose **Python SDK** or **Node.js SDK** and set the stage's secret named in the tab, for example
   `AXIOM_DEV_TOKEN`, in your backend's environment.
3. **Run.** Copy the example: the tab fills in the API URL, grant ID, item key and input. Save Node examples as
   `.mjs`. It prints a request ID before submitting, then the run ID and the finished output.

`Compose.from_env()` reads three variables:

| Variable | Value |
| --- | --- |
| `AXIOM_API_URL` | The API base URL shown in Integration, including `/api/v1` when using the web gateway |
| `AXIOM_API_KEY` | The secret for your selected key |
| `AXIOM_GRANT_ID` | Optional. Leave it unset when the key has one grant. When the key holds several (for example Dev and Production, or two workspaces), set it to the grant ID in the copied example to pick one; without it the API answers HTTP 400 `grant_required`. |

### Try the standalone examples

[`run-agent.py`](examples/run-agent.py) and [`run-agent.mjs`](examples/run-agent.mjs) run an agent with a string
input called `topic`. Set the three variables above and `AXIOM_AGENT_KEY` (the published agent's key), then:

```sh
python run-agent.py        # or: node run-agent.mjs
```

In your own application, keep one stable request ID per logical submission, check the returned status before using
the output, and pass inputs as JSON values. JavaScript callers should pass large identifiers as strings when the
input schema accepts strings.

## Upload a document

A file can be up to **50 MB (50,000,000 bytes)**. Upload it, then pass the returned source to the same grant and stage
within 24 hours. All files and file data sets in one run share a 50 MB total.

```python
inputs = {"source": client.upload("report.pdf")}
```

```js
const inputs = { source: await client.upload("report.pdf") };
```

That shape is for a string field named `source`. For a file field named `report`, use
`{"report": {"source": source}}`. The Integration tab writes either shape for you when you pick a local file.

## Recover or retry a run

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/recovery-dark.svg">
  <img src="assets/recovery-light.svg" alt="If you have the run ID, call get_run or wait. If the submission timed out before you got one, call find_run with the request ID: a run comes back, so wait on it; a 404 means nothing was committed, so retry with the same request ID and input. To repeat a finished job, use a new request ID." width="100%">
</picture>

`find_run` / `findRun` send the request ID as a query parameter, so any ID the submission accepted can be recovered.
UUIDs are still a good choice for request IDs. For the standalone programs, set `AXIOM_REQUEST_ID` to the printed request ID before retrying.

<details>
<summary><strong>Every case, in detail</strong></summary>

| Situation | Action |
| --- | --- |
| You have the run ID | Call `get_run(id)` / `getRun(id)` for its current status. |
| Submission timed out before you got the run ID | Call `find_run(request_id)` / `findRun(requestId)` with the original grant. HTTP 404 means the lookup found no committed submission at that moment. Retry the original submission with the same ID and input. |
| You want to repeat a completed job | Generate a fresh request ID. Reusing one with a different item or input returns HTTP 409. |
| Waiting timed out | Resume waiting with the run ID. The default is five minutes. Use `wait(id, timeout=60)` in Python or `wait(id, { timeoutMs: 60000 })` in Node for a one-minute wait. |
| The run finished | `wait` returns a run for all three terminal statuses. Read `output` on `SUCCEEDED` and inspect `status` and `error` on `FAILED` or `CANCELLED`. |
| The API refused a request | Catch `ComposeError` and inspect `status` and `code`. Transport errors and local argument errors are raised separately. |

</details>

## React and API reference

Call Compose from a Server Action or a backend endpoint on behalf of an authenticated user. Keep the API key on the
server and authorise each request against your application's tenant.

- [React and Next.js example](examples/react-next.md)
- [OpenAPI contract for runs and uploads](openapi/v1.json)

| Python | Node.js | Does |
| --- | --- | --- |
| `Compose.from_env()` | `Compose.fromEnv()` | Connects with the three environment variables |
| `upload(filename)` | `upload(filename)` | Uploads a document and returns its source |
| `start_agent(key, inputs, idempotency_key=…)` | `startAgent(key, inputs, idempotencyKey)` | Starts a published agent |
| `start_workflow(key, inputs, idempotency_key=…)` | `startWorkflow(key, inputs, idempotencyKey)` | Starts a published workflow |
| `get_run(run_id)` | `getRun(runId)` | Reads a run's current status |
| `find_run(idempotency_key)` | `findRun(idempotencyKey)` | Finds the run a request ID started |
| `wait(run_id, timeout=300)` | `wait(runId, { timeoutMs })` | Waits for a terminal status |

<details>
<summary><strong>Test the SDK checkout</strong></summary>

From the repository root, run `python -m unittest discover -s tests` with Node.js on your `PATH`. The suite runs both
clients against a loopback HTTP fixture with disposable credentials. The standalone examples above use your own
configured Compose instance.

</details>
