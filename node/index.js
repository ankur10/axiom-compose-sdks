import { isDeepStrictEqual } from "node:util";
import { createHash, randomUUID } from "node:crypto";
import { setTimeout as sleep } from "node:timers/promises";
import { binaryViews } from "./media.js";

export class ComposeError extends Error {
  constructor(status, problem) {
    const code = typeof problem?.code === "string" && /^[a-z][a-z0-9_]{0,63}$/.test(problem.code) &&
      !problem.code.startsWith("axk_") ? problem.code : "http_error";
    super("HTTP " + status + " (" + code + ")");
    this.name = "ComposeError";
    this.status = status;
    this.code = code;
    if (validUuid(problem?.request_id)) this.requestId = problem.request_id.toLowerCase();
    this.retryable = problem?.retryable === true;
    // Error objects are often logged by default. Preserve explicit access without enumerating response data.
    Object.defineProperties(this, {
      detail: {value: typeof problem?.message === "string" ? problem.message : undefined},
      errors: {value: Array.isArray(problem?.errors) ? problem.errors : []},
    });
  }
}

function segment(value) {
  if (typeof value !== "string" || !value || value === "." || value === ".." || /[/\\\0]/.test(value))
    throw new TypeError("Expected a key or ID");
  return encodeURIComponent(value);
}

function validUuid(value) {
  return typeof value === "string" && /^[a-f\d]{8}-(?:[a-f\d]{4}-){3}[a-f\d]{12}$/i.test(value);
}

function validRelease(data, outputs) {
  if (typeof data.release_hash !== "string" || !/^[0-9a-f]{64}$/.test(data.release_hash)) return false;
  if (outputs) return data.output && typeof data.output === "object" && !Array.isArray(data.output);
  return validUuid(data.workspace_id) && ["dev", "stage", "production"].includes(data.stage) &&
    typeof data.version === "string" && data.version.length > 0 &&
    ["agent", "workflow", "module"].includes(data.capability?.kind) && typeof data.capability.key === "string" && data.capability.key.length > 0;
}

function uuid(value) {
  if (!validUuid(value)) throw new TypeError("Expected a UUID");
  return value.toLowerCase();
}

function checkedNumber(_, value) {
  if (typeof value === "number" && (!Number.isFinite(value) || (Number.isInteger(value) && !Number.isSafeInteger(value))))
    throw new RangeError("Expected a finite JSON number or an exact decimal string");
  return value;
}

async function wait(read, field, { timeoutMs = 300000 } = {}, recovering = false) {
  if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) throw new RangeError("Expected a positive timeout in milliseconds");
  const deadline = performance.now() + timeoutMs;
  let backoff = 250;
  while (performance.now() < deadline) {
    let receipt;
    try {
      receipt = await read(Math.min(30000, deadline - performance.now()));
    } catch (error) {
      if (error instanceof ComposeError ? ![429, 502, 503, 504].includes(error.status) && !(recovering && error.status === 404)
        : !(error instanceof TypeError && error.cause) && error.name !== "TimeoutError") throw error;
      await sleep(Math.max(0, Math.min(Math.max(backoff, error.retryAfterMs ?? 0), deadline - performance.now())));
      backoff = Math.min(5000, backoff * 2);
      continue;
    }
    backoff = 250;
    if (performance.now() >= deadline) break;
    if (typeof receipt[field] !== "string") throw new ComposeError(200, { code: "invalid_response" });
    if (recovering || !["queued", "running"].includes(receipt[field])) return receipt;
    const delay = deadline - performance.now();
    await sleep(Math.max(0, Math.min(1000, Math.ceil(delay))));
    if (delay <= 1000) break;
  }
  throw new DOMException("Polling deadline reached. Resume with the same ID.", "TimeoutError");
}

export class Compose {
  constructor({ apiUrl, apiKey, stage }) {
    if (stage !== undefined && !["dev", "stage", "production"].includes(stage)) throw new TypeError("Invalid application stage.");
    const url = new URL(apiUrl);
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    const base = url.href.replace(/\/+$/, "");
    if (url.username || url.password || url.search || url.hash || apiUrl.includes("\\") || !base.endsWith("/v2") ||
        !(url.protocol === "https:" || local && url.protocol === "http:"))
      throw new TypeError("Expected an HTTPS v2 base URL, or HTTP on loopback");
    if (typeof apiKey !== "string" || !apiKey || /\s/.test(apiKey)) throw new TypeError("Expected an application credential");

    async function request(path, { params, body, requestId, binary, method, expected, timeout = 30000 } = {}) {
      const target = new URL(base + path);
      for (const [k, v] of Object.entries(params ?? {})) if (v != null) target.searchParams.set(k, v);
      const headers = { Authorization: "Bearer " + apiKey, "User-Agent": "axiom-compose-sdk-node/2.2.0" };
      if (stage !== undefined) headers["X-Axiom-Stage"] = stage;
      if (requestId) headers["Idempotency-Key"] = requestId;
      const uploading = body instanceof Uint8Array;
      if (body !== undefined) headers["Content-Type"] = uploading ? "application/octet-stream" : "application/json";
      const response = await fetch(target, {
        method: method ?? (body === undefined ? "GET" : "POST"), headers,
        body: body === undefined || uploading ? body : JSON.stringify(body, checkedNumber), redirect: "manual",
        signal: AbortSignal.timeout(Math.max(1, Math.ceil(timeout))),
      });
      if (!response.ok) {
        const error = new ComposeError(response.status, await response.json().catch(() => null));
        const retry = response.headers.get("retry-after");
        if (retry) {
          const ms = /^\d+$/.test(retry) ? Number(retry) * 1000 : Date.parse(retry) - Date.now();
          if (Number.isFinite(ms)) error.retryAfterMs = Math.max(0, ms);
        }
        throw error;
      }
      const media = response.headers.get("content-type")?.split(";")[0].trim().toLowerCase();
      const attachment = response.headers.get("content-disposition")?.split(";")[0].trim().toLowerCase() === "attachment";
      if (binary && (binary.includes(media) || (binary.includes("*/*") && attachment)))
        return new Uint8Array(await response.arrayBuffer());
      if (binary || media !== "application/json" || attachment) {
        await response.body?.cancel();
        throw new ComposeError(response.status, { code: "unexpected_content_type" });
      }
      let data;
      try {
        data = JSON.parse(await response.text(), checkedNumber);
      } catch (error) {
        // A parser error can quote part of a private response in the application log.
        if (error instanceof SyntaxError) throw new ComposeError(response.status, { code: "invalid_response" });
        throw error;
      }
      if (!data || typeof data !== "object" || Array.isArray(data))
        throw new ComposeError(response.status, { code: "invalid_response" });
      if (stage && (path === "/identity" || Object.hasOwn(data, "stage")) && data.stage !== stage)
        throw new ComposeError(response.status, { code: "invalid_response" });
      if (expected) {
        if (requestId) expected.request_id = requestId;
        for (const [key, value] of Object.entries(expected)) {
          const matches = key === "capability" ? data.capability?.key === value.key && data.capability?.kind === value.kind : data[key] === value;
          if (!matches) throw new ComposeError(response.status, { code: "invalid_response" });
        }
        if (path.startsWith("/changes/") || (requestId && (/^\/(agents|workflows)(\/|$)/.test(path) || path.endsWith("/effects")))) {
          if (!validUuid(data.change_id)) throw new ComposeError(response.status, {code: "invalid_response"});
          return data;
        }
        if ((path.startsWith("/runs") || path.startsWith("/capabilities/")) && !validRelease(data, path.endsWith("/outputs")))
          throw new ComposeError(response.status, { code: "invalid_response" });
        if (path.startsWith("/runs") && !path.endsWith("/outputs")) {
          if (!validUuid(data.run_id) || !validUuid(data.request_id) || typeof data.status !== "string" || !data.status)
            throw new ComposeError(response.status, { code: "invalid_response" });
        } else if (path.startsWith("/operations/") || requestId) {
          if (!validUuid(data.operation_id) || !validUuid(data.request_id) || typeof data.state !== "string" || !data.state)
            throw new ComposeError(response.status, { code: "invalid_response" });
        }
      }
      return data;
    }

    const capability = (kind, key) => "/capabilities/" + segment(kind) + "/" + segment(key);
    const companyPath = company => "/data/market.company/" + uuid(company);
    const start = (company, body, requestId) => request(companyPath(company) + "/operations", { body, requestId: uuid(requestId), expected: { company: uuid(company), ...body } });
    const run = (id, suffix = "", options) => request("/runs/" + uuid(id) + suffix, { ...options, expected: { run_id: uuid(id) } });
    const operation = (id, timeout) => request("/operations/" + uuid(id), { timeout, expected: { operation_id: uuid(id) } });
    const recover = (path, id, timeout) => request(path + "/by-request/" + uuid(id), { timeout, expected: { request_id: uuid(id) } });
    const list = ({ kind, q = "", limit = 25, cursor, executable, recent } = {}) => request("/capabilities", { params: { kind, q, limit, cursor, executable, recent } });
    this.identity = {
      get: () => request("/identity"),
      permissions: async () => (await this.identity.get()).permissions,
      access: (kind, id) => request("/identity/access", { params: { kind, id } }),
    };
    this.capabilities = {
      list,
      search: (q, options) => list({ ...options, q }),
      eligibility: async (kind, key) => (await this.capabilities.describe(kind, key)).execution,
      validate: (kind, key, input, expectedRelease = null) => request(capability(kind, key) + "/validate", {
        body: { input, expected_release: expectedRelease },
        expected: { capability: { kind, key }, ...(expectedRelease === null ? {} : { release_hash: expectedRelease }) },
      }),
      async *iterate({ kind, q, limit, executable, recent } = {}) {
        let cursor;
        do {
          const page = await list({ kind, q, limit, cursor, executable, recent });
          yield* page.items;
          cursor = page.next_cursor;
        } while (cursor);
      },
      describe: (kind, key, { view } = {}) => request(capability(kind, key), { params: { view } }),
      resolve: (kind, key) => request(capability(kind, key) + "/release", { expected: { capability: { kind, key } } }),
    };
    const executable = kind => {
      const prepare = async (key, { input, requestId = randomUUID(), expectedRelease }) => {
        const request_id = uuid(requestId);
        const value = structuredClone(input);
        const identity = await this.identity.get();
        const release = await this.capabilities.validate(kind, key, value, expectedRelease);
        if (!validUuid(identity.grant_id) || !Array.isArray(release.components) || !release.components.length || identity.workspace_id !== release.workspace_id || identity.stage !== release.stage)
          throw new ComposeError(200, {code: "invalid_response"});
        return { request_id, grant_id: identity.grant_id, release,
          submission: { capability: release.capability, input: value, expected_release: release.release_hash } };
      };
      return { prepare, run: async (key, options) => {
        const { beforeStart, wait = true, timeoutMs = 300000 } = options;
        if (!Number.isFinite(timeoutMs) || timeoutMs <= 0) throw new RangeError("Expected a positive timeout.");
        const prepared = await prepare(key, options);
        if (beforeStart !== undefined) {
          const decision = await beforeStart(structuredClone(prepared));
          if (decision === false) throw new Error("Submission declined by beforeStart.");
          if (typeof decision?.next === "function") throw new TypeError("beforeStart must complete before submission.");
        }
        const { request_id, grant_id, release, submission } = prepared;
        try {
          let receipt = await this.runs.start(submission, request_id);
          const id = receipt.run_id;
          if (wait && ["running","queued"].includes(receipt.status)) receipt = await this.runs.wait(id, {timeoutMs});
          if (["workspace_id","stage","capability","version","release_hash","components"].some(k => !isDeepStrictEqual(release[k], receipt[k]))
            || id !== receipt.run_id || receipt.request_id !== request_id
            || !["queued","running","waiting","failed","cancelled","succeeded"].includes(receipt.status))
            throw new ComposeError(200, {code: "invalid_response"});
          let output = null;
          if (wait && receipt.status === "succeeded" && receipt.outputs) {
            const result = await this.runs.outputs(id);
            if (result.release_hash !== release.release_hash) throw new ComposeError(200, {code: "invalid_response"});
            output = result.output;
          }
          return { receipt, output, usage: receipt.usage, cost: receipt.cost };
        } catch (error) {
          error.recovery = {request_id, grant_id, stage: release.stage, release_hash: release.release_hash};
          throw error;
        }
      } };
    };
    this.modules = executable("module");
    const lifecycle = kind => {
      const root = "/" + kind + "s";
      const path = key => root + "/" + segment(key);
      const write = (key, suffix, body, requestId, method = "POST") =>
        request(path(key) + suffix, { method, body, requestId: uuid(requestId), expected: { kind, key } });
      const page = ({ offset = 0, limit = 25 } = {}) => ({ params: { offset, limit } });
      return {
        ...executable(kind),
        create: (body, requestId) => request(root, { method: "POST", body, requestId: uuid(requestId), expected: { kind } }),
        get: key => request(path(key), { expected: { kind, key } }),
        update: (key, body, requestId) => write(key, "", body, requestId, "PATCH"),
        test: (key, body, requestId) => write(key, "/test", body, requestId),
        setVisibility: (key, body, requestId) => write(key, "/visibility", body, requestId, "PATCH"),
        publish: (key, body, requestId) => write(key, "/publish", body, requestId),
        deployments: (key, options) => request(path(key) + "/deployments", page(options)),
        deploy: (key, body, requestId) => write(key, "/deployments", body, requestId),
        effects: (key, options) => request(capability(kind, key) + "/effects", page(options)),
        reviewEffects: (key, body, requestId) => request(capability(kind, key) + "/effects",
          { body, requestId: uuid(requestId), expected: { kind, key, release_hash: body.expected_release } }),
      };
    };
    this.agents = lifecycle("agent");
    this.workflows = lifecycle("workflow");
    this.changes = { recover: id => recover("/changes", id) };
    const draftTest = async (id, timeout) => {
      const data = await request("/draft-tests/" + uuid(id), { timeout });
      if (data.test?.test_id !== uuid(id) || !data.status) throw new ComposeError(200, { code: "invalid_response" });
      return data;
    };
    this.draftTests = { get: id => draftTest(id), wait: (id, options) => wait(t => draftTest(id, t), "status", options) };
    this.runs = {
      start: (submission, requestId) => request("/runs", { body: submission, requestId: uuid(requestId),
        expected: { capability: { ...submission.capability }, release_hash: submission.expected_release } }),
      recover: (requestId, opts) => opts?.timeoutMs === undefined ? recover("/runs", requestId)
        : wait(timeout => recover("/runs", requestId, timeout), "status", opts, true),
      get: id => run(id),
      wait: (id, options) => wait(timeout => run(id, "", { timeout }), "status", options),
      cancel: id => run(id, "/cancel", { method: "POST" }),
      outputs: id => run(id, "/outputs"),
    };
    this.usage = { get: async id => (await run(id)).usage };
    const read = (kind, id, view, params) => request("/data/" + segment(kind) + "/" + segment(id) + "/" + segment(view),
      { params, binary: binaryViews[kind + "/" + view] });
    this.files = {
      get: id => read("file", id, "content"),
      upload: async (filename, content) => {
        if (!(content instanceof Uint8Array)) throw new TypeError("Expected file bytes");
        const staged = await request("/files", { params: { filename }, body: content,
          expected: { filename: filename.trim(), bytes: content.byteLength, sha256: createHash("sha256").update(content).digest("hex") } });
        if (!/^a1_[0-9a-f]{64}$/.test(staged.source) || !staged.expires_at)
          throw new ComposeError(200, { code: "invalid_response" });
        return staged;
      },
    };
    this.data = {
      list: (kind, { q = "", limit = 25, offset = 0 } = {}) => request("/data/" + segment(kind), { params: { q, limit, offset } }),
      get: (kind, id) => request("/data/" + segment(kind) + "/" + segment(id), { expected: { kind, id } }),
      read,
      preparation: company => request(companyPath(company) + "/preparation"),
      research: (company, params) => request(companyPath(company) + "/research", { params }),
      collect: (company, requestId) => start(company, { action: "collect" }, requestId),
      extractFacts: (company, requestId) => start(company, { action: "extract_facts" }, requestId),
      startResearch: (company, requestId) => start(company, { action: "research" }, requestId),
      recover: requestId => recover("/operations", requestId),
      operation,
      wait: (id, options) => wait(timeout => operation(id, timeout), "state", options),
    };
  }

  static fromEnv({ stage } = {}) {
    return new Compose({ apiUrl: process.env.AXIOM_API_URL, apiKey: process.env.AXIOM_API_KEY, stage });
  }
}
