"use client";

import { useEffect, useState } from "react";
import { submitUpdate, type Extraction, getUsers, type User } from "@/lib/api";

const PRESETS: Record<string, string> = {
  Ahmad:
    "I'm working on the login API. I'm blocked because I need the final design specs from Sara.",
  Sara: "I'm finishing the login screens. I should have the final specs ready by 3 PM.",
};

export default function UpdatePage() {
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
      setError(err instanceof Error ? err.message : "Failed to submit");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-bold">Submit daily update</h1>
        <p className="text-slate-600">Agent Pod → Company Brain extracts structured memory into MongoDB.</p>
      </div>

      <form onSubmit={onSubmit} className="space-y-4 rounded-xl border bg-white p-6">
        <label className="block text-sm font-medium">
          Employee
          <select
            className="mt-1 w-full rounded-lg border px-3 py-2"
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
        </label>

        {selected && PRESETS[selected.name] && (
          <button
            type="button"
            className="text-sm text-indigo-600 hover:underline"
            onClick={() => setText(PRESETS[selected.name])}
          >
            Use demo message for {selected.name}
          </button>
        )}

        <label className="block text-sm font-medium">
          Update
          <textarea
            className="mt-1 min-h-[120px] w-full rounded-lg border px-3 py-2"
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="What are you working on? Any blockers?"
          />
        </label>

        <button
          type="submit"
          disabled={loading}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white disabled:opacity-50"
        >
          {loading ? "Extracting…" : "Submit to Company Brain"}
        </button>
        {error && <p className="text-sm text-red-600">{error}</p>}
      </form>

      {result && (
        <div className="space-y-3 rounded-xl border border-emerald-200 bg-emerald-50/50 p-6">
          <h2 className="font-semibold text-emerald-900">Extraction result</h2>
          <p className="text-sm">{result.extraction.summary}</p>
          <div className="flex flex-wrap gap-2">
            {result.extraction.tasks.map((t) => (
              <span key={t.title} className="rounded-full bg-white px-3 py-1 text-xs border">
                Task: {t.title} ({t.status})
              </span>
            ))}
            {result.extraction.blockers.map((b) => (
              <span key={b.title} className="rounded-full bg-amber-100 px-3 py-1 text-xs">
                Blocker: {b.title}
              </span>
            ))}
            {result.extraction.dependencies.map((d, i) => (
              <span key={i} className="rounded-full bg-slate-100 px-3 py-1 text-xs">
                Depends on {d.on_person}
              </span>
            ))}
          </div>
          <p className="text-xs text-slate-500">
            Stored: {result.stored.tasks ?? 0} tasks, {result.stored.blockers ?? 0} blockers,{" "}
            {result.stored.graph_edges ?? 0} graph edges
          </p>
        </div>
      )}
    </div>
  );
}
