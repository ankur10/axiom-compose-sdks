# Axiom Compose SDKs

Start a published agent or workflow from a backend, upload a document as run input, and retrieve the result. Python 3.10+ and Node.js 20+ are supported. The Node package includes TypeScript declarations.

## Installation

Install directly from the public GitHub repository’s `main` branch. For a reproducible build, replace `main` with a full commit SHA.

**Python** — run in your application’s virtual environment.

```sh
python -m pip install 'git+https://github.com/ankur10/axiom-compose-sdks.git@main#subdirectory=python'
```

**Node.js and TypeScript** — run in your application’s project directory.

```sh
npm install 'git+https://github.com/ankur10/axiom-compose-sdks.git#main'
```

For a local SDK checkout, use `python -m pip install /path/to/axiom-compose-sdks/python` or `npm install /path/to/axiom-compose-sdks`.

## Run your first agent or workflow

1. Open the item's **Integration** tab in Compose. Select a key with the **runs** scope for the desired workspace and stage. Dev uses the latest published version. Stage and Production use the version deployed there.
2. Select **Python SDK** or **Node.js SDK**. Set the stage-specific secret named in the tab, for example `AXIOM_DEV_TOKEN`, in your backend environment.
3. Copy the example and run it. The tab fills in the API URL, grant ID, item key and input. Save Node examples as `.mjs`. The example prints a request ID before submission, then a run ID and the completed output.

### Try the standalone examples

The two example programs run an agent with a string input called `topic`. Set these values in the server environment first.

| Variable | Value |
| --- | --- |
| `AXIOM_API_URL` | The API base URL shown in Integration, including `/api/v1` when using the web gateway |
| `AXIOM_API_KEY` | The secret for your selected key |
| `AXIOM_GRANT_ID` | The grant ID in the copied example |
| `AXIOM_AGENT_KEY` | The published agent's key |

Download the example into your project and run the corresponding command. [Python example](examples/run-agent.py) · [Node.js example](examples/run-agent.mjs)

```sh
python run-agent.py
# or
node run-agent.mjs
```

In your own application, keep a stable ID for each logical submission. Here is the equivalent workflow call using those same three connection variables.

```python
from axiom_compose import Compose

client = Compose.from_env()
run = client.start_workflow(workflow_key, inputs, idempotency_key=request_id)
result = client.wait(run["id"])
```

```js
import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const run = await client.startWorkflow(workflowKey, inputs, requestId);
const result = await client.wait(run.id);
```

Supply your workflow key, its input object and a request ID. Check the returned status before using the output. Use JSON values for inputs. JavaScript callers should pass large identifiers as strings when the input schema accepts strings.

## Upload a document

A file can contain up to **50 MB (50,000,000 bytes)**. Upload a supported document and pass its returned source string to the same grant and stage within 24 hours. All attached files and file data sets in one run share a 50 MB total. The input shape comes from the published schema. For a string field named `source`, use the following input.

```python
inputs = {"source": client.upload("report.pdf")}
```

```js
const inputs = { source: await client.upload("report.pdf") };
```

For a file field named `report`, use `{"report": {"source": source}}`. The Integration tab generates either shape when you select a local file.

## Recover or retry a run

| Situation | Action |
| --- | --- |
| You have the run ID | Call `get_run(id)` / `getRun(id)` for its current status. |
| Submission timed out before you got the run ID | Call `find_run(request_id)` / `findRun(requestId)` with the original grant. HTTP 404 means the lookup found no committed submission at that moment. Retry the original submission with the same ID and input. |
| You want to repeat a completed job | Generate a fresh request ID. Reusing one with a different item or input returns HTTP 409. |
| Waiting timed out | Resume waiting with the run ID. The default is five minutes. Use `wait(id, timeout=60)` in Python or `wait(id, { timeoutMs: 60000 })` in Node for a one-minute wait. |
| The run finished | `wait` returns a run for all three terminal statuses. Read `output` on `SUCCEEDED` and inspect `status` and `error` on `FAILED` or `CANCELLED`. |
| The API refused a request | Catch `ComposeError` and inspect `status` and `code`. Transport errors and local argument errors are raised separately. |

Use UUIDs for request IDs so they work in both the submission header and the recovery URL. For the standalone programs, set `AXIOM_REQUEST_ID` to the printed request ID before retrying.

## React and API reference

Use a Server Action or backend endpoint to call Compose on behalf of an authenticated user. Keep the API key on the server and authorize each request against your application's tenant. [React and Next.js example](examples/react-next.md) · [OpenAPI run and upload contract](openapi/v1.json)

## Test the SDK checkout

From the SDK repository root, run `python -m unittest discover -s tests` with Node.js on your PATH. The suite runs both clients against a loopback HTTP fixture using disposable credentials. The standalone examples above use your configured Compose instance.
