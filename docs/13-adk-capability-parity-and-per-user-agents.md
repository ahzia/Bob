# BOB — ADK Capability Parity & Real Per-User Agents (Recommendation)

> **Date:** June 10, 2026
> **Reads with:** `12-agent-framework-and-multi-agent-architecture.md` (framework choice + finalized
> architecture), `11-pod-agent-review-and-gaps.md` (current pods are a keyword router, not agents),
> `04-full-product-architecture.md` (governance: all cross-agent traffic via the Brain).
> **Questions this answers:** *Can ADK do everything CrewAI / LangChain can? If so, can we build a real
> agent per user — alongside the Company Brain?*

---

## TL;DR

1. **For agent orchestration: yes — ADK can do everything you'd use CrewAI or LangChain/LangGraph for.**
   Every multi-agent pattern (roles, crews, sequential/hierarchical processes, tools, memory, cyclic
   control) maps onto ADK primitives. ADK goes *further* with **A2A** (cross-process agent-to-agent) and
   **`McpToolset`** (the thing that fixes BOB's current MCP crash).
2. **One honest nuance:** LangChain has a *larger integration catalog* (loaders, retrievers, vector-store
   connectors) and LangGraph offers lower-level graph/checkpoint control. ADK's orchestration is fully
   capable; its connector catalog is smaller — **but ADK can wrap LangChain (`LangchainTool`) and CrewAI
   (`CrewaiTool`) tools**, so you keep their ecosystems on the Google-native, compliant spine. Net: you
   lose nothing practical.
3. **Yes, build a real agent per user.** With ADK each user gets a genuine agent — own persona, own
   **private memory (namespaced by `user_id`)**, own **scoped tools**, own reason→act loop where the
   *model* (not regex) decides local-vs-delegate. This replaces today's keyword router (`11` §3).
4. **Recommendation:** ship **Pattern A — per-user agent *instances* + per-user memory namespacing**
   (real agents, cheap, hours to build). Keep **Pattern B — separately deployed A2A agents** as the
   documented production upgrade.

---

## 1. ADK ↔ CrewAI / LangChain capability map

| Capability | CrewAI / LangChain | ADK equivalent | Parity |
|---|---|---|---|
| Role-playing agent (role/goal/persona) | CrewAI `Agent` | `LlmAgent(instruction=…, model=…)` | ✅ |
| Crew / team of agents | CrewAI `Crew` | Coordinator `LlmAgent` + `sub_agents` | ✅ |
| Sequential / hierarchical process | CrewAI process | `SequentialAgent` / `ParallelAgent` / `LoopAgent` / agent transfer | ✅ |
| Tools | LangChain tools | Python fns as tools, `McpToolset`, OpenAPI tools | ✅ |
| State graph / cyclic, branchy control | LangGraph graph | Workflow agents + callbacks, **or nest a LangGraph graph inside an ADK tool** | ✅ (nest if very complex) |
| Short- & long-term memory | LangChain memory | Sessions + State + **Memory Bank** | ✅ |
| Pre-built integrations (loaders, retrievers, vector stores) | **LangChain (largest catalog)** | smaller native catalog, **but wraps LangChain/CrewAI tools** | ⚠️ borrow via wrappers |
| Cross-process agent-to-agent | (not native) | **A2A (Agent2Agent)** | ✅ ADK is ahead |
| Managed runtime + tracing + eval | deploy yourself / partial | **Agent Runtime**, Memory Bank, traces, eval | ✅ ADK is ahead |
| Hackathon "Agent Builder" compliance | weaker story | native Google path | ✅ ADK is ahead |

**Verdict:** for BOB's needs (per-user agents + Company Brain + tools + MongoDB MCP + Gemini + autonomy),
ADK is not merely sufficient — it is the better fit. Use LangGraph only *inside* an ADK tool if a genuinely
complex deterministic state machine appears (the "ADK outer, LangGraph inner" note in `12` §2A.3).

---

## 2. Real per-user agents — two patterns

This is the upgrade from "simulated pods" (`05-hackathon-architecture.md`) / keyword router (`11` §3) to
genuine agents. What makes an agent *real* is not a separate server — it is **its own persona + its own
private memory scope + its own scoped tools + its own decision loop.**

### Pattern A — per-user agent *instances* (recommended for the hackathon)

One service; instantiate a distinct Pod agent per `user_id`, each bound to that user's private memory and
permission scope.

```python
from google.adk.agents import LlmAgent

def build_pod_agent(user: dict) -> LlmAgent:
    return LlmAgent(
        name=f"pod_{user['id']}",
        model="gemini-2.5-flash",
        instruction=(
            f"You are {user['name']}'s personal work agent ({user['role']}). "
            "Check private memory first. Decide whether to answer locally or to "
            "delegate to the Company Brain. Never expose private notes or another "
            "person's private data."
        ),
        # tools are bound to THIS user's scope (memory + permitted integrations only)
        tools=[recall_private_memory, share_update, ask_company_brain],
    )
```

- **Real separation comes from memory namespacing:** private memory keyed by `user_id` (Memory Bank
  namespace, or the existing `agent_memories` partition). Pod A can never read Pod B's private scope.
- **Real agency comes from tool-calling:** the model decides `recall_private_memory` vs `share_update` vs
  `ask_company_brain` — not the `classify_intent()` regex in `pod_agent.py` today.
- **Cost:** instantiating N agent objects is cheap; you are not deploying N servers.

### Pattern B — separately deployed agents + A2A (production upgrade)

Each Pod is its own deployed `reasoningEngine` on **Agent Runtime** with an **A2A agent card**; the Brain
calls Pods over A2A. True process-level isolation and independent autonomy — higher ops cost. Use
post-hackathon, or for just 1–2 demo users to show the architecture is real.

| | Pattern A (instances) | Pattern B (A2A deployed) |
|---|---|---|
| "Real agent" (persona + private memory + scoped tools + loop) | ✅ | ✅ |
| Process isolation | ❌ (in-process) | ✅ |
| Independent deploy/scale per user | ❌ | ✅ |
| Ops cost / setup time | Low (hours) | High |
| Hackathon fit | **Best** | Demo 1–2 users only |

---

## 3. How the Company Brain coordinates them (governance preserved)

The Brain is the coordinator/hub for both patterns. **Pod ↔ Pod is always brokered by the Brain**
(authenticate caller → check permission/scope → fan out → merge → audit) — no direct peer-to-peer chatter,
per `04-full-product-architecture.md` §1.5.

```python
company_brain = LlmAgent(
    name="company_brain",
    model="gemini-2.5-pro",
    instruction=(
        "Central company context + governance. Broker every Pod-to-Pod request, "
        "enforce permission scope, and audit each exchange to the activity log."
    ),
    tools=[mongodb_mcp_toolset, query_graph, propose_action, route_to_pod],
    sub_agents=[...],   # Pattern A: Pods as sub-agents · Pattern B: Pods as A2A peers
)
```

- **Pod → Brain:** `share_update` / `ask_company_brain` (Pattern A: tool/sub-agent call · Pattern B: A2A).
- **Brain → Pod:** `route_to_pod` for context requests ("ask Sara's pod for spec ETA") + notifications.
- **Every hop audited** into the `activity` collection → powers the live feed and the
  "Pod decided: local vs delegated" trace that `11` §3 asks for.
- **Demo-safe shortcut:** if real Pod↔Pod is too risky under the clock, use the *simulated dialogue*
  pattern (`12` §5c) — one Gemini call renders "Ahmad's Pod ↔ Sara's Pod" turns — and upgrade to real A2A
  later.

---

## 4. Recommendation & where it slots into the plan

1. **Adopt ADK as the single agent spine** (already in `requirements.txt`; compliance + `McpToolset` +
   A2A). Do **not** add CrewAI/LangChain as a second framework; wrap their tools only if a specific
   integration is needed (`12` §2A.3).
2. **Build real per-user Pod agents via Pattern A** — replace `core/pod_agent.py`'s keyword router with a
   `build_pod_agent(user)` factory + per-user private-memory namespacing. This is the concrete form of
   migration steps **M4** (Pod `LlmAgent`) and **M6** (per-user memory) in `12` §8.
3. **Keep the Company Brain as the audited A2A/sub-agent hub** (M3) and Workers as autonomous `LoopAgent`s
   (M7) — `12` §7.
4. **Sequence for the deadline:** M1 (`McpToolset`) → M3 (Brain `LlmAgent`) → **M4/M6 (per-user Pods,
   Pattern A)** → M5 (task completion) → M7-lite (autonomous scan). Pattern B (deployed A2A Pods) is
   post-hackathon.
5. **Always keep the safety nets** (`USE_DEMO_FALLBACK`, demo replay) so an ADK/Gemini hiccup never kills
   the live demo (`12` §9, RelAi A3/A4).

> **Bottom line:** ADK covers everything BOB would want from CrewAI/LangChain (and adds A2A + MCP +
> managed runtime). Real per-user agents are absolutely doable — make each user a scoped `LlmAgent` with
> namespaced private memory (Pattern A) now, and graduate to independently deployed A2A Pods (Pattern B)
> when BOB becomes a product.

---

## 5. References

- ADK docs (agents, tools, multi-agent, A2A, LangChain/CrewAI tool wrappers): https://google.github.io/adk-docs/
- ADK on Agent Runtime (deploy real agents): https://docs.cloud.google.com/gemini-enterprise-agent-platform/build/runtime/quickstart-adk
- Internal: `12-agent-framework-and-multi-agent-architecture.md` (§2A framework choice, §5 agent-to-agent,
  §7 architecture, §8 migration), `11-pod-agent-review-and-gaps.md` (current pod gaps),
  `04-full-product-architecture.md` (governance).
