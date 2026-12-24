# SDK 2.1 migration guide

## Updating from 2.0.0

Existing single-stage applications keep their current SDK calls. A new shared key requires an API that supports stage selection and SDK 2.1 or later. Use [one client per environment](README.md#one-key-for-dev-and-stage). Verify `identity.get()` on each before work. Keep old clients pinned to their existing grant for in-flight requests. Never retry a write across stage boundaries.

## Updating from 0.1.0

Both packages now target Platform API 2.0. Use Python 3.11+ for standard library TypedDict optional fields and Node.js 20+ for server fetch. Keep an existing client pinned while draining its work.

| Earlier interface | 2.0 replacement |
|---|---|
| `/api/v1`, scoped key, optional grant selector | `/api/v2`, one application credential per workspace with one or two stage grants. Confirm identity and review individual grants. |
| Data set names and aliases | Use `data.list(kind, …)`, then `data.get(kind, id)` and the saved view with the exact returned ID. Catalogue discovery alone grants no record access. |
| `start_agent`, `start_workflow` and Node equivalents | Resolve and approve the release. Use `runs.start` with the saved submission and UUID. Modules use the same envelope. |
| `find_run`, `findRun` and arbitrary strings | `runs.recover` with a canonical UUID. Run starts, market operations and browser approvals share the grant's UUID namespace. |
| `get_run`, `getRun`, top-level `wait` | `runs.get` and `runs.wait`. Check lowercase status, `mock`, `usage` and `cost`. Handle `waiting` separately. |
| `id` and inline `output` | `run_id` and `runs.outputs`. Verify the result's release hash. |
| `upload` and inline files | Use `files.upload(filename, content)` with staging permission. Supply the source to a separately approved release within 24 hours. `files.get` still requires saved file access. |
| v1 run-only schema | `openapi/v2.json`, generated Python and Node types and [operation reference](openapi/reference.md). Human approval also requires a signed-in browser session. |

An application with the same display name does not inherit prior requests. Preserve previous grants, receipts and recoverable work until the coordinated cutover. Never convert outstanding non-UUID requests into new starts.

## Updating from the 41-operation v2 contract

Existing calls keep their paths. Accept additional operation keys in identity responses. A custom agent or workflow needs a current workspace review in each destination before a new release can be resolved for execution. Existing receipts remain recoverable. A discovery credential, an old `draft.edit` policy or an earlier OAuth consent confers no lifecycle write permission. Configure separate grants using the [lifecycle guide](LIFECYCLE.md). All lifecycle mutations join the existing request UUID namespace. Keep a request journal per grant. Recover ambiguous changes with `changes.recover`, including after `invalid_response`.

Read saved HTML citations by document ID and anchor. A passage without a heading has a null heading and empty display label. No re-extraction is necessary.
