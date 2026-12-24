import type * as M from "./models.js";
export type * from "./models.js";

export class ComposeError extends Error {
  constructor(status: number, problem?: {code?: string; request_id?: string; retryable?: boolean});
  readonly status: number;
  readonly code: string;
  readonly requestId?: string;
  readonly retryable: boolean;
  readonly detail?: string;
  readonly errors: { path: string; rule: string }[];
}

type Query = Record<string, string | number | boolean | undefined>;
type Search = { kind?: M.Summary["kind"]; q?: string; limit?: number };
type Wait = { timeoutMs?: number };

type Pagination = { offset?: number; limit?: number };
interface Lifecycle<Create, Patch> {
  create(body: Create, requestId: string): Promise<M.ChangeReceipt>;
  get(key: string): Promise<M.Draft>;
  update(key: string, body: Patch, requestId: string): Promise<M.ChangeReceipt>;
  test(key: string, body: M.TestDraft, requestId: string): Promise<M.ChangeReceipt>;
  setVisibility(key: string, body: M.VisibilityChange, requestId: string): Promise<M.ChangeReceipt>;
  publish(key: string, body: M.Publication, requestId: string): Promise<M.ChangeReceipt>;
  deployments(key: string, options?: Pagination): Promise<M.DeploymentHistory>;
  deploy(key: string, body: M.DeploymentChange, requestId: string): Promise<M.ChangeReceipt>;
  effects(key: string, options?: Pagination): Promise<M.ReviewState>;
  reviewEffects(key: string, body: M.EffectDecision, requestId: string): Promise<M.ChangeReceipt>;
}

export class Compose {
  readonly agents: Lifecycle<M.CreateAgent, M.PatchAgent>;
  readonly workflows: Lifecycle<M.CreateWorkflow, M.PatchWorkflow>;
  readonly changes: { recover(requestId: string): Promise<M.ChangeReceipt> };
  readonly draftTests: { get(testId: string): Promise<M.DraftResult>; wait(testId: string, options?: Wait): Promise<M.DraftResult> };
  constructor(options: { apiUrl: string; apiKey: string; stage?: M.ApplicationIdentity["stage"] });
  static fromEnv(options?: { stage?: M.ApplicationIdentity["stage"] }): Compose;
  readonly identity: {
    get(): Promise<M.ApplicationIdentity>;
    access(kind: M.Access["kind"], id?: string): Promise<M.Access>;
  };
  readonly capabilities: {
    list(params?: Search & {cursor?: string}): Promise<M.Page>;
    iterate(params?: Search): AsyncIterableIterator<M.Summary>;
    describe(kind: M.Summary["kind"], key: string, options?: {view?: string}): Promise<M.Contract>;
    resolve(kind: M.Subject["kind"], key: string): Promise<M.Release>;
  };
  readonly runs: {
    start(submission: M.Submission, requestId: string): Promise<M.Receipt>;
    get(id: string): Promise<M.Receipt>;
    recover(requestId: string): Promise<M.Receipt>;
    outputs(id: string): Promise<M.Outputs>;
    cancel(id: string): Promise<M.Receipt>;
    wait(id: string, options?: Wait): Promise<M.Receipt>;
  };
  readonly files: { get(id: string): Promise<Uint8Array>; upload(filename: string, content: Uint8Array): Promise<M.StagedSource> };
  readonly usage: { get(id: string): Promise<M.Usage | null> };
  readonly data: M.SavedViews & {
    list(kind: M.RecordSummary["kind"], params?: { q?: string; limit?: number; offset?: number }): Promise<M.RecordPage>;
    get(kind: M.RecordSummary["kind"], id: string): Promise<M.RecordDetail>;
    read<K extends string, V extends string>(kind: K, id: string, view: V,
      ...args: string extends K | V ? [params?: Query] : [invalid: never]): Promise<Record<string, unknown> | Uint8Array>;
    research(company: string, params?: M.ResearchQuery): Promise<M.SavedResearch>;
    preparation(company: string): Promise<M.Preparation>;
    collect(company: string, requestId: string): Promise<M.Progress>;
    extractFacts(company: string, requestId: string): Promise<M.Progress>;
    startResearch(company: string, requestId: string): Promise<M.Progress>;
    recover(requestId: string): Promise<M.Progress>;
    operation(id: string): Promise<M.Progress>;
    wait(id: string, options?: Wait): Promise<M.Progress>;
  };
}
