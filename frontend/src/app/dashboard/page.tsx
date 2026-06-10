"use client";

import { useCallback, useEffect, useState } from "react";
import { getActivity, getDashboard, runBlockerMonitor } from "@/lib/api";

export default function DashboardPage() {
  const [data, setData] = useState<Awaited<ReturnType<typeof getDashboard>> | null>(null);
  const [events, setEvents] = useState<{ message: string; actor?: string; type: string }[]>([]);
  const [error, setError] = useState("");
  const [scanning, setScanning] = useState(false);

  const load = useCallback(async () => {
    try {
      const [dash, act] = await Promise.all([getDashboard(), getActivity()]);
      setData(dash);
      setEvents(act.events);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load");
    }
  }, []);

  useEffect(() => {
    load();
    const id = setInterval(load, 1500);
    return () => clearInterval(id);
  }, [load]);

  async function onScan() {
    setScanning(true);
    try {
      await runBlockerMonitor();
      await load();
    } finally {
      setScanning(false);
    }
  }

  if (error) {
    return (
      <div className="rounded-xl border border-red-200 bg-red-50 p-6 text-sm text-red-700">
        {error}
        <p className="mt-2 text-slate-600">Is the agent service running? Set NEXT_PUBLIC_API_URL in .env.local</p>
      </div>
    );
  }

  if (!data) return <p className="text-slate-500">Loading dashboard…</p>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Mission Control</h1>
          <p className="text-slate-600">Live company memory — Agent Pod · Company Brain · Worker Agents</p>
        </div>
        <button
          onClick={onScan}
          disabled={scanning}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm hover:bg-white disabled:opacity-50"
        >
          {scanning ? "Scanning…" : "Run Blocker Monitor"}
        </button>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <section className="rounded-xl border bg-white p-4 lg:col-span-2">
          <h2 className="font-semibold">Open blockers</h2>
          <ul className="mt-3 space-y-2">
            {data.open_blockers.length === 0 && (
              <li className="text-sm text-slate-500">No open blockers — submit demo updates first.</li>
            )}
            {data.open_blockers.map((b) => (
              <li key={b.id} className="rounded-lg bg-amber-50 px-3 py-2 text-sm">
                <strong>{b.title}</strong> — {b.blocked_user} blocked by {b.blocking_user || "—"} (
                {b.severity}, {b.age_hours}h)
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold">Activity feed</h2>
          <ul className="mt-3 max-h-64 space-y-2 overflow-y-auto text-xs">
            {events.slice(0, 12).map((e, i) => (
              <li key={i} className="border-l-2 border-indigo-300 pl-2">
                <span className="text-slate-400">{e.actor || e.type}</span> — {e.message}
              </li>
            ))}
          </ul>
        </section>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <section className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold">Team</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {data.people.map((p) => (
              <li key={p.id} className="flex justify-between">
                <span>
                  {p.name} <span className="text-slate-500">({p.role})</span>
                </span>
                <span>{p.blocked ? "🔴 blocked" : p.current_task || "—"}</span>
              </li>
            ))}
          </ul>
        </section>

        <section className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold">Projects</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {data.projects.map((p) => (
              <li key={p.id}>
                {p.name} — risk <strong>{p.risk_level}</strong>, deadline {p.deadline}
              </li>
            ))}
          </ul>
        </section>
      </div>

      {data.findings.length > 0 && (
        <section className="rounded-xl border bg-white p-4">
          <h2 className="font-semibold">Worker findings</h2>
          <ul className="mt-3 space-y-2 text-sm">
            {data.findings.map((f) => (
              <li key={f.id} className="rounded bg-slate-50 p-2">
                {f.summary} — {f.suggested_action}
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}
