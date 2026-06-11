"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { RoutingFlowViz } from "@/components/routing/RoutingFlowViz";
import { RoutingTimeline } from "@/components/routing/RoutingTimeline";
import { getRoutingTrace, getRoutingTraces, type RoutingTrace } from "@/lib/api";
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

type Props = {
  /** Pin to a specific trace (e.g. from pod chat response). */
  traceId?: string | null;
  compact?: boolean;
};

export function LiveRoutingPanel({ traceId, compact = false }: Props) {
  const [traces, setTraces] = useState<RoutingTrace[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(traceId ?? null);
  const [active, setActive] = useState<RoutingTrace | null>(null);
  const [error, setError] = useState("");
  const lastUpdated = useRef<string>("");

  const load = useCallback(async () => {
    try {
      const list = await getRoutingTraces(compact ? 8 : 15);
      setTraces(list.traces);
      setError("");

      const focusId = traceId ?? selectedId ?? list.traces[0]?.id;
      if (!focusId) {
        setActive(null);
        return;
      }

      const cached = list.traces.find((t) => t.id === focusId);
      if (cached && cached.updated_at !== lastUpdated.current) {
        lastUpdated.current = cached.updated_at;
        setActive(cached);
      } else if (!cached || cached.status === "running") {
        const detail = await getRoutingTrace(focusId);
        if (detail.trace.updated_at !== lastUpdated.current) {
          lastUpdated.current = detail.trace.updated_at;
          setActive(detail.trace);
        }
      }

      if (!selectedId && list.traces[0]) {
        setSelectedId(list.traces[0].id);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load routing traces.");
    }
  }, [compact, selectedId, traceId]);

  useEffect(() => {
    if (traceId) setSelectedId(traceId);
  }, [traceId]);

  useEffect(() => {
    load();
    const ms = active?.status === "running" ? 400 : 1200;
    const id = setInterval(load, ms);
    return () => clearInterval(id);
  }, [load, active?.status]);

  useEffect(() => {
    if (!selectedId) return;
    getRoutingTrace(selectedId)
      .then((r) => {
        lastUpdated.current = r.trace.updated_at;
        setActive(r.trace);
      })
      .catch(() => {});
  }, [selectedId]);

  return (
    <div className={cn("space-y-4", compact && "space-y-3")}>
      {error && (
        <p className="rounded-lg border border-destructive-border bg-destructive px-3 py-2 text-sm text-destructive-foreground">
          {error}
        </p>
      )}

      <div className={cn("grid gap-4", compact ? "grid-cols-1" : "lg:grid-cols-[220px_1fr]")}>
        {!compact && (
          <Card className="h-fit lg:sticky lg:top-20">
            <CardHeader className="pb-2">
              <CardTitle className="text-sm">Recent messages</CardTitle>
            </CardHeader>
            <CardContent className="space-y-1 p-2">
              {traces.length === 0 && (
                <p className="px-2 py-4 text-xs text-muted-foreground">No traces yet.</p>
              )}
              {traces.map((t) => (
                <button
                  key={t.id}
                  type="button"
                  onClick={() => setSelectedId(t.id)}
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
                    {channelLabel(t.channel)}
                  </p>
                </button>
              ))}
            </CardContent>
          </Card>
        )}

        <div className="space-y-4">
          {active ? (
            <>
              <Card>
                <CardHeader className="flex flex-row flex-wrap items-center justify-between gap-2 pb-2">
                  <div>
                    <CardTitle className="text-base">Live routing graph</CardTitle>
                    <p className="mt-1 text-xs text-muted-foreground">
                      {active.user_name} · {channelLabel(active.channel)} ·{" "}
                      <span className="text-foreground">&ldquo;{active.message}&rdquo;</span>
                    </p>
                  </div>
                  {statusBadge(active.status)}
                </CardHeader>
                <CardContent>
                  <RoutingFlowViz trace={active} graph={active.graph} />
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm">Step-by-step timeline</CardTitle>
                  <p className="text-xs text-muted-foreground">
                    Expand any step to see request/response payloads.
                  </p>
                </CardHeader>
                <CardContent>
                  <RoutingTimeline steps={active.steps} />
                </CardContent>
              </Card>

              {active.reply && active.status === "complete" && (
                <Card className="border-success-border bg-success/30">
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
            <Card>
              <CardContent className="py-12 text-center">
                <p className="text-sm text-muted-foreground">
                  Waiting for the first message…
                </p>
                <Link
                  href="/pod"
                  className="mt-4 inline-flex rounded-lg border border-border bg-card px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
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
