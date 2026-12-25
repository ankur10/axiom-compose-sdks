import { Compose, type Receipt, type Submission, type Prices, type Preparation } from "axiom-compose-sdk";

export async function check(client: Compose, company: string, body: Submission, requestId: string) {
  Compose.fromEnv({ stage: "dev" });
  // @ts-expect-error Only canonical stage names are accepted.
  Compose.fromEnv({ stage: "staging" });
  const draft = await client.agents.get("welcome");
  const saved = await client.agents.update(draft.key, { revision: draft.revision, description: "Edited" }, requestId);
  await client.changes.recover(saved.request_id);
  await client.workflows.deployments("campaign", { limit: 1 });
  // @ts-expect-error Withdrawal always requires an explicit null version.
  await client.workflows.deploy("campaign", { stage: "stage", expected_target: "token" }, requestId);
  const me = await client.identity.get();
  await client.capabilities.search("cash", {recent:true, executable:true});
  const prepared = await client.modules.prepare("cash", {input:body.input});
  await client.agents.run("review", {input:{},wait:false});
  await client.workflows.run("campaign", {input:body.input,beforeStart: v => { void v.submission; }});
  await client.runs.recover(prepared.request_id);
  const { kind, key } = body.capability;
  const contract = await client.capabilities.describe(kind, key);
  const page = await client.data.list("market.company", { q: "ACME", limit: 1 });
  if (page.items[0]) await client.data.get(page.items[0].kind, page.items[0].id);
  // @ts-expect-error Contracts for executable Modules are not stored data records.
  await client.data.list("module");
  const prices: Prices = await client.data.read("market.company", company, "prices", { limit: 10 });
  // @ts-expect-error A known document view requires its document ID.
  await client.data.read("market.company", company, "passages");
  // @ts-expect-error A known view enforces its exact query parameters.
  await client.data.read("market.company", company, "prices", { limit: "ten" });
  await client.data.read("market.company", company, String(contract.view));
  const evidence: Preparation = await client.data.preparation(company);
  const upload = await client.files.upload("sample.pdf", new Uint8Array([1]));
  const source: string = upload.source;
  const bytes: Uint8Array = await client.files.get("file");
  const run: Receipt = await client.runs.start(body, requestId);
  const receipt = await client.runs.wait(run.run_id, { timeoutMs: 1000 });
  const usage = await client.usage.get(receipt.run_id);
  // @ts-expect-error A release digest is mandatory.
  await client.runs.start({ capability: body.capability, input: {} }, requestId);
  // @ts-expect-error A human decision is outside the server SDK.
  await client.runs.decide(run.run_id);
  return { me, source, contract, prices, evidence, bytes, usage };
}
