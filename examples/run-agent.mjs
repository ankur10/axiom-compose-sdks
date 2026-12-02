import { randomUUID } from "node:crypto";
import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const requestId = process.env.AXIOM_REQUEST_ID || randomUUID();
console.log("Request ID:", requestId);

const run = await client.startAgent(process.env.AXIOM_AGENT_KEY, { topic: "Quarterly results" }, requestId);
console.log("Run ID:", run.id);
const result = await client.wait(run.id);
if (result.status !== "SUCCEEDED") throw new Error(result.status + ": " + result.error);
console.log(result.output);
