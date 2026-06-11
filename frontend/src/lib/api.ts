const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8080";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      ...(init?.headers || {}),
    },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(text || res.statusText);
  }
  return res.json() as Promise<T>;
}

export type User = {
  id: string;
  name: string;
  role: string;
  persona: string;
};

export type Extraction = {
  summary: string;
  tasks: { title: string; status: string; project?: string }[];
  blockers: { title: string; blocking_person?: string; severity: string }[];
  dependencies: { on_person: string; reason: string }[];
  risks: string[];
};

export async function getUsers() {
  return request<{ users: User[] }>("/api/users");
}

export async function submitUpdate(userId: string, text: string) {
  return request<{
    update_id: string;
    extraction: Extraction;
    stored: Record<string, number>;
  }>("/api/updates", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, text, channel: "web" }),
  });
}

export async function askBrain(userId: string, question: string) {
  return request<{
    answer: string;
    reasoning: string;
    suggested_actions: { kind: string; target_user?: string; label: string; blocker_id?: string }[];
    sources: { type: string; id: string }[];
  }>("/api/ask", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, question }),
  });
}

export async function draftFollowUp(blockerId: string, requestedBy: string) {
  return request<{ draft: string }>("/api/actions/follow-up", {
    method: "POST",
    body: JSON.stringify({ blocker_id: blockerId, requested_by: requestedBy }),
  });
}

export async function getDashboard() {
  return request<{
    projects: { id: string; name: string; status: string; risk_level: string; deadline?: string }[];
    open_blockers: {
      id: string;
      title: string;
      blocked_user: string;
      blocking_user: string;
      severity: string;
      age_hours: number;
    }[];
    latest_updates: { id: string; user: string; summary: string; date: string }[];
    people: { id: string; name: string; role: string; current_task?: string; blocked: boolean }[];
    findings: { id: string; summary: string; risk: string; suggested_action: string }[];
  }>("/api/dashboard");
}

export type ActivityEvent = {
  id?: string;
  type: string;
  message: string;
  actor?: string;
  created_at?: string;
  metadata?: { routing_graph?: RoutingGraphData; channel?: string };
};

export async function getActivity() {
  return request<{ events: ActivityEvent[] }>("/api/activity");
}

export async function runBlockerMonitor() {
  return request<{ findings: unknown[]; stored: number }>("/api/workers/blocker-monitor/run", {
    method: "POST",
    body: JSON.stringify({ scope: { since_hours: 48 } }),
  });
}

export type DemoReplayStatus = {
  running: boolean;
  step: string;
  error: string | null;
  completed: boolean;
};

export async function startDemoReplay() {
  return request<{ status: string; step: string }>("/api/demo/replay", { method: "POST" });
}

export async function getDemoReplayStatus() {
  return request<DemoReplayStatus>("/api/demo/replay/status");
}

export type MemoryAccessSummary = {
  mcp_reads?: number;
  mcp_writes?: number;
  direct_reads?: number;
  direct_writes?: number;
  used_mcp?: boolean;
  used_direct?: boolean;
};

export type RoutingGraphData = {
  nodes: { id: string; label: string; type: string }[];
  edges: { from: string; to: string; label: string; active?: boolean }[];
  steps?: string[];
  channel?: string;
  intent?: string;
  memory_access?: MemoryAccessSummary;
};

export type RoutingStep = {
  id: string;
  at: string;
  phase: string;
  node: string;
  title: string;
  detail?: string;
  status: "done" | "active" | "error";
  request?: unknown;
  response?: unknown;
};

export type RoutingTrace = {
  id: string;
  status: "running" | "complete" | "error";
  user_id: string;
  user_name: string;
  channel: string;
  message: string;
  reply?: string | null;
  started_at: string;
  updated_at: string;
  active_node: string;
  active_step_id?: string | null;
  steps: RoutingStep[];
  graph?: RoutingGraphData | null;
};

export async function getRoutingConfig() {
  return request<{ enabled: boolean }>("/api/routing/config");
}

export async function getRoutingTraces(limit = 15, since?: string) {
  const params = new URLSearchParams({ limit: String(limit) });
  if (since) params.set("since", since);
  return request<{ enabled?: boolean; traces: RoutingTrace[] }>(
    `/api/routing/traces?${params}`
  );
}

export async function getRoutingTracesSince(since: string, limit = 20) {
  return getRoutingTraces(limit, since);
}

export async function getRoutingTrace(traceId: string) {
  return request<{ trace: RoutingTrace }>(`/api/routing/traces/${encodeURIComponent(traceId)}`);
}

export type AgentInfo = {
  id: string;
  name: string;
  type: string;
  framework?: string;
  model?: string;
  user_id?: string;
  role?: string;
  tools?: string[];
  description?: string;
};

export async function getAgents() {
  return request<{ framework: string; agents: AgentInfo[] }>("/api/agents");
}

export type PodMessageMetadata = {
  intent?: "update" | "question" | "chat";
  routed_to?: string;
  trace_id?: string;
  trace?: string[];
  routing_graph?: RoutingGraphData;
  extraction?: Extraction;
  brain_answer?: {
    answer: string;
    reasoning: string;
    suggested_actions: { label: string; target_user?: string; blocker_id?: string }[];
    sources: { type: string; id: string }[];
  };
};

export type PodMessage = {
  id: string;
  role: "user" | "pod";
  content: string;
  created_at?: string;
  metadata?: PodMessageMetadata;
};

export async function getPodMessages(userId: string) {
  return request<{ messages: PodMessage[] }>(
    `/api/pod/messages?user_id=${encodeURIComponent(userId)}`
  );
}

export async function sendPodMessage(userId: string, message: string) {
  return request<{
    message_id: string;
    role: "pod";
    content: string;
    metadata: PodMessageMetadata;
  }>("/api/pod/chat", {
    method: "POST",
    body: JSON.stringify({ user_id: userId, message }),
  });
}
