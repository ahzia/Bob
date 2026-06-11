"use client";

import { useMemo } from "react";
import { cn } from "@/lib/cn";
import type { RoutingGraphData, RoutingTrace } from "@/lib/api";
import { graphMemoryAccess, memoryAccessFromSteps, transportLabel } from "@/lib/memoryAccess";

const NODE_LAYOUT: Record<string, { x: number; y: number }> = {
  user: { x: 48, y: 120 },
  bob: { x: 148, y: 120 },
  brain: { x: 248, y: 64 },
  mcp: { x: 248, y: 120 },
  memory: { x: 248, y: 176 },
};

const NODE_META: Record<string, { label: string; color: string; ring: string }> = {
  user: { label: "You", color: "fill-primary/15 stroke-primary", ring: "stroke-primary" },
  bob: { label: "BOB", color: "fill-accent stroke-accent-foreground/40", ring: "stroke-accent-foreground" },
  brain: { label: "Brain", color: "fill-amber-500/15 stroke-amber-500", ring: "stroke-amber-500" },
  mcp: { label: "MCP", color: "fill-sky-500/15 stroke-sky-500", ring: "stroke-sky-500" },
  memory: { label: "Atlas", color: "fill-emerald-500/15 stroke-emerald-500", ring: "stroke-emerald-500" },
};

function edgePath(from: { x: number; y: number }, to: { x: number; y: number }) {
  const mx = (from.x + to.x) / 2;
  return `M ${from.x} ${from.y} C ${mx} ${from.y}, ${mx} ${to.y}, ${to.x} ${to.y}`;
}

type Props = {
  trace: RoutingTrace;
  graph?: RoutingGraphData | null;
};

export function RoutingFlowViz({ trace, graph }: Props) {
  const access = useMemo(
    () => graphMemoryAccess(graph) ?? memoryAccessFromSteps(trace.steps),
    [graph, trace.steps]
  );

  const edges =
    graph?.edges?.length
      ? graph.edges
      : [{ from: "user", to: "bob", label: trace.channel, active: trace.active_node === "bob" }];

  const visibleNodes = useMemo(() => {
    const ids = new Set<string>(["user", "bob"]);
    edges.forEach((e) => {
      ids.add(e.from);
      ids.add(e.to);
    });
    trace.steps.forEach((s) => ids.add(s.node));
    return Array.from(ids).filter((id) => NODE_LAYOUT[id]);
  }, [edges, trace.steps]);

  const activeNode = trace.status === "running" ? trace.active_node : null;

  return (
    <div className="relative overflow-hidden rounded-xl border border-border bg-card/60 p-4">
      {(access.used_mcp || access.used_direct) && (
        <div className="mb-3 flex flex-wrap justify-center gap-2">
          {access.used_mcp && (
            <span className="rounded-full bg-sky-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-sky-700 dark:text-sky-300">
              MongoDB MCP
            </span>
          )}
          {access.used_direct && (
            <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
              PyMongo direct
            </span>
          )}
          <span className="text-[10px] text-muted-foreground">{transportLabel(access)}</span>
        </div>
      )}

      <svg
        viewBox="0 0 320 240"
        className="mx-auto h-auto w-full max-w-md"
        role="img"
        aria-label="Message routing flow diagram"
      >
        <defs>
          <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
            <path d="M0,0 L0,6 L6,3 z" className="fill-muted-foreground" />
          </marker>
        </defs>

        {edges.map((edge, i) => {
          const from = NODE_LAYOUT[edge.from];
          const to = NODE_LAYOUT[edge.to];
          if (!from || !to || edge.from === edge.to) return null;
          const isActive =
            edge.active ||
            (activeNode === edge.to && trace.status === "running") ||
            trace.steps.some(
              (s) => s.node === edge.to && (s.status === "active" || s.status === "done")
            );
          return (
            <g key={`${edge.from}-${edge.to}-${i}`}>
              <path
                d={edgePath(from, to)}
                fill="none"
                className={cn(
                  "transition-all duration-500",
                  edge.to === "mcp" && isActive ? "stroke-sky-500/80" : "",
                  edge.from === "mcp" && isActive ? "stroke-sky-500/60" : "",
                  isActive && edge.to !== "mcp" && edge.from !== "mcp" ? "stroke-primary/70" : "",
                  !isActive ? "stroke-border" : ""
                )}
                strokeWidth={isActive ? 2.5 : 1.5}
                strokeDasharray={isActive && trace.status === "running" ? "6 4" : undefined}
                markerEnd="url(#arrow)"
                style={
                  isActive && trace.status === "running"
                    ? { animation: "routing-dash 1.2s linear infinite" }
                    : undefined
                }
              />
              <text
                x={(from.x + to.x) / 2}
                y={(from.y + to.y) / 2 - 8}
                textAnchor="middle"
                className="fill-muted-foreground text-[8px] font-medium"
              >
                {edge.label}
              </text>
            </g>
          );
        })}

        {visibleNodes.map((id) => {
          const pos = NODE_LAYOUT[id];
          const meta = NODE_META[id] ?? NODE_META.bob;
          const isActive = activeNode === id;
          const isDone = trace.steps.some((s) => s.node === id && s.status === "done");
          const label =
            id === "user"
              ? trace.user_name.split(" ")[0]
              : graph?.nodes.find((n) => n.id === id)?.label ?? meta.label;

          return (
            <g key={id} transform={`translate(${pos.x}, ${pos.y})`}>
              {isActive && (
                <circle
                  r={34}
                  className={cn("fill-none opacity-60", meta.ring)}
                  strokeWidth={2}
                  style={{ animation: "routing-pulse 1.6s ease-out infinite" }}
                />
              )}
              <circle
                r={26}
                className={cn(
                  "stroke-2 transition-all duration-300",
                  meta.color,
                  isActive && "stroke-[2.5px]",
                  isDone && !isActive && "opacity-100",
                  !isDone && !isActive && "opacity-80"
                )}
              />
              <text
                textAnchor="middle"
                dominantBaseline="middle"
                className="fill-foreground text-[10px] font-semibold"
              >
                {label.length > 10 ? `${label.slice(0, 9)}…` : label}
              </text>
            </g>
          );
        })}
      </svg>

      {trace.status === "running" && (
        <div className="absolute right-3 top-3 flex items-center gap-1.5 rounded-full bg-primary/10 px-2.5 py-1 text-[10px] font-medium text-primary">
          <span className="routing-live-dot h-1.5 w-1.5 rounded-full bg-primary" />
          Live
        </div>
      )}
    </div>
  );
}
