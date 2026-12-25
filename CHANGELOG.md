# 2.2.0

* Added effective permission details, revision, UTC monthly admission limits and explanation fields for discovery.
* Added intent search, eligibility filtering, publication ordering and non-executing input validation.
* Added stage-bound `agents`, `workflows` and `modules` preparation and convenience runs. The callback receives the original UUID, release, grant and submission before dispatch. Only status reads are retried. Keep decimal values as strings.
* Retained the 2.1 low-level clients and explicit shared-stage selector. A new server is required for the new helpers. SEC snapshots require explicit upstream access.
* Ordinary model-only publications no longer require reviewer credentials. Existing exact grants, denials and immutable pins retain their boundaries.

Python 3.11+ and Node 20+ are supported. See [installation](README.md), [migration](MIGRATION.md), [lifecycle](LIFECYCLE.md) and the [generated API reference](openapi/reference.md).
