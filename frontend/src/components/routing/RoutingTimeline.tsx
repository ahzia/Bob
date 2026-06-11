"use client";

import { useState } from "react";
import { cn } from "@/lib/cn";
import type { RoutingStep } from "@/lib/api";

const PHASE_STYLES: Record<string, string> = {
  inbound: "bg-primary/10 text-primary",
  agent: "bg-accent text-accent-foreground",
  tool: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-300",
  brain: "bg-amber-500/10 text-amber-700 dark:text-amber-300",
  memory: "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
  polish: "bg-violet-500/10 text-violet-700 dark:text-violet-300",
  outbound: "bg-primary/10 text-primary",
  error: "bg-destructive text-destructive-foreground",
};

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
  style,
}: {
  step: RoutingStep;
  isLatest: boolean;
  style?: React.CSSProperties;
}) {
  const [open, setOpen] = useState(isLatest);
  const hasLogs = step.request != null || step.response != null;

  return (
    <li
      className={cn(
        "routing-step-enter relative pl-8",
        step.status === "active" && "routing-step-active"
      )}
      style={style}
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
  if (!steps.length) {
    return (
      <p className="py-8 text-center text-sm text-muted-foreground">
        Send a message to BOB to see the routing timeline.
      </p>
    );
  }

  const latestId = steps[steps.length - 1]?.id;

  return (
    <ol className="relative space-y-4 border-l-2 border-primary/20 pl-4">
      {steps.map((step, i) => (
        <StepRow
          key={step.id}
          step={step}
          isLatest={step.id === latestId}
          style={animateNew ? { animationDelay: `${i * 0.06}s` } : undefined}
        />
      ))}
    </ol>
  );
}
