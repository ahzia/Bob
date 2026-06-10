# RelAI Learnings — What BOB Must Consider

> Distilled from [`../learnings-from-relai/`](../learnings-from-relai/). RelAI was a shipped Gemini multi-agent
> platform (Telegram + dashboard) from a previous hackathon. BOB shares the same skeleton: messaging entry,
> structured extraction, central orchestrator, graph memory, human-in-the-loop, fixed demo scenario.
>
> **Use this during the hackathon.** Full analysis and RelAI file references live in the source folder.

---

## Why this matters for BOB

RelAI already solved **"make a multi-agent demo reliable under a tight deadline."** BOB is about to hit the
same failure modes: flaky JSON extraction, dead-looking dashboards, integration surprises (especially MCP),
and live-demo risk. The items below are the patterns that actually kept RelAI shippable.

---

## Must consider (non-negotiable for demo reliability)

### 1. Schema-validated Gemini + one retry

Structured extraction is the fragile heart of BOB. Every extraction and QA call should:

- Force JSON / structured output
- Validate with **Pydantic** before writing to Mongo
- On parse/validation failure, **retry once** with the bad output + error echoed back to the model

RelAI did this in ~40 lines (`callGemini` + Zod). BOB must replicate the *behavior* in Python/ADK even if
the wrapper looks different.

### 2. Safe fallbacks + `USE_DEMO_FALLBACK`

Wrap risky Gemini paths (`extract_company_context`, `ask_brain`) with safe siblings that return
**hand-tuned results for the three fixed demo messages** when Gemini errors or when
`USE_DEMO_FALLBACK=true`. The demo must not die on rate limits during recording or judging.

### 3. Scripted demo replay — not just reset

`reset_demo.py` wipes and reseeds. RelAI proved you also need a **paced replay** that emits events over
time (update → extraction → blocker → worker finding → suggested action) so the dashboard animates even if
Gemini is slow or offline. Add `demo_replay.py` or a "Play demo" button. Live multi-step runs can take
30–40s and are risky on stage.

### 4. Smoke tests before building UI

Run at the start of each milestone:

| Script | Proves |
|---|---|
| `check_gemini.py` | Model id works for *your* API key (new keys often 404 on older model names) |
| `check_mongo.py` | Atlas reachable |
| `check_mcp.py` | ADK/service can reach MongoDB MCP and call a tool |
| `check_api.py` | Deployed endpoints respond |

BOB's riskiest integration is **MCP inside Cloud Run** — a 30-second smoke test beats a 2-hour debug spiral.

### 5. Tune extraction on fixed inputs first

Before any UI: run the extraction prompt on Ahmad / Sara / Maria messages and assert exact tasks,
blockers, dependencies, and Sara's **3 PM** detail. Formalize as a runnable check (RelAI used per-prompt
live tests). Doc 07 already defines these inputs — treat them as acceptance tests.

---

## Should consider (quality + judging story)

### 6. Pure core + injected side effects

Keep `core/pipeline.py` and `core/brain.py` free of vendor imports. Inject `MemoryStore` and an optional
`emit(event)` callback; MCP writes and activity logging live in adapters. RelAI proved this shape is
testable and matches BOB's ports-and-adapters plan in doc 04.

### 7. Activity feed + ~1.5s polling (skip SSE)

Append human-readable events when the Brain ingests updates and when the Blocker Monitor runs. Dashboard
polls an `activity` collection. Makes Pods / Brain / Workers *visible* — abstract multi-agent pitches need
motion. RelAI used `graph_events` + polling deliberately to avoid SSE complexity.

### 8. Deterministic detection, LLM only for wording

Blocker age, deadline proximity, stale tasks = **Mongo aggregation / Python**. Gemini phrases the finding
and risk summary only. Same lesson as RelAI's scheduling overlap (no LLM for math you can code).

### 9. Two-tier models from config

Flash for extraction (cheap, fast); stronger model for grounded Brain answers. Model ids in env/config, not
hardcoded. Confirms `gemini-2.5-flash` on day one — avoid preview models that may 404 on new keys.

### 10. Label full architecture in UI while backend is collapsed

RelAI labeled five agents but ran three Gemini calls. BOB simulates pods — keep **"Agent Pod" / "Company
Brain" / "Worker Agent"** visible in the UI so judges see the architecture story without paying for full
isolation.

---

## Warnings specific to BOB (RelAI differences)

| RelAI | BOB | Implication |
|---|---|---|
| One Next.js app, one deploy | Next.js + Python ADK on Cloud Run + MongoDB MCP (npx in container) | **More deploy surface** — deploy a hello container on day one; know the Node/`@google/genai` fallback if ADK blocks >2h |
| Gemini SDK direct | ADK + Agent Builder (rules) + MCP for partner track | Can't copy RelAI's `callGemini` file literally; replicate its *reliability behavior* |
| Workers = on-demand workflows | Vision includes "monitoring" workers | **Hackathon: on-demand only** (`POST …/blocker-monitor/run`, button-triggered). No cron/daemons |
| Telegram inline approve/reject | Web propose-then-approve | Same human-in-the-loop pattern — copy the *interaction design*, not the channel |
| Supabase + Zod | MongoDB + Pydantic | Same schema-first discipline |

---

## Process (if more than one builder or long sessions)

- **`updates/` handoff log** — dated entries: what / why / verify / next / blockers (RelAI's `updates/`
  template kept parallel workstreams aligned and is ideal for AI session handoff).
- **Contracts first, then fan out** — BOB already has doc 07; lock repo skeleton + env layout before splitting
  FE / agent-service work.
- **Visually impressive early** — RelAI built dashboard + fake animation before AI was fully wired. Consider
  dashboard shell + demo replay early as insurance if the Gemini/MCP loop runs long.

---

## Priority order (if time is tight)

Do these in order — RelAI's retrospective says this spine is what saved the demo:

1. Smoke tests (gemini, mongo, mcp)
2. Validated extraction + retry (R1)
3. Safe fallbacks (R2)
4. Core loop on fixed demo messages (R5)
5. Activity feed + architecture labels in UI (R7, R10)
6. Demo replay (R3)
7. Everything else

---

## Where to go deeper

| Topic | Source |
|---|---|
| Side-by-side similarities & differences | [`learnings-from-relai/01-similarities.md`](../learnings-from-relai/01-similarities.md) |
| Patterns with RelAI code paths | [`learnings-from-relai/02-what-relai-did-right.md`](../learnings-from-relai/02-what-relai-did-right.md) |
| Full rec → BOB milestone mapping | [`learnings-from-relai/03-recommendations-for-bob.md`](../learnings-from-relai/03-recommendations-for-bob.md) |

If you need a specific RelAI implementation reference (e.g. `callGemini`, `demo-fallback`, orchestrator
`onEvent` wiring), point to the file and we can port it directly into BOB's Python/ADK stack.
