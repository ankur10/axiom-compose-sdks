import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { Compose, ComposeError } from "axiom-compose-sdk";

const [request, run, company, op, source, body, views] = JSON.parse(readFileSync(0, "utf8"));
for (const apiUrl of ["http://example.org/v2", "https://a:b@example.org/v2", "https://example.org/v1", "https://example.org/v2?a=1"])
  assert.throws(() => new Compose({ apiUrl, apiKey: "fixture" }));
assert.throws(() => Compose.fromEnv({ stage: "Stage" }), TypeError);
const c = process.argv.includes("--faults") ? Compose.fromEnv() : Compose.fromEnv({ stage: "stage" });
if (process.argv.includes("--faults")) {
  await assert.rejects(c.runs.outputs(run), RangeError);
  await assert.rejects(c.runs.start({ ...body, input: { rows: [{ id: 2 ** 53 }] } }, request), RangeError);
  await assert.rejects(c.runs.wait(run), { code: "unexpected_content_type" });
  await assert.rejects(c.files.get(source), { code: "unexpected_content_type" });
  await assert.rejects(c.data.wait(op), { code: "invalid_response" });
  await assert.rejects(c.identity.get(), { code: "invalid_response" });
  const recovering = performance.now();
  assert.equal((await c.runs.recover(company,{timeoutMs:5000})).status,"queued");
  assert(performance.now()-recovering >= 1000);
  await assert.rejects(c.runs.recover(op), { code: "invalid_response" });
  await assert.rejects(c.runs.recover(request), { code: "invalid_response" });
  await assert.rejects(c.capabilities.resolve("module", body.capability.key), { code: "invalid_response" });
  await assert.rejects(c.runs.outputs(source), { code: "invalid_response" });
  await assert.rejects(c.data.recover(request), { code: "invalid_response" });
  assert.equal((await c.runs.wait(op, { timeoutMs: 3000 })).status, "unrecognized");
  await assert.rejects(c.runs.start(body, request), { code: "invalid_response" });
  const error = new ComposeError(502, { code: "private response", request_id: "private identifier" });
  assert.equal(error.code, "http_error");
  assert.equal(error.requestId, undefined);
  const start = performance.now();
  await assert.rejects(c.runs.wait(company, { timeoutMs: 120 }), { name: "TimeoutError" });
  assert(performance.now() - start < 500);
  process.exit(0);
}
assert.throws(() => c.runs.start(body, ""));
assert.throws(() => c.data.read("file", "..", "content"));
const items = [];
for await (const item of c.capabilities.iterate({ q: "cash & debt", limit: 1, recent: true })) items.push(item);
const key = body.capability.key;
const results = [await c.identity.get(), await c.identity.access("module", key), items,
  await c.capabilities.describe("module", key), await c.capabilities.resolve("module", key),
  await c.capabilities.describe("data", "market.company", { view: "research" }),
  await c.data.list("market.company", { q: "A & B", offset: 2 }), await c.data.get("market.company", company)];
results.push(await c.files.upload("a & b.pdf", new Uint8Array([0, 255, 10])));
for (const [kind, view] of views) {
  const value = await c.data.read(kind, company, view, ["document", "passages"].includes(view) ? { document_id: op } : view === "scenario" ? { snapshot_id: "a".repeat(64) } : {});
  results.push(value instanceof Uint8Array ? [...value] : value);
}
results.push(await c.data.research(company, { limit: 2, news: false }), await c.data.preparation(company), [...await c.files.get("a b")],
  await c.runs.start(body, request), await c.runs.recover(request), await c.runs.get(run), await c.runs.wait(run),
  await c.runs.outputs(run), await c.usage.get(run), await c.runs.cancel(run), await c.data.collect(company, source),
  await c.data.extractFacts(company, run), await c.data.startResearch(company, op), await c.data.operation(op),
  await c.data.recover(source), await c.data.wait(op));
await assert.rejects(c.modules.run(key, {input:body.input, requestId:request, beforeStart:function* () {}}), TypeError);
await assert.rejects(c.modules.run(key, {input:body.input, requestId:request, beforeStart:async () => false}), /declined/);
const journal = [];
const completed = await c.modules.run(key, {input:body.input, requestId:request, beforeStart: prepared => { journal.push(prepared); }});
results.push(journal[0],completed.receipt,completed.output,completed.usage,completed.cost);
for (const client of [c.agents, c.workflows]) {
  const create = { name: "Welcome" };
  if (client === c.workflows) create.steps = [{ agent: "welcome", version: "1" }];
  results.push(await client.create(create, request), await client.get("welcome"),
    await client.update("welcome", {revision:1, description:"new"}, source),
    await client.test("welcome", {revision:2, input:{}, mode:"mock"}, op),
    await client.setVisibility("welcome", {revision:2, visibility:"public"}, run),
    await client.publish("welcome", {revision:3, change_note:"QA"}, company),
    await client.deployments("welcome"), await client.deploy("welcome", {stage:"stage",expected_target:"t",version:"1"}, request));
}
results.push(await c.agents.effects("welcome"), await c.agents.reviewEffects("welcome",
  {expected_release:"a".repeat(64),expected_review:null,effects:"read",note:"QA"}, request),
  await c.changes.recover(source), await c.draftTests.get(run), await c.draftTests.wait(run));
for (const name of ["denied", "offline", "redirect", "stale"]) {
  try { await c.capabilities.describe("agent", name); }
  catch (e) {
    assert(e instanceof ComposeError);
    results.push([e.status, e.code, e.requestId, e.retryable]);
  }
}
await assert.rejects(c.runs.wait(company, { timeoutMs: 100 }), { name: "TimeoutError" });
console.log(JSON.stringify(results));
