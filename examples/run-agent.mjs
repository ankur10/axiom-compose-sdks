import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const submission = {
  capability: { kind: "agent", key: process.env.AXIOM_AGENT_KEY },
  expected_release: process.env.AXIOM_EXPECTED_RELEASE,
  input: { topic: "Quarterly results" },
};
const run = await client.runs.start(submission, process.env.AXIOM_REQUEST_ID);
console.log("Run ID:", run.run_id);
const receipt = await client.runs.wait(run.run_id, { timeoutMs: 60000 });
if (receipt.status !== "succeeded") throw new Error(receipt.status);
const result = await client.runs.outputs(run.run_id);
if (result.run_id !== run.run_id || result.release_hash !== submission.expected_release)
  throw new Error("Unexpected execution receipt");
console.log(result.output);
