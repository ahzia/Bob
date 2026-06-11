"use client";

import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/cn";
import type { RoutingStep } from "@/lib/api";

const PHASE_STYLES: Record<string, string> = {
  inbound: "bg-primary/10 text-primary",
  agent: "bg-accent text-accent-foreground",
  tool: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-300",
  brain: "bg-amber-500/10 text-amber-700 dark:text-amber-300",
  mcp: "bg-sky-500/10 text-sky-700 dark:text-sky-300",
  memory: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  polish: "bg-violet-500/10 text-violet-700 dark:text-violet-300",
  outbound: "bg-primary/10 text-primary",
  error: "bg-destructive text-destructive-foreground",
};

function transportBadge(step: RoutingStep) {
  const resp = step.response as Record<string, unknown> | undefined;
  const transport = resp?.transport as string | undefined;
  if (!transport) return null;
  const isMcp = transport === "mcp";
  return (
    <span
      className={
        isMcp
          ? "rounded bg-sky-500/15 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-sky-700 dark:text-sky-300"
          : "rounded bg-emerald-500/15 px-1.5 py-0.5 text-[9px] font-semibold uppercase text-emerald-700 dark:text-emerald-300"
      }
    >
      {isMcp ? "MCP" : "Direct"}
    </span>
  );
}

function formatTime(iso: string) {
  try {
    return new Intl.DateTimeFormat(undefined, {
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
    }).format(new Date(iso));
  } catch {
    return iso;
  }
}

function JsonBlock({ label, data }: { label: string; data: unknown }) {
  if (data == null) return null;
  return (
    <div className="mt-2">
      <p className="mb-1 text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">
        {label}
      </p>
      <pre className="max-h-40 overflow-auto rounded-lg border border-border bg-muted/50 p-2 font-mono text-[11px] leading-relaxed text-foreground">
        {typeof data === "string" ? data : JSON.stringify(data, null, 2)}
      </pre>
    </div>
  );
}

function StepRow({
  step,
  isLatest,
  isNew,
}: {
  step: RoutingStep;
  isLatest: boolean;
  isNew: boolean;
}) {
  const [open, setOpen] = useState(isLatest && step.status === "active");
  const hasLogs = step.request != null || step.response != null;

  useEffect(() => {
    if (isLatest && step.status === "active") setOpen(true);
  }, [isLatest, step.status]);

  return (
    <li
      className={cn(
        isNew && "routing-step-enter",
        "relative pl-8",
        step.status === "active" && "routing-step-active"
      )}
    >
      <span
        className={cn(
          "absolute left-0 top-1 flex h-5 w-5 items-center justify-center rounded-full border-2 border-background text-[9px] font-bold",
          step.status === "done" && "bg-primary text-primary-foreground",
          step.status === "active" && "bg-primary text-primary-foreground routing-pulse-dot",
          step.status === "error" && "bg-destructive-foreground text-destructive"
        )}
        aria-hidden
      >
        {step.status === "done" ? "✓" : step.status === "error" ? "!" : "•"}
      </span>

      <div
        className={cn(
          "rounded-lg border border-border bg-card p-3 transition-shadow",
          step.status === "active" && "border-primary/40 shadow-sm shadow-primary/10",
          isLatest && step.status === "active" && "routing-glow"
        )}
      >
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={cn(
                  "rounded px-1.5 py-0.5 text-[10px] font-medium uppercase",
                  PHASE_STYLES[step.phase] ?? "bg-muted text-muted-foreground"
                )}
              >
                {step.phase}
              </span>
              {transportBadge(step)}
              <span className="text-[10px] tabular-nums text-muted-foreground">
                {formatTime(step.at)}
              </span>
            </div>
            <p className="mt-1 text-sm font-medium text-foreground">{step.title}</p>
            {step.detail && (
              <p className="mt-0.5 text-xs text-muted-foreground">{step.detail}</p>
            )}
          </div>
          {hasLogs && (
            <button
              type="button"
              onClick={() => setOpen((v) => !v)}
              className="focus-ring shrink-0 rounded-md px-2 py-1 text-[11px] font-medium text-primary hover:bg-primary/10"
            >
              {open ? "Hide logs" : "View logs"}
            </button>
          )}
        </div>

        {open && hasLogs && (
          <div className="routing-expand mt-2 border-t border-border pt-2">
            <JsonBlock label="Request" data={step.request} />
            <JsonBlock label="Response" data={step.response} />
          </div>
        )}
      </div>
    </li>
  );
}

export function RoutingTimeline({
  steps,
  animateNew = false,
}: {
  steps: RoutingStep[];
  animateNew?: boolean;
}) {
  const seenRef = useRef<Set<string>>(new Set());

  if (!steps.length) {
    return (
      <p className="py-4 text-center text-sm text-muted-foreground">
        Steps will appear here as routing progresses…
      </p>
    );
  }

  const latestId = steps[steps.length - 1]?.id;

  return (
    <ol className="relative space-y-4 border-l-2 border-primary/20 pl-4">
      {steps.map((step) => {
        const isNew = animateNew && !seenRef.current.has(step.id);
        if (animateNew) seenRef.current.add(step.id);
        return (
          <StepRow
            key={step.id}
            step={step}
            isLatest={step.id === latestId}
            isNew={isNew}
          />
        );
      })}
    </ol>
  );
}
