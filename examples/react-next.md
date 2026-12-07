# Start a workflow from React

This example uses the Next.js App Router and the Node.js runtime. Install the Node SDK and set `AXIOM_API_URL`, `AXIOM_API_KEY` and `AXIOM_WORKFLOW_KEY` on the server, and `AXIOM_GRANT_ID` too if the key holds more than one grant. It assumes the configured workflow accepts a string field called `topic`. Supply your application’s `requireWorkflowRunner` guard. It must verify the signed-in user can run this workflow in the workspace bound to your server credential.

`app/run/actions.ts`

```ts
"use server";

import { createHash } from "node:crypto";
import { Compose } from "axiom-compose-sdk";
import { requireWorkflowRunner } from "@/lib/permissions";

export async function submitTopic(topic: string, submissionId: string) {
  const user = await requireWorkflowRunner();
  if (typeof topic !== "string" || !topic.trim() || topic.length > 500) throw new Error("Enter a topic of 1–500 characters.");
  if (!/^[0-9a-f-]{36}$/i.test(submissionId)) throw new Error("Invalid submission ID.");
  const client = Compose.fromEnv();
  const requestId = createHash("sha256").update(JSON.stringify([user.id, submissionId, topic])).digest("hex");
  const run = await client.startWorkflow(process.env.AXIOM_WORKFLOW_KEY!, { topic }, requestId);
  return run.id;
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
