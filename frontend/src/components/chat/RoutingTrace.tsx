"use client";

import { useState } from "react";
import { cn } from "@/lib/cn";

export function RoutingTrace({ trace }: { trace: string[] }) {
  const [open, setOpen] = useState(false);

  return (
    <div className="text-xs">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className={cn(
          "focus-ring touch-manipulation text-muted-foreground transition-colors hover:text-foreground"
        )}
        aria-expanded={open}
      >
        {open ? "Hide routing" : "Show routing"} — Pod → Company Brain → MongoDB
      </button>
      {open && (
        <ol className="mt-2 space-y-1 border-l-2 border-primary/40 pl-3 text-muted-foreground">
          {trace.map((step, i) => (
            <li key={i} className="break-words">
              {i + 1}. {step}
            </li>
          ))}
        </ol>
      )}
    </div>
  );
}
