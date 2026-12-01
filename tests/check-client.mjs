import assert from "node:assert/strict";
import { Compose, ComposeError } from "../node/index.js";

const client = new Compose({ apiUrl: process.env.TEST_URL, apiKey: "fixture", grantId: "grant" });
assert.equal((await client.findRun("recover")).id, "recovered");
for (const [id, status, code] of [["absent", 404, "not_found"], ["redirect", 302, "http_error"]]) {
  await assert.rejects(client.getRun(id), error =>
    error instanceof ComposeError && error.status === status && error.code === code);
}
