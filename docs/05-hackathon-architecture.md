# BOB — Hackathon Architecture & Tech Stack

> Which slice of the full architecture (`04-full-product-architecture.md`) we build **now**, with which
> concrete technologies, and why. The step-by-step plan is in `06-implementation-plan.md`.

---

## 1. Scope Decision

We build **one vertical slice** through every layer, proving the core loop:

> **Update in → structured memory → grounded answer + suggested action out.**

| Layer (from 04) | Full product | Hackathon slice |
|---|---|---|
| L1 Channels | Slack, web, email, mobile… | **Web dashboard** (must) + Slack slash commands (bonus only) |
| L2 Gateway | Full auth, Context API | Minimal: demo-user switcher, role on each request |
| L3 Orchestration | Real pods, Brain, many workers | **Simulated pods** (per-user context in backend), **Company Brain agent**, **1 worker (Blocker Monitor)** |
| L4 Reasoning | Provider-agnostic | **Gemini** behind `ReasoningProvider` interface |
| L5 Tools (MCP) | Many tool families | **MongoDB MCP Server** tools + our custom agent tools |
| L6 Memory | 4 stores, full graph | **MongoDB Atlas**: shared work memory + basic graph collections; private memory = schema present, minimal use |
| L7 Integrations | Jira, GitHub, Calendar… | **None** (out of scope) |
| L8 Governance | Permissions, consent, audit | Timestamps + `source` on every record; role field checked in queries; no full ACL |

### Explicitly NOT building (do not get tempted)

- Real per-employee agents, Slack OAuth install flow, full event subscriptions
- Vector Search as a core dependency (bonus only, after everything works)
- GitHub/Jira/Calendar connectors, graph visualization, admin console, real permission system
- Autonomous message sending (everything is propose-then-approve)

---

## 2. The Critical Compliance Decision: How We Use "Agent Builder"

The rules require the agent be **"powered by Gemini and Google Cloud Agent Builder"** and integrate the
partner MCP server. Calling the Gemini API raw from a Node backend is weak compliance and a judging risk.

**Decision: use Google's Agent Development Kit (ADK, Python) as the agent runtime.**

Why ADK:

- ADK is part of the Google Cloud Agent Builder product family (code-first path) — explicit compliance
- Built-in `McpToolset` connects natively to the **MongoDB MCP Server** (stdio or HTTP) — the partner
  integration becomes 5 lines of config, and tool calls are visible/traceable for the demo
- Multi-agent support out of the box → Company Brain + Blocker Monitor as sub-agent maps directly to
  our architecture
- Runs in a plain container → Cloud Run deploy (Agent Runtime not required)

**Fallback** (only if ADK blocks us > 2 hours): Node backend with `@google/genai` SDK + MongoDB MCP via
the TypeScript MCP client. Keep the same tool names and API contract so the swap is invisible to the
frontend. Note in README that ADK migration is the production path.

---

## 3. Concrete System Architecture

```txt
                 ┌────────────────────────────────────────┐
                 │   Next.js Web App  (Vercel or C.Run)   │
                 │   landing · dashboard · brain chat ·   │
                 │   employee update form                 │
                 └────────────────┬───────────────────────┘
                                  │ REST (JSON)
                 ┌────────────────▼───────────────────────┐
                 │   BOB Agent Service (Cloud Run)        │
                 │   Python · FastAPI · Google ADK        │
                 │                                        │
                 │   ┌──────────────────────────────┐     │
                 │   │ Company Brain (ADK root agent│     │
                 │   │  - extraction pipeline       │     │
                 │   │  - Q&A with grounding        │     │
                 │   │  - action proposals          │     │
                 │   ├──────────────────────────────┤     │
                 │   │ Blocker Monitor (sub-agent / │     │
                 │   │  scheduled tool)             │     │
                 │   ├──────────────────────────────┤     │
                 │   │ Pod Simulator (per-user      │     │
                 │   │  context loader)             │     │
                 │   └──────────────┬───────────────┘     │
                 │                  │ McpToolset           │
                 └──────────────────┼─────────────────────┘
                                    │ MCP protocol
                 ┌──────────────────▼─────────────────────┐
                 │   MongoDB MCP Server                   │
                 │   (find, aggregate, insert, update…)   │
                 └──────────────────┬─────────────────────┘
                                    │
                 ┌──────────────────▼─────────────────────┐
                 │   MongoDB Atlas (free M0 cluster)      │
                 │   users · teams · projects ·           │
                 │   work_updates · tasks · blockers ·    │
                 │   decisions · dependencies ·           │
                 │   company_graph · agent_memories ·     │
                 │   findings                             │
                 └────────────────────────────────────────┘

  Gemini (gemini-2.5-flash / latest) ──── ADK model backend (Vertex AI / AI Studio key)
  Secret Manager / Cloud Run env ──────── MONGODB_URI, model config
  (Bonus) Slack slash commands ────────── hits same REST endpoints
```

## 4. Tech Stack (final)

| Concern | Choice | Notes |
|---|---|---|
| Reasoning | **Gemini** (via ADK model config) | Only AI model allowed by rules |
| Agent runtime | **Google ADK (Python)** | = Agent Builder compliance; `pip install google-adk` |
| Partner MCP | **MongoDB MCP Server** (`mongodb-mcp-server` via npx or Docker) | Connected with `McpToolset`; read-write mode |
| Memory | **MongoDB Atlas** M0 free cluster | All collections in one DB `bob` |
| Agent service | **FastAPI** wrapping ADK runner | REST endpoints in `07-data-model-and-contracts.md` |
| Frontend | **Next.js + React + TypeScript + Tailwind** | Pages: landing, dashboard, brain chat, update form |
| Backend hosting | **Cloud Run** | Makes Google Cloud usage visible to judges |
| Frontend hosting | **Vercel** (fast) or same Cloud Run service | Either is fine; Cloud Run backend is the GCP proof |
| Secrets | Cloud Run env vars; **Secret Manager if time** | `MONGODB_URI`, Gemini config, (Slack tokens) |
| Bonus channel | Slack **slash commands** `/bob-update`, `/bob-ask` | Only after web demo is complete |
| Bonus search | **Atlas Vector Search** on `work_updates` | Only after everything else works |

## 5. Architecture Boundaries to Respect (swap-safety in code)

Repo layout enforcing ports & adapters:

```txt
rapid-agent-hackthon/            # hackathon project root
├── docs/                        # planning, architecture, contracts
├── frontend/                    # Next.js app
└── agent-service/
    ├── app/
    │   ├── main.py              # FastAPI entrypoints (L2)
    │   ├── core/                # DOMAIN — no vendor imports
    │   │   ├── ports.py         # ReasoningProvider, MemoryStore, ChannelAdapter protocols
    │   │   ├── pipeline.py      # ingest → extract → store flow
    │   │   ├── brain.py         # Q&A flow, action proposals
    │   │   └── workers/blocker_monitor.py
    │   ├── adapters/
    │   │   ├── gemini_adk.py    # ADK agents + Gemini config (L3/L4 adapter)
    │   │   ├── mongo_mcp.py     # McpToolset wiring to MongoDB MCP (L5)
    │   │   └── mongo_direct.py  # thin direct driver fallback for seeding/dashboard reads
    │   ├── prompts/             # versioned prompt templates (extraction, qa, actions)
    │   └── config.py
    ├── Dockerfile
    └── requirements.txt
```

Rules:

1. `core/` never imports `google.*`, `pymongo`, or MCP libraries — only `ports.py` protocols.
2. Prompts are template files in `prompts/`, not inline strings.
3. Tool names and REST contracts are defined once in `07-data-model-and-contracts.md`; frontend and
   Slack both consume the same REST API.
4. Dashboard list views may read MongoDB directly (`mongo_direct.py`) for speed; **all agent flows must
   go through MCP tools** so the partner integration is real and demonstrable.

## 6. Why This Wins on Judging Criteria

| Criterion | How this architecture scores |
|---|---|
| Technological Implementation | ADK (Agent Builder) + Gemini + MongoDB MCP wired natively; clean ports/adapters; Cloud Run deploy |
| Design | Web dashboard demo with clear flows; human-in-the-loop approvals |
| Potential Impact | Context layer for AI automation — every company has this problem |
| Quality of Idea | Not a doc-chatbot: living company memory + multi-agent + graph, with a credible long-term architecture (doc 04) |
