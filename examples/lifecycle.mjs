// Loopback-only counterpart to lifecycle.py. Receive synthetic credentials on stdin.
import { Compose, ComposeError } from "../node/index.js";
import { randomUUID } from "node:crypto";
import { readFileSync, appendFileSync } from "node:fs";
import assert from "node:assert/strict";

const { port, keys, journal, definition, subjects } = JSON.parse(readFileSync(0, "utf8"));
assert(Number.isInteger(port));
const clients = Object.fromEntries(Object.entries(keys).map(([role, apiKey]) =>
  [role, new Compose({ apiUrl: `http://127.0.0.1:${port}/v2`, apiKey, stage: ["stage", "production"].includes(role) ? role : "dev" })]));

async function write(role, operation, ...args) {
  const id = randomUUID();
  appendFileSync(journal, `${role} ${operation.name} ${id}\n`);
  // If the response is lost, use this same grant and id to recover before retrying.
  const receipt = await operation(...args, id);
  assert.deepEqual(await clients[role].changes.recover(id), receipt);
  return receipt;
}

async function create() {
  const result = {};
  for (const kind of ["agent", "workflow"]) {
    const api = clients.author[kind + "s"];
    const body = kind === "agent" ? { name: "Welcome reviewer", definition } : {
      name: "Welcome campaign", steps: [
        { id: "proposal", agent: result.agent, version: "1", inputs: { brief: "input.brief" } },
        { id: "review", agent: result.agent, version: "1", inputs: { brief: "proposal.answer" } },
      ],
    };
    const { key } = await write("author", api.create, body);
    result[kind] = key;
    const draft = await api.get(key);
    const edit = kind === "agent" ? { definition: { ...draft.definition, instructions: "Improve {brief}." } } : { description: "Two reviews" };
    const { revision } = await write("author", api.update, key, { revision: draft.revision, ...edit });
    const test = await write("author", api.test, key, { revision, mode: "mock", input: { brief: "Welcome!" } });
    const outcome = await clients.author.draftTests.wait(test.test_id, { timeoutMs: 10000 });
    assert(outcome.status === "succeeded" && outcome.test.mock && outcome.output);
    const visible = await write("author", api.setVisibility, key, { revision, visibility: "public" });
    await write("author", api.publish, key, { revision: visible.revision, change_note: "First QA version" });
  }
  return result;
}

async function release() {
  for (const [kind, key] of Object.entries(subjects)) {
    const api = role => clients[role][kind + "s"];
    const draft = await api("author").get(key);
    await assert.rejects(write("viewer", api("viewer").publish, key, { revision: draft.revision, change_note: "Forbidden" }),
      e => e instanceof ComposeError && [403, 404].includes(e.status));
    for (const version of ["1", "2"]) {
      if (version === "2") {
        const { revision } = await write("author", api("author").update, key, { revision: draft.revision, description: "Revision two" });
        await write("author", api("author").publish, key, { revision, change_note: "Second QA version" });
      }
      const state = await api("review").effects(key);
      // Only this synthetic fixture is eligible for automatic attestation.
      assert.equal(state.classification, "read");
      assert.deepEqual(state.dependencies, ["model"]);
      await write("review", api("review").reviewEffects, key, { effects: "read", expected_review: null,
        expected_release: state.release.release_hash, note: "Inspected fixture and model pins" });
      assert.equal((await clients.viewer.capabilities.describe(kind, key)).effects, "read");
      for (const stage of ["stage", "production"]) {
        const { target, source } = await api(stage).deployments(key);
        const body = { stage, version, expected_target: target.token, note: "Synthetic QA" };
        if (stage === "production") {
          assert.equal(source.version, version);
          body.expected_source = source.token;
        }
        await write(stage, api(stage).deploy, key, body);
      }
    }
    const prod = api("production");
    await write("production", prod.deploy, key, { stage: "production", version: "1", rollback: true,
      expected_target: (await prod.deployments(key)).target.token, note: "Rehearse recovery" });
    assert.deepEqual((await prod.deployments(key)).items.map(item => item.version), ["1", "2", "1"]);
  }
  return "rolled back";
}

console.log(JSON.stringify(subjects ? await release() : await create()));
