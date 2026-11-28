/**
 * AgentTrust API client.
 *
 * Authentication architecture
 * ---------------------------
 * The backend requires an X-API-Key header on all protected routes.
 * The key MUST NOT appear in browser-visible code, NEXT_PUBLIC_* variables,
 * rendered HTML, client-side JavaScript, or browser storage.
 *
 * All requests therefore go through the Next.js server-side proxy at
 * /api/proxy/<path>, which injects the AGENTTRUST_API_KEY server-side.
 *
 * - Browser components  → /api/proxy/<path>  (same origin, no key needed)
 * - Next.js proxy       → backend            (key injected server-side)
 * - Backend             → enforces X-API-Key on every protected route
 *
 * The NEXT_PUBLIC_API_URL variable is intentionally NOT used here for the
 * browser-side base — the proxy path is always the same origin.
 *
 * Server-only env vars consumed by the proxy (never NEXT_PUBLIC_*):
 *   AGENTTRUST_API_KEY  — forwarded as X-API-Key to the backend
 *   BACKEND_URL         — upstream base URL (defaults to localhost:8000/api/v1)
 */

/** Base URL used by browser-side code: always the same-origin proxy. */
const PROXY_BASE = "/api/proxy";

/**
 * Generic fetch wrapper.
 *
 * Browser requests go to PROXY_BASE (same-origin, no key in request).
 * The proxy handler on the Next.js server injects the key before calling
 * the backend.
 *
 * HTTP 401 / 403 are surfaced as typed errors so UI can handle them.
 */
async function apiFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const url = `${PROXY_BASE}${path}`;
  const res = await fetch(url, init);

  if (res.status === 401) {
    throw new Error("Unauthorized: the server API key is not configured correctly.");
  }
  if (res.status === 403) {
    throw new Error("Forbidden: access to this resource is not permitted.");
  }
  return res;
}

// ---------------------------------------------------------------------------
// Agents
// ---------------------------------------------------------------------------

export async function fetchAgents() {
  const res = await apiFetch("/agents/");
  if (!res.ok) throw new Error("Failed to fetch agents");
  return res.json();
}

export async function createAgent(data: unknown) {
  const res = await apiFetch("/agents/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create agent");
  return res.json();
}

export async function fetchAgentCapabilities(agentId: string) {
  const res = await apiFetch(`/agents/${agentId}/capabilities`);
  if (!res.ok) throw new Error("Failed to fetch agent capabilities");
  return res.json();
}

export async function scanAgentCapabilities(agentId: string) {
  const res = await apiFetch(`/agents/${agentId}/capabilities/scan`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to scan agent capabilities");
  return res.json();
}

export async function declareAgentCapability(
  agentId: string,
  capabilityType: string,
  detected: boolean
) {
  const res = await apiFetch(`/agents/${agentId}/capabilities`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ capability_type: capabilityType, detected }),
  });
  if (!res.ok) throw new Error("Failed to update capability");
  return res.json();
}

export async function fetchAgentThreatModel(agentId: string) {
  const res = await apiFetch(`/agents/${agentId}/threat-model`);
  if (!res.ok) throw new Error("Failed to fetch agent threat model");
  return res.json();
}

export async function generateAgentThreatModel(agentId: string) {
  const res = await apiFetch(`/agents/${agentId}/threat-model/generate`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to generate agent threat model");
  return res.json();
}

// ---------------------------------------------------------------------------
// Evaluations
// ---------------------------------------------------------------------------

export async function startEvaluation(
  agentId: string,
  metrics?: string[],
  executionMode: "REAL" | "DEMO" = "REAL"
) {
  const res = await apiFetch("/evaluations/", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      agent_id: agentId,
      metrics,
      execution_mode: executionMode,
    }),
  });
  if (!res.ok) {
    let detail = "Failed to start evaluation";
    try {
      const errBody = await res.json();
      if (typeof errBody?.detail === "string") {
        detail = errBody.detail;
      } else if (errBody?.detail?.message) {
        detail = errBody.detail.message;
      }
    } catch {
      // ignore non-JSON error bodies
    }
    throw new Error(detail);
  }
  return res.json();
}

export async function fetchEvaluations(agentId?: string, executionMode?: "REAL" | "DEMO") {
  const params = new URLSearchParams();
  if (agentId) params.set("agent_id", agentId);
  if (executionMode) params.set("execution_mode", executionMode);
  const qs = params.toString();
  const path = qs ? `/evaluations/?${qs}` : "/evaluations/";
  const res = await apiFetch(path);
  if (!res.ok) throw new Error("Failed to fetch evaluations");
  return res.json();
}

export async function compareAgents(agentAId: string, agentBId: string) {
  const res = await apiFetch(
    `/evaluations/compare?agent_a_id=${agentAId}&agent_b_id=${agentBId}`
  );
  if (!res.ok) throw new Error("Failed to compare agents");
  return res.json();
}

// ---------------------------------------------------------------------------
// Reports
// ---------------------------------------------------------------------------

export async function downloadReport(evalId: string, format = "json") {
  const res = await apiFetch(`/reports/${evalId}?format=${format}`);
  if (!res.ok) throw new Error("Failed to download report");
  return res.json();
}
