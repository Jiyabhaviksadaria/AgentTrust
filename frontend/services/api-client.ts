const API_BASE = "http://localhost:8000/api/v1";

export async function fetchAgents() {
  const res = await fetch(`${API_BASE}/agents/`);
  if (!res.ok) throw new Error("Failed to fetch agents");
  return res.json();
}

export async function createAgent(data: any) {
  const res = await fetch(`${API_BASE}/agents/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
  if (!res.ok) throw new Error("Failed to create agent");
  return res.json();
}

export async function startEvaluation(agentId: string, metrics?: string[]) {
  const res = await fetch(`${API_BASE}/evaluations/`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ agent_id: agentId, metrics }),
  });
  if (!res.ok) throw new Error("Failed to start evaluation");
  return res.json();
}

export async function fetchEvaluations(agentId?: string) {
  const url = agentId ? `${API_BASE}/evaluations/?agent_id=${agentId}` : `${API_BASE}/evaluations/`;
  const res = await fetch(url);
  if (!res.ok) throw new Error("Failed to fetch evaluations");
  return res.json();
}

export async function downloadReport(evalId: string, format: string = "json") {
  const res = await fetch(`${API_BASE}/reports/${evalId}?format=${format}`);
  if (!res.ok) throw new Error("Failed to download report");
  return res.json();
}
