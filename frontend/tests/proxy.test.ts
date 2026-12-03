import { test, expect, vi, beforeEach, afterEach } from "vitest";
import {
  handleProxyRequest,
  ALLOWED_PREFIXES,
  ALLOWED_METHODS,
  getBackendUrl,
  getApiKey,
  isAllowedPath,
  SAFE_RESPONSE_HEADERS,
} from "../lib/proxy-handler";

/*
 * AgentTrust proxy tests.
 *
 * The proxy logic lives in frontend/lib/proxy-handler.ts (no next/server
 * dependency) so it can be unit-tested in plain Node/Vitest. The Next.js
 * route handler (app/api/proxy/[...path]/route.ts) is a thin wrapper around
 * handleProxyRequest and is covered indirectly by these tests.
 *
 * Security assertions covered here:
 *  - AGENTTRUST_API_KEY is injected as X-API-Key upstream.
 *  - A missing server key is never fabricated or echoed from the client.
 *  - Client-supplied Authorization / Cookie / X-API-Key headers are stripped.
 *  - Only allowed path prefixes and methods are forwarded.
 *  - Upstream errors (401/403/404/422/5xx) pass through unchanged.
 *  - Upstream outages map to 502 with no stack trace.
 *  - The API key never appears in the response sent to the browser.
 */

const REAL_FETCH = globalThis.fetch;
const ORIG_ENV = { ...process.env };

function setEnv(vars: Record<string, string | undefined | null>) {
  for (const [key, value] of Object.entries(vars)) {
    if (value === undefined || value === null) {
      delete process.env[key];
    } else {
      process.env[key] = value;
    }
  }
}

function restoreEnv() {
  for (const key of Object.keys(process.env)) {
    if (!(key in ORIG_ENV)) {
      delete process.env[key];
    }
  }
  for (const [key, value] of Object.entries(ORIG_ENV)) {
    process.env[key] = value;
  }
}

function headerOf(
  headers: Record<string, string> | undefined,
  name: string
): string | undefined {
  if (!headers) return undefined;
  for (const [key, value] of Object.entries(headers)) {
    if (key.toLowerCase() === name.toLowerCase()) return value;
  }
  return undefined;
}

function jsonResponse(
  status: number,
  body: unknown,
  extraHeaders: Record<string, string> = {}
): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "content-type": "application/json", ...extraHeaders },
  });
}

function textResponse(status: number, body: string): Response {
  return new Response(body, { status });
}

function toBuffer(str: string): ArrayBuffer {
  return new TextEncoder().encode(str).buffer;
}

beforeEach(() => {
  globalThis.fetch = REAL_FETCH;
  restoreEnv();
});

afterEach(() => {
  globalThis.fetch = REAL_FETCH;
  restoreEnv();
});

// ---------------------------------------------------------------------------
// Helpers: env / config
// ---------------------------------------------------------------------------

test("getApiKey returns AGENTTRUST_API_KEY when set", () => {
  setEnv({ AGENTTRUST_API_KEY: "prod-key-123" });
  expect(getApiKey()).toBe("prod-key-123");
});

test("getApiKey returns empty string when AGENTTRUST_API_KEY is unset", () => {
  setEnv({});
  expect(getApiKey()).toBe("");
});

test("getBackendUrl prefers BACKEND_URL", () => {
  setEnv({ BACKEND_URL: "http://backend:8000/api/v1" });
  expect(getBackendUrl()).toBe("http://backend:8000/api/v1");
});

test("getBackendUrl falls back to NEXT_PUBLIC_API_URL", () => {
  setEnv({ NEXT_PUBLIC_API_URL: "http://localhost:8000/api/v1" });
  expect(getBackendUrl()).toBe("http://localhost:8000/api/v1");
});

test("getBackendUrl defaults to localhost:8000/api/v1", () => {
  setEnv({});
  expect(getBackendUrl()).toBe("http://localhost:8000/api/v1");
});

// ---------------------------------------------------------------------------
// isAllowedPath / ALLOWED_PREFIXES / ALLOWED_METHODS
// ---------------------------------------------------------------------------

test("isAllowedPath accepts exact allowed prefixes", () => {
  expect(isAllowedPath("/agents")).toBe(true);
  expect(isAllowedPath("/evaluations")).toBe(true);
  expect(isAllowedPath("/benchmarks")).toBe(true);
  expect(isAllowedPath("/reports")).toBe(true);
});

test("isAllowedPath accepts nested routes under allowed prefixes", () => {
  expect(isAllowedPath("/agents/")).toBe(true);
  expect(isAllowedPath("/agents/agent-1")).toBe(true);
  expect(isAllowedPath("/agents/agent-1/capabilities")).toBe(true);
  expect(isAllowedPath("/evaluations/compare")).toBe(true);
  expect(isAllowedPath("/reports/eval-123")).toBe(true);
});

test("isAllowedPath preserves query strings", () => {
  expect(isAllowedPath("/evaluations/compare?agent_a_id=a&agent_b_id=b")).toBe(
    true
  );
  expect(isAllowedPath("/agents/?limit=10")).toBe(true);
});

test("isAllowedPath rejects disallowed paths", () => {
  expect(isAllowedPath("/users")).toBe(false);
  expect(isAllowedPath("/users/1")).toBe(false);
  expect(isAllowedPath("/admin")).toBe(false);
  expect(isAllowedPath("/agent")).toBe(false); // not a prefix of "/agents"
  expect(isAllowedPath("/agentss/1")).toBe(false);
  expect(isAllowedPath("/")).toBe(false);
  expect(isAllowedPath("")).toBe(false);
});

test("ALLOWED_PREFIXES contains the expected allowed prefixes", () => {
  expect(Array.from(ALLOWED_PREFIXES)).toEqual([
    "/agents",
    "/evaluations",
    "/benchmarks",
    "/reports",
    "/github",
    "/health",
  ]);
});

test("ALLOWED_METHODS contains only GET POST PUT PATCH DELETE", () => {
  expect(Array.from(ALLOWED_METHODS).sort()).toEqual(
    ["DELETE", "GET", "PATCH", "POST", "PUT"]
  );
});

// ---------------------------------------------------------------------------
// Authenticated proxy requests (key injected server-side)
// ---------------------------------------------------------------------------

test("forwards AGENTTRUST_API_KEY as X-API-Key to the upstream backend", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key", BACKEND_URL: "http://localhost:8000/api/v1" });
  const mockFn = vi.fn(async () => jsonResponse(200, { ok: true }));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest(
    "GET",
    "/agents/",
    "",
    new Headers(),
    null
  );

  expect(res.status).toBe(200);
  expect(mockFn).toHaveBeenCalledTimes(1);
  const [url, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  expect(url).toBe("http://localhost:8000/api/v1/agents/");
  expect(headerOf(init.headers as Record<string, string>, "X-API-Key")).toBe(
    "server-secret-key"
  );
  expect(headerOf(init.headers as Record<string, string>, "Accept")).toBe(
    "application/json"
  );
});

test("preserves query parameters on the upstream request", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { results: [] }));
  globalThis.fetch = mockFn;

  await handleProxyRequest(
    "GET",
    "/evaluations/compare",
    "?agent_a_id=a&agent_b_id=b",
    new Headers(),
    null
  );

  const [url] = mockFn.mock.calls[0] as unknown as [string];
  expect(url).toBe(
    "http://localhost:8000/api/v1/evaluations/compare?agent_a_id=a&agent_b_id=b"
  );
});

test("preserves request body and content type for POST", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const body = JSON.stringify({ name: "SecureBot", adapter_type: "demo" });
  const mockFn = vi.fn(async () => jsonResponse(200, { id: "agent_1" }));
  globalThis.fetch = mockFn;

  await handleProxyRequest(
    "POST",
    "/agents/",
    "",
    new Headers({ "content-type": "application/json" }),
    toBuffer(body)
  );

  const [, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  expect(init.method).toBe("POST");
  expect(headerOf(init.headers as Record<string, string>, "Content-Type")).toBe(
    "application/json"
  );
  expect(new TextDecoder().decode(init.body as ArrayBuffer)).toBe(body);
});

test("does not send a body for GET requests", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  await handleProxyRequest("GET", "/agents/", "", new Headers(), null);

  const [, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  expect(init.body).toBeUndefined();
});

// ---------------------------------------------------------------------------
// Missing server credentials
// ---------------------------------------------------------------------------

test("does not forward X-API-Key when AGENTTRUST_API_KEY is not configured", async () => {
  setEnv({});
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  await handleProxyRequest("GET", "/agents/", "", new Headers(), null);

  const [, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  expect(
    headerOf(init.headers as Record<string, string>, "X-API-Key")
  ).toBeUndefined();
});

// ---------------------------------------------------------------------------
// Client-supplied credentials are never forwarded upstream
// ---------------------------------------------------------------------------

test("strips client Authorization, Cookie and X-API-Key headers; injects only the server key", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  const clientHeaders = new Headers({
    authorization: "Bearer client-token-abc",
    cookie: "session=client-session-xyz",
    "x-api-key": "client-supplied-key",
    "content-type": "application/json",
  });

  await handleProxyRequest(
    "POST",
    "/agents/",
    "",
    clientHeaders,
    toBuffer("{}")
  );

  const [, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  const h = init.headers as Record<string, string>;
  expect(headerOf(h, "authorization")).toBeUndefined();
  expect(headerOf(h, "cookie")).toBeUndefined();
  expect(headerOf(h, "x-api-key")).toBe("server-secret-key");
  expect(headerOf(h, "x-api-key")).not.toBe("client-supplied-key");
});

// ---------------------------------------------------------------------------
// Rejected paths and methods
// ---------------------------------------------------------------------------

test("rejects disallowed paths with 403", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  for (const path of ["/users/", "/admin/agents", "/agent/1", "/", ""]) {
    const res = await handleProxyRequest("GET", path, "", new Headers(), null);
    expect(res.status).toBe(403);
    const body = await res.json();
    expect(body.error).toMatch(/not permitted/i);
  }

  // Upstream must never be called for disallowed paths.
  expect(mockFn).not.toHaveBeenCalled();
});

test("rejects disallowed methods with 405", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  for (const method of ["OPTIONS", "HEAD", "TRACE", "CONNECT"]) {
    const res = await handleProxyRequest(
      method,
      "/agents/",
      "",
      new Headers(),
      null
    );
    expect(res.status).toBe(405);
    const body = await res.json();
    expect(body.error).toMatch(/not allowed/i);
  }

  expect(mockFn).not.toHaveBeenCalled();
});

test("rejects a disallowed method before checking the path", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { list: [] }));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("OPTIONS", "/users/", "", new Headers(), null);
  expect(res.status).toBe(405);
  expect(mockFn).not.toHaveBeenCalled();
});

// ---------------------------------------------------------------------------
// Upstream errors pass through consistently
// ---------------------------------------------------------------------------

test("passes upstream 401 through to the browser", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => textResponse(401, "Invalid or missing API key."));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  expect(res.status).toBe(401);
  expect(await res.text()).toBe("Invalid or missing API key.");
});

test("passes upstream 403 through to the browser", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => textResponse(403, "Forbidden"));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  expect(res.status).toBe(403);
});

test("passes upstream 404 through to the browser", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => textResponse(404, "Agent not found"));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/nope", "", new Headers(), null);
  expect(res.status).toBe(404);
  expect(await res.text()).toBe("Agent not found");
});

test("passes upstream 422 through to the browser", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(422, { message: "unreachable", evaluation_id: "ev_1" }));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("POST", "/evaluations/", "", new Headers(), null);
  expect(res.status).toBe(422);
  const body = await res.json();
  expect(body.message).toBe("unreachable");
});

test("passes upstream 5xx through to the browser without a stack trace", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => textResponse(500, "internal error"));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  expect(res.status).toBe(500);
  expect(await res.text()).toBe("internal error");
});

test("uses redirect=follow so upstream 307/308 redirects are followed transparently", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => jsonResponse(200, { ok: true }));
  globalThis.fetch = mockFn;

  await handleProxyRequest("GET", "/agents/", "", new Headers(), null);

  const [, init] = mockFn.mock.calls[0] as unknown as [string, RequestInit];
  expect(init.redirect).toBe("follow");
});

test("location header is in SAFE_RESPONSE_HEADERS so redirect targets are forwarded", () => {
  expect(SAFE_RESPONSE_HEADERS.has("location")).toBe(true);
});

test("maps an unreachable upstream to 502 without leaking a stack trace", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () => {
    throw new TypeError("connect ECONNREFUSED localhost:8000");
  });
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  expect(res.status).toBe(502);
  const body = await res.json();
  expect(body.error).toMatch(/unavailable/i);
  const text = JSON.stringify(body);
  expect(text).not.toMatch(/ECONNREFUSED|stack|TypeError/i);
});

// ---------------------------------------------------------------------------
// API key never appears in browser-visible output
// ---------------------------------------------------------------------------

test("does not forward upstream response headers that contain the API key", async () => {
  setEnv({ AGENTTRUST_API_KEY: "super-secret-do-not-leak" });
  // Malicious/misconfigured upstream echoes the key in a response header.
  const mockFn = vi.fn(async () =>
    jsonResponse(200, { data: "x" }, { "x-api-key": "super-secret-do-not-leak" })
  );
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  const responseHeaders = Object.fromEntries(res.headers.entries());

  expect(responseHeaders["x-api-key"]).toBeUndefined();
  expect(responseHeaders["authorization"]).toBeUndefined();
  expect(headerOf(Object.fromEntries(res.headers.entries()) as Record<string, string>, "x-api-key")).toBeUndefined();

  const body = await res.text();
  expect(body).not.toContain("super-secret-do-not-leak");
});

test("response body does not echo the server API key", async () => {
  setEnv({ AGENTTRUST_API_KEY: "super-secret-do-not-leak" });
  const mockFn = vi.fn(async () => jsonResponse(200, { agents: [], note: "no key here" }));
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  const body = await res.text();

  expect(body).not.toContain("super-secret-do-not-leak");
  expect(JSON.parse(body).agents).toEqual([]);
});

// ---------------------------------------------------------------------------
// Safe response headers only
// ---------------------------------------------------------------------------

test("forwards only safe response headers to the browser", async () => {
  setEnv({ AGENTTRUST_API_KEY: "server-secret-key" });
  const mockFn = vi.fn(async () =>
    jsonResponse(200, { ok: true }, {
      "content-type": "application/json",
      "cache-control": "no-store",
      "x-request-id": "req-123",
      "set-cookie": "session=internal; Path=/",
      "x-internal-trace": "trace-456",
      "authorization": "Bearer upstream-internal",
    })
  );
  globalThis.fetch = mockFn;

  const res = await handleProxyRequest("GET", "/agents/", "", new Headers(), null);
  const headers = Object.fromEntries(res.headers.entries());

  expect(headers["content-type"]).toBe("application/json");
  expect(headers["cache-control"]).toBe("no-store");
  expect(headers["x-request-id"]).toBe("req-123");
  expect(headers["set-cookie"]).toBeUndefined();
  expect(headers["x-internal-trace"]).toBeUndefined();
  expect(headers["authorization"]).toBeUndefined();
});
