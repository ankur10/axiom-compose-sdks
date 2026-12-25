import type { Compose, Prepared, RunResult, Submission } from "axiom-compose-sdk";

export function execute(client: Compose, kind: "agent" | "workflow" | "module", key: string,
  input: Submission["input"], approveAndSave: (journal: Prepared) => Promise<void>): Promise<RunResult> {
  if (typeof approveAndSave !== "function") throw new TypeError("Supply an approval callback");
  const resource = {agent:client.agents, workflow:client.workflows, module:client.modules}[kind];
  return resource.run(key, {input, beforeStart:approveAndSave});
}
