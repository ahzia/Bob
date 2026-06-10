"use client";

import { useEffect, useId, useState } from "react";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { FieldError, inputClassName, Label } from "@/components/ui/Field";
import { askBrain, draftFollowUp, getUsers, type User } from "@/lib/api";

export default function BrainPage() {
  const askerId = useId();
  const questionId = useId();
  const errorId = useId();
  const answerId = useId();

  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState("");
  const [question, setQuestion] = useState("What is blocking the login project?");
  const [loading, setLoading] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [error, setError] = useState("");
  const [answer, setAnswer] = useState<{
    answer: string;
    reasoning: string;
    suggested_actions: { label: string; target_user?: string; blocker_id?: string }[];
  } | null>(null);
  const [draft, setDraft] = useState("");

  useEffect(() => {
    getUsers().then((d) => {
      setUsers(d.users);
      const maria = d.users.find((u) => u.name === "Maria");
      if (maria) setUserId(maria.id);
    });
  }, []);

  async function onAsk(e: React.FormEvent) {
    e.preventDefault();
    if (!userId || !question.trim()) return;
    setLoading(true);
    setError("");
    setAnswer(null);
    setDraft("");
    try {
      const res = await askBrain(userId, question.trim());
      setAnswer(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to get an answer. Check the agent service.");
    } finally {
      setLoading(false);
    }
  }

  async function onDraft(blockerId?: string) {
    if (!blockerId) return;
    setDrafting(true);
    try {
      const res = await draftFollowUp(blockerId, userId);
      setDraft(res.draft);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to draft follow-up.");
    } finally {
      setDrafting(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold text-balance">Company Brain</h1>
        <p className="text-muted-foreground">Manager Q&A grounded in MongoDB company memory.</p>
      </header>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={onAsk} className="space-y-4">
            <div>
              <Label htmlFor={askerId}>Asking As</Label>
              <select
                id={askerId}
                name="asker"
                autoComplete="off"
                className={inputClassName()}
                value={userId}
                onChange={(e) => setUserId(e.target.value)}
              >
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name} — {u.role}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <Label htmlFor={questionId}>Question</Label>
              <input
                id={questionId}
                name="question"
                type="text"
                autoComplete="off"
                className={inputClassName()}
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                placeholder="What is blocking the login project…"
                aria-describedby={error ? errorId : undefined}
              />
            </div>

            <Button type="submit" disabled={loading || !question.trim()}>
              {loading ? "Thinking…" : "Ask BOB"}
            </Button>

            {error && <FieldError id={errorId}>{error}</FieldError>}
          </form>
        </CardContent>
      </Card>

      {answer && (
        <Card id={answerId} aria-live="polite" aria-atomic="true">
          <CardHeader>
            <CardTitle className="text-base">Answer</CardTitle>
            <CardDescription className="text-foreground">{answer.answer}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-4 pt-0">
            <section>
              <h2 className="text-sm font-medium text-muted-foreground">Reasoning</h2>
              <p className="mt-1 text-sm text-muted-foreground">{answer.reasoning}</p>
            </section>

            {answer.suggested_actions.length > 0 && (
              <section>
                <h2 className="text-sm font-medium text-muted-foreground">Suggested Actions</h2>
                <ul className="mt-2 space-y-2">
                  {answer.suggested_actions.map((a, i) => (
                    <li
                      key={i}
                      className="flex min-w-0 items-center justify-between gap-2 rounded-lg bg-muted p-3 text-sm"
                    >
                      <span className="min-w-0 break-words">{a.label}</span>
                      {a.blocker_id && (
                        <Button
                          type="button"
                          size="sm"
                          disabled={drafting}
                          onClick={() => onDraft(a.blocker_id)}
                        >
                          {drafting ? "Drafting…" : "Draft Message"}
                        </Button>
                      )}
                    </li>
                  ))}
                </ul>
              </section>
            )}

            {draft && (
              <section className="rounded-lg border border-accent bg-accent p-4 text-sm">
                <h2 className="font-medium text-accent-foreground">
                  Proposed Follow-Up (approve before sending)
                </h2>
                <p className="mt-2 whitespace-pre-wrap break-words text-accent-foreground/90">{draft}</p>
              </section>
            )}
          </CardContent>
        </Card>
      )}
    </div>
  );
}
