export interface Run {
  id: string;
  status: "PENDING" | "RUNNING" | "WAITING" | "SUCCEEDED" | "FAILED" | "CANCELLED";
  output: Record<string, unknown> | null;
  error: string | null;
}
export class ComposeError extends Error {
  constructor(status: number, code: string, message: string);
  readonly status: number;
  readonly code: string;
}
export class Compose {
  /** A key belongs to one workspace and stage, so `apiUrl` and `apiKey` are all it needs. `grantId` is accepted for
   * older code and otherwise unused. */
  constructor(options: { apiUrl: string; apiKey: string; grantId?: string });
  static fromEnv(): Compose;
  upload(filename: string): Promise<string>;
  startAgent(key: string, inputs: Record<string, unknown>, idempotencyKey: string): Promise<Run>;
  startWorkflow(key: string, inputs: Record<string, unknown>, idempotencyKey: string): Promise<Run>;
  getRun(runId: string): Promise<Run>;
  findRun(idempotencyKey: string): Promise<Run>;
  wait(runId: string, options?: { timeoutMs?: number }): Promise<Run>;
}
