import { createReadStream } from "node:fs";
import { buffer } from "node:stream/consumers";
import { basename } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

const MAX_FILE_BYTES = 50_000_000;

export class ComposeError extends Error {
  constructor(status, code, message) {
    super(`HTTP ${status} (${code}): ${message}`);
    this.name = "ComposeError";
    this.status = status;
    this.code = code;
  }
}

function segment(value) {
  if (!value || value === "." || value === "..") throw new Error("Expected a non-empty key or ID");
  return encodeURIComponent(value);
}

export class Compose {
  #base;
  #headers;

  constructor({ apiUrl, apiKey, grantId }) {
    const url = new URL(apiUrl);
    const local = ["localhost", "127.0.0.1", "[::1]"].includes(url.hostname);
    if (url.username || url.password || url.search || url.hash ||
        !(url.protocol === "https:" || local && url.protocol === "http:")) {
      throw new Error("Use an HTTPS API URL, or HTTP on loopback for local development");
    }
    if (!apiKey) throw new Error("An API key is required");
    this.#base = url.href.replace(/\/+$/, "");
    // grantId picks one of the key's grants (a workspace and stage). Leave it out when the key has one grant; a key
    // with several answers HTTP 400 grant_required until one is named.
    this.#headers = { Authorization: "Bearer " + apiKey, ...(grantId ? { "X-Axiom-Grant": grantId } : {}) };
  }

  static fromEnv() {
    const { AXIOM_API_URL, AXIOM_API_KEY, AXIOM_GRANT_ID } = process.env;
    if (!AXIOM_API_URL) throw new Error("Set AXIOM_API_URL to the Compose API URL");
    return new Compose({ apiUrl: AXIOM_API_URL, apiKey: AXIOM_API_KEY, grantId: AXIOM_GRANT_ID || undefined });
  }

  async #request(path, body, headers, timeoutMs = 30000) {
    const response = await fetch(this.#base + path, {
      method: body === undefined ? "GET" : "POST", headers: { ...this.#headers, ...headers },
      body, redirect: "manual", signal: AbortSignal.timeout(Math.max(1, Math.ceil(timeoutMs))),
    });
    if (!response.ok) {
      const error = await response.json().catch(() => null);
      throw new ComposeError(response.status, error?.detail?.code ?? "http_error",
        error?.detail?.message ?? response.statusText);
    }
    return response.json();
  }

  async upload(filename) {
    // end is inclusive, so one extra byte distinguishes an exact-limit file from a larger one.
    const content = await buffer(createReadStream(filename, { end: MAX_FILE_BYTES }));
    if (content.length > MAX_FILE_BYTES) throw new RangeError("A file is at most 50 MB (50,000,000 bytes).");
    const result = await this.#request("/files?" + new URLSearchParams({ filename: basename(filename) }),
      content, { "Content-Type": "application/octet-stream" });
    return result.source;
  }

  async #start(collection, key, inputs, requestId) {
    if (!requestId || requestId.length > 200) throw new Error("Provide an idempotency key of 1 to 200 characters");
    const body = JSON.stringify({ input: inputs }, (field, value) => {
      if ((typeof value === "number" && !Number.isFinite(value)) ||
          ["undefined", "function", "symbol"].includes(typeof value)) {
        throw new TypeError(`Input field "${field}" must contain a JSON value`);
      }
      return value;
    });
    return this.#request(`/${collection}/${segment(key)}/runs`, body,
      { "Content-Type": "application/json", "Idempotency-Key": requestId });
  }

  startAgent(key, inputs, idempotencyKey) { return this.#start("agents", key, inputs, idempotencyKey); }
  startWorkflow(key, inputs, idempotencyKey) { return this.#start("workflows", key, inputs, idempotencyKey); }
  getRun(runId) { return this.#request("/runs/" + segment(runId)); }
  findRun(idempotencyKey) {
    if (!idempotencyKey) throw new Error("Expected a non-empty idempotency key");
    // A query parameter, not a path segment, so keys such as "invoice/123" or "." can be recovered too.
    return this.#request("/runs/by-idempotency-key?" + new URLSearchParams({ key: idempotencyKey }));
  }

  async wait(runId, { timeoutMs = 300000 } = {}) {
    const path = "/runs/" + segment(runId);
    const deadline = performance.now() + timeoutMs;
    while (performance.now() < deadline) {
      const run = await this.#request(path, undefined, undefined, Math.min(30000, deadline - performance.now()));
      if (["SUCCEEDED", "FAILED", "CANCELLED"].includes(run.status)) return run;
      await sleep(Math.max(0, Math.min(1000, deadline - performance.now())));
    }
    throw new Error("Run still pending: " + runId);
  }
}
