# Agent and workflow lifecycle

Use a trusted `/api/v2` gateway or direct `/v2` base. All steps use a bearer credential. The [reference](openapi/reference.md) describes request and response shapes.

## Configure authority

For one shared key, choose Dev, select **Also configure Stage on this key** and configure both permission panels independently before preview. The two grants share one principal, workspace and expiration. Select `dev` or `stage` using `X-Axiom-Stage` on every request. Keep separate keys for different people or trust boundaries. Production always uses a separate key.

In Settings → API tokens → Connect an application open Advanced restrictions and management and select Builder. Choose the workspace, identity and stage explicitly. Pick only the required actions. Preview and check the selected principal before issuing. Remove actions through Edit permissions or revoke the credential. Additions require explicit approval for an existing credential. Existing `draft.edit` flags cannot authorize these routes.

| Connection | Selection |
|---|---|
| Dev creator | For each kind select Allow creation. A selection with `id: null` includes `catalogue.inspect` and `draft.create`. Add `draft.read`, `draft.update` and `draft.test` independently. These rights on a creation selection cover only items created by the same grant. No blanket discovery or released execution follows. |
| Dev publisher | Personal builder or admin. Explicit `visibility.change` and `version.publish` on that creation selection or a specific key. Only an owner or admin changes visibility. |
| Exceptional reviewer | Personal administrator, exact kind and key in the destination, `effects.review` and independently `effects.withdraw`. |
| Stage deployer | Personal builder or admin, eligible category or exact key, `deployment.read` and `deployment.stage`. |
| Production manager | Personal administrator, exact key, `deployment.read` and individually authorized `deployment.promote` or `deployment.rollback`. |
| Withdrawal | Personal administrator with `deployment.withdraw` at the chosen destination. |
| Consumer | Choose discovery alone or enable execution by category or exact selection. Grant spending, external actions and data access independently. |

Include `catalogue.inspect` on key selections. Enter an exact key for drafts or an empty destination. A service needs an assigned active builder or admin and works only on its own drafts. Locks, archives, private ownership, System ownership and effective credential limits still apply. Use `GET /identity`, `GET /identity/access?kind=agent` before creation and `GET /identity/access?kind=agent&id=KEY` thereafter. Replace `agent` with `workflow` for workflows. Conditional operations require further server checks.

## Author, test and publish

For each write persist the grant, canonical lowercase UUID, subject, exact payload and intended change securely before sending. Use `Idempotency-Key`. The following paths use `subjects` for either `agents` or `workflows`.

1. `POST /subjects` with a name and an agent definition or ordered workflow steps. The private Dev draft starts at revision 1. Read `GET /subjects/{key}` for the current revision and blocking checks. This interface supports linear workflows, including mapped steps. Studio graphs that cannot round-trip as a chain are refused.
2. `PATCH /subjects/{key}` with `revision` and changed fields. A supplied definition or steps array replaces that unit. Preserve field types, step IDs and mappings. A numeric step version pins a publication. `latest` follows the newest Dev publication or the destination agent deployment. Referencing a private agent or its draft requires its own draft read permission. Draft references cannot be published or run through this test API. Workflow tests require published agents that remain public through execution and result retrieval.
3. `POST /subjects/{key}/test` with `{"revision":2,"mode":"mock","input":{"brief":"Welcome!"}}`. Poll `GET /draft-tests/{test_id}`. A mock test uses synthetic answers. Tools, Modules, external dependencies and unsupported control steps are refused in mock mode. Live tests require execution authority plus applicable data, external and spending permissions. Workers recheck the credential before work. Test output is grant-private and gives no released evidence.
4. `PATCH /subjects/{key}/visibility` with `{"revision":2,"visibility":"public"}`. Public means workspace visibility. Read the returned revision. `POST /subjects/{key}/publish` with `revision` and a nonblank `change_note`. Store the immutable version, release hash and components. Dev publication leaves both deployment targets unchanged.

## Review effects

First inspect the published contract. Model-only agents and workflows do not require manual review. Reserve these operations for exceptional integrations and institutional decisions. A withdrawal blocks the reviewed release. Replacing a dependency changes its release identity.

Read `GET /capabilities/{kind}/{key}/effects` under the reviewer connection. Inspect the immutable version, component hashes, model, step pins, dependencies and proposed classification. Compare with the expected code and approved business behaviour. Inspect tools and connections separately. Never auto-approve a real release from a label. If review is incomplete, leave it unknown.

Send `POST` to the same path with `expected_release` equal to the reviewed release hash, `expected_review` equal to the current change ID or explicit null, `effects` and a nonblank `note`. Use the returned classification. Model-only work may be reviewed as `read`, Modules and tools conservatively classify as `mixed`, and external dependencies require `external`. A reviewer cannot downgrade the derived classification. Explicit null effects withdraw an existing decision. Review history includes the actor, time and note. Page with `offset` and `limit`. A changed component, subject, workspace or stage invalidates that attestation. Compose evaluates the new plan independently. Recheck both summary and detail. A model remains billable, and a review cannot enable autonomous calculation or grant execution.

## Deploy and recover

Read `GET /subjects/{key}/deployments` with each destination grant. The newest entry comes first. Continue with `next_offset`. Empty authorized targets still have a concurrency token. Send `POST` to the same path with `stage`, string `version`, `expected_target` from the destination and a change `note`. Stage accepts eligible public versions. Production requires a nonblank note and `expected_source` from that Production grant’s Stage source. Compare the source version and release to the reviewed Stage result. A change to an agent followed by a workflow can invalidate the source token. Deploy followers’ dependencies explicitly. Inspect and approve each destination release separately.

To roll back Production supply `rollback: true`, a version from that subject’s Production history, current target token and note. Omit the source token. To withdraw, supply `version: null` explicitly. Followers must be pinned, moved or withdrawn first. A deployment starts no run.

Recover an uncertain write through `GET /changes/by-request/{request_id}` on the original grant. A lost create response needs no subject key. HTTP `X-Request-ID` identifies an exchange only. A response validation failure is `500 invalid_response` with a sanitized problem, diagnostic UUID, private no-store caching and no automatic retry. Acceptance remains possible. Retry only an identical request with its saved UUID and grant. Replays return 200 and the original receipt. A 409 requires reconciliation. Never reuse a business UUID across actions or obtain a new grant to retry an ambiguous submission. Protect change notes as audit metadata and exclude credentials, prompts and customer content.

## Examples

The [Python](examples/lifecycle.py) and [Node](examples/lifecycle.mjs) examples are loopback harnesses for synthetic grants. Their viewer and Production checks demonstrate separate role boundaries. The [reference](openapi/reference.md) lists all operations.
