import { readFile } from "node:fs/promises";
import { basename } from "node:path";
import { setTimeout as sleep } from "node:timers/promises";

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
    if (!apiKey || !grantId) throw new Error("API key and grant ID are required");
    this.#base = url.href.replace(/\/+$/, "");
    this.#headers = { Authorization: "Bearer " + apiKey, "X-Axiom-Grant": grantId };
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
    const result = await this.#request("/files?" + new URLSearchParams({ filename: basename(filename) }),
      await readFile(filename), { "Content-Type": "application/octet-stream" });
    return result.source;
  }

  #start(collection, key, inputs, requestId) {
    if (!requestId || requestId.length > 200) throw new Error("Provide an idempotency key of 1 to 200 characters");
    return this.#request(`/${collection}/${segment(key)}/runs`, JSON.stringify({ input: inputs }),
      { "Content-Type": "application/json", "Idempotency-Key": requestId });
  }

  startAgent(key, inputs, idempotencyKey) { return this.#start("agents", key, inputs, idempotencyKey); }
  startWorkflow(key, inputs, idempotencyKey) { return this.#start("workflows", key, inputs, idempotencyKey); }
  getRun(runId) { return this.#request("/runs/" + segment(runId)); }
  findRun(idempotencyKey) { return this.#request("/runs/by-idempotency-key/" + segment(idempotencyKey)); }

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
