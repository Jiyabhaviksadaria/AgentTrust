/**
 * AgentTrust GitHub service.
 *
 * All requests go through the same-origin Next.js proxy at /api/proxy
 * so the AGENTTRUST_API_KEY is injected server-side and never exposed
 * to the browser.
 */

const PROXY_BASE = "/api/proxy";

async function githubFetch(path: string, init: RequestInit = {}): Promise<Response> {
  const url = `${PROXY_BASE}${path}`;
  const res = await fetch(url, init);
  return res;
}

/** Initiate a GitHub repository connection. */
export async function githubConnect(repoUrl: string): Promise<GithubConnectResult> {
  const res = await githubFetch(
    `/github/connect?repo_url=${encodeURIComponent(repoUrl)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    let detail = "Failed to connect repository";
    try {
      const body = await res.json();
      detail = body?.detail || detail;
    } catch { /* non-JSON */ }
    throw new Error(detail);
  }
  return res.json();
}

/** Analyze an already-connected repository by connection_id. */
export async function githubAnalyze(
  connectionId: string,
  branch = "main"
): Promise<GithubAnalyzeResult> {
  const res = await githubFetch(
    `/github/analyze/${encodeURIComponent(connectionId)}?branch=${encodeURIComponent(branch)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    let detail = "Failed to analyze repository";
    try {
      const body = await res.json();
      detail = body?.detail || detail;
    } catch { /* non-JSON */ }
    throw new Error(detail);
  }
  return res.json();
}

/** Analyze a public GitHub repository directly by owner/repo name. */
export async function githubAnalyzePublic(
  repoName: string,
  branch = "main"
): Promise<GithubAnalyzeResult> {
  const res = await githubFetch(
    `/github/analyze/public/${encodeURIComponent(repoName)}?branch=${encodeURIComponent(branch)}`,
    { method: "POST" }
  );
  if (!res.ok) {
    let detail = "Failed to analyze public repository";
    try {
      const body = await res.json();
      detail = body?.detail || detail;
    } catch { /* non-JSON */ }
    throw new Error(detail);
  }
  return res.json();
}

/** Poll status of a connection. */
export async function githubStatus(connectionId: string): Promise<GithubStatusResult> {
  const res = await githubFetch(
    `/github/status/${encodeURIComponent(connectionId)}`
  );
  if (!res.ok) throw new Error("Failed to fetch connection status");
  return res.json();
}

/** Disconnect a repository. */
export async function githubDisconnect(connectionId: string): Promise<void> {
  await githubFetch(
    `/github/disconnect/${encodeURIComponent(connectionId)}`,
    { method: "POST" }
  );
}

// ---------------------------------------------------------------------------
// Types
// ---------------------------------------------------------------------------

export interface GithubConnectResult {
  status: string;
  connection_id: string;
  is_private?: boolean;
  requires_auth?: boolean;
  message?: string;
}

export interface GithubAnalysisDetail {
  framework?: string | null;
  entry_point?: string | null;
  language?: string | null;
  agent_name?: string | null;
  agent_description?: string | null;
  dependencies?: Record<string, string>;
  execution_command?: string | null;
  environment_variables?: Record<string, string>;
  is_runnable?: boolean;
  confidence?: number;
  error?: string | null;
}

export interface GithubAnalyzeResult {
  status: string;
  analysis?: GithubAnalysisDetail;
  connection_id?: string;
  error?: string;
}

export interface GithubStatusResult {
  connection_id: string;
  repository_url: string;
  is_private: boolean;
  connection_status: string;
  analysis_status: string;
  framework_detected?: string | null;
  entry_point?: string | null;
  language?: string | null;
  agent_name?: string | null;
  is_runnable?: boolean;
  confidence_score?: number;
  last_analyzed?: string | null;
}
