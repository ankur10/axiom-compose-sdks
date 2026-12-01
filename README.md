# Axiom Compose SDKs

Run published agents and workflows from Python, Node.js or a React app’s backend. Both clients use the same five operations. They have no runtime package dependencies. The JavaScript package includes TypeScript declarations.

## Installation

From a checkout of this repository, run the command for your server project. Replace the example checkout path with its absolute path.

```sh
# Python 3.10+ in your application’s virtual environment
python -m pip install /path/to/axiom-compose-sdks/python

# Node.js 20+ with ES modules, including TypeScript projects
npm install /path/to/axiom-compose-sdks
```

To install the preview branch directly from GitHub:

```sh
python -m pip install 'git+https://github.com/ankur10/axiom-compose-sdks.git@codex/public-sdks#subdirectory=python'
npm install 'git+https://github.com/ankur10/axiom-compose-sdks.git#codex/public-sdks'
```

Pin the branch’s full commit SHA in place of `codex/public-sdks` to reproduce a build.

## First run

Open an agent or workflow’s **Integration** tab in Compose. Select a key with the **runs** scope in your target stage. The tab supplies the API URL, grant ID, item key and input for that version. Put the key’s secret in your backend’s environment. Choosing a different workspace or stage requires a corresponding grant.

The following examples use `AXIOM_API_URL` (including `/api/v1` when using the web gateway), `AXIOM_API_KEY` and `AXIOM_GRANT_ID`. Set `AXIOM_WORKFLOW_KEY` to a published workflow that accepts a string field called `topic`, or adapt the input to your workflow.

```python
import os
from uuid import uuid4
from axiom_compose import Compose

client = Compose(api_url=os.environ["AXIOM_API_URL"], api_key=os.environ["AXIOM_API_KEY"],
                 grant_id=os.environ["AXIOM_GRANT_ID"])
request_id = os.environ.get("AXIOM_REQUEST_ID") or str(uuid4())
print("Request ID:", request_id, flush=True)
run = client.start_workflow(os.environ["AXIOM_WORKFLOW_KEY"], {"topic": "Quarterly results"},
                            idempotency_key=request_id)
print("Run ID:", run["id"], flush=True)
result = client.wait(run["id"])
print(result["status"], result["error"] or result["output"])
```

```js
import { randomUUID } from "node:crypto";
import { Compose } from "axiom-compose-sdk";

const client = new Compose({ apiUrl: process.env.AXIOM_API_URL, apiKey: process.env.AXIOM_API_KEY,
  grantId: process.env.AXIOM_GRANT_ID });
const requestId = process.env.AXIOM_REQUEST_ID || randomUUID();
console.log("Request ID:", requestId);
const run = await client.startWorkflow(process.env.AXIOM_WORKFLOW_KEY, { topic: "Quarterly results" }, requestId);
console.log("Run ID:", run.id);
const result = await client.wait(run.id);
console.log(result.status, result.error ?? result.output);
```

| Operation | Python | Node.js / TypeScript |
| --- | --- | --- |
| Start an agent | `start_agent(key, inputs, idempotency_key=...)` | `startAgent(key, inputs, requestId)` |
| Start a workflow | `start_workflow(key, inputs, idempotency_key=...)` | `startWorkflow(key, inputs, requestId)` |
| Upload a local document and get its source string | `upload(path)` | `await upload(path)` |
| Read run status and output | `get_run(id)` | `getRun(id)` |
| Recover a submission after losing its response | `find_run(request_id)` | `findRun(requestId)` |
| Wait for a terminal status | `wait(id, timeout=300)` (seconds) | `wait(id, { timeoutMs: 300000 })` |

Use the same request ID and input to retry one submission. Generate a new ID for a new run. Save the ID before submitting when you need crash recovery. A wait timeout leaves the run executing. Resume with its run ID. Check for `SUCCEEDED`, `FAILED` or `CANCELLED` before using the output. HTTP refusals raise `ComposeError` with a status and an API error code. A recovery lookup returns HTTP 404 if the current grant has no matching submission.

For a document workflow, call `upload` and put its result in the input shape shown by the Integration tab. A string field named `source` accepts the source directly. A file field accepts an object containing `source`. A staged upload is scoped to the grant and stage and expires after 24 hours.

## React

Keep the SDK and its API key on your server. The example uses a Next.js Server Action, starts one configured workflow, and returns the run ID. Wire its permission check to your own app’s authenticated user and tenant. A shared service key authenticates your backend to Compose. Your backend controls which of its users may submit runs and see results. [React integration example](examples/react-next.md)

The versioned OpenAPI document covers the run and upload operations used by these SDKs. [Run API contract](openapi/v1.json)
