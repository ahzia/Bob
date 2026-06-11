"use client";

import Link from "next/link";
import { useCallback, useEffect, useRef, useState } from "react";
import { ChatBubble } from "@/components/chat/ChatBubble";
import { ChatInput } from "@/components/chat/ChatInput";
import { useDemoUser } from "@/components/UserPicker";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import { FieldError } from "@/components/ui/Field";
import { getPodMessages, sendPodMessage, type PodMessage } from "@/lib/api";

const PRESETS: Record<string, string> = {
  Ahmad: "I'm working on the login API. I'm blocked because I need the final design specs from Sara.",
  Sara: "I'm finishing the login screens. I should have the final specs ready by 3 PM.",
  Maria: "What is blocking the login project?",
};

export default function PodChatPage() {
  const { users, userId, user, setUser } = useDemoUser();
  const [messages, setMessages] = useState<PodMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [lastTraceId, setLastTraceId] = useState<string | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);

  const loadHistory = useCallback(async () => {
    if (!userId) return;
    try {
      const res = await getPodMessages(userId);
      setMessages(res.messages);
      setError("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load conversation.");
    }
  }, [userId]);

  useEffect(() => {
    loadHistory();
  }, [loadHistory]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function onSend(text: string) {
    if (!userId) return;
    setLoading(true);
    setError("");

    const optimistic: PodMessage = {
      id: `temp-${Date.now()}`,
      role: "user",
      content: text,
      created_at: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, optimistic]);

    try {
      const reply = await sendPodMessage(userId, text);
      const podMsg: PodMessage = {
        id: reply.message_id,
        role: "pod",
        content: reply.content,
        metadata: reply.metadata,
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev.filter((m) => m.id !== optimistic.id), optimistic, podMsg]);
      setLastTraceId(reply.metadata?.trace_id ?? null);
    } catch (err) {
      setMessages((prev) => prev.filter((m) => m.id !== optimistic.id));
      setError(err instanceof Error ? err.message : "Failed to send message.");
    } finally {
      setLoading(false);
    }
  }

  const preset = user ? PRESETS[user.name] : undefined;

  return (
    <div className="mx-auto flex h-[calc(100vh-8rem)] max-w-3xl flex-col">
      <header className="mb-4 space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h1 className="text-2xl font-bold text-balance">Talk to BOB</h1>
            <p className="text-sm text-muted-foreground">
              Chat with BOB — open{" "}
              <Link href="/routing" className="font-medium text-primary hover:underline">
                Live Graph
              </Link>{" "}
              to watch routing in real time.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {lastTraceId && (
              <Link
                href={`/routing?trace=${lastTraceId}`}
                className="text-xs font-medium text-primary hover:underline"
              >
                View last route →
              </Link>
            )}
            <Badge className="bg-accent text-accent-foreground">BOB</Badge>
          </div>
        </div>

        {users.length > 0 && (
          <div className="flex flex-wrap items-center gap-2 text-sm">
            <label htmlFor="pod-user" className="text-muted-foreground">
              Chatting as
            </label>
            <select
              id="pod-user"
              value={userId}
              onChange={(e) => setUser(e.target.value)}
              className="rounded-lg border border-input bg-card px-3 py-1.5 text-sm focus-ring"
            >
              {users.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} — {u.role}
                </option>
              ))}
            </select>
            {preset && (
              <button
                type="button"
                onClick={() => onSend(preset)}
                disabled={loading}
                className="focus-ring text-xs text-primary hover:underline"
              >
                Use demo message
              </button>
            )}
          </div>
        )}
      </header>

      <Card className="flex min-h-0 flex-1 flex-col overflow-hidden">
        <div className="flex-1 space-y-4 overflow-y-auto overscroll-contain p-4" aria-live="polite">
          {messages.length === 0 && !loading && (
            <div className="flex h-full flex-col items-center justify-center gap-2 text-center text-sm text-muted-foreground">
              <p>No messages yet.</p>
              <p>
                {user?.persona === "manager"
                  ? "Ask a question about the company — your Pod will query the Company Brain."
                  : "Share a work update — your Pod will extract and store it in MongoDB."}
              </p>
            </div>
          )}

          {messages.map((m) => (
            <ChatBubble key={m.id} message={m} />
          ))}

          {loading && (
            <div className="flex gap-3">
              <div className="flex size-8 items-center justify-center rounded-full bg-accent text-xs font-semibold text-accent-foreground">
                BOB
              </div>
              <div className="rounded-2xl rounded-tl-md border border-border bg-muted px-4 py-2.5 text-sm text-muted-foreground">
                BOB is thinking…
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {error && (
          <div className="border-t border-destructive-border bg-destructive px-4 py-2">
            <FieldError>{error}</FieldError>
          </div>
        )}

        <ChatInput
          disabled={loading || !userId}
          onSend={onSend}
          placeholder={
            user?.persona === "manager"
              ? "Ask the Company Brain a question…"
              : "Share what you're working on…"
          }
        />
      </Card>
    </div>
  );
}
