import assert from "node:assert/strict";
import { Compose, ComposeError } from "../node/index.js";

const client = Compose.fromEnv();
assert.equal((await client.findRun("invoice/123")).id, "recovered");
const apiUrl = process.env.AXIOM_API_URL;
assert.equal((await new Compose({ apiUrl, apiKey: "fixture" }).findRun("invoice/123")).id, "recovered");
await assert.rejects(new Compose({ apiUrl, apiKey: "fixture", grantId: "another" }).findRun("invoice/123"),
  error => error instanceof ComposeError && error.status === 401);
for (const [id, status, code] of [["absent", 404, "not_found"], ["redirect", 302, "http_error"]]) {
  await assert.rejects(client.getRun(id), error =>
    error instanceof ComposeError && error.status === status && error.code === code);
}
const [limitFile, oversizedFile] = process.argv.slice(2);
assert.equal(await client.upload(limitFile), "stored");
await assert.rejects(client.upload(oversizedFile), /50 MB/);
for (const value of [NaN, Infinity, undefined, Symbol(), () => {}]) {
  await assert.rejects(client.startAgent("example", { nested: [value] }, "request"), /JSON value/);
}
