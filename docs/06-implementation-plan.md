# BOB — Step-by-Step Implementation Plan (Hackathon)

> **Deadline: June 11, 2026 @ 2:00 PM PDT = 11:00 PM June 11 (your local time, UTC+2).**
> Starting point: ~2:30 PM June 10 → **~32 hours total**, minus sleep ≈ **22–24 working hours**.
>
> Read together with `05-hackathon-architecture.md` (what/why) and
> `07-data-model-and-contracts.md` (exact schemas, endpoints, prompts).

---

## Golden Rules

1. **A working end-to-end loop beats any individual feature.** Cut features, never the loop.
2. **Deploy early, deploy ugly.** First Cloud Run deploy by Milestone B, not at the end.
3. **Submit early.** Target Devpost submission at **8:00 PM June 11**, 3 hours before deadline.
4. **Time-box every step.** If a step exceeds its box by 50%, trigger its fallback.
5. The demo scenario is fixed: **Ahmad / Sara / Maria + Login Project** (from `01-product-overview.md`).
   Seed data and prompts are tuned to make exactly this scenario shine.

---

## Milestone Map

| Milestone | Definition of done | Target (local time) |
|---|---|---|
| **A — Foundations** | Repo public + licensed; Atlas + GCP ready; ADK "hello agent" runs locally | Jun 10, 5:00 PM |
| **B — Memory & MCP** | Collections seeded; ADK agent calls MongoDB MCP tools successfully; first Cloud Run deploy | Jun 10, 8:30 PM |
| **C — Core loop** | Update → Gemini extraction → stored in Mongo → manager Q&A grounded answer, all via REST | Jun 11, 0:30 AM |
| **D — Web demo** | Next.js: update form, brain chat, dashboard working against deployed backend | Jun 11, 11:00 AM |
| **E — Worker + polish** | Blocker Monitor findings + suggested follow-ups visible; deployed and stable | Jun 11, 2:00 PM |
| **F — Submission** | Video recorded/uploaded; README done; Devpost form submitted | **Jun 11, 8:00 PM** |
| (Bonus) | Slack slash commands; Vector Search | only after F |

---

## Phase 0 — Foundations (≈2h, Milestone A)

**0.1 Repository** (20 min)
- Create public GitHub repo `bob` with `frontend/` and `agent-service/` per layout in doc 05
- Add **MIT LICENSE** now (rule requirement; visible in About section → set repo description + license)
- README skeleton: one-liner, architecture diagram placeholder, setup steps placeholder

**0.2 Google Cloud** (30 min)
- GCP project (free trial if no credits), enable: Vertex AI API, Cloud Run, Secret Manager, Cloud Build
- `gcloud auth` working locally
- Decide Gemini access path: **Vertex AI** (preferred, shows GCP usage) — test one
  `gemini-2.5-flash` call

**0.3 MongoDB Atlas** (30 min)
- Free M0 cluster, database `bob`, DB user, allow access from anywhere (hackathon only)
- Save `MONGODB_URI`
- Test MongoDB MCP server locally: `npx -y mongodb-mcp-server --connectionString "$MONGODB_URI"`

**0.4 ADK hello world** (40 min)
- `pip install google-adk fastapi uvicorn`
- Minimal ADK agent with Gemini answering "hello" via `adk run` / Python runner
- ⚠️ **Fallback trigger:** if ADK + Gemini auth not working within 2h total → switch to Node +
  `@google/genai` fallback (doc 05 §2) and continue the same plan

---

## Phase 1 — Memory layer & MCP integration (≈3h, Milestone B)

**1.1 Schemas + seed script** (60 min)
- Implement collections exactly as defined in doc 07: `users`, `teams`, `projects`, `work_updates`,
  `tasks`, `blockers`, `decisions`, `dependencies`, `company_graph`, `agent_memories`, `findings`
- Seed script (`agent-service/scripts/seed.py`): Ahmad (Backend Dev), Sara (Designer),
  Maria (Manager), team "Product Eng", project "Login Project" + 1 older resolved example update so
  dashboard isn't empty

**1.2 Wire MongoDB MCP into ADK** (60 min)
- `McpToolset` with stdio connection to `npx mongodb-mcp-server` inside the agent service
- Verify the Brain agent can call `find` on `users` and `insert-many` on `work_updates` from a prompt
- This is the **partner integration** — get screenshots/logs of working tool calls now (for video + README)

**1.3 First Cloud Run deploy** (60 min)
- Dockerfile (Python slim + Node for npx MCP server in same image)
- Deploy with `MONGODB_URI` env var; `GET /health` returns ok
- ⚠️ Fallback: if MCP-via-stdio inside Cloud Run is painful, run MCP server as a second process in the
  container via supervisor script, or temporarily run agent flows with direct driver and fix MCP after
  Milestone D — but MCP **must** be in the final demo

---

## Phase 2 — Core agent loop (≈4h, Milestone C)

**2.1 Extraction pipeline** (90 min)
- `POST /api/updates` (contract in doc 07): raw text + user →
  1. store raw `work_updates` record
  2. Gemini extraction with structured-output prompt (template in doc 07)
  3. write `tasks` / `blockers` / `dependencies` / `decisions` via MCP tools
  4. upsert `company_graph` edges (person→task, task→project, blocker→person…)
- Test with Ahmad's and Sara's demo messages; iterate prompt until extraction is correct for them

**2.2 Company Brain Q&A** (90 min)
- `POST /api/ask`: question + user role →
  1. Brain agent retrieves context via MCP (`find`/`aggregate` on blockers, tasks, updates, graph)
  2. Gemini answers grounded with the QA prompt template; returns `answer`, `reasoning`, `sources`,
     `suggested_actions[]`
- Test the money question: *"What is blocking the login project?"* — must mention Ahmad, Sara,
  specs, 3 PM, risk

**2.3 Follow-up generation** (30 min)
- `POST /api/actions/follow-up`: blocker id → drafted message (propose-only, never sent)

**2.4 Redeploy + API smoke test** (30 min) — all three endpoints work on Cloud Run via curl

🛌 **Recommended sleep break here (Jun 11, ~0:30–7:30 AM).** Backend loop is done and deployed.

---

## Phase 3 — Web demo (≈3.5h, Milestone D)

**3.1 Scaffold + API client** (30 min) — Next.js + Tailwind; typed client for the 4 endpoints; demo-user
switcher (Ahmad/Sara/Maria) in header (no real auth)

**3.2 Employee update page** (45 min) — textarea → `POST /api/updates`; render extraction result as
chips/cards (task, blocker, dependency, deadline, risk) — this visualizes the magic moment

**3.3 Company Brain chat** (60 min) — chat UI for Maria → `POST /api/ask`; render answer + collapsible
"reasoning/sources" + suggested action cards with **Approve draft** button → shows generated follow-up
message (copy-to-clipboard)

**3.4 Dashboard** (60 min) — `GET /api/dashboard`: projects with risk badge, open blockers list, latest
updates feed, team members. Read-optimized; direct Mongo reads are fine here

**3.5 Landing page** (15 min) — problem, solution, 3-layer vision diagram, tech badges (Gemini, Agent
Builder/ADK, MongoDB MCP, Cloud Run), "Try demo" button

**3.6 Deploy frontend** (30 min) — Vercel (or same Cloud Run); set API base URL; click through the full
demo flow on production URLs

---

## Phase 4 — Worker agent + polish (≈2.5h, Milestone E)

**4.1 Blocker Monitor** (60 min)
- `POST /api/workers/blocker-monitor/run` (+ "Run scan" button on dashboard):
  scans open blockers + stale tasks via MCP `aggregate`, Gemini ranks risk, writes `findings`,
  returns summary + suggested follow-ups
- Dashboard "Findings" panel renders results

**4.2 Demo data reset** (30 min) — `scripts/reset_demo.py` to wipe + reseed; you'll re-run the demo many
times for the video

**4.3 Polish pass** (60 min) — loading states, error toasts, empty states; consistent naming ("Company
Brain", "Agent Pod", "Worker Agent" labels in UI reinforce the architecture story)

---

## Phase 5 — Submission package (≈4h, Milestone F) — **do not compress this phase**

**5.1 README** (60 min)
- Problem → solution → architecture diagram (from doc 05) → tech stack table → how MongoDB MCP is used
  (with example tool-call log) → how Gemini + ADK/Agent Builder are used → local setup + deploy steps
  → demo walkthrough → future vision (link doc 04 content) → license badge

**5.2 Demo video ≤3 min** (120 min, including retakes) — script in `08-submission-checklist.md`:
0:00 problem · 0:30 Ahmad update + extraction · 1:00 Sara update + linking · 1:20 Maria asks Brain ·
1:50 suggested action + draft · 2:10 Blocker Monitor scan · 2:30 architecture + tech slide · 2:50 vision
- Upload to YouTube **public**; English audio or subtitles

**5.3 Devpost form** (45 min) — hosted URL, repo URL, video URL, **MongoDB track**, text description
(features, tech, data sources, findings/learnings — reuse README), all team members added

**5.4 Final verification** (15 min) — checklist in doc 08, item by item, on a clean browser profile

---

## Bonus (only after submission is in)

| Bonus | Time | Step |
|---|---|---|
| Slack slash commands | ~2h | `/bob-update`, `/bob-ask` → same REST endpoints; ngrok or Cloud Run URL in Slack app config; re-record one video segment only if it works flawlessly |
| Atlas Vector Search | ~2h | Embed `work_updates.raw_message` (Gemini embeddings), vector index, `search_semantic_memory` tool, "related past updates" in Q&A answers |
| Secret Manager | ~30min | Move `MONGODB_URI` from env var to Secret Manager reference |

---

## Risk Register

| Risk | Mitigation / fallback |
|---|---|
| ADK learning curve eats hours | 2h time-box → Node + `@google/genai` fallback (doc 05 §2); same contracts |
| MCP server in Cloud Run container is fiddly | Bundle Node in image; supervisor script; worst case demo MCP locally in video + direct driver in cloud, disclosed in README |
| Gemini extraction inconsistent | Constrain with JSON schema / structured output; few-shot with the exact demo messages; demo data is fixed |
| GCP credits/billing issue | Free trial account ready as backup; deploy minimal container early to surface issues (Milestone B) |
| Vercel/Cloud Run CORS pain | Single origin via Next.js rewrites, or serve frontend from the same Cloud Run service |
| Time overrun | Cut order: Slack ❌ → Vector Search ❌ → Findings panel simplification → dashboard simplification. **Never cut**: update→extraction→storage→Q&A loop, MCP usage, video, README, license |
