"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { ArchitectureOverview } from "@/components/routing/ArchitectureOverview";
import { RealtimeRoutingWatch } from "@/components/routing/RealtimeRoutingWatch";
import { cn } from "@/lib/cn";

type Tab = "architecture" | "live";

function RoutingTabs() {
  const params = useSearchParams();
  const initial = params.get("tab") === "live" ? "live" : "architecture";
  const [tab, setTab] = useState<Tab>(initial);

  useEffect(() => {
    if (params.get("tab") === "live") setTab("live");
  }, [params]);

  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <p className="text-sm font-medium text-primary">System map & observability</p>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
          Routing & architecture
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          <strong className="font-medium text-foreground">Architecture</strong> explains how BOB is
          wired. <strong className="font-medium text-foreground">Live</strong> watches new messages
          in real time (empty until you send one after opening the tab).
        </p>
      </header>

      <div
        role="tablist"
        aria-label="Routing views"
        className="inline-flex rounded-lg border border-border bg-muted/40 p-1"
      >
        {(
          [
            ["architecture", "Architecture"],
            ["live", "Live"],
          ] as const
        ).map(([id, label]) => (
          <button
            key={id}
            type="button"
            role="tab"
            aria-selected={tab === id}
            onClick={() => setTab(id)}
            className={cn(
              "focus-ring rounded-md px-4 py-2 text-sm font-medium transition-colors",
              tab === id
                ? "bg-card text-foreground shadow-sm"
                : "text-muted-foreground hover:text-foreground"
            )}
          >
            {label}
            {id === "live" && (
              <span className="ml-1.5 inline-block h-1.5 w-1.5 rounded-full bg-primary align-middle" />
            )}
          </button>
        ))}
      </div>

      {tab === "architecture" ? (
        <ArchitectureOverview />
      ) : (
        <RealtimeRoutingWatch />
      )}

      <p className="text-center text-xs text-muted-foreground">
        Send messages via{" "}
        <Link href="/pod" className="text-primary hover:underline">
          Talk to BOB
        </Link>{" "}
        or Slack — replies are never blocked by this view.
      </p>
    </div>
  );
}

export default function RoutingPage() {
  return (
    <Suspense fallback={<p className="text-sm text-muted-foreground">Loading…</p>}>
      <RoutingTabs />
    </Suspense>
  );
}
