"use client";

import { useEffect, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/Card";
import { getAgents } from "@/lib/api";
import { cn } from "@/lib/cn";

const CHANNELS = [
  { id: "slack", label: "Slack", detail: "DM · @mention · /bob" },
  { id: "web", label: "Web", detail: "Talk to BOB · Dashboard" },
];

const TOOLS = [
  { name: "recall_private_memory", label: "Private context" },
  { name: "share_work_update", label: "Work update → Brain" },
  { name: "ask_company_brain", label: "Company Q&A" },
  { name: "list_my_open_tasks", label: "Open tasks" },
];

const MEMORY_COLLECTIONS = [
  "users & teams",
  "tasks & blockers",
  "work updates",
  "pod conversations",
  "agent memories",
];

function FlowArrow({ className }: { className?: string }) {
  return (
    <div className={cn("flex justify-center py-1 text-muted-foreground", className)} aria-hidden>
      <svg width="20" height="24" viewBox="0 0 20 24" className="opacity-60">
        <path d="M10 0 L10 18 M4 12 L10 20 L16 12" fill="none" stroke="currentColor" strokeWidth="1.5" />
      </svg>
    </div>
  );
}

function Node({
  title,
  subtitle,
  className,
  children,
}: {
  title: string;
  subtitle?: string;
  className?: string;
  children?: React.ReactNode;
}) {
  return (
    <div
      className={cn(
        "rounded-xl border border-border bg-card px-4 py-3 shadow-sm transition-shadow hover:shadow-md",
        className
      )}
    >
      <p className="text-sm font-semibold text-foreground">{title}</p>
      {subtitle && <p className="mt-0.5 text-xs text-muted-foreground">{subtitle}</p>}
      {children}
    </div>
  );
}

export function ArchitectureOverview() {
  const [agents, setAgents] = useState<{ name: string; role?: string }[]>([]);
  const [framework, setFramework] = useState("google-adk");

  useEffect(() => {
    getAgents()
      .then((res) => {
        setFramework(res.framework);
        setAgents(
          res.agents
            .filter((a) => a.id.startsWith("pod_"))
            .map((a) => ({ name: a.name.replace("'s Agent Pod", ""), role: a.role }))
        );
      })
      .catch(() => {});
  }, []);

  return (
    <div className="space-y-6">
      <Card className="border-primary/20 bg-gradient-to-br from-card to-accent/20">
        <CardHeader>
          <CardTitle className="text-lg">BOB agentic architecture</CardTitle>
          <p className="text-sm text-muted-foreground">
            How messages flow from people → channels → personal agents → Company Brain → MongoDB.
            Use this view to explain the system; switch to <strong className="text-foreground">Live</strong> to
            watch a real message route step-by-step.
          </p>
        </CardHeader>
        <CardContent>
          <div className="mx-auto max-w-2xl">
            {/* Users */}
            <div className="text-center">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                People
              </p>
              <div className="flex flex-wrap justify-center gap-2">
                {(agents.length ? agents : [{ name: "Team members", role: "employee" }]).map((u) => (
                  <Node
                    key={u.name}
                    title={u.name}
                    subtitle={u.role}
                    className="min-w-[100px] border-primary/30 bg-primary/5"
                  />
                ))}
              </div>
            </div>

            <FlowArrow />

            {/* Channels */}
            <div className="text-center">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                Channels
              </p>
              <div className="grid grid-cols-2 gap-3">
                {CHANNELS.map((ch) => (
                  <Node key={ch.id} title={ch.label} subtitle={ch.detail} className="bg-muted/40" />
                ))}
              </div>
            </div>

            <FlowArrow />

            <Node
              title="Channel gateway"
              subtitle="Identity resolution · dedup · routing trace (optional)"
              className="mx-auto max-w-md border-dashed"
            />

            <FlowArrow />

            {/* BOB Pods */}
            <div className="text-center">
              <p className="mb-2 text-[10px] font-semibold uppercase tracking-widest text-muted-foreground">
                Personal agents (Pattern A)
              </p>
              <Node
                title="BOB — per-user LlmAgent"
                subtitle={`Google ADK · ${framework}`}
                className="mx-auto max-w-lg border-accent-foreground/30 bg-accent/30"
              >
                <div className="mt-3 flex flex-wrap justify-center gap-1.5">
                  {TOOLS.map((t) => (
                    <Badge key={t.name} variant="muted" className="font-mono text-[10px]">
                      {t.label}
                    </Badge>
                  ))}
                </div>
              </Node>
            </div>

            <FlowArrow />

            <div className="grid gap-3 sm:grid-cols-2">
              <Node
                title="Company Brain"
                subtitle="Extract · answer · reason over company memory"
                className="border-amber-500/40 bg-amber-500/10"
              />
              <Node
                title="Blocker monitor"
                subtitle="Scheduled worker · stale blocker scans"
                className="border-violet-500/30 bg-violet-500/10"
              />
            </div>

            <FlowArrow />

            <Node
              title="MongoDB MCP Server"
              subtitle="Partner tool bridge — find · insert-many · count (stdio)"
              className="mx-auto max-w-lg border-sky-500/40 bg-sky-500/10"
            >
              <p className="mt-2 text-center text-[11px] text-muted-foreground">
                Company Brain reads context via <strong className="text-foreground">MCP find</strong>.
                Work updates also log an <strong className="text-foreground">insert-many</strong> audit row.
                Transactional writes use PyMongo direct (reliable fallback).
              </p>
              <div className="mt-2 flex flex-wrap justify-center gap-1.5">
                {["find", "insert-many", "count"].map((t) => (
                  <span
                    key={t}
                    className="rounded-md bg-sky-500/15 px-2 py-0.5 font-mono text-[10px] text-sky-800 dark:text-sky-200"
                  >
                    {t}
                  </span>
                ))}
              </div>
            </Node>

            <FlowArrow />

            <Node
              title="MongoDB Atlas"
              subtitle="Company memory store · PyMongo direct + MCP paths"
              className="border-emerald-500/40 bg-emerald-500/10"
            >
              <ul className="mt-2 flex flex-wrap justify-center gap-1.5">
                {MEMORY_COLLECTIONS.map((c) => (
                  <span
                    key={c}
                    className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[10px] text-emerald-800 dark:text-emerald-200"
                  >
                    {c}
                  </span>
                ))}
              </ul>
            </Node>

            <FlowArrow />

            <Node
              title="Reply to user"
              subtitle="BOB voice · polished for Slack/web · internals stay in metadata"
              className="mx-auto max-w-md border-primary/30"
            />
          </div>
        </CardContent>
      </Card>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Design pattern</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            One <strong className="text-foreground">LlmAgent per user</strong> (Google ADK Pattern A).
            Tools decide whether to handle locally, log an update, or query the Company Brain.
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">Privacy</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            Private pod memory stays per-user. Company Brain only sees shared work signals — never
            another person&apos;s private context.
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm">MongoDB access paths</CardTitle>
          </CardHeader>
          <CardContent className="text-xs text-muted-foreground">
            The <strong className="text-foreground">Live</strong> tab labels each step{" "}
            <span className="rounded bg-sky-500/15 px-1 text-sky-700 dark:text-sky-300">MCP</span> or{" "}
            <span className="rounded bg-emerald-500/15 px-1 text-emerald-700 dark:text-emerald-300">
              Direct
            </span>
            . When MCP is used, the graph shows Brain → MCP → Atlas.
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
