"use client";

import { useEffect, useState } from "react";
import { askBrain, draftFollowUp, getUsers, type User } from "@/lib/api";

export default function BrainPage() {
  const [users, setUsers] = useState<User[]>([]);
  const [userId, setUserId] = useState("");
  const [question, setQuestion] = useState("What is blocking the login project?");
  const [loading, setLoading] = useState(false);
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
    setLoading(true);
    setError("");
    setAnswer(null);
    setDraft("");
    try {
      const res = await askBrain(userId, question);
      setAnswer(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed");
    } finally {
      setLoading(false);
    }
  }

  async function onDraft(blockerId?: string) {
    if (!blockerId) return;
    const res = await draftFollowUp(blockerId, userId);
    setDraft(res.draft);
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Company Brain</h1>
        <p className="text-slate-600">Manager Q&A grounded in MongoDB company memory.</p>
      </div>

      <form onSubmit={onAsk} className="space-y-4 rounded-xl border bg-white p-6">
        <label className="block text-sm font-medium">
          Asking as
          <select className="mt-1 w-full rounded-lg border px-3 py-2" value={userId} onChange={(e) => setUserId(e.target.value)}>
            {users.map((u) => (
              <option key={u.id} value={u.id}>
                {u.name} — {u.role}
              </option>
            ))}
          </select>
        </label>
        <label className="block text-sm font-medium">
          Question
          <input
            className="mt-1 w-full rounded-lg border px-3 py-2"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {loading ? "Thinking…" : "Ask BOB"}
        </button>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </form>

      {answer && (
        <div className="space-y-4 rounded-xl border bg-white p-6">
          <div>
            <h2 className="text-sm font-medium text-slate-500">Answer</h2>
            <p className="mt-1">{answer.answer}</p>
          </div>
          <div>
            <h2 className="text-sm font-medium text-slate-500">Reasoning</h2>
            <p className="mt-1 text-sm text-slate-600">{answer.reasoning}</p>
          </div>
          {answer.suggested_actions.length > 0 && (
            <div>
              <h2 className="text-sm font-medium text-slate-500">Suggested actions</h2>
              <ul className="mt-2 space-y-2">
                {answer.suggested_actions.map((a, i) => (
                  <li key={i} className="flex items-center justify-between gap-2 rounded-lg bg-slate-50 p-3 text-sm">
                    <span>{a.label}</span>
                    {a.blocker_id && (
                      <button
                        type="button"
                        className="shrink-0 rounded bg-indigo-600 px-2 py-1 text-xs text-white"
                        onClick={() => onDraft(a.blocker_id)}
                      >
                        Draft message
                      </button>
                    )}
                  </li>
                ))}
              </ul>
            </div>
          )}
          {draft && (
            <div className="rounded-lg border border-indigo-200 bg-indigo-50 p-4 text-sm">
              <p className="font-medium text-indigo-900">Proposed follow-up (approve before sending)</p>
              <p className="mt-2 whitespace-pre-wrap">{draft}</p>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
