"use client";

import { cn } from "@/lib/cn";

export type RoutingNode = {
  id: string;
  label: string;
  type: "user" | "personal_agent" | "brain" | "memory";
};

export type RoutingEdge = {
  from: string;
  to: string;
  label: string;
  active?: boolean;
};

export type RoutingGraphData = {
  nodes: RoutingNode[];
  edges: RoutingEdge[];
  steps?: string[];
  channel?: string;
  intent?: string;
};

const NODE_STYLES: Record<string, string> = {
  user: "border-primary bg-primary/10 text-primary",
  personal_agent: "border-accent bg-accent/20 text-accent-foreground",
  brain: "border-amber-500/60 bg-amber-500/10 text-amber-700 dark:text-amber-300",
  memory: "border-emerald-500/60 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300",
};

export function RoutingGraph({ graph }: { graph: RoutingGraphData }) {
  const nodeMap = Object.fromEntries(graph.nodes.map((n) => [n.id, n]));

  return (
    <div className="space-y-3 text-xs">
      <div className="flex flex-wrap items-center justify-center gap-2 py-2">
        {graph.edges
          .filter((e) => e.from !== e.to)
          .map((edge, i) => {
            const from = nodeMap[edge.from];
            const to = nodeMap[edge.to];
            if (!from || !to) return null;
            return (
              <div key={i} className="flex items-center gap-1.5">
                <span
                  className={cn(
                    "rounded-full border px-2.5 py-1 font-medium",
                    NODE_STYLES[from.type] ?? "border-border bg-muted"
                  )}
                >
                  {from.label}
                </span>
                <span
                  className={cn(
                    "text-muted-foreground",
                    edge.active && "font-medium text-foreground"
                  )}
                  title={edge.label}
                >
                  → {edge.label} →
                </span>
                <span
                  className={cn(
                    "rounded-full border px-2.5 py-1 font-medium",
                    NODE_STYLES[to.type] ?? "border-border bg-muted"
                  )}
                >
                  {to.label}
                </span>
              </div>
            );
          })}
      </div>

      {graph.steps && graph.steps.length > 0 && (
        <ol className="space-y-1 border-l-2 border-primary/30 pl-3 text-muted-foreground">
          {graph.steps.map((step, i) => (
            <li key={i} className="break-words">
              {i + 1}. {step}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
