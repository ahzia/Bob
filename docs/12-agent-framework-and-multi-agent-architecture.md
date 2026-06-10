# BOB — Agent Framework Choice & Real Multi-Agent Architecture

> **Date:** June 10, 2026
> **Reads with:** `10-implementation-status.md`, `11-pod-agent-review-and-gaps.md`,
> `05-hackathon-architecture.md`, `04-full-product-architecture.md`,
> `../../learnings-from-relai/02-what-relai-did-right.md`.
> **Question this answers:** *Which library gives us "an already-structured agent, with tools"? Did
> RelAi use one? Can it work with ADK? And what does a real multi-agent BOB — agents that talk to each
> other and act autonomously — actually look like?*
> **Reference:** Google ADK on Agent Runtime quickstart
> ([docs.cloud.google.com](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)).

---

## 0. TL;DR

1. **Neither RelAi nor BOB used an agent framework.** Both **hand-rolled** the agent layer. RelAi used the
   raw Gemini SDK (`@google/generative-ai`) + **Zod** + a custom orchestrator where "tools" were plain typed
   functions. BOB uses `google-genai` + **Pydantic** + a custom keyword router (`pod_agent.py`). The
   "structured agent with tools" abstraction was *manual* in both. There is no magic library to copy from
   RelAi — RelAi's win was discipline (schema validation, fallbacks, a pure orchestrator), not a framework.
   **RelAi went further and explicitly *rejected* agent infrastructure**: its `ARCHITECTURE.md` lists
   "Always-running agent infrastructure" as a **non-goal** and "No separate FastAPI service" as a stack
   decision (§1.1). So the recollection of "a Python library that gave us agent infrastructure" is **not in
   RelAi's committed docs** — it was either early brainstorming that was dropped, or a conflation with BOB
   (whose `requirements.txt` already carries `google-adk`).
2. **The library that gives you structured agents + tools out of the box is Google ADK** (`google-adk`) —
   and it is **already in BOB's `requirements.txt` but not imported anywhere** (`11` §5). ADK is the
   sanctioned "Agent Builder" path for the hackathon, so wiring it also fixes the compliance story.
3. **ADK composes with everything BOB already has:** your pure `core/` becomes ADK *tools*; the broken
   per-request MCP bridge is replaced by ADK's **`McpToolset`** (one managed connection); `google-genai`
   can stay during migration; and **A2A (Agent2Agent)** gives real agent-to-agent messaging.
4. **Real multi-agent + autonomy** = per-user **Pod agents** (ADK `LlmAgent`, private memory + tools that
   *decide* local-vs-delegate), a **Company Brain** orchestrator agent, and **Worker agents** as
   autonomous **`LoopAgent`s** deployed on **Agent Runtime**, with **Memory Bank** for long-term memory and
   **A2A** for inter-agent contact. §7 gives the finalized design; §8 the migration path from today's code.
5. **Frameworks like CrewAI / LangGraph are *allowed* by the rules** — the "no other AI tools" clause
   restricts AI *models* (you must use Gemini), **not** orchestration libraries. The guide even lists
   LangChain/LlamaIndex/ADK as supported on Agent Runtime, and MongoDB is explicitly "framework-agnostic."
   **But for BOB specifically, ADK is still the right pick** because the rules also require the agent be
   "powered by Gemini **and Google Cloud Agent Builder**," and ADK is the native Agent Builder path that's
   already a dependency. CrewAI/LangGraph would *add* risk (extra deps + a weaker "Agent Builder" story) for
   little gain on a sub-24h clock. Full analysis + rule citations in **§2A**.

---

## 1. What RelAi and BOB actually implemented (honest comparison)

The premise "what library did we use to get an already-structured agent with tools" needs correcting:
**we never used one.** Here is what each project actually did.

| Concern | RelAi (shipped) | BOB (today) |
|---|---|---|
| LLM SDK | `@google/generative-ai` (raw Gemini) | `google-genai` (raw Gemini) |
| "Agent" abstraction | **Hand-rolled** `runAgentWorkflow()` orchestrator (`lib/orchestrator/workflow.ts`) | **Hand-rolled** `handle_pod_message()` keyword router (`app/core/pod_agent.py`) |
| "Tools" | Plain typed TS functions (`rankMatches`, `simulateConversation`, …) called in sequence | Plain Python functions (`ingest_update`, `ask_company_brain`) + a `ReasoningProvider` port |
| Structured output | `responseMimeType: json` + **Zod** validate + 1 retry (`lib/gemini/client.ts`) | JSON mode + **Pydantic** validate + retry (`adapters/gemini_client.py`) |
| Multi-agent | 5 *logical* agents collapsed to ~3 Gemini calls; **no framework** | 3 *labeled* layers (Pod/Brain/Worker) = one FastAPI service; **no framework** |
| Agent-to-agent comms | None — orchestrator calls steps directly | None — Pod always routes to Brain via function calls |
| Tool protocol (MCP) | Not used | `mcp` Python client spawning `npx mongodb-mcp-server` **per request → stdio crashes** (`11` §1) |
| Agent framework (`ADK`) | n/a | **Listed in `requirements.txt`, never imported** (`11` §5) |
| Autonomy | Explicitly none — short-lived, user-triggered workflows | None — request/response only; "workers" are a button-triggered scan |

**The shared truth:** both projects *simulated* agents with good engineering, not with an agent runtime.
That was the correct call for a 24h build (RelAi's `02-what-relai-did-right.md` C2). BOB's gap, per `11`,
is that the simulation is now **over-promised in the UI** (it says "Agent Pod → Company Brain → MongoDB"
and "MCP") while the backend is a keyword router with a broken MCP bridge.

So the real question is not "copy RelAi's framework" (there is none) but **"should BOB now adopt a real
agent framework, and which one?"**

### 1.1 Was there an actual multi-agent plan in RelAi? (No — it was a deliberate non-goal)

Re-reading `RelAi/ARCHITECTURE.md` and `RelAi/Idea.md` end-to-end (and grepping for `CrewAI`, `LangGraph`,
`LangChain`, `AutoGen`, `framework`, `multi-agent`), the documented plan was the **opposite** of an agent
framework:

| RelAi doc | Quote | Meaning |
|---|---|---|
| `ARCHITECTURE.md` §1 Non-goals | *"Always-running agent infrastructure."* | An agent-runtime/framework was **explicitly out of scope** |
| `ARCHITECTURE.md` §1 Goals | *"All multi-agent reasoning runs as **short-lived workflows** triggered by user action — no always-on agents."* | Workflow, not agents-as-services |
| `ARCHITECTURE.md` §2 | *"**One process, one VM.** Single Next.js app … No separate FastAPI service"* | Deliberately avoided a Python agent backend |
| `Idea.md` | *"For fastest development, use Next.js API routes **unless the team strongly prefers Python**."* | Python was the *fallback*, not the plan |
| `ARCHITECTURE.md` §7 | *"Five logical agents (collapsed to **3 Gemini calls** per candidate in MVP). UI still labels all five for narrative."* | "Agents" were prompt steps, not framework agents |

**Conclusion:** RelAi never planned CrewAI / LangGraph / any agent-infra library — it intentionally chose a
hand-rolled, single-process orchestrator and *rejected* always-on agent infrastructure as a hackathon risk.
The "multi-agent system" framing was a **narrative built on a workflow of Gemini calls**, which is exactly
what won credibility on the Collaborative Systems track without the operational cost. The memory of "a
Python library for agent infrastructure" most likely refers to **BOB's own ADK choice** (`google-adk` is in
BOB's `requirements.txt`) or to options explored verbally and never committed. Either way, it's a useful
*counter-example*: a shipped, award-credible "multi-agent" demo did **not** need a framework — see the
risk note in §9.

> **Reusable RelAi pattern (add to BOB's playbook):** define N *logical* agents for the narrative,
> implement them as the **fewest Gemini calls that work**, and **label all N in the UI**. RelAi's §7
> role→implementation table (User Rep = persona prompt; Matchmaker = 1 Flash call; Target Rep = folded into
> the conversation prompt; Scheduler = **deterministic JS**; Summary = 1 Pro call) is the template.

---

## 2. The library that gives "a structured agent, with tools": Google ADK

**Google Agent Development Kit (ADK)** is the framework that provides exactly the thing the question is
reaching for: a ready-made *agent object* that owns a model, a system instruction (persona), a set of
**tools**, memory/session, and the reason→act→observe loop — without you writing the orchestration.

A minimal ADK agent with a tool is ~6 lines (from the
[quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)):

```python
from google.adk.agents import Agent

def get_exchange_rate(currency_from: str = "USD", currency_to: str = "EUR"):
    """Tool docstring becomes the tool description the model sees."""
    ...

agent = Agent(
    model="gemini-2.5-flash",
    name="currency_agent",
    tools=[get_exchange_rate],   # ← functions become callable tools automatically
)
```

What ADK gives you that BOB currently hand-writes:

| ADK capability | Replaces in BOB today |
|---|---|
| `LlmAgent` (model + instruction + tools + auto tool-calling loop) | `pod_agent.classify_intent()` keyword regex + manual routing |
| **Function tools** (any typed Python fn → tool, docstring = schema) | `ReasoningProvider` methods wired by hand |
| **`McpToolset`** — managed MCP connection, tools auto-discovered | `adapters/mongo_mcp.py` per-request `npx` subprocess (the thing that crashes, `11` §1) |
| **Multi-agent**: `sub_agents`, agent transfer/delegation; `SequentialAgent` / `ParallelAgent` / `LoopAgent` | "three labeled code paths" in one service |
| **Sessions + State** | `pod_conversations` + ad-hoc dicts |
| **Memory** (`MemoryService` / Vertex **Memory Bank**) | `agent_memories` collection + custom upsert |
| **Runtime + tracing/eval** (Agent Runtime / Agent Engine) | none (request/response FastAPI only) |
| **A2A (Agent2Agent)** for cross-agent / cross-process calls | none (no real agent-to-agent) |

ADK is the **code-first member of the Google Cloud Agent Builder / Gemini Enterprise Agent Platform**
family, which is why `05-hackathon-architecture.md` §2 chose it for compliance in the first place. It is
**already a dependency** — wiring it is an integration task, not a new install.

### Where the other frameworks fit (so the choice is informed)

| Framework | What it is | Relevance to BOB |
|---|---|---|
| **Google ADK** | Google's agent framework; Gemini-native; A2A + MCP + Agent Runtime | **Primary pick** — compliance + already in deps |
| **LangGraph** | Graph/state-machine agent orchestration | ADK can call LangGraph/LangChain tools; good if you want explicit graph control. Extra dep, not Google-native |
| **OpenAI Agents SDK** | OpenAI's agent loop + handoffs | Off-limits: hackathon requires Gemini as the only model |
| **CrewAI** | Role-based multi-agent crews | ADK can wrap CrewAI tools (`CrewaiTool`); concept overlaps but adds a dependency |

**Recommendation:** standardize on **ADK**. It is the only option that simultaneously (a) provides
structured agents + tools, (b) satisfies the "Gemini + Agent Builder" rule, (c) is already declared, and
(d) ships A2A + MCP + a managed runtime for the autonomy goal. §2A explains *why ADK over CrewAI/LangGraph*
and proves the choice is rules-compliant.

---

## 2A. CrewAI vs. LangGraph vs. ADK — and what the hackathon rules actually allow

You explored **CrewAI** and **LangGraph** earlier. They are both legitimate, popular ways to get
"structured agents with tools," so the question is (1) do the rules permit them, and (2) are they the right
call for BOB. Short answer: **permitted, but ADK wins for BOB.**

### 2A.1 Are orchestration frameworks even allowed? — Yes (with one nuance)

The relevant rule text from `docs/03-hackathon-guide.md`:

| Rule (from the guide) | What it actually restricts | Effect on CrewAI/LangGraph |
|---|---|---|
| §"AI & technology restrictions": *"Required: Google Cloud AI (Gemini…). **Not allowed: Other third-party AI tools**; competing cloud platforms; competing partner products."* | Restricts the **AI model / inference provider** — you must reason with **Gemini**, not OpenAI/Anthropic/etc. | ✅ CrewAI/LangGraph are **orchestration libraries, not AI models** — fine, *as long as the model is Gemini* |
| §"What You Must Build": *"powered by **Gemini** and **Google Cloud Agent Builder**"* | Two required ingredients: the model **and** the build environment | ⚠️ A framework satisfies neither by itself; you must still use **Gemini** and show **Agent Builder/Agent Platform** usage |
| Phase 4 resource: *"Agent Runtime (Python agents; **LangChain/LlamaIndex/ADK**)"* | Google **explicitly supports** these frameworks on Agent Runtime | ✅ Using LangChain/LangGraph/LlamaIndex on Agent Runtime is sanctioned |
| MongoDB partner blurb: *"production-grade AI … while remaining completely **framework-agnostic**."* | Partner track is indifferent to framework | ✅ No partner conflict |
| §"competing … products" | No services that compete with Google Cloud / your partner | ⚠️ Avoid the frameworks' **paid clouds** (LangSmith/LangGraph Platform, CrewAI Enterprise) as the *runtime*; the **OSS libraries are fine**, deployed on Cloud Run / Agent Runtime |

**Verdict:** CrewAI and LangGraph are **allowed**. The only real constraints are: keep **Gemini** as the
sole model, demonstrate **Agent Builder / Agent Platform** (ADK, Agent Runtime, or Cloud Run counts —
see the Arize track note: *"Visual Agent Builder alone is not sufficient; Gemini CLI, Agent Platform SDK,
Google ADK, Agent Runtime, or Cloud Run"* are the accepted code-owned runtimes), and don't lean on a
competing managed cloud.

### 2A.2 Feature & fit comparison

| Dimension | **Google ADK** | **LangGraph** | **CrewAI** |
|---|---|---|---|
| Mental model | Agents + tools + sub-agents/workflow agents | **Graph** of nodes/edges with explicit shared state | **Crew** of role-playing agents + tasks |
| Structured agent + tools | ✅ native (`LlmAgent`, fn tools) | ✅ via LangChain tools | ✅ role/goal/tools |
| Multi-agent | ✅ sub-agents, transfer, `Sequential/Parallel/Loop` | ✅ via graph topology (very explicit control) | ✅ crews/hierarchical process |
| Agent-to-agent protocol | ✅ **A2A** (cross-process) | ⚠️ in-graph only (no native cross-process A2A) | ⚠️ in-crew only |
| Gemini support | ✅ first-class | ✅ via `langchain-google-genai` | ✅ via LiteLLM/Google |
| MCP support | ✅ **`McpToolset`** (fixes BOB's MCP bug) | ⚠️ via adapters | ⚠️ via adapters |
| "Agent Builder" compliance | ✅ **native Google path** | ⚠️ allowed on Agent Runtime, but weaker story | ⚠️ allowed, weakest story |
| Managed runtime / autonomy | ✅ **Agent Runtime**, Memory Bank, tracing, eval | partial (deploy yourself / Agent Runtime) | partial |
| Already in BOB deps | ✅ `google-adk` present | ❌ new dep | ❌ new dep |
| Best at | Google-native multi-agent + autonomy + MCP | **deterministic, complex control flow / cyclic graphs** | fast role-play multi-agent prototypes |

### 2A.3 Recommendation for BOB

**Use ADK as the spine.** Reasons, in order of weight:

1. **Compliance:** ADK is the native "Agent Builder family" runtime → strongest answer to "powered by
   Gemini *and* Agent Builder." CrewAI/LangGraph satisfy "Gemini" but make the "Agent Builder" claim
   thinner, which is a needless risk in front of Google judges.
2. **Already a dependency** (`requirements.txt`) — zero install/learning-curve tax vs. adopting a new
   framework the day before the deadline.
3. **`McpToolset` directly fixes** the current MCP crash (`11` §1) — a framework swap to CrewAI/LangGraph
   would leave you re-solving MCP wiring.
4. **A2A** gives real cross-process agent-to-agent contact (the "agents talk to each other" goal); the
   others keep multi-agent *inside* one process.

**When a framework *would* be worth it (post-hackathon or if a specific need appears):**

- **LangGraph** — adopt it *inside* an ADK tool if BOB needs **complex, cyclic, deterministic control
  flow** (e.g., a multi-step approval state machine with retries/branches). ADK can call a LangGraph graph
  as a tool; you keep ADK for compliance + A2A + MCP and use LangGraph only where its explicit state graph
  is clearly better. This is the one combination worth remembering: **ADK outer, LangGraph inner.**
- **CrewAI** — only if the team is already fluent in it and wants fast role-play agents; ADK can wrap
  CrewAI tools (`CrewaiTool`). For BOB it adds dependency surface without a distinct payoff over ADK's own
  multi-agent primitives. Not recommended for this hackathon.

> **Bottom line:** Frameworks are not against the rules; ADK is simply the lowest-risk, highest-compliance
> path for BOB, and it can **absorb** LangGraph/CrewAI tools later if a real need shows up. Do **not** swap
> spines under the deadline.

---

## 3. Benefits of adopting ADK

1. **Fixes the compliance narrative.** `11` §5 flags that judges expect "Gemini + Agent Builder"; today it
   is raw `google-genai`. One real `LlmAgent` + `McpToolset` makes the claim true.
2. **Fixes the MCP crash for free.** ADK's `McpToolset` holds a managed MCP session and auto-discovers
   tools, eliminating the per-request `npx` spawn that throws `BrokenResourceError` (`11` §1).
3. **Real tool-calling instead of keyword routing.** The Pod stops guessing intent with regex; the model
   *decides* which tool to call (share update vs. answer locally vs. ask Brain) — directly closing the
   "every message goes to the Brain" gap (`11` §3).
4. **Native multi-agent primitives.** `sub_agents`, agent transfer, and `SequentialAgent`/`ParallelAgent`/
   `LoopAgent` express the Pod/Brain/Worker topology as first-class objects instead of labels.
5. **Built-in sessions + Memory Bank.** Long-term, per-user memory becomes a managed service instead of
   bespoke `agent_memories` upserts.
6. **Autonomy via Agent Runtime.** Deploy agents as managed `reasoningEngine` resources that can run
   background/streaming workloads — the substrate for autonomous workers
   ([quickstart](https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk)).
7. **Observability + evaluation** out of the box (agent traces, eval, Example Store) — useful for tuning
   extraction and for the demo's "look inside the agents" story.
8. **Swap-safe.** ADK keeps the agent *definition* (role, instruction, tools, policy) separate from the
   runtime — exactly the "agents are configuration, not code lock-in" principle in
   `04-full-product-architecture.md` §1.

**Costs / risks to weigh:** ADK has a learning curve under a deadline (the reason `05` §2 kept a
`google-genai` fallback). Deploying to Agent Runtime adds a managed resource (staging bucket, IAM roles:
`aiplatform.user`, `storage.admin`). Mitigation in §9.

---

## 4. Can ADK be used *together* with what we have?

Yes — ADK is additive, not a rewrite. It coexists with every current piece:

| Existing piece | How it composes with ADK |
|---|---|
| **Pure `core/` logic** (`pipeline.ingest_update`, `brain.ask_company_brain`, `workers/blocker_monitor`) | Wrap each as an **ADK function tool**. The pure functions don't change; ADK just calls them. This is why the "pure core + ports" design (`10`, RelAi A1) pays off now. |
| **`google-genai`** (`adapters/gemini_client.py`) | Keep it. ADK uses Gemini under the hood; you can run direct `google-genai` calls for deterministic extraction/fallback while ADK drives the conversational agent loop. Migrate incrementally. |
| **MongoDB MCP** (`adapters/mongo_mcp.py`) | Replace the hand-rolled stdio client with ADK **`McpToolset`** pointed at `mongodb-mcp-server`. Same server, managed lifecycle. |
| **`MemoryStore` / `ReasoningProvider` ports** (`core/ports.py`) | Unchanged. ADK tools call through the same ports; adapters stay swappable. |
| **Pydantic models** (`core/models.py`) | Become ADK tool input/output schemas and structured-output contracts. |
| **Demo fallback + replay** (`adapters/demo_fallback.py`, `core/demo_replay.py`) | Keep as the safety net (RelAi A3/A4). ADK agent runs when live; fallback runs when `USE_DEMO_FALLBACK=true` or ADK/Gemini errors. |
| **FastAPI** (`app/main.py`) | Stays the HTTP gateway. It calls an ADK `Runner` (local) or an Agent Runtime endpoint instead of `handle_pod_message()`. |
| **A2A / other frameworks** | ADK exposes/consumes **A2A** agents and can wrap **LangChain/LangGraph/CrewAI** tools — so future agents in any framework can still talk to BOB's agents. |

**Pattern:** ADK is the *agent runtime + tool layer*; your `core/` is the *domain*; adapters remain the
*I/O*. Nothing in `core/` should import ADK directly — only a thin `adapters/adk_agents.py` wires
ADK ↔ tools, exactly like `mongo_mcp.py` is the only file importing `mcp`.

---

## 5. Agent-to-agent communication (the "talk to each other" requirement)

Today there is no agent-to-agent messaging — the Pod just calls Brain functions in-process. Two ADK
mechanisms enable real inter-agent contact:

### 5a. In-process: ADK sub-agents + agent transfer
Within one runtime, a parent agent can **delegate** to `sub_agents` (the model decides to "transfer" to a
specialist), or compose them with workflow agents (`Sequential`/`Parallel`/`Loop`). Use this for
Brain ⇄ Workers and Brain → specialist reasoning.

### 5b. Cross-agent / cross-process: A2A (Agent2Agent) protocol
A2A is the open protocol (in the ADK family, see *Agent2Agent* in the ADK docs) for one agent to call
another **independently deployed** agent via its published *agent card*. Use this so each **Pod is its own
agent** (its own identity, memory scope, tools) and Pods talk to the Brain — and to each other *only
through the Brain* — over A2A. This preserves BOB's governance rule ("all cross-agent traffic routes
through the Company Brain", `04` §1.5) while making the agents genuinely separate processes/identities.

```
Pod(Ahmad)  --A2A request-->  Company Brain  --A2A request-->  Pod(Sara)
   ^                              | (permission check, audit)        |
   └────────── A2A response ──────┴──────── A2A response ───────────┘
```

The Brain is the **A2A hub**: it authenticates the caller, checks permission/scope, fans out to the right
Pod or Worker, merges results, and audits the exchange — no uncontrolled peer-to-peer chatter.

### 5c. Demo-safe shortcut: *simulated* agent-to-agent dialogue (RelAi pattern)
Real A2A (5b) is the production goal, but it is the riskiest thing to wire under a deadline. RelAi shipped a
convincing "agents talking to each other" demo with **zero agent infrastructure**: a single Gemini call
(`simulateConversation`, Pro, temp 0.7) generated a 4–8 turn **alternating dialogue between two agents**
plus a `should_meet` decision. The UI animated it as two agents negotiating; judges read it as multi-agent.

For BOB, the equivalent is a `simulate_pod_dialogue(pod_a, pod_b, topic)` tool: e.g., when the Brain needs
Sara's spec ETA for Ahmad's blocker, one Gemini call produces *"Ahmad's Pod ↔ Sara's Pod"* turns
("Can you confirm specs by 3 PM?" / "Yes, on track"), surfaced in the activity feed. **Recommendation:**
build the simulated path first (reliable, demo-grade), put real A2A behind it as the production upgrade
(§8 M6), and label both as "Pod-to-Pod via Company Brain" so the narrative is honest either way.

---

## 6. Autonomy (the "work autonomously" requirement)

"Autonomous" for BOB means workers that act **without a human pressing a button**, on a schedule or in
reaction to events, then escalate to humans only for approval. ADK + Agent Runtime provide the substrate:

| Need | Mechanism |
|---|---|
| Long-running / background agent | Deploy agent as a `reasoningEngine` on **Agent Runtime** (`client.agent_engines.create(...)`, per the quickstart) — managed, scalable, supports streaming/background queries |
| Repeating monitoring loop | ADK **`LoopAgent`** (e.g. Blocker Monitor re-scans until no open high-risk blockers) |
| Scheduled triggers | Cloud Scheduler → Cloud Run/Agent Runtime endpoint that invokes the worker agent (e.g. every 15 min) |
| Event-driven triggers | On new `work_update`/`blocker`, enqueue a Worker run (Pub/Sub or an in-app emit) |
| Persistent memory across runs | **Memory Bank** (managed) or the existing `agent_memories` collection |
| Human-in-the-loop safety | Autonomy is *propose-then-approve* per `04` §1.6: workers may read/analyze autonomously but **proposed actions** (messages, status changes) require human approval |

This keeps the hackathon-safe principle (no fragile always-on infra for the demo) while giving a credible
autonomous path: for the demo, autonomy is a scheduled/looped Worker that produces findings + proposals;
in production it runs continuously on Agent Runtime.

---

## 7. Finalized target architecture — real multi-agent, inter-agent, autonomous

### 7.1 Topology

```txt
                       ┌─────────────────────────────────────────────┐
        Slack / Web ──▶│  L1 Channels  →  L2 FastAPI Gateway (A2A in) │
                       └───────────────┬─────────────────────────────┘
                                       │  A2A
            ┌──────────────────────────▼───────────────────────────┐
            │            COMPANY BRAIN  (ADK LlmAgent, root)        │
            │  • A2A hub: authn + permission + audit                │
            │  • tools: McpToolset(mongodb), query_graph,           │
            │           propose_action, notify_pod                  │
            │  • sub_agents / A2A peers: Pods, Workers              │
            └───┬───────────────────────┬───────────────────┬──────┘
        A2A     │                A2A     │            transfer│ / Loop
    ┌───────────▼─────────┐   ┌──────────▼────────┐   ┌───────▼──────────────┐
    │ POD AGENT (per user)│   │ POD AGENT (Sara…) │   │ WORKER AGENTS         │
    │ ADK LlmAgent        │   │ …one per employee │   │ ADK LoopAgent(s)      │
    │ • private memory    │   │                   │   │ • Blocker Monitor     │
    │ • decides local vs  │   │                   │   │ • Deadline Monitor    │
    │   delegate (tools)  │   │                   │   │ • autonomous on       │
    │ • tools: share_     │   │                   │   │   Agent Runtime +     │
    │   update, ask_brain │   │                   │   │   Cloud Scheduler     │
    └─────────┬───────────┘   └───────────────────┘   └───────────┬──────────┘
              │ tools (function + McpToolset)                       │ findings + proposals
              ▼                                                     ▼
    ┌───────────────────────────────────────────────────────────────────────┐
    │  L6 MEMORY:  MongoDB Atlas (shared work memory + company_graph)         │
    │             via MongoDB MCP Server  ·  Memory Bank (per-pod long-term)  │
    └───────────────────────────────────────────────────────────────────────┘
       Reasoning: Gemini 2.5 Flash (extract/route) + 2.5 Pro (Brain answers)
       Deploy:    Agent Runtime (agents) + Cloud Run (gateway) + Cloud Scheduler
```

### 7.2 Agent roster

| Agent | ADK type | Identity | Tools | Memory scope | Autonomy |
|---|---|---|---|---|---|
| **Pod Agent** (1 / employee) | `LlmAgent` | own A2A card | `share_update`, `ask_company_brain` (A2A→Brain), `recall_private_memory` | private (Memory Bank) + own shared | reactive (user-triggered); *decides* local vs delegate |
| **Company Brain** | `LlmAgent` (root/orchestrator) | A2A hub | `McpToolset(mongodb)`, `query_graph`, `propose_action`, `route_to_pod` (A2A), `dispatch_worker` | all shared + company graph; **never** private | reactive + coordinates workers |
| **Blocker Monitor** | `LoopAgent` | internal/A2A | `detect_blocker_issues` (deterministic), `phrase_finding`, `write_finding`, `propose_follow_up` | read shared/graph; write findings | **autonomous** (scheduled/loop) |
| **Deadline Monitor** (future) | `LoopAgent` | internal/A2A | deterministic deadline scan + propose | read shared/graph | autonomous |

### 7.3 Communication rules (governance preserved)
- **Pod → Brain:** A2A `WorkSignal` / `Question`. The Pod model decides *whether* to call this tool.
- **Brain → Pod:** A2A `ContextRequest` / `Notification` (e.g. "ask Sara's pod for spec ETA").
- **Pod ⇄ Pod:** **forbidden directly**; always brokered by the Brain (authn + permission + audit).
- **Worker → Brain:** `Finding` + `ProposedAction`; Brain decides who is notified.
- **Every A2A hop is audited** into the `activity` collection → powers the live feed and the
  "Pod decided: delegated vs local" trace that `11` §3 asks for.

### 7.4 Autonomy loop (Blocker Monitor example)
```
Cloud Scheduler (every 15m)
   → Agent Runtime: BlockerMonitor LoopAgent
       1. detect_blocker_issues(since_hours=48)      # deterministic (no LLM)  — RelAi A5
       2. for each issue: phrase_finding() (Gemini)   # wording only
       3. write_finding() → MongoDB
       4. propose_follow_up() → ProposedAction (NOT sent)
       5. A2A → Company Brain: "3 findings, 1 high risk"
   → Brain notifies the owning Pod; human approves the draft before anything is sent
```

This is **autonomous detection + human-approved action** — safe for both demo and production.

---

## 8. Migration path from today's code (concrete)

Maps onto current files; each step is independently shippable and keeps the demo working throughout.

| Step | Change | Files | RelAi/ADK principle |
|---|---|---|---|
| **M1** | Replace per-request MCP with **`McpToolset`** in a new `adapters/adk_tools.py`; keep `mongo_direct` as fallback | `adapters/adk_tools.py` (new), retire `mongo_mcp.py` per-request spawns | Fixes `11` §1 |
| **M2** | Wrap `core/` functions as ADK tools (`share_update`, `ask_company_brain`, `detect_blocker_issues`, `propose_follow_up`) | `adapters/adk_tools.py` | "pure core as tools" (§4) |
| **M3** | Build **Company Brain** as an ADK `LlmAgent` with those tools + `McpToolset`; FastAPI `/api/ask` calls the ADK `Runner` instead of `ask_company_brain` directly | `adapters/adk_agents.py` (new), `app/main.py` | §2, compliance |
| **M4** | Replace `pod_agent.classify_intent()` regex with a **Pod `LlmAgent`** whose tools are `share_update` + `ask_company_brain`; the model decides routing; log `pod_decision` events | `core/pod_agent.py` → thin caller; `adapters/adk_agents.py` | Fixes `11` §3 |
| **M5** | Add **task completion + blocker resolution** as a tool (upsert task→`done`, resolve blocker) so "Sara finished" works | `core/pipeline.py`, `adapters/mongo_direct.py`, `prompts/extraction.md` | Fixes `11` §2 |
| **M6** | Make Pods **separate A2A agents** (own card + Memory Bank scope); Brain becomes the A2A hub | `adapters/adk_agents.py` | §5b |
| **M7** | Deploy **Blocker Monitor** as a `LoopAgent` on **Agent Runtime** + Cloud Scheduler trigger | `core/workers/blocker_monitor.py`, `scripts/deploy_cloud_run.sh` (+ agent engine create) | §6 |

`core/ports.py` and `core/models.py` stay stable; only a thin ADK adapter layer is added — the
ports-&-adapters boundary from `04` §1 is what makes this incremental.

---

## 9. Hackathon-pragmatic scope vs. full vision

Under the deadline, do **not** build all of §7. Build the minimal slice that makes the multi-agent story
*real* and *demonstrable*, and keep the rest as the documented roadmap.

**Minimum viable "real agents" for submission (in priority order):**
1. **M1 + M3** — one **ADK Company Brain `LlmAgent` + `McpToolset`** (fixes compliance *and* the MCP crash;
   highest judging value).
2. **M4** — **Pod `LlmAgent`** with real tool-decided routing (kills the "everything goes to Brain" gap and
   the over-promise in `11`).
3. **M5** — task completion/blocker resolution (fixes the visible Sara bug).
4. **M7-lite** — Blocker Monitor as a `LoopAgent` invoked by the existing "Run scan" button (call it
   "autonomous scan"); add Cloud Scheduler only if time remains.

**Keep as safety nets throughout:** demo fallback + replay (`adapters/demo_fallback.py`,
`core/demo_replay.py`) and `USE_DEMO_FALLBACK` — so an ADK/Gemini hiccup never kills the live demo
(RelAi A3/A4). If ADK eats >2–3h, the `05` §2 `google-genai` fallback remains valid; document ADK as the
production path.

**Full vision (post-hackathon):** per-user A2A Pods with Memory Bank, multiple autonomous Workers on Agent
Runtime with Cloud Scheduler, permissioned propose-then-approve everywhere, and the external Context API as
A2A/MCP endpoints other companies' agents call.

---

## 10. References

- Google ADK on Agent Runtime — quickstart (agent + tool + deploy):
  https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk
- Gemini Enterprise Agent Platform: Agent Runtime (deploy/scale), Memory Bank (long-term memory),
  Sessions, A2A / Agent2Agent, ADK `McpToolset` — see the same docs site's *Build → Create agents →
  Frameworks → ADK* and *Scale → Agent Runtime / Memory Bank* sections.
- LangGraph (OSS): https://langchain-ai.github.io/langgraph/ · CrewAI (OSS): https://docs.crewai.com/ ·
  ADK + CrewAI/LangChain tool interop and A2A: https://google.github.io/adk-docs/
- **Hackathon rules** (framework/model restrictions): `docs/03-hackathon-guide.md` §"AI & technology
  restrictions", §"What You Must Build", Phase 4 ("Agent Runtime — LangChain/LlamaIndex/ADK"), and the
  MongoDB "framework-agnostic" partner note.
- **RelAi multi-agent decision** (it had *no* framework plan): `RelAi/ARCHITECTURE.md` §1 (non-goals),
  §2 (one process / no FastAPI), §7 (five logical agents → 3 calls); `RelAi/Idea.md` (Next.js over Python).
- BOB internal: `04-full-product-architecture.md` (ports & adapters, governance), `05-hackathon-architecture.md`
  §2 (ADK compliance decision + fallback), `11-pod-agent-review-and-gaps.md` (current gaps),
  `../../learnings-from-relai/02-what-relai-did-right.md` (A1 pure orchestrator, A3 safe fallback,
  A4 demo replay, A5 deterministic logic).
