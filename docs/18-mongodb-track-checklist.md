# MongoDB Track — Judging Checklist

> Use this before Devpost submission. Judges: **Daoud Farooqi**, **Gaurab Aryal** (MongoDB) + Google partner engineers.
> Official partner focus: [03-hackathon-guide.md](./03-hackathon-guide.md#mongodb-persistent-memory--data-layer).

---

## What MongoDB judges need to see

| Requirement | BOB status | How to prove |
|-------------|------------|--------------|
| **MongoDB Atlas** as persistent memory | ✅ | 14+ collections; seeded demo data |
| **MongoDB MCP Server** meaningful integration | ✅ (after MCP fix) | Activity feed + `/api/mongodb/status` |
| Agent **reads** via MCP | ✅ | Maria asks Brain → `MCP find` in activity |
| Agent **writes** via MCP | ✅ | Ahmad update → `MCP insert-many` → `agent_operations` |
| Multi-step agent (not just chat) | ✅ | ADK tools → extract → store → retrieve |
| Framework-agnostic story | ✅ | ADK + Atlas; MongoDB as unified data layer |

---

## Agent → MongoDB paths (truth for README/video)

```
Employee message (Slack/Web)
  → ADK Agent Pod (Gemini)
    → share_work_update
        → Gemini extraction
        → PyMongo: tasks, blockers, graph (reliable transactional write)
        → MCP insert-many: agent_operations (audit trail for judges)
    → ask_company_brain
        → MCP find: blockers, tasks, work_updates, dependencies
        → Gemini answer (grounded in Atlas data)
```

**Honest fallback line:** *"PyMongo handles multi-document extraction writes; MCP is the partner-tool interface for agent reads and operation audit logs."*

---

## Pre-submission verification (15 min)

### 1. MCP smoke test

```bash
cd agent-service
source .venv/bin/activate
USE_MCP=true python3 scripts/check_mcp.py
```

Expected: `OK: MongoDB MCP connected — users: Ahmad, Maria, Sara`

### 2. API status (local or Cloud Run)

```bash
curl -s "http://localhost:8080/api/mongodb/status?refresh_mcp=true" | jq
```

Check:
- `mcp_status`: `"connected"`
- `last_mcp_success.tool`: `"find"` or `"insert-many"`
- `collections.tasks` / `blockers` > 0 after seed

### 3. Demo flow — MCP visible in activity

1. `python3 scripts/seed.py`
2. Ahmad submits work update (web or Slack)
3. Open dashboard activity feed → look for:
   - `MongoDB MCP — MCP insert-many: logged agent operation to agent_operations`
4. Maria: *"What is blocking the login project?"*
5. Activity feed → `MongoDB MCP — MCP find: N blocker(s), M task(s)...`

### 4. Atlas proof (optional screenshot for README)

In MongoDB Atlas → Browse Collections:
- `agent_operations` — rows with `via: "mongodb_mcp"` after updates
- `blockers`, `tasks`, `work_updates` — demo extraction data
- `company_graph` — person→task edges

---

## Video moments (MongoDB track)

| Time | Shot |
|------|------|
| 0:45 | Architecture tab: **MongoDB Atlas** node highlighted |
| 1:15 | Maria Q&A → flash activity feed with **MongoDB MCP** actor |
| 2:05 | Terminal: `python3 scripts/check_mcp.py` success OR `curl /api/mongodb/status` |
| 2:10 | Atlas UI: `agent_operations` collection (5 sec) |

Script line: *"Gemini agents read and write company memory through the MongoDB MCP server on Atlas — not just RAG over a flat file."*

---

## README bullets (copy-paste)

```markdown
## How we use MongoDB

- **MongoDB Atlas** (M0) stores company memory: tasks, blockers, dependencies, company graph, per-user agent memories.
- **MongoDB MCP Server** (`mongodb-mcp-server` via stdio) is the partner tool interface:
  - `find` — Company Brain loads blockers, tasks, and updates before answering
  - `insert-many` — every work update logs an `agent_operations` audit document
- **Google ADK** agents call these paths through `share_work_update` and `ask_company_brain` tools.
- Direct PyMongo is used for multi-document extraction writes (reliability); MCP is the demonstrable partner integration layer.
```

---

## Devpost "Built with"

MongoDB Atlas, MongoDB MCP Server, Gemini, Google ADK, Cloud Run, FastAPI, Next.js

---

## Common pitfalls

| Pitfall | Fix |
|---------|-----|
| Activity shows MCP fallback errors | Run `check_mcp.py`; ensure Node/npx installed; `USE_MCP=true` |
| Empty `agent_operations` | Submit at least one work update with `USE_MCP=true` |
| Claim "all reads/writes via MCP" | Don't — use the honest hybrid story above |
| No Atlas in video | Show Architecture tab + one Atlas collection screenshot |
| `USE_MCP=false` on Cloud Run | Set `USE_MCP=true` in `.env` before deploy if `check_mcp.py` passes in Docker |

---

## Collections reference

| Collection | Purpose |
|------------|---------|
| `users`, `teams`, `projects` | Org structure |
| `work_updates` | Raw employee check-ins |
| `tasks`, `blockers`, `dependencies` | Extracted operational signals |
| `company_graph` | Person↔task↔project edges |
| `agent_memories` | Private per-user pod context |
| `findings` | Blocker monitor worker output |
| `activity` | Live feed (includes MCP tool-call events) |
| `agent_operations` | **MCP audit trail** (judges) |
| `pod_conversations` | Chat history |
| `routing_traces` | Live routing graph (observability) |

---

*Last updated: June 10, 2026*
