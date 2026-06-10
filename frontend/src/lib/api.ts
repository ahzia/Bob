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

export async function getActivity() {
  return request<{ events: { id: string; type: string; message: string; actor?: string; created_at?: string }[] }>(
    "/api/activity"
  );
}

export async function runBlockerMonitor() {
  return request<{ findings: unknown[]; stored: number }>("/api/workers/blocker-monitor/run", {
    method: "POST",
    body: JSON.stringify({ scope: { since_hours: 48 } }),
  });
}
