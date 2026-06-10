# BOB — Full Product Architecture (Technology-Agnostic)

> This document defines the **target architecture** for the full BOB product (Company AI Operating System).
> It is intentionally **technology-agnostic**: every layer is defined as an interface (a "port"), and every
> concrete technology (Gemini, MongoDB, Slack, …) is an **adapter** that can be replaced.
>
> The hackathon MVP (see `05-hackathon-architecture.md`) implements a thin vertical slice of this
> architecture. Nothing built for the hackathon should violate the boundaries defined here.

---

## 1. Architectural Principles

1. **Ports & Adapters (Hexagonal).** Core domain logic never imports a vendor SDK directly. It depends on
   interfaces; adapters implement them.
2. **Agents are configuration + tools, not code lock-in.** An agent is defined by its role, instructions,
   memory scopes, and tool grants — independent of the runtime that executes it.
3. **Tools speak MCP.** All agent-to-system capabilities are exposed as MCP-style tools. MCP is an open,
   vendor-neutral protocol, so the tool layer is portable by design.
4. **Memory is scoped and permissioned at the schema level**, not as an afterthought. Private memory and
   shared work memory are different stores (or partitions) with different access rules.
5. **All cross-agent communication flows through the Company Brain.** No uncontrolled peer-to-peer agent
   chatter. This gives governance, auditability, and permission safety.
6. **Human-in-the-loop by default.** Agents propose; humans approve. Autonomy is granted per-action-type
   via policy, never globally.
7. **Every write is auditable.** Source, actor, timestamp, and confidence on every record.

---

## 2. Layer Overview

```txt
┌─────────────────────────────────────────────────────────────────┐
│  L1 · CHANNEL LAYER (interfaces to humans)                      │
│  Slack · Web · Email · Mobile · Browser ext · Calendar · …      │
└──────────────────────────┬──────────────────────────────────────┘
                           │  ChannelAdapter port
┌──────────────────────────▼──────────────────────────────────────┐
│  L2 · API / GATEWAY LAYER                                       │
│  AuthN/AuthZ · routing · rate limiting · session context        │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│  L3 · AGENT ORCHESTRATION LAYER                                 │
│                                                                 │
│   ┌────────────────┐   ┌──────────────────┐   ┌──────────────┐  │
│   │ Personal Agent │◄──┤  COMPANY BRAIN   ├──►│ Worker Agents│  │
│   │ Pods (1/user)  │   │  (central agent) │   │ (specialized)│  │
│   └────────────────┘   └──────────────────┘   └──────────────┘  │
│            ▲  all inter-agent traffic routes through Brain  ▲   │
└────────────┼─────────────────────┬───────────────────────────┼──┘
             │ ReasoningProvider   │ ToolRegistry (MCP)         │
┌────────────▼─────────────┐ ┌─────▼──────────────────────────────┐
│  L4 · REASONING LAYER    │ │  L5 · TOOL LAYER (MCP)             │
│  LLM provider interface  │ │  memory tools · integration tools  │
│  (extract/reason/generate│ │  action tools · context tools      │
└──────────────────────────┘ └─────┬──────────────────────────────┘
                                   │ MemoryStore / Connector ports
┌──────────────────────────────────▼──────────────────────────────┐
│  L6 · MEMORY LAYER                 L7 · INTEGRATION LAYER       │
│  private memory   shared memory    Jira · GitHub · Calendar ·   │
│  company graph    vector memory    Drive · CRM · Support · …    │
└─────────────────────────────────────────────────────────────────┘
┌─────────────────────────────────────────────────────────────────┐
│  L8 · GOVERNANCE LAYER (cross-cutting)                          │
│  permissions · consent · audit log · retention · observability  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 3. The Layers in Detail

### L1 — Channel Layer

How humans talk to BOB. Each channel implements the same `ChannelAdapter` port:

```txt
ChannelAdapter
  receiveMessage(rawEvent) -> InboundMessage {userRef, text, channel, threadRef, ts}
  sendMessage(OutboundMessage) -> deliveryReceipt
  requestApproval(ProposedAction) -> ApprovalResult
```

Planned channels: Slack (first), web app, email, mobile app, browser extension, desktop assistant.
A new channel requires only a new adapter — zero changes to agents or memory.

### L2 — API / Gateway Layer

Single entry point for all channels and external API consumers.

- Maps channel identity (e.g., Slack user ID) → BOB identity (`users` record)
- Enforces authentication, role-based authorization, rate limits
- Exposes the future **Context API** (Phase 5 of the roadmap): other AI agents query BOB for
  company context before acting

### L3 — Agent Orchestration Layer

Three agent types, one router. The router is the **only** message path between agents.

| Agent | Cardinality | Role | Memory access |
|---|---|---|---|
| **Personal Agent Pod** | 1 per employee | Works for the employee: day planning, reminders, standup prep, blocker tracking, sharing permissioned updates | Own private memory (RW) + own shared memory (RW) |
| **Company Brain** | 1 per company | Company-level reasoning, Q&A, coordination, graph maintenance, context provision | All shared memory (RW) + company graph (RW); **never** private memory |
| **Worker Agents** | N, spawned/scheduled by Brain | Specialized monitoring: blockers, deadlines, doc freshness, customer risk, decisions, approvals | Read shared memory/graph; write findings only |

**Agent definition contract (runtime-independent):**

```yaml
agent:
  id: company-brain
  role: "Central company context and coordination agent"
  instructions: <system prompt>
  memory_scopes: [shared_work, company_graph]
  tools: [query_company_memory, save_structured_context, ...]
  policies:
    autonomy: propose_only        # propose_only | auto_with_audit | autonomous
    escalation: notify_manager
```

This contract can be executed by any agent runtime (Google ADK / Agent Builder today; LangGraph,
OpenAI Agents SDK, or a custom loop tomorrow).

**Communication rules:**

- Pod → Brain: structured `WorkSignal` (task, blocker, decision, dependency, status…)
- Brain → Pod: `ContextRequest` ("ask Ahmad's agent for an update on X") and notifications
- Worker → Brain: `Finding` (issue detected + evidence + suggested action)
- Pod ↔ Pod: **forbidden**; routed through Brain with permission checks

### L4 — Reasoning Layer

A single `ReasoningProvider` port hides the LLM vendor:

```txt
ReasoningProvider
  extract(text, schema, context) -> StructuredData     # update -> tasks/blockers/…
  answer(question, retrievedContext, persona) -> GroundedAnswer
  summarize(records, audience) -> Summary
  propose(situation, constraints) -> ProposedAction[]
```

- Hackathon adapter: **Gemini** (required by rules).
- Future adapters: any model. Prompts live in versioned template files, not inline code, so
  swapping models means re-tuning templates, not rewriting logic.

### L5 — Tool Layer (MCP)

All capabilities agents can invoke, registered in a `ToolRegistry`. Tools are MCP servers/tools, so they
are portable across any MCP-compatible runtime.

Tool families:

- **Memory tools**: `create_work_update`, `save_structured_context`, `query_company_memory`,
  `update_company_graph`, `search_semantic_memory`
- **Action tools**: `generate_follow_up_message`, `send_notification` (gated by approval policy)
- **Worker tools**: `run_blocker_monitor`, `run_deadline_monitor`, …
- **Integration tools** (future): `jira.search_issues`, `github.get_pr_status`, `calendar.get_events`, …

### L6 — Memory Layer

Four logical stores behind one `MemoryStore` port (repository pattern):

| Store | Contents | Visibility |
|---|---|---|
| **Private memory** | personal notes, preferences, reminders | employee + their pod only |
| **Shared work memory** | updates, tasks, blockers, decisions, dependencies, deadlines | Brain + permitted roles |
| **Company graph** | typed nodes & edges: people, teams, projects, customers, policies, workflows, ownership | Brain + permitted roles |
| **Vector memory** | embeddings of updates/decisions/docs for semantic retrieval | follows source record's visibility |

```txt
MemoryStore
  put(scope, record) -> id            # every record: source, actor, ts, confidence
  get(scope, query, permissions) -> records
  graphUpsert(node|edge) / graphQuery(pattern, permissions)
  vectorSearch(scope, embedding, k, permissions)
```

- Hackathon adapter: **MongoDB Atlas** (documents + graph-as-collections + Atlas Vector Search) —
  one platform covers all four stores, which is why the MongoDB track fits.
- Future adapters: any document DB + graph DB + vector DB combination. The port doesn't change.

### L7 — Integration Layer

Connectors ingest signals from company tools (Jira, GitHub, Calendar, Drive, CRM, support desks,
meeting transcripts). Each connector implements:

```txt
Connector
  pull(since) -> WorkSignal[]         # normalized, permissioned signals
  capabilities() -> ToolDescriptor[]  # optional: exposes actions as MCP tools
```

Connectors never write to memory directly — they emit `WorkSignal`s that flow through the Brain's
extraction/validation pipeline, same as human updates.

### L8 — Governance Layer (cross-cutting)

- **Permission model**: role-based + scope-based (record visibility derives from memory scope)
- **Consent**: employees see and approve what their pod shares with the Brain
- **Audit log**: every read/write/share recorded with actor, reason, timestamp
- **Retention**: per-scope policies
- **Observability**: agent traces, tool-call logs, token/cost metrics

---

## 4. Core Data Flow (full product)

```txt
1. SIGNAL IN     employee message (any channel) or connector event
2. POD           personal agent extracts via ReasoningProvider, stores private parts,
                 produces permissioned WorkSignal
3. BRAIN INGEST  validates signal, writes shared memory, updates company graph
4. WORKERS       scheduled workers scan shared memory/graph, emit Findings
5. BRAIN ACT     merges findings, decides notify/ask/propose per policy
6. HUMAN LOOP    proposed actions go to the right human for approval via their channel
7. QUERY PATH    manager (or external AI via Context API) asks → Brain retrieves
                 permissioned context → ReasoningProvider answers grounded
```

---

## 5. What Makes This Swap-Safe

| Today (hackathon) | Port | Swap later to |
|---|---|---|
| Gemini | `ReasoningProvider` | any LLM |
| Google ADK / Agent Builder | Agent definition contract | LangGraph, custom loop, … |
| MongoDB MCP Server | `ToolRegistry` (MCP) | any MCP server |
| MongoDB Atlas | `MemoryStore` | Postgres+pgvector, Neo4j+ES, … |
| Slack / Next.js web | `ChannelAdapter` | Teams, email, mobile, … |
| Cloud Run | deployment target | any container host |

The rule for all hackathon code: **vendor SDK imports are allowed only inside adapter modules.**
Domain logic (extraction pipeline, brain reasoning flow, worker logic, permission checks) imports
only the ports.

---

## 6. Roadmap Mapping (from 01-product-overview)

| Roadmap phase | Architecture elements activated |
|---|---|
| P1 Hackathon MVP | L1 (web), L2, L3 (simulated pods + Brain + 1 worker), L4 (Gemini), L5 (MongoDB MCP), L6 (shared memory + basic graph) |
| P2 Real Agent Pods | L3 full pods, L6 private memory, L8 consent |
| P3 Tool Integrations | L7 connectors, L5 integration tools |
| P4 Context Graph | L6 graph maturity, graph queries in L5 |
| P5 Context API | L2 external API surface |
| P6 Safe Automation | L8 policy engine, L5 action tools with autonomy levels |
