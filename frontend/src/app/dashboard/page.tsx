"use client";

import { useCallback, useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import Link from "next/link";
import {
  getActivity,
  getDashboard,
  getDemoReplayStatus,
  runBlockerMonitor,
  startDemoReplay,
  type ActivityEvent,
  type DemoReplayStatus,
} from "@/lib/api";

function formatDeadline(value?: string) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat(undefined, { dateStyle: "medium" }).format(date);
}

export default function DashboardPage() {
  const [data, setData] = useState<Awaited<ReturnType<typeof getDashboard>> | null>(null);
  const [events, setEvents] = useState<ActivityEvent[]>([]);
  const [error, setError] = useState("");
  const [scanning, setScanning] = useState(false);
  const [replaying, setReplaying] = useState(false);
  const [replayStep, setReplayStep] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [dash, act] = await Promise.all([getDashboard(), getActivity()]);
      setData(dash);
      setEvents(act.events);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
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

  async function pollReplay() {
    let status: DemoReplayStatus;
    do {
      await new Promise((r) => setTimeout(r, 1000));
      status = await getDemoReplayStatus();
      setReplayStep(status.step);
      await load();
    } while (status.running);
    setReplaying(false);
    setReplayStep(null);
    if (status.error) setError(status.error);
  }

  async function onPlayDemo() {
    setReplaying(true);
    setReplayStep("starting");
    setError("");
    try {
      await startDemoReplay();
      await pollReplay();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Demo replay failed.");
      setReplaying(false);
      setReplayStep(null);
    }
  }

  if (error) {
    return (
      <Card className="border-destructive-border bg-destructive" role="alert">
        <CardContent className="p-6 text-sm text-destructive-foreground">
          <p>{error}</p>
          <p className="mt-2 text-destructive-foreground/80">
            Is the agent service running? Set <code className="font-mono">NEXT_PUBLIC_API_URL</code> in{" "}
            <code className="font-mono">.env.local</code>.
          </p>
        </CardContent>
      </Card>
    );
  }

  if (!data) {
    return (
      <p className="text-muted-foreground" aria-live="polite">
        Loading dashboard…
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <h1 className="text-2xl font-bold text-balance">Mission Control</h1>
          <p className="text-muted-foreground">
            Live company memory — user-facing BOB · internal routing graph below
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button type="button" onClick={onPlayDemo} disabled={replaying || scanning}>
            {replaying ? `Playing Demo… (${replayStep})` : "Play Demo"}
          </Button>
          <Button type="button" variant="outline" onClick={onScan} disabled={scanning || replaying}>
            {scanning ? "Scanning…" : "Run Blocker Monitor"}
          </Button>
        </div>
      </header>

      {replaying && (
        <p className="text-sm text-muted-foreground" aria-live="polite">
          Demo replay in progress — watch the activity feed update…
        </p>
      )}

      <Card>
        <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2">
          <div>
            <CardTitle>Routing & architecture</CardTitle>
            <p className="text-xs text-muted-foreground">
              Explain the system or watch live message routing (optional observability)
            </p>
          </div>
          <Link
            href="/routing"
            className="rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-primary hover:bg-muted"
          >
            Open routing →
          </Link>
        </CardHeader>
        <CardContent className="pt-0 text-xs text-muted-foreground">
          Architecture diagram + session-scoped live graph. Does not affect Slack or web replies.
        </CardContent>
      </Card>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <CardHeader>
            <CardTitle>Open Blockers</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <ul className="space-y-2">
              {data.open_blockers.length === 0 && (
                <li className="text-sm text-muted-foreground">
                  No open blockers — submit demo updates first.
                </li>
              )}
              {data.open_blockers.map((b) => (
                <li
                  key={b.id}
                  className="rounded-lg border border-warning-border bg-warning px-3 py-2 text-sm text-warning-foreground"
                >
                  <strong className="break-words">{b.title}</strong> — {b.blocked_user} blocked by{" "}
                  {b.blocking_user || "—"} ({b.severity},{" "}
                  <span className="tabular-nums">{b.age_hours}h</span>)
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Activity Feed</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <ul
              className="max-h-64 space-y-2 overflow-y-auto overscroll-contain text-xs"
              aria-live="polite"
              aria-label="Recent activity"
            >
              {events.length === 0 && (
                <li className="text-muted-foreground">No activity yet.</li>
              )}
              {events.slice(0, 12).map((e, i) => (
                <li key={i} className="min-w-0 border-l-2 border-primary pl-2">
                  <span className="text-muted-foreground">{e.actor || e.type}</span> —{" "}
                  <span className="break-words">{e.message}</span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Team</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <ul className="space-y-2 text-sm">
              {data.people.map((p) => (
                <li key={p.id} className="flex min-w-0 items-start justify-between gap-2">
                  <span className="min-w-0">
                    {p.name} <span className="text-muted-foreground">({p.role})</span>
                  </span>
                  <span className="shrink-0">
                    {p.blocked ? (
                      <Badge variant="warning">Blocked</Badge>
                    ) : (
                      <span className="text-muted-foreground">{p.current_task || "—"}</span>
                    )}
                  </span>
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Projects</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <ul className="space-y-2 text-sm">
              {data.projects.map((p) => (
                <li key={p.id} className="break-words">
                  {p.name} — risk <strong>{p.risk_level}</strong>, deadline{" "}
                  {formatDeadline(p.deadline)}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      </div>

      {data.findings.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Worker Findings</CardTitle>
          </CardHeader>
          <CardContent className="pt-0">
            <ul className="space-y-2 text-sm">
              {data.findings.map((f) => (
                <li key={f.id} className="rounded-lg bg-muted p-3 break-words">
                  {f.summary} — {f.suggested_action}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
