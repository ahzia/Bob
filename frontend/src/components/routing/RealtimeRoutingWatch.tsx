"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { RoutingFlowViz } from "@/components/routing/RoutingFlowViz";
import { RoutingTimeline } from "@/components/routing/RoutingTimeline";
import { usePageVisible } from "@/hooks/usePageVisible";
import {
  getRoutingConfig,
  getRoutingTrace,
  getRoutingTracesSince,
  type RoutingTrace,
} from "@/lib/api";
import { liveGraphFromTrace } from "@/lib/liveGraph";
import { connectRoutingStream } from "@/lib/routingStream";
import { cn } from "@/lib/cn";

const CHANNEL_LABELS: Record<string, string> = {
  web_pod: "Web",
  web_dashboard: "Web",
  slack_dm: "Slack DM",
  slack_mention: "Slack mention",
  slack_slash: "Slack /bob",
};

function channelLabel(channel: string) {
  return CHANNEL_LABELS[channel] ?? channel;
}

function statusBadge(status: RoutingTrace["status"]) {
  if (status === "running") return <Badge variant="warning">Running</Badge>;
  if (status === "error") {
    return (
      <Badge className="border-destructive-border bg-destructive text-destructive-foreground">
        Error
      </Badge>
    );
  }
  return <Badge variant="success">Complete</Badge>;
}

function mergeTrace(list: RoutingTrace[], incoming: RoutingTrace): RoutingTrace[] {
  const idx = list.findIndex((t) => t.id === incoming.id);
  if (idx === -1) return [incoming, ...list];
  const existing = list[idx];
  const merged =
    incoming.steps.length >= existing.steps.length ? incoming : existing;
  const next = [...list];
  next[idx] = merged;
  return next;
}

export function RealtimeRoutingWatch() {
  const pageVisible = usePageVisible();
  const watchSince = useRef(new Date().toISOString());
  const [enabled, setEnabled] = useState<boolean | null>(null);
  const [active, setActive] = useState<RoutingTrace | null>(null);
  const [sessionTraces, setSessionTraces] = useState<RoutingTrace[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [streamConnected, setStreamConnected] = useState(false);
  const selectedIdRef = useRef<string | null>(null);

  useEffect(() => {
    selectedIdRef.current = selectedId;
  }, [selectedId]);

  const applyTrace = useCallback((trace: RoutingTrace) => {
    setSessionTraces((prev) => mergeTrace(prev, trace));
    const sid = selectedIdRef.current;
    if (!sid) {
      selectedIdRef.current = trace.id;
      setSelectedId(trace.id);
      setActive(trace);
      return;
    }
    if (sid === trace.id) {
      setActive(trace);
    }
  }, []);

  useEffect(() => {
    getRoutingConfig()
      .then((c) => setEnabled(c.enabled))
      .catch(() => setEnabled(false));
  }, []);

  // SSE — push on every backend step
  useEffect(() => {
    if (!enabled || !pageVisible) return;

    setStreamConnected(true);
    const close = connectRoutingStream(
      watchSince.current,
      (trace) => {
        applyTrace(trace);
        setStreamConnected(true);
      },
      () => setStreamConnected(false)
    );

    return () => {
      close();
      setStreamConnected(false);
    };
  }, [enabled, pageVisible, applyTrace]);

  // Poll fallback (200ms while running, 800ms while listening)
  const poll = useCallback(async () => {
    if (!enabled) return;
    try {
      const list = await getRoutingTracesSince(watchSince.current, 20);
      if (list.traces.length === 0) return;

      setSessionTraces(list.traces);

      const focusId =
        selectedIdRef.current ??
        list.traces.find((t) => t.status === "running")?.id ??
        list.traces[0]?.id;

      if (!focusId) return;

      const detail = await getRoutingTrace(focusId).catch(() => null);
      const trace = detail?.trace ?? list.traces.find((t) => t.id === focusId);
      if (trace) applyTrace(trace);
    } catch {
      /* observability only */
    }
  }, [enabled, applyTrace]);

  useEffect(() => {
    if (!enabled || !pageVisible) return;
    poll();
    const ms = active?.status === "running" ? 200 : streamConnected ? 800 : 300;
    const id = setInterval(poll, ms);
    return () => clearInterval(id);
  }, [enabled, pageVisible, poll, active?.status, streamConnected]);

  const liveGraph = active ? liveGraphFromTrace(active) : null;

  if (enabled === null) {
    return (
      <Card>
        <CardContent className="py-12 text-center text-sm text-muted-foreground">
          Checking live routing…
        </CardContent>
      </Card>
    );
  }

  if (!enabled) {
    return (
      <Card className="border-dashed">
        <CardContent className="py-12 text-center">
          <p className="text-sm font-medium text-foreground">Live routing is disabled</p>
          <p className="mt-2 text-xs text-muted-foreground">
            Set <code className="font-mono">ROUTING_LIVE_ENABLED=true</code> in agent-service{" "}
            <code className="font-mono">.env</code> and restart the API.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/30 px-4 py-3">
        <div className="flex items-center gap-2">
          <span
            className={cn(
              "h-2 w-2 rounded-full",
              pageVisible ? "routing-live-dot bg-primary" : "bg-muted-foreground"
            )}
          />
          <span className="text-sm text-foreground">
            {pageVisible
              ? streamConnected
                ? "Live stream connected — steps appear as they happen"
                : "Listening (poll fallback)…"
              : "Paused (tab in background)"}
          </span>
        </div>
        <p className="text-[11px] tabular-nums text-muted-foreground">
          Watch started {new Date(watchSince.current).toLocaleTimeString()}
          {active?.status === "running" && active.steps.length > 0 && (
            <span className="ml-2 text-primary">· step {active.steps.length}</span>
          )}
        </p>
      </div>

      <div className="grid gap-4 lg:grid-cols-[200px_1fr]">
        <Card className="h-fit lg:sticky lg:top-20">
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">This session</CardTitle>
            <p className="text-[10px] text-muted-foreground">Messages since page load only</p>
          </CardHeader>
          <CardContent className="space-y-1 p-2">
            {sessionTraces.length === 0 && (
              <div className="px-2 py-6 text-center">
                <p className="text-xs text-muted-foreground">No messages yet.</p>
                <p className="mt-1 text-[10px] text-muted-foreground">
                  Send via Slack or{" "}
                  <Link href="/pod" className="text-primary hover:underline">
                    Talk to BOB
                  </Link>
                </p>
              </div>
            )}
            {sessionTraces.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => {
                  setSelectedId(t.id);
                  setActive(t);
                }}
                className={cn(
                  "focus-ring w-full rounded-lg px-2.5 py-2 text-left text-xs transition-colors",
                  selectedId === t.id
                    ? "bg-accent text-accent-foreground"
                    : "hover:bg-muted text-muted-foreground hover:text-foreground"
                )}
              >
                <div className="flex items-center justify-between gap-1">
                  <span className="font-medium text-foreground">{t.user_name}</span>
                  {t.status === "running" && (
                    <span className="routing-live-dot h-1.5 w-1.5 shrink-0 rounded-full bg-primary" />
                  )}
                </div>
                <p className="mt-0.5 truncate text-[11px]">{t.message}</p>
                <p className="mt-0.5 text-[10px] text-muted-foreground">
                  {channelLabel(t.channel)} · {t.steps.length} step{t.steps.length !== 1 ? "s" : ""}
                </p>
              </button>
            ))}
          </CardContent>
        </Card>

        <div className="space-y-4">
          {active ? (
            <>
              <Card className="routing-step-enter">
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                  <div>
                    <CardTitle className="text-base">Live routing</CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {active.user_name} · {channelLabel(active.channel)} ·{" "}
                      <span className="text-foreground">&ldquo;{active.message}&rdquo;</span>
                    </p>
                  </div>
                  {statusBadge(active.status)}
                </CardHeader>
                <CardContent>
                  <RoutingFlowViz trace={active} graph={liveGraph} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Steps</CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Each step appears as BOB processes the message
                  </p>
                </CardHeader>
                <CardContent>
                  <RoutingTimeline steps={active.steps} animateNew />
                </CardContent>
              </Card>

              {active.reply && active.status === "complete" && (
                <Card className="routing-step-enter border-success-border bg-success/30">
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm text-success-foreground">BOB reply</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <p className="text-sm leading-relaxed text-success-foreground">{active.reply}</p>
                  </CardContent>
                </Card>
              )}
            </>
          ) : (
            <Card className="border-dashed">
              <CardContent className="flex flex-col items-center py-16 text-center">
                <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-full border-2 border-dashed border-primary/40 bg-primary/5">
                  <span className="routing-live-dot h-3 w-3 rounded-full bg-primary" />
                </div>
                <p className="text-sm font-medium text-foreground">Waiting for a new message</p>
                <p className="mt-2 max-w-sm text-xs text-muted-foreground">
                  Open this tab, then send from Slack or web. You&apos;ll see each step live — message
                  received → personal agent → Company Brain → MongoDB → reply.
                </p>
                <Link
                  href="/pod"
                  className="mt-6 inline-flex rounded-lg border border-border bg-card px-4 py-2 text-xs font-medium hover:bg-muted"
                >
                  Talk to BOB
                </Link>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}
