import { Compose } from "axiom-compose-sdk";

const client = Compose.fromEnv();
const me = await client.identity.get();
console.log(me.workspace_id, me.stage);
for await (const item of client.capabilities.iterate({ kind: "agent", limit: 10 }))
  console.log(item.key, item.purpose);
