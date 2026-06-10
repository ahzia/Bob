import Link from "next/link";
import { Badge } from "@/components/ui/Badge";
import { buttonSizes, buttonVariants } from "@/components/ui/Button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/Card";
import { cn } from "@/lib/cn";

const linkButton =
  "inline-flex items-center justify-center rounded-lg font-medium transition-colors focus-ring touch-manipulation";

const pillars = [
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
];

export default function HomePage() {
  return (
    <div className="space-y-10">
      <section>
        <Card className="overflow-hidden">
          <CardContent className="space-y-6 p-8">
            <Badge className="bg-accent text-accent-foreground">Google Cloud Rapid Agent Hackathon</Badge>
            <div className="space-y-4">
              <h1 className="text-4xl font-bold tracking-tight text-balance">
                BOB — Business Operations Brain
              </h1>
              <p className="max-w-2xl text-lg text-muted-foreground text-pretty">
                Companies want AI agents, but agents do not understand how a specific company works. BOB turns
                daily work updates into structured, permissioned company memory — a living brain for your team.
              </p>
            </div>
            <div className="flex flex-wrap gap-3">
              <Link
                href="/pod"
                className={cn(linkButton, buttonVariants.primary, buttonSizes.md)}
              >
                Open Agent Pod Chat
              </Link>
              <Link
                href="/update"
                className={cn(linkButton, buttonVariants.outline, buttonSizes.md)}
              >
                Submit Update Form
              </Link>
              <Link
                href="/brain"
                className={cn(linkButton, buttonVariants.outline, buttonSizes.md)}
              >
                Ask the Company Brain
              </Link>
            </div>
          </CardContent>
        </Card>
      </section>

      <section className="grid gap-4 md:grid-cols-3" aria-label="Product pillars">
        {pillars.map((card) => (
          <Card key={card.title}>
            <CardHeader>
              <CardTitle>{card.title}</CardTitle>
              <CardDescription>{card.body}</CardDescription>
            </CardHeader>
          </Card>
        ))}
      </section>

      <section>
        <Card className="border-dashed">
          <CardContent className="p-5 text-sm text-muted-foreground">
            <strong className="text-foreground">Demo scenario:</strong> Ahmad (backend) and Sara (design) work
            on the Login Project. Maria (manager) asks what is blocking the project. BOB extracts blockers,
            links dependencies, and proposes a follow-up — powered by Gemini + MongoDB Atlas.
          </CardContent>
        </Card>
      </section>
    </div>
  );
}
