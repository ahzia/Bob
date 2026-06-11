"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { LiveRoutingPanel } from "@/components/routing/LiveRoutingPanel";

function RoutingContent() {
  const params = useSearchParams();
  const traceId = params.get("trace");

  return <LiveRoutingPanel traceId={traceId} />;
}

export default function RoutingPage() {
  return (
    <div className="space-y-6">
      <header className="space-y-2">
        <p className="text-sm font-medium text-primary">Live observability</p>
        <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
          Message routing graph
        </h1>
        <p className="max-w-2xl text-sm text-muted-foreground">
          Watch BOB route each message in real time — from Slack, web, or other channels — through
          the personal agent, Company Brain, and company memory. Send a message on{" "}
          <Link href="/pod" className="font-medium text-primary underline-offset-2 hover:underline">
            Talk to BOB
          </Link>{" "}
          or Slack to see the flow animate here.
        </p>
      </header>

      <Suspense fallback={<p className="text-sm text-muted-foreground">Loading routing graph…</p>}>
        <RoutingContent />
      </Suspense>
    </div>
  );
}
