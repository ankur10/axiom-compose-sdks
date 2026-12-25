# SDK 2.2.0 migration and release checklist

## Updating from 2.1.0

Deploy API and worker support before invoking the new helpers. Upgrade both SDKs from the same approved tag. Existing low-level calls and pin journals remain valid. Keep selecting a stage for shared keys. A missing permission summary on an older server means unknown. Refresh discovery on a stale cursor. Inspect `classification_source` and `requirements` separately from `execution`. Remove unconditional reviewer calls for model-only publications.

Old grants stay selected-only unless explicitly expanded. Edit permissions in Settings, preview changes and approve the current key or explicitly authorize replacement. Each grant must be reviewed separately. Upstream access is now required for the SEC snapshot and applicable network calls. Reading saved records does not require upstream access. Review pre-existing integrations before rollout. Preserve stored UUIDs and grant IDs when switching client versions. Use `runs.recover` on the original grant before considering an identical retry.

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

Existing calls keep their paths. Accept additional operation keys in identity responses. Compose evaluates the resolved release in each destination. An exceptional effect review applies to those pins only. Existing receipts remain recoverable. A discovery credential, an old `draft.edit` policy or an earlier OAuth consent confers no lifecycle write permission. Configure separate grants using the [lifecycle guide](LIFECYCLE.md). All lifecycle mutations join the existing request UUID namespace. Keep a request journal per grant. Recover ambiguous changes with `changes.recover`, including after `invalid_response`.

Read saved HTML citations by document ID and anchor. A passage without a heading has a null heading and empty display label. No re-extraction is necessary.

## Coordinated release

1. In Compose, regenerate the browser schema and run `uv run --no-sync python scripts/export_sdk_openapi.py --check`. Verify the API and worker migrations, SDK fixtures and clean-install browser tests for the same source revision.
2. Review the SDK-only tree against the separate public repository. Copy only the two packages, examples, tests, OpenAPI directory and SDK documentation. Remove the obsolete run-only export. Exclude generated build directories, credentials and Compose internals.
3. Build and clean-install the Python wheel and Node tarball. Run the shared fixture and type checks with those packages. Record the approved source revisions, artifact digests and API contract.
4. Coordinate the release tag, package publication and consumer configuration with API rollout. Keep publication, credential issuance and hosted host-consent changes as separate authorized steps. Verify discovery and recovery with a read-only canary before enabling explicit starts.
