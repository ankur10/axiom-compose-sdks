# Platform API resource reference

Generated from the reviewed [OpenAPI document](v2.json). Paths include the API version. The gateway adds /api. See [client examples](../README.md) for authentication and recovery.

## getIdentity

`GET /v2/identity`

Effective action ceilings. Check the specific resource before use.

- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `ApplicationIdentity`

## checkAccess

`GET /v2/identity/access`

Explain one visible resource without checking worker availability or starting work.

- query `kind` (required, "agent" | "workflow" | "module" | "market.company" | "bank.statement" | "file" | "collection" | "link")
- query `id` (optional, string | null)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Access`

## listCapabilities

`GET /v2/capabilities`

Search published contracts in this stage. Restart without a cursor on stale_cursor.

- query `kind` (optional, "agent" | "workflow" | "module" | "data" | null)
- query `executable` (optional, boolean | null)
- query `recent` (optional, boolean) Published agents and workflows first, newest publication first. Modules have no publication timestamp.
- query `q` (optional, string)
- query `limit` (optional, number)
- query `cursor` (optional, string | null)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Page`

## describeCapability

`GET /v2/capabilities/{kind}/{key}`

Inspect a public contract or a data view without fetching records or starting work.

- path `kind` (required, "agent" | "workflow" | "module" | "data")
- path `key` (required, string)
- query `view` (optional, string | null)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Contract`

## resolveRelease

`GET /v2/capabilities/{kind}/{key}/release`

Resolve the executable plan for this stage. Review its digest before submitting.

- path `kind` (required, "agent" | "module" | "workflow")
- path `key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Release`

## validateInput

`POST /v2/capabilities/{kind}/{key}/validate`

Check eligibility and contract shape without staging data, starting work or reserving budget. Inputs and authority are rechecked at submission.

- path `kind` (required, "agent" | "module" | "workflow")
- path `key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `Validation`
- 200 `Release`

## submitRun

`POST /v2/runs`

Accept a pinned execution. Keep this request UUID across retries and look it up after ambiguous responses.

- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `Submission`
- 202 `Receipt`
- 200 `Receipt`

## recoverRun

`GET /v2/runs/by-request/{request_id}`

Look up an accepted request without dispatching or re-resolving it.

- path `request_id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Receipt`

## getRun

`GET /v2/runs/{id}`

Read this grant's current receipt.

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Receipt`

## getRunOutputs

`GET /v2/runs/{id}/outputs`

Only the final published output of a successful run.

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Outputs`

## cancelRun

`POST /v2/runs/{id}/cancel`

Request cancellation. Poll the receipt for the actual outcome.

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Receipt`

## decideRun

`POST /v2/runs/{id}/decisions`

A personal approver must also present their active Compose session, workspace context and CSRF header.

- path `id` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- header `X-Axiom-Workspace-Context` (required, string)
- header `X-Requested-With` (required, "axiom-compose")
- JSON body `RunDecision`
- Requires the personal browser session in addition to bearer authorization. Excluded from server clients.
- 200 `Receipt`

## uploadFile

`POST /v2/files`

Stage up to 50 MB of raw bytes for this application for 24 hours. Repeating a file refreshes its staging deadline.

- query `filename` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- Raw body `application/octet-stream` (50000000 bytes maximum)
- 200 `StagedSource`

## listRecords

`GET /v2/data/{kind}`

Search authorized saved records. A catalogue grant alone reveals no records.

- path `kind` (required, "market.company" | "bank.statement" | "file" | "collection" | "link")
- query `q` (optional, string) Filter authorized records by name. Company search also accepts a ticker.
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `RecordPage`

## getRecord

`GET /v2/data/{kind}/{id}`

Inspect saved metadata and visible collection members without fetching content.

- path `kind` (required, "market.company" | "bank.statement" | "file" | "collection" | "link")
- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `RecordDetail`

## readFileContent

`GET /v2/data/file/{id}/content`

Read saved file content

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `application/octet-stream, */*`

## readLinkTarget

`GET /v2/data/link/{id}/target`

Read saved link target

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Target`

## readStatementLines

`GET /v2/data/bank.statement/{id}/lines`

Read saved bank.statement lines

- path `id` (required, string)
- query `category` (optional, string | null) Only lines in this category, e.g. expense.rent.
- query `from` (optional, string | null) First date, inclusive.
- query `to` (optional, string | null) Last date, inclusive.
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `LinesOutput`

## readCompanyPrices

`GET /v2/data/market.company/{id}/prices`

Read saved market.company prices

- path `id` (required, string)
- query `interval` (optional, "day" | "week" | "month")
- query `start` (optional, string | null) First day; by default a year back for days, more for weeks and months.
- query `end` (optional, string | null) Last day; by default today.
- query `listing` (optional, string | null) EXCHANGE:SYMBOL; by default the main listing.
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Prices`

## readCompanyActions

`GET /v2/data/market.company/{id}/actions`

Read saved market.company actions

- path `id` (required, string)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Actions`

## readCompanyDocuments

`GET /v2/data/market.company/{id}/documents`

Read saved market.company documents

- path `id` (required, string)
- query `kind` (optional, string | null) results, transcript, annual_report, presentation, ...
- query `filed_from` (optional, string | null)
- query `filed_to` (optional, string | null)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Documents`

## readCompanyDocument

`GET /v2/data/market.company/{id}/document`

Read saved market.company document

- path `id` (required, string)
- query `document_id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `application/pdf, application/octet-stream, */*`

## readCompanyFinancials

`GET /v2/data/market.company/{id}/financials`

Read saved market.company financials

- path `id` (required, string)
- query `statement` (optional, "income" | "balance" | "cash_flow")
- query `period` (optional, "annual" | "quarter")
- query `start` (optional, string | null) Earliest period end.
- query `end` (optional, string | null) Latest period end.
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Financials`

## readCompanyProfile

`GET /v2/data/market.company/{id}/profile`

Read saved market.company profile

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Profile`

## readCompanyAnalysis

`GET /v2/data/market.company/{id}/analysis`

Read saved market.company analysis

- path `id` (required, string)
- query `aspects` (optional, string | null) Aspect keys, comma-separated (`tax,cash`): only the questions about these, with what they rest on. The analysis lists every aspect in `aspects`.
- query `questions` (optional, string | null) Question ids, comma-separated (`E5,B2`): these questions too, whatever their aspect.
- query `peers` (optional, string | null) A collection of companies to compare with; by default the company's peer group, or the watchlist's companies in its industry.
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `CompanyAnalysis`

## readCompanyPassages

`GET /v2/data/market.company/{id}/passages`

Read saved market.company passages

- path `id` (required, string)
- query `document_id` (required, string)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Passages`

## readCompanyPeers

`GET /v2/data/market.company/{id}/peers`

Read saved market.company peers

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Peers`

## readCompanyModel

`GET /v2/data/market.company/{id}/model`

Read saved market.company model

- path `id` (required, string)
- query `format` (optional, "xlsx" | "html") An Excel workbook of live formulas, or one self-contained page whose assumptions the reader moves.
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `application/vnd.openxmlformats-officedocument.spreadsheetml.sheet, application/octet-stream`

## readCompanySecSnapshot

`GET /v2/data/market.company/{id}/sec_snapshot`

Read market.company sec_snapshot from upstream

- path `id` (required, string)
- query `cutoff` (optional, string | null)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `SecSnapshot`

## readCompanyModelSnapshot

`GET /v2/data/market.company/{id}/model_snapshot`

Read saved market.company model_snapshot

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `ModelSnapshot`

## readCompanyScenario

`GET /v2/data/market.company/{id}/scenario`

Read saved market.company scenario

- path `id` (required, string)
- query `snapshot_id` (required, string)
- query `years` (optional, number)
- query `scenario` (optional, "base" | "upside" | "downside")
- query `terminal_method` (optional, "growth" | "multiple")
- query `drivers` (optional, string) JSON array of up to 60 driver overrides, each with key, year and numeric value.
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Result`

## readCompanyPreparation

`GET /v2/data/market.company/{id}/preparation`

Read saved market.company preparation

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Preparation`

## readCompanySummaries

`GET /v2/data/market.company/{id}/summaries`

Read saved market.company summaries

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Summaries`

## readCompanyComparisons

`GET /v2/data/market.company/{id}/comparisons`

Read saved market.company comparisons

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Comparisons`

## readCompanyFacts

`GET /v2/data/market.company/{id}/facts`

Read saved market.company facts

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `PublicMarketFacts`

## readCompanySaid

`GET /v2/data/market.company/{id}/said`

Read saved market.company said

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `PublicMarketSaid`

## readCompanyReported

`GET /v2/data/market.company/{id}/reported`

Read saved market.company reported

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `PublicMarketReported`

## readCompanyResearch

`GET /v2/data/market.company/{id}/research`

Read saved market.company research

- path `id` (required, string)
- query `aspects` (optional, string | null) Aspect keys, comma-separated (`tax,cash`): only the questions about these, with what they rest on. The analysis lists every aspect in `aspects`.
- query `questions` (optional, string | null) Question ids, comma-separated (`E5,B2`): these questions too, whatever their aspect.
- query `answers` (optional, boolean) Include the selected checked answers.
- query `sections` (optional, boolean) Include the entire report summary and sections, independent of answer filters.
- query `news` (optional, boolean) Include all saved news, independent of answer filters.
- query `sources` (optional, boolean) Include citations on returned answers.
- query `offset` (optional, number) Skip this many matching answers.
- query `limit` (optional, number) Maximum matching answers to return.
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `SavedResearch`

## readCompanyAsks

`GET /v2/data/market.company/{id}/asks`

Read saved market.company asks

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `CompanyAsks`

## startCompanyOperation

`POST /v2/data/market.company/{id}/operations`

Collect adds the company to the workspace watchlist and retrieves sources. Extraction and research can incur model charges.

- path `id` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `Order`
- 202 `Progress`
- 200 `Progress`

## recoverOperation

`GET /v2/operations/by-request/{request_id}`

Check the original request before retrying an interrupted submission.

- path `request_id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Progress`

## getOperation

`GET /v2/operations/{id}`

Check this attempt and the current saved edition independently.

- path `id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Progress`

## createAgent

`POST /v2/agents`

Create a private Dev draft. Recover the assigned key with the request UUID.

- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `CreateAgent`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## getAgent

`GET /v2/agents/{key}`

Read the saved Dev draft under a separate draft grant.

- path `key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Draft`

## updateAgent

`PATCH /v2/agents/{key}`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `PatchAgent`
- 200 `ChangeReceipt`

## listAgentDeployments

`GET /v2/agents/{key}/deployments`

Inspect this grant's destination and, for promotion, its Stage source token.

- path `key` (required, string)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `DeploymentHistory`

## deployAgent

`POST /v2/agents/{key}/deployments`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `DeploymentChange`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## testAgent

`POST /v2/agents/{key}/test`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `TestDraft`
- 202 `ChangeReceipt`
- 200 `ChangeReceipt`

## setAgentVisibility

`PATCH /v2/agents/{key}/visibility`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `VisibilityChange`
- 200 `ChangeReceipt`

## publishAgent

`POST /v2/agents/{key}/publish`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `Publication`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## createWorkflow

`POST /v2/workflows`

Create a private Dev draft. Recover the assigned key with the request UUID.

- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `CreateWorkflow`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## getWorkflow

`GET /v2/workflows/{key}`

Read the saved Dev draft under a separate draft grant.

- path `key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `Draft`

## updateWorkflow

`PATCH /v2/workflows/{key}`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `PatchWorkflow`
- 200 `ChangeReceipt`

## listWorkflowDeployments

`GET /v2/workflows/{key}/deployments`

Inspect this grant's destination and, for promotion, its Stage source token.

- path `key` (required, string)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `DeploymentHistory`

## deployWorkflow

`POST /v2/workflows/{key}/deployments`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `DeploymentChange`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## testWorkflow

`POST /v2/workflows/{key}/test`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `TestDraft`
- 202 `ChangeReceipt`
- 200 `ChangeReceipt`

## setWorkflowVisibility

`PATCH /v2/workflows/{key}/visibility`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `VisibilityChange`
- 200 `ChangeReceipt`

## publishWorkflow

`POST /v2/workflows/{key}/publish`

Apply a reviewed change once. A replay returns the original receipt.

- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `Publication`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`

## getDraftTest

`GET /v2/draft-tests/{test_id}`

Read an authorized draft test. Its output is never published evidence.

- path `test_id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `DraftResult`

## recoverChange

`GET /v2/changes/by-request/{request_id}`

Find the original lifecycle receipt on this grant, including a lost create response.

- path `request_id` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `ChangeReceipt`

## getEffectReview

`GET /v2/capabilities/{kind}/{key}/effects`

Inspect current component pins and review history without execution authority.

- path `kind` (required, "agent" | "workflow")
- path `key` (required, string)
- query `offset` (optional, number)
- query `limit` (optional, number)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- 200 `ReviewState`

## reviewEffects

`POST /v2/capabilities/{kind}/{key}/effects`

Attest the observed classification for one release or explicitly withdraw a review.

- path `kind` (required, "agent" | "workflow")
- path `key` (required, string)
- header `Idempotency-Key` (required, string)
- header `X-Axiom-Stage` (optional, "dev" | "stage" | "production" | null) Required for a shared Dev and Stage key. Select exactly one grant on every request.
- JSON body `EffectDecision`
- 201 `ChangeReceipt`
- 200 `ChangeReceipt`
