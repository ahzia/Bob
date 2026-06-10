# BOB — Architecture Decision & Execution Plan

> **Date:** June 10, 2026  
> **Status:** **Approved — executing now**  
> **Reads with:** `12-agent-framework-and-multi-agent-architecture.md`, `13-adk-capability-parity-and-per-user-agents.md`, `11-pod-agent-review-and-gaps.md`, `../../startup-strategy-notes.md`  
> **Budget:** ~$300 GCP demo credits (hackathon + early post-hackathon runway)

---

## 1. Decision (TL;DR)

**We adopt Google ADK as the agent spine, Pattern A (per-user `LlmAgent` instances), with the existing FastAPI service as the API gateway.**

| Choice | Decision | Why |
|--------|----------|-----|
| Agent framework | **Google ADK** (`google-adk`) | Already in deps; hackathon compliance (Agent Builder); `McpToolset`; A2A path for production |
| Multi-agent model | **Pattern A** — per-user Pod instances + Company Brain hub | Real agents (model decides tools), hours not days; matches `13` |
| LLM access | **Gemini via ADK** (Flash for Pods, Pro for Brain extraction/Q&A) | Hackathon rule; `google-genai` kept as fallback |
| Memory | **MongoDB Atlas** (shared graph) + `agent_memories` (private per-user) | Already built; namespacing = real Pod isolation |
| MCP | **ADK `McpToolset`** for Brain reads (M1); fix stdio env in interim | Fixes broken per-request MCP crash (`11` §1) |
| Deploy | **Cloud Run** (agent-service + frontend) on GCP | Fits $300 credits; upgrade to Agent Runtime post-hackathon |
| Demo resilience | **`USE_DEMO_FALLBACK`** + demo replay | RelAI pattern — live demo never dies |

**Not doing for hackathon:** CrewAI/LangGraph as second frameworks; Pattern B (A2A-deployed Pods per user); passive capture pivot (`startup-strategy-notes.md` §2 — post-hackathon).

---

## 2. What “best option” means here

The user asked for something that **looks capable and is extendable**, within **$300 GCP credits** and **~24h clock**.

| Option considered | Verdict |
|-------------------|---------|
| Keep keyword router + `google-genai` only | ❌ Fast but over-promises UI; weak compliance story |
| Add CrewAI / LangGraph | ❌ Extra deps; weaker Agent Builder narrative |
| Full ADK + Agent Runtime + Memory Bank + A2A | ⚠️ Best long-term; too much ops for deadline |
| **ADK Pattern A in existing FastAPI + Cloud Run** | ✅ **Selected** — real tool-calling agents, GCP-native, extendable |

This gives judges:
- Per-user Agent Pods that **reason** (model picks tools, not regex)
- Company Brain with MongoDB (+ MCP when stable)
- Activity feed showing Pod decisions and Brain hops
- Clear upgrade path to Agent Runtime / A2A (`12` §7)

---

## 3. Architecture (hackathon build)

```
┌─────────────┐     ┌──────────────────────────────────────────┐
│  Next.js    │────▶│  FastAPI (Cloud Run)                     │
│  frontend   │     │  ┌────────────────────────────────────┐  │
└─────────────┘     │  │ Per-user ADK LlmAgent (Pattern A)  │  │
                    │  │  tools: recall_private_memory      │  │
                    │  │         share_work_update          │  │
                    │  │         ask_company_brain          │  │
                    │  └──────────────┬─────────────────────┘  │
                    │                 │ delegate               │
                    │  ┌──────────────▼─────────────────────┐  │
                    │  │ Company Brain (extract + Q&A)    │  │
                    │  │  MongoDB direct + MCP toolset    │  │
                    │  └──────────────┬─────────────────────┘  │
                    │                 │                          │
                    └─────────────────┼──────────────────────────┘
                                      ▼
                              MongoDB Atlas (bob)
```

**Post-hackathon extension (documented, not built now):**
- Deploy Brain + Workers on **Agent Runtime**
- Pattern B: Pods as A2A peers
- **Context API / MCP server** as product identity (`startup-strategy-notes.md` §2.3)

---

## 4. Migration steps (from `12` §8) — execution order

| Step | What | Status |
|------|------|--------|
| **M1** | Fix MCP env (`MDB_MCP_CONNECTION_STRING`); ADK `McpToolset` for Brain | 🔄 In progress |
| **M3** | Company Brain `LlmAgent` with Mongo tools | 📋 Next (Brain tools via ADK optional; core path works) |
| **M4/M6** | Per-user Pod `LlmAgent` + private memory namespacing | ✅ **Implementing** (`adk_runtime.py`) |
| **M5** | Task completion: upsert `done`, resolve blockers | ✅ **Implementing** (`save_extraction`) |
| **M7-lite** | Blocker monitor worker (existing button) | ✅ Exists |
| **Deploy** | Cloud Run + env secrets | 📋 After local verify |

---

## 5. GCP & credits plan ($300)

| Resource | Use | Est. cost (hackathon week) |
|----------|-----|----------------------------|
| **Cloud Run** (agent-service) | API + ADK runtime in container | ~$5–20 |
| **Cloud Run** (frontend) or Vercel | Static/SSR UI | ~$0–10 |
| **Gemini API** (Flash + Pro calls) | Pod + Brain + demo replay | ~$10–50 |
| **MongoDB Atlas** | Free tier M0 | $0 |
| **Agent Runtime** (optional demo) | 1 Brain engine deploy | ~$20–80 if used |

**Reserve ~$150+** for post-hackathon iteration (Agent Runtime trial, more Gemini).

**Env on Cloud Run:**
- `GOOGLE_API_KEY` or Vertex (`GOOGLE_CLOUD_PROJECT`, `GOOGLE_CLOUD_LOCATION`)
- `MONGODB_URI`, `USE_ADK=true`, `USE_MCP=true`, `USE_DEMO_FALLBACK=false`

---

## 6. Demo script (aligned with fixes)

1. **Ahmad** — share blocker update → Brain extracts → dashboard shows open blocker  
2. **Maria** — ask “what is blocking login?” → Brain Q&A from MongoDB  
3. **Sara** — “I finished the login screen” → task → `done`, blocker resolved  
4. **Activity feed** — shows Pod tool calls (`recall_private_memory`, `share_work_update`, etc.)  
5. **Blocker monitor** — worker scan surfaces stale blocker (if any left)

---

## 7. Files touched in this execution

| File | Change |
|------|--------|
| `agent-service/app/config.py` | `USE_ADK` flag |
| `agent-service/app/adapters/adk_tools.py` | Pod tool functions |
| `agent-service/app/adapters/adk_runtime.py` | Per-user `LlmAgent` + `Runner` |
| `agent-service/app/core/pod_agent.py` | ADK path + legacy fallback |
| `agent-service/app/adapters/mongo_direct.py` | Task upsert + blocker resolve (M5) |
| `agent-service/app/adapters/mongo_mcp.py` | `MDB_MCP_CONNECTION_STRING` |
| `agent-service/app/prompts/extraction.md` | Completion rules |
| `agent-service/app/main.py` | `/api/agents`, health metadata |
| `frontend/src/app/pod/page.tsx` | ADK badge copy |
| `docs/14-decision-and-execution-plan.md` | This doc |

---

## 8. Success criteria

- [ ] Pod chat uses ADK tool-calling when `USE_ADK=true`
- [ ] Sara “finished login screen” marks task `done` and resolves blocker
- [ ] Activity feed shows Pod decisions (tools used), not only keyword intent
- [ ] Health endpoint reports `agent_framework: google-adk`
- [ ] README/video say “Google ADK + Gemini + MongoDB MCP + Cloud Run”
- [ ] Cloud Run deploy with GCP project

---

*This document supersedes ad-hoc architecture threads in chat. Implementation follows M4 → M5 → M1 → Deploy.*
