import { Badge } from "@/components/ui/Badge";
import { cn } from "@/lib/cn";
import type { PodMessage } from "@/lib/api";
import { RoutingTrace } from "./RoutingTrace";

export function ChatBubble({ message }: { message: PodMessage }) {
  const isUser = message.role === "user";
  const meta = message.metadata;
  const extraction = meta?.extraction;
  const brainAnswer = meta?.brain_answer;

  return (
    <div className={cn("flex gap-3", isUser ? "flex-row-reverse" : "flex-row")}>
      <div
        className={cn(
          "flex size-8 shrink-0 items-center justify-center rounded-full text-xs font-semibold",
          isUser ? "bg-primary text-primary-foreground" : "bg-accent text-accent-foreground"
        )}
        aria-hidden="true"
      >
        {isUser ? "You" : "BOB"}
      </div>

      <div className={cn("min-w-0 max-w-[85%] space-y-2", isUser ? "items-end" : "items-start")}>
        <div
          className={cn(
            "rounded-2xl px-4 py-2.5 text-sm leading-relaxed",
            isUser
              ? "rounded-tr-md bg-primary text-primary-foreground"
              : "rounded-tl-md border border-border bg-card text-foreground"
          )}
        >
          <p className="whitespace-pre-wrap break-words">{message.content}</p>
        </div>

        {!isUser && meta?.routing_graph?.steps && (
          <RoutingTrace trace={meta.routing_graph.steps} />
        )}
        {!isUser && !meta?.routing_graph?.steps && meta?.trace && (
          <RoutingTrace trace={meta.trace} />
        )}

        {!isUser && extraction && (
          <div className="flex flex-wrap gap-1.5">
            {extraction.tasks?.map((t) => (
              <Badge key={t.title} variant="default">
                Task: {t.title}
              </Badge>
            ))}
            {extraction.blockers?.map((b) => (
              <Badge key={b.title} variant="warning">
                Blocker: {b.title}
              </Badge>
            ))}
            {extraction.dependencies?.map((d, i) => (
              <Badge key={i} variant="muted">
                Depends on {d.on_person}
              </Badge>
            ))}
          </div>
        )}

        {!isUser && brainAnswer?.suggested_actions && brainAnswer.suggested_actions.length > 0 && (
          <div className="rounded-lg border border-border bg-muted/50 p-3 text-xs">
            <p className="font-medium text-muted-foreground">Suggested actions</p>
            <ul className="mt-1 space-y-1">
              {brainAnswer.suggested_actions.map((a, i) => (
                <li key={i} className="break-words text-foreground">
                  {a.label}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
}
