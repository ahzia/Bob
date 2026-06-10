# BOB — Pod Agent Review, MCP Issue, and Architecture Gaps

> **Date:** June 10, 2026  
> **Triggered by:** Activity feed MCP errors, Sara “finished task” not updating, concern that every pod message routes straight to Company Brain.  
> **Sources:** `docs/logs/01_messages.md`, MongoDB `activity` / `agent_memories` / `tasks` / `blockers`, code review, `09-relai-learnings.md`, RelAI `02-what-relai-did-right.md`.

---

## Executive summary

| Area | Status | Severity |
|------|--------|----------|
| MongoDB MCP integration | **Broken** — stdio subprocess crashes; app falls back to direct driver | High (hackathon partner track) |
| Per-user Agent Pod as real agent | **Not implemented** — keyword router + shared Gemini client | High (product narrative) |
| Private pod memory | **Partial** — `agent_memories` exists (7 records) but no agent reasoning over it | Medium |
| “Finished task” updates | **Broken** — inserts duplicate tasks; never marks `done` or resolves blockers | High (demo scenario) |
| Company Brain Q&A | **Improved** — context fallback works when Gemini Pro fails | Medium |
| Framework used for “agents” | **FastAPI + `google-genai`** — ADK listed in requirements but **not wired** | High (compliance story) |

The UI says “Agent Pod → Company Brain → MongoDB,” but the backend is closer to **one Python service with three labeled code paths** than to separate per-user agents with their own tools and memory.

---

## 1. MongoDB MCP error — what it is

### What you see in Activity Feed

```
MongoDB MCP — MCP read fallback to direct driver: unhandled errors in a TaskGroup (1 sub-exception)
```

This appears on **every** Company Brain Q&A that tries MCP enrichment (`brain.py` → `_enrich_context_with_mcp`).

### Root cause (verified)

Running `MongoMcpClient.get_open_blockers()` produces:

```
ExceptionGroup: unhandled errors in a TaskGroup (1 sub-exception)
  └─ anyio.BrokenResourceError  (in mcp/client/stdio stdout_reader)
```

**Meaning:** The MongoDB MCP server subprocess (`npx mongodb-mcp-server`) starts, then its stdio stream closes before the Python MCP client finishes reading. The MCP session dies; the app catches the error and continues with **direct PyMongo** reads (same data, different path).

**Contributing factors:**

1. **New MCP process per request** — `mongo_mcp.py` spawns `npx mongodb-mcp-server` on every `find` call inside FastAPI request handlers via `asyncio.run()`. Heavy, fragile under concurrent dashboard + pod traffic.
2. **Deprecated CLI flag** — logs show: `--connectionString` is deprecated; server may exit early. Prefer `MDB_MCP_CONNECTION_STRING` or positional connection string per [MongoDB MCP docs](https://www.mongodb.com/docs/mcp-server/get-started/).
3. **ADK `McpToolset` not used** — planned in `05-hackathon-architecture.md` but not implemented; custom stdio bridge is less stable than ADK’s toolset.
4. **Not fatal for demo data** — direct driver still returns blockers/tasks/updates; judges may not notice unless you claim “all reads go through MCP.”

### Activity DB snapshot (last MCP errors)

All five recent `mcp_tool_call` events share the same metadata:

```json
{
  "type": "mcp_tool_call",
  "actor": "MongoDB MCP",
  "message": "MCP read fallback to direct driver: unhandled errors in a TaskGroup (1 sub-exception)",
  "metadata": { "tool": "find", "error": "unhandled errors in a TaskGroup (1 sub-exception)" }
}
```

Brain answers still complete **after** the fallback; the activity line is a warning, not a user-facing failure.

### Suggested fixes (priority order)

| # | Fix | Effort |
|---|-----|--------|
| 1 | Update `mongo_mcp.py` to use `MDB_MCP_CONNECTION_STRING` env + current MCP server CLI | 30 min |
| 2 | **One long-lived MCP subprocess** per app instance (or pool), not per request | 1–2 h |
| 3 | Wire **Google ADK `McpToolset`** as documented in `05-hackathon-architecture.md` | 2–4 h |
| 4 | Until fixed: set `USE_MCP=false` locally to stop noisy activity errors; disclose in README/video that MCP is wired but fallback used in dev | 5 min |
| 5 | For submission: capture terminal/log of **one successful MCP `find`** on blockers (even if local only) | 30 min |

---

## 2. Sara “finished login screen” — why it doesn’t update properly

### What you sent (from logs)

| Message | Classified as | Pod behavior |
|---------|---------------|--------------|
| `is there a tsk I need to do today?` | question → Brain | Brain stub/fallback: “not enough memory” (typo `tsk`, weak signals) |
| `what is my todays tasks?` | question → Brain | Brain answered from context (focus on login screens, blocker on Ahmad) |
| `I just finished the login screen` | update → Brain | Extraction ran; pod replied with old “3 PM / in progress” narrative |

### Database after “I just finished the login screen”

```
Sara tasks:
  Login Screens  status=in_progress  (duplicate rows from earlier extractions)
  Login Screens  status=in_progress

Sara-related blocker:
  Waiting for final design specs  status=open  (unchanged)
```

**Nothing moved to `done`. Blocker not resolved.**

### Root causes

1. **Extraction creates new rows; never updates existing tasks**  
   `mongo_direct.save_extraction()` only `insert_one` on tasks/blockers. Saying “finished” adds another “Login Screens / in_progress” extraction (or Sara demo template), instead of updating the existing task to `done`.

2. **Demo / Gemini extraction bias for Sara**  
   Fallback and sometimes live extraction still bias toward “Finishing login screens; specs expected by 3 PM” for Sara-shaped context, ignoring “finished” semantics.

3. **No “resolve blocker” path**  
   When Sara completes specs, the system should set `blockers.status = resolved` and Ahmad’s task to `in_progress` — **no code exists** for completion events.

4. **Extraction prompt lacks completion rules**  
   `extraction.md` lists `done` as a task status but does not say: “if employee says finished/completed, mark matching task done and clear related blockers.”

### Suggested fixes

| # | Fix |
|---|-----|
| 1 | In `save_extraction`: **upsert** tasks by title+owner; set `status=done` when extraction says done |
| 2 | Add `resolve_blockers_for_update()` when completion mentions specs/screens |
| 3 | Tune extraction prompt + acceptance test: Sara “I finished the login screen” → `tasks[].status: done`, blocker resolved |
| 4 | Pod agent should **read private `current_focus`** before routing and pass “completing Login Screens” context to extraction |

---

## 3. “Every message goes straight to Company Brain” — you’re right

### Current flow (actual code)

```
User message
    → pod_agent.classify_intent()   # keyword regex only
        → "chat"     → pod_chat_reply() locally
        → "update"   → ingest_update() → Company Brain pipeline → MongoDB
        → "question" → ask_company_brain() → MongoDB (+ broken MCP)
    → pod_reply() wraps result in conversational text
```

There is **no LLM at the Pod layer** deciding whether to contact the Brain. Classification is:

- Greetings → local chat  
- `?` or question keywords → **always** Brain  
- `finished` / `working` / etc. → **always** Brain  
- Default for employees → update → Brain  

So for most substantive messages, the Pod is a **thin router**, not an agent that reasons with its own memory first.

### What the product vision expects

From `00-ovrall-product-idea.md` and `04-full-product-architecture.md`:

1. Employee talks to **their** Agent Pod  
2. Pod uses **private memory** (preferences, focus, drafts)  
3. Pod **decides** what structured signals are safe to share  
4. Only then does shared data go to **Company Brain** / MongoDB  

### What RelAI did (relevant reference)

From `learnings-from-relai/02-what-relai-did-right.md`:

- **A1 — Pure orchestrator** with `onEvent` callback; workflow logic separate from I/O  
- **A6 — Short-lived workflows** triggered by user action, not always-on agents  
- **C2 — Five logical agents, collapsed to ~3 Gemini calls**; UI still labels all agents for narrative  

RelAI **also collapsed** agents for the hackathon, but the **orchestrator** still ran steps (classify → act → emit events) before side effects. BOB skipped the orchestrator layer and jumped from keywords to Brain.

`09-relai-learnings.md` §10 explicitly says: *“BOB simulates pods — keep Agent Pod / Company Brain / Worker Agent visible in UI.”* Simulation was planned; the gap is that **routing is too eager** and **not visible as a Pod decision** in the activity feed.

### Suggested target flow (hackathon-realistic)

```
User → Pod Agent (Gemini flash, private memory in prompt)
         ├─ answer locally (schedule, recap private focus)
         ├─ ask clarifying question
         └─ when needed: call tools
                ├─ share_update → Company Brain extract → MongoDB
                └─ ask_company_brain → read MongoDB (+ MCP)
```

Pod should log: **“Pod decided: sharing update with Company Brain”** vs **“Pod decided: answering from private memory.”**

---

## 4. Does each user have their own agent today?

### Short answer: **No — not as separate agents.**

| Capability | Per-user today? | How |
|------------|-----------------|-----|
| Chat UI thread | Yes | `pod_conversations` filtered by `user_id` |
| Private memory records | Partial | `agent_memories` scope=`private` (7 docs: `last_interaction`, `conversation_summary`, `current_focus`) |
| Separate LLM agent / ADK agent | **No** | One shared `GeminiReasoningProvider` |
| Separate tools / MCP connection | **No** | One broken shared MCP client |
| Pod decides routing | **No** | Shared `classify_intent()` keywords |
| Own system prompt / persona | **No** | Name/role injected into shared prompts |

### Memory layers (current vs intended)

```
INTENDED                          TODAY
────────                          ─────
Private (per pod)                 agent_memories (basic upsert, not read for routing)
Shared company memory             work_updates, tasks, blockers, graph ✓
Company Brain memory              same MongoDB collections ✓
```

Inspect private memory:

```bash
curl "http://127.0.0.1:8080/api/pod/memory?user_id=<SARA_ID>"
```

---

## 5. Which library / framework creates “user agents”?

| Component | Library | Actually used in code? |
|-----------|---------|------------------------|
| HTTP API | **FastAPI** + Uvicorn | Yes |
| LLM calls | **`google-genai`** (`google.genai.Client`) | Yes — extraction, Q&A, pod reply |
| Agent orchestration | **Google ADK** (`google-adk` in requirements.txt) | **No** — not imported anywhere |
| MongoDB (direct) | **pymongo** | Yes |
| MongoDB MCP | **`mcp`** Python package + `npx mongodb-mcp-server` | Attempted; broken stdio |
| Validation | **Pydantic** | Yes |
| Pod routing | **Custom Python** (`pod_agent.py` keywords) | Yes — not an agent framework |

**Honest hackathon story:** Agents are **simulated in architecture labeling** (doc 05 §1 L3) using a **single FastAPI service** and the **Gemini SDK**, not ADK multi-agent runners. ADK + `McpToolset` remain the **planned** compliance path.

For submission, either:

- **Wire ADK** (even one `LlmAgent` for Company Brain + `McpToolset`), or  
- **Document clearly** in README: “Agent Builder ecosystem via Gemini + MCP; ADK migration in progress.”

---

## 6. Activity feed — full picture from database

Recent sequence (newest first):

| Time | Actor | Event |
|------|-------|-------|
| 17:15:40 | Ahmad's Pod | pod_reply |
| 17:15:35 | Company Brain | brain_answer (did sara finished her task?) |
| 17:15:34 | MongoDB MCP | **mcp_tool_call — fallback error** |
| 17:14:27 | Sara's Pod | pod_reply |
| 17:14:21 | Company Brain | extraction_done (1 task, 0 blockers) — “finished login screen” |
| 17:13:54 | MongoDB MCP | **mcp_tool_call — fallback error** |
| 17:02:23–17:03:01 | demo replay | Ahmad update → Sara update → Brain Q&A → Blocker Monitor |

**Healthy events:** `pod_message`, `update_received`, `extraction_done`, `brain_answer`, `pod_reply`, `worker_finding`, `demo`.

**Unhealthy pattern:** `mcp_tool_call` with TaskGroup error on **every** Brain question when `USE_MCP=true`.

---

## 7. Recommendations (ordered for hackathon time)

### P0 — Demo correctness (today)

1. **Task completion logic** — upsert + `done` + resolve blocker when Sara finishes screens  
2. **Pod routing** — add Gemini-based “should I contact Company Brain?” step (or stricter rules: questions about *company* → Brain; questions about *my* tasks → private memory first)  
3. **MCP** — fix connection string env OR disable `USE_MCP` until stable; record one successful MCP tool call for video  

### P1 — Architecture honesty (submission)

4. **Wire minimal ADK** — one Brain agent with `McpToolset` OR update README/video script to match actual `google-genai` stack  
5. **Activity feed** — log `pod_decision` events: “Pod kept local” vs “Pod delegated to Brain”  
6. **UI routing trace** — already on pod chat; align with real backend decisions  

### P2 — Post-hackathon / startup path

7. Real per-user ADK agents with private tool scope  
8. Permissioned share: pod proposes, user approves before `ingest_update`  
9. RelAI-style `updates/` handoff log for long sessions (`09-relai-learnings.md` §Process)  

---

## 8. RelAI learnings cross-reference

| RelAI pattern | BOB status | Doc |
|---------------|------------|-----|
| Schema-validated Gemini + retry | Implemented (`gemini_client._call_json`) | 09 §1 |
| Safe fallbacks | Implemented; **too aggressive** for Sara name | 09 §2 |
| Demo replay | Implemented | 09 §3 |
| Smoke tests (`check_mcp.py`) | MCP test **fails** with same TaskGroup error | 09 §4 |
| Pure core + injected side effects | Implemented (`core/` + adapters) | 09 §6 |
| Activity feed + polling | Implemented | 09 §7 |
| Deterministic worker detection | Implemented (`detect_blocker_issues`) | 09 §8 |
| **Collapsed agents, full UI labels** | UI yes; **routing too direct to Brain** | RelAI C2 |
| **Orchestrator before side effects** | **Missing at Pod layer** | RelAI A1 |

---

## 9. Quick verification commands

```bash
cd agent-service && source .venv/bin/activate

# MCP (expect fail until fixed)
python3 scripts/check_mcp.py

# Private memory per user
curl -s "http://127.0.0.1:8080/api/pod/memory?user_id=<ID>" | python3 -m json.tool

# Sara tasks / blockers
python3 scripts/inspect_db.py

# Brain with context (should work via direct driver)
python3 -c "
from dotenv import load_dotenv; load_dotenv('.env')
from app.services import get_memory, get_reasoning
from app.core.brain import ask_company_brain
u = [x for x in get_memory().list_users() if x['name']=='Ahmad'][0]
print(ask_company_brain(get_memory(), get_reasoning(), user_id=u['id'], question='any update about login?')['answer'])
"
```

---

## 10. Bottom line

- **MCP error:** subprocess/stdio lifecycle bug — data still flows via PyMongo; fix or disable before claiming MCP in judging.  
- **Sara finished task:** extraction/storage model only **appends**; no completion or blocker resolution.  
- **Pod → Brain on every message:** by design of keyword router, **not** by product vision; needs a real Pod decision step.  
- **Per-user agents:** **simulated** — shared Gemini service + per-user MongoDB partitions for chat/private memory, not separate agent runtimes.  
- **Framework:** **FastAPI + google-genai** today; **ADK + McpToolset** planned but not integrated.

This matches the hackathon scope in `05-hackathon-architecture.md` (“simulated pods”) but **over-promises** in the UI and activity feed unless Pod decisions and MCP are tightened before submission.
