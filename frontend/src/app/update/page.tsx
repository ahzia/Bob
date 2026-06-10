"use client";

import { useEffect, useId, useState } from "react";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { FieldError, inputClassName, Label } from "@/components/ui/Field";
import { submitUpdate, type Extraction, getUsers, type User } from "@/lib/api";

const PRESETS: Record<string, string> = {
  Ahmad:
    "I'm working on the login API. I'm blocked because I need the final design specs from Sara.",
  Sara: "I'm finishing the login screens. I should have the final specs ready by 3 PM.",
};

export default function UpdatePage() {
  const employeeId = useId();
  const updateId = useId();
  const errorId = useId();
  const resultId = useId();

  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState("");
  const [text, setText] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState<{ extraction: Extraction; stored: Record<string, number> } | null>(
    null
  );

  useEffect(() => {
    getUsers().then((d) => {
      setUsers(d.users);
      const ahmad = d.users.find((u) => u.name === "Ahmad");
      if (ahmad) setUserId(ahmad.id);
    });
  }, []);

  const selected = users.find((u) => u.id === userId);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!userId || !text.trim()) return;
    setLoading(true);
    setError("");
    setResult(null);
    try {
      const res = await submitUpdate(userId, text.trim());
      setResult({ extraction: res.extraction, stored: res.stored });
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to submit. Check that the agent service is running.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold text-balance">Submit Daily Update</h1>
        <p className="text-muted-foreground">
          Agent Pod → Company Brain extracts structured memory into MongoDB.
        </p>
      </header>

      <Card>
        <CardContent className="pt-6">
          <form onSubmit={onSubmit} className="space-y-4" noValidate>
            <div>
              <Label htmlFor={employeeId}>Employee</Label>
              <select
                id={employeeId}
                name="employee"
                autoComplete="off"
                className={inputClassName()}
                value={userId}
                onChange={(e) => {
                  setUserId(e.target.value);
                  const u = users.find((x) => x.id === e.target.value);
                  if (u && PRESETS[u.name]) setText(PRESETS[u.name]);
                }}
              >
                {users.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.name} — {u.role}
                  </option>
                ))}
              </select>
            </div>

            {selected && PRESETS[selected.name] && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                className="text-primary"
                onClick={() => setText(PRESETS[selected.name])}
              >
                Use demo message for {selected.name}
              </Button>
            )}

            <div>
              <Label htmlFor={updateId}>Update</Label>
              <textarea
                id={updateId}
                name="update"
                autoComplete="off"
                className={inputClassName("min-h-[120px] resize-y")}
                value={text}
                onChange={(e) => setText(e.target.value)}
                placeholder="What are you working on? Any blockers…"
                aria-describedby={error ? errorId : undefined}
              />
            </div>

            <Button type="submit" disabled={loading || !text.trim()}>
              {loading ? "Extracting…" : "Submit to Company Brain"}
            </Button>

            {error && (
              <FieldError id={errorId}>
                {error} Try restarting the agent service on port 8080.
              </FieldError>
            )}
          </form>
        </CardContent>
      </Card>

      {result && (
        <Card
          id={resultId}
          className="border-success-border bg-success"
          aria-live="polite"
          aria-atomic="true"
        >
          <CardHeader>
            <CardTitle className="text-success-foreground">Extraction Result</CardTitle>
            <CardDescription className="text-success-foreground/80">{result.extraction.summary}</CardDescription>
          </CardHeader>
          <CardContent className="space-y-3 pt-0">
            <div className="flex flex-wrap gap-2">
              {result.extraction.tasks.map((t) => (
                <Badge key={t.title} variant="default">
                  Task: {t.title} ({t.status})
                </Badge>
              ))}
              {result.extraction.blockers.map((b) => (
                <Badge key={b.title} variant="warning">
                  Blocker: {b.title}
                </Badge>
              ))}
              {result.extraction.dependencies.map((d, i) => (
                <Badge key={i} variant="muted">
                  Depends on {d.on_person}
                </Badge>
              ))}
            </div>
            <p className="text-xs text-success-foreground/70 tabular-nums">
              Stored: {result.stored.tasks ?? 0} tasks, {result.stored.blockers ?? 0} blockers,{" "}
              {result.stored.graph_edges ?? 0} graph edges
            </p>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
