import { createInterface } from "node:readline";
import assert from "node:assert/strict";
import { Compose } from "axiom-compose-sdk";

let client, setup;
for await (const line of createInterface({input:process.stdin})) {
  const data = JSON.parse(line);
  if (!client) {
    assert(data.url.startsWith("http://127.0.0.1:"));
    setup = {apiUrl:data.url,apiKey:data.secret,stage:"dev"};
    client = new Compose(setup);
    const me = await client.identity.get();
    assert.equal(me.principal_type,"service");
    assert.deepEqual(me.permissions.resources,[]);
    assert.equal(me.permissions.categories.length,3);
    continue;
  }
  const results = [];
  for (const {kind,key,input,absent,blocked,lost} of data) {
    const found = (await client.capabilities.search(key,{kind})).items.find(r => r.key === key);
    if (absent) { assert(!found); continue; }
    const detail = await client.capabilities.describe(kind,key);
    assert.deepEqual(found.execution,detail.execution);
    assert.equal(detail.classification_source,"automatic");
    if (blocked) { assert.equal(detail.execution.reason,"external_action_required"); continue; }
    const release = await client.capabilities.resolve(kind,key);
    const journal = [];
    if (lost) {
      await assert.rejects(client.modules.run(key,{input,beforeStart:v=>journal.push(v)}),
        e=>e.code==="invalid_response" && e.recovery.request_id===journal[0].request_id);
      const restarted = new Compose(setup);
      const receipt = await restarted.runs.recover(journal[0].request_id);
      assert.deepEqual(receipt.components,release.components);
      assert.equal(receipt.release_hash,release.release_hash);
      assert.equal((await restarted.runs.outputs(receipt.run_id)).output.unexplained,"0");
      assert.deepEqual(await restarted.runs.start(journal[0].submission,receipt.request_id),receipt);
      continue;
    }
    const result = await client[kind+"s"].run(key,{input,expectedRelease:release.release_hash,beforeStart:v=>journal.push(v)});
    assert.equal(result.receipt.status,"succeeded");
    assert(result.output && result.usage.attempts);
    assert.deepEqual(await client.runs.recover(journal[0].request_id),result.receipt);
    if (kind === "module") {
      assert.equal(result.output.movement,"20");
      assert.equal(result.output.unexplained,"0");
      assert.equal(result.output.unit,"USD million");
    }
    results.push([release.version,release.release_hash,result.receipt.run_id]);
  }
  console.log(JSON.stringify(results));
}
