// Pass a stage-bound server client. Throw from approveAndSave to prevent submission.
export function execute(client, kind, key, input, approveAndSave) {
  if (typeof approveAndSave !== "function") throw new TypeError("Supply an approval callback");
  if (!["agent","workflow","module"].includes(kind)) throw new TypeError("Choose an executable kind");
  return client[kind+"s"].run(key, {input, beforeStart:approveAndSave});
}

export async function recover(client, journal) {
  if ((await client.identity.get()).grant_id !== journal.grant_id) throw new Error("Use the original grant");
  const receipt = await client.runs.recover(journal.request_id);
  if (receipt.release_hash !== journal.submission.expected_release) throw new Error("Unexpected release");
  return receipt;
}
