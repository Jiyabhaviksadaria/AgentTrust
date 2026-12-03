/**
 * Core proxy logic extracted from the Next.js route handler.
 *
 * This module has NO dependency on next/server so it can be tested
 * in a plain Node/Vitest environment without an edge-runtime shim.
 *
 * The route handler (app/api/proxy/[...path]/route.ts) is a thin wrapper
 * that feeds a standard Request into handleProxyRequest and converts the
 * returned standard Response into a NextResponse.
 */

/** Path prefixes that are allowed to be forwarded. */
export const ALLOWED_PREFIXES = [
  "/agents",
  "/evaluations",
  "/benchmarks",
  "/reports",
  "/github",
  "/health",
] as const;

/** HTTP methods the proxy will forward. */
export const ALLOWED_METHODS = new Set(["GET", "POST", "PUT", "PATCH", "DELETE"]);

/**
 * Response headers from upstream that are safe to forward to the browser.
 * Credentials, Set-Cookie, and internal server headers are excluded.
 *
 * content-length is intentionally excluded: the body passes through two
 * string conversions (upstreamRes.text() → new Response(string) → result.text()
 * → new NextResponse(string)) which can change the byte count for non-ASCII
 * content.  Forwarding a stale content-length causes browsers to close the
 * connection before reading the full body (ERR_CONNECTION_CLOSED).  Next.js
 * sets the correct content-length on the outgoing NextResponse automatically.
 */
const SAFE_RESPONSE_HEADERS = new Set([
  "content-type",
  "cache-control",
  "retry-after",
  "x-request-id",
  "location",
]);

export { SAFE_RESPONSE_HEADERS };

export function getBackendUrl(): string {
  return (
    process.env.BACKEND_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    "http://localhost:8000/api/v1"
  );
}

export function getApiKey(): string {
  return process.env.AGENTTRUST_API_KEY ?? "";
}

export function isAllowedPath(proxyPath: string): boolean {
  return ALLOWED_PREFIXES.some(
    (prefix) =>
      proxyPath === prefix ||
      proxyPath.startsWith(prefix + "/") ||
      proxyPath.startsWith(prefix + "?")
  );
}

/**
 * Handle a proxy request.
 *
 * @param method   HTTP method string (already uppercased)
 * @param path     The path segment after /api/proxy, starting with "/"
 * @param search   The query string including "?", or ""
 * @param headers  Incoming request headers
 * @param body     Request body (null for GET/HEAD)
 * @returns A standard Response
 */
export async function handleProxyRequest(
  method: string,
  path: string,
  search: string,
  headers: Headers,
  body: ArrayBuffer | null
): Promise<Response> {
  if (!ALLOWED_METHODS.has(method)) {
    return Response.json({ error: "Method not allowed." }, { status: 405 });
  }

  if (!isAllowedPath(path)) {
    return Response.json(
      { error: "Path not permitted by proxy policy." },
      { status: 403 }
    );
  }

  const backendUrl = `${getBackendUrl().replace(/\/$/, "")}${path}${search}`;

  const upstreamHeaders: Record<string, string> = {
    Accept: "application/json",
  };
  const apiKey = getApiKey();
  if (apiKey) {
    upstreamHeaders["X-API-Key"] = apiKey;
  }
  const contentType = headers.get("content-type");
  if (contentType) {
    upstreamHeaders["Content-Type"] = contentType;
  }

  let upstreamRes: Response;
  try {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 25_000); // 25 s hard limit
    try {
      upstreamRes = await fetch(backendUrl, {
        method,
        headers: upstreamHeaders,
        body: body && body.byteLength > 0 ? body : undefined,
        redirect: "follow",
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timeoutId);
    }
  } catch (err) {
    const isTimeout = err instanceof Error && err.name === "AbortError";
    console.error(
      "[proxy] upstream fetch failed:",
      err instanceof Error ? err.message : String(err)
    );
    if (isTimeout) {
      return Response.json(
        { error: "Backend service timed out." },
        { status: 504 }
      );
    }
    return Response.json(
      { error: "Backend service is unavailable." },
      { status: 502 }
    );
  }

  const responseHeaders = new Headers();
  upstreamRes.headers.forEach((value, key) => {
    if (SAFE_RESPONSE_HEADERS.has(key.toLowerCase())) {
      responseHeaders.set(key, value);
    }
  });

  let responseBody: string | null = null;
  try {
    responseBody = await upstreamRes.text();
  } catch {
    responseBody = null;
  }

  return new Response(responseBody, {
    status: upstreamRes.status,
    headers: responseHeaders,
  });
}
