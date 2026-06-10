import Link from "next/link";

export default function HomePage() {
  return (
    <div className="space-y-10">
      <section className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <p className="text-sm font-medium uppercase tracking-wide text-indigo-600">Google Cloud Rapid Agent Hackathon</p>
        <h1 className="mt-2 text-4xl font-bold tracking-tight">BOB — Business Operations Brain</h1>
        <p className="mt-4 max-w-2xl text-lg text-slate-600">
          Companies want AI agents, but agents do not understand how a specific company works. BOB turns
          daily work updates into structured, permissioned company memory — a living brain for your team.
        </p>
        <div className="mt-6 flex flex-wrap gap-3">
          <Link
            href="/update"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Try demo — submit update
          </Link>
          <Link
            href="/brain"
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-50"
          >
            Ask the Company Brain
          </Link>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-3">
        {[
          {
            title: "Agent Pod",
            body: "Each employee shares structured work signals. Personal context stays private; shared memory feeds the brain.",
          },
          {
            title: "Company Brain",
            body: "Gemini reasons over MongoDB company memory to answer what is blocked, at risk, and what changed.",
          },
          {
            title: "Worker Agents",
            body: "Blocker Monitor scans open issues and surfaces findings with suggested follow-ups — humans approve actions.",
          },
        ].map((card) => (
          <div key={card.title} className="rounded-xl border border-slate-200 bg-white p-5">
            <h2 className="font-semibold">{card.title}</h2>
            <p className="mt-2 text-sm text-slate-600">{card.body}</p>
          </div>
        ))}
      </section>

      <section className="rounded-xl border border-dashed border-slate-300 p-5 text-sm text-slate-600">
        <strong>Demo scenario:</strong> Ahmad (backend) and Sara (design) work on the Login Project. Maria
        (manager) asks what is blocking the project. BOB extracts blockers, links dependencies, and proposes
        a follow-up — powered by Gemini + MongoDB Atlas.
      </section>
    </div>
  );
}
