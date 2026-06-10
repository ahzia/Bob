# BOB — Submission Checklist & Demo Script

> Final-mile document. Work through it top to bottom before submitting on Devpost.
> **Deadline: June 11, 2026 @ 2:00 PM PDT (11:00 PM local, UTC+2). Target submission: 8:00 PM local.**
> Requirements source: `03-hackathon-guide.md`.

---

## 1. Hard Requirements (any miss = disqualification risk)

- [ ] **Hosted project URL** — live, public, works in a clean browser profile (no login wall)
- [ ] **Public repo** with **open-source license** (MIT) — license must be **visible in the GitHub
      About section** (set via repo settings; GitHub auto-detects LICENSE file)
- [ ] **Demo video ≤ 3 minutes** — public on **YouTube or Vimeo**; shows the project actually
      functioning; English audio or English subtitles
- [ ] **Track selected: MongoDB**
- [ ] **Text description** — features, technologies, data sources, findings & learnings
- [ ] All **team members added** to the Devpost project (max 4)
- [ ] Project is **new work** created during the contest period
- [ ] Only **Google Cloud AI** (Gemini) used — no other AI models anywhere in the product
- [ ] No services that compete with Google Cloud or MongoDB in the stack

## 2. Judging-Visibility Requirements (what judges must be able to SEE)

- [ ] **Gemini + Agent Builder (ADK)** usage explicit in README + visible in video
- [ ] **MongoDB MCP** integration is *meaningful and demonstrable*: show actual MCP tool calls
      (log excerpt or terminal in video); state in README: *"MongoDB MCP is the memory bridge between
      Gemini and BOB's company brain — the agent reads and writes structured operational context
      through MCP tools, it doesn't just chat."*
- [ ] **Cloud Run** deployment mentioned (architecture diagram + README)
- [ ] Multi-step agent behavior obvious: collect → extract → store → retrieve → reason → propose,
      human approves
- [ ] README includes architecture diagram, setup instructions that actually work, and the
      future-vision section (from doc 04) to score "Quality of the Idea"

## 3. README Structure (copy this outline)

```txt
# BOB — Business Operations Brain
one-liner + hero screenshot
## The Problem  /  ## The Solution
## Demo (hosted URL + video link + 3-step try-it guide)
## Architecture (diagram from doc 05; note ports/adapters & swap-safety from doc 04)
## How we use Gemini & Google Cloud Agent Builder (ADK) — bullets + code pointer
## How we use MongoDB MCP — bullets + tool-call log excerpt + collections list
## Tech Stack (table)
## Running Locally (env vars, seed script, commands)
## Deployment (Cloud Run)
## What's Next (full product vision, 3 layers, context API)
## Findings & Learnings
## License (MIT)
```

## 4. Demo Video Script (target 2:50)

| Time | Scene | Script / action |
|---|---|---|
| 0:00–0:25 | Slide: problem | "Companies want AI agents, but agents don't understand how a specific company works. Knowledge is scattered across chats, tickets and people's heads. BOB turns daily work updates into a living company brain." |
| 0:25–0:55 | Web app: Ahmad submits update | Type Ahmad's update → show extraction cards appear (task, blocker, dependency, risk). "Gemini, orchestrated by Google's Agent Development Kit, extracts structured work signals and stores them in MongoDB Atlas **through the MongoDB MCP server**." (flash tool-call log) |
| 0:55–1:15 | Sara submits update | Show BOB linking Sara's task to Ahmad's blocker (dependency view). |
| 1:15–1:50 | Maria asks the Brain | "What is blocking the login project?" → grounded answer naming Ahmad, Sara, 3 PM, risk level + sources. |
| 1:50–2:10 | Suggested action | Click suggested action → drafted follow-up message → "BOB proposes, the human approves — human-in-the-loop by design." |
| 2:10–2:30 | Blocker Monitor | Run scan → findings panel. "Worker agents continuously watch for risks the team would otherwise discover too late." |
| 2:30–2:50 | Slide: architecture + vision | Architecture diagram with Gemini / ADK / MCP / Atlas / Cloud Run highlighted. "This is step one of a company AI operating system: a personal agent for every employee, one living brain for the company." |

Recording tips:
- [ ] Run `scripts/reset_demo.py` before each take
- [ ] Record at 1080p+, hide bookmarks/notifications, zoom UI to ~125%
- [ ] Keep one continuous app take if possible; slides bookend it
- [ ] Upload as **public** (not unlisted) and test the link logged out

## 5. Devpost Form Fields (prepare text in advance)

- [ ] Project name: **BOB — Business Operations Brain**
- [ ] Tagline: *Personal agents for every employee. One living brain for the company.*
- [ ] Description: reuse README sections (problem, solution, features, tech, MCP usage, learnings)
- [ ] "Built with": Gemini, Google Cloud Agent Builder (ADK), Cloud Run, MongoDB Atlas, MongoDB MCP
      Server, Next.js, TypeScript, Python, FastAPI, Tailwind
- [ ] Track: **MongoDB**
- [ ] URLs: hosted app · GitHub repo · YouTube video

## 6. Final Smoke Test (clean browser, 10 min before submitting)

- [ ] Landing page loads on hosted URL
- [ ] Submit Ahmad's update → extraction renders
- [ ] Submit Sara's update → dependency linked
- [ ] Ask the money question → correct grounded answer + suggested action
- [ ] Generate follow-up draft
- [ ] Run Blocker Monitor → findings appear
- [ ] Repo: LICENSE visible in About, README renders correctly, no secrets committed
      (`git log -p | grep -i -E "mongodb\+srv|api_key"` comes back clean)
- [ ] Video link plays logged-out, subtitles/audio in English
- [ ] **Submit** — then stop touching production
