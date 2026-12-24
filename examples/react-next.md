# Start a workflow from React

This example uses the Next.js App Router and the Node.js runtime. Install the Node SDK and set `AXIOM_API_URL`, `AXIOM_API_KEY`, `AXIOM_EXPECTED_RELEASE` and `AXIOM_WORKFLOW_KEY` on the server. It assumes the configured workflow accepts a string field called `topic`. Supply your application’s `requireWorkflowRunner` guard and durable `saveSubmission` helper. Save the first approved submission under the tenant, user and form UUID, assigning a server-generated request UUID. On retry return the original record and reject changes to its subject, inputs or approval. It must verify the signed-in user can run this workflow in the workspace bound to your server credential.

`app/run/actions.ts`

```ts
"use server";

import { saveSubmission } from "@/lib/submissions";
import { Compose } from "axiom-compose-sdk";
import { requireWorkflowRunner } from "@/lib/permissions";

export async function submitTopic(topic: string, submissionId: string) {
  const user = await requireWorkflowRunner();
  if (typeof topic !== "string" || !topic.trim() || topic.length > 500) throw new Error("Enter a topic of 1–500 characters.");
  if (!/^[0-9a-f-]{36}$/i.test(submissionId)) throw new Error("Invalid submission ID.");
  const client = Compose.fromEnv();
  const { body, requestId } = await saveSubmission(user, submissionId, {
    capability: { kind: "workflow", key: process.env.AXIOM_WORKFLOW_KEY! },
    input: { topic },
    expected_release: process.env.AXIOM_EXPECTED_RELEASE!,
  });
  const run = await client.runs.start(body, requestId);
  return run.run_id;
}
```

`app/run/page.tsx`

```tsx
"use client";

import { useRef, useState } from "react";
import { submitTopic } from "./actions";

export default function RunPage() {
  const requestId = useRef("");
  const [message, setMessage] = useState("");
  const [pending, setPending] = useState(false);
  return <form onSubmit={async event => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    requestId.current ||= crypto.randomUUID();
    setPending(true);
    try {
      const id = await submitTopic(String(form.get("topic")), requestId.current);
      setMessage("Submitted run " + id);
      requestId.current = "";
    } catch {
      setMessage("Submission could not be confirmed. Retry with the same topic.");
    } finally {
      setPending(false);
    }
  }}>
    <label>Topic <input name="topic" required maxLength={500} /></label>
    <button disabled={pending}>Start workflow</button>
    <output aria-live="polite">{message}</output>
  </form>;
}
```

If you add a results page, persist the run ID with its app user or tenant and verify ownership before returning results from the server.
