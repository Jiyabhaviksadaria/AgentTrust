/**
 * AgentTrust server-side proxy — Next.js App Router route handler.
 *
 * This file is a thin Next.js adapter.  All logic lives in
 * frontend/lib/proxy-handler.ts, which has no next/server dependency
 * and can be unit-tested in a plain Node environment.
 *
 * Security model
 * --------------
 * - Only an explicit allowlist of path prefixes is forwarded.
 * - Only GET, POST, PUT, PATCH, DELETE are forwarded.
 * - AGENTTRUST_API_KEY is injected server-side (never sent to browser).
 * - BACKEND_URL is a server-only env var (never NEXT_PUBLIC_*).
 * - Upstream errors return sanitised responses; no stack traces leaked.
 * - Only safe response headers are forwarded to the browser.
 * - Redirects are not followed.
 */

import { NextRequest, NextResponse } from "next/server";
import { handleProxyRequest } from "../../../../lib/proxy-handler";

// Allow the proxy function up to 30 seconds so upstream cold-starts on
// Render's free tier (which can take 20–50 s) have time to respond.
// The upstream fetch has its own 25 s AbortController timeout, so the
// function always returns before this limit is reached.
export const maxDuration = 30;

async function handleRequest(
  req: NextRequest,
  { params }: { params: { path: string[] } }
): Promise<NextResponse> {
  const method = req.method.toUpperCase();
  const pathSegment = "/" + (params.path ?? []).join("/");
  const search = req.nextUrl.search ?? "";

  let body: ArrayBuffer | null = null;
  if (method !== "GET" && method !== "HEAD") {
    try {
      body = await req.arrayBuffer();
    } catch {
      body = null;
    }
  }

  const result = await handleProxyRequest(
    method,
    pathSegment,
    search,
    req.headers,
    body
  );

  const responseHeaders = new Headers();
  result.headers.forEach((value, key) => {
    responseHeaders.set(key, value);
  });

  const responseBody = await result.text();
  return new NextResponse(responseBody, {
    status: result.status,
    headers: responseHeaders,
  });
}

export const GET = handleRequest;
export const POST = handleRequest;
export const PUT = handleRequest;
export const PATCH = handleRequest;
export const DELETE = handleRequest;
