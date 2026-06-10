# BOB — Data Model, API Contracts, Agent Tools & Prompts

> Single source of truth for everything with a name: collection schemas, REST endpoints, agent tool
> signatures, and prompt templates. Frontend, agent service, and Slack bonus all code against this.
> If something here changes, change it here first.

---

## 1. MongoDB Collections (database: `bob`)

Conventions: `_id` = ObjectId; every record has `created_at`, `updated_at` (ISO dates) and, where
derived by AI, `source` + `confidence`.

### users
```json
{
  "_id": "...",
  "name": "Ahmad",
  "role": "Backend Developer",
  "persona": "employee",            // employee | manager | admin
  "team_id": "...",
  "slack_user_id": null,
  "avatar": "ahmad.png",
  "created_at": "...", "updated_at": "..."
}
```

### teams
```json
{ "_id": "...", "name": "Product Engineering", "manager_id": "<maria>", "description": "..." }
```

### projects
```json
{
  "_id": "...",
  "name": "Login Project",
  "description": "New login flow incl. API and screens",
  "owner_id": "<maria>", "team_id": "...",
  "status": "active",               // active | paused | done
  "deadline": "2026-06-15",
  "risk_level": "moderate",         // low | moderate | high  (maintained by Brain/worker)
  "created_at": "...", "updated_at": "..."
}
```

### work_updates  (raw signal — always stored before extraction)
```json
{
  "_id": "...",
  "user_id": "<ahmad>",
  "project_id": "<login>",          // nullable; Brain may infer
  "raw_message": "I'm working on the login API. I'm blocked because I need the final design specs from Sara.",
  "extracted_summary": "Working on login API; blocked on Sara's design specs.",
  "channel": "web",                 // web | slack
  "date": "2026-06-10",
  "status": "processed",            // received | processed | failed
  "created_at": "..."
}
```

### tasks
```json
{
  "_id": "...",
  "title": "Login API",
  "description": "...",
  "owner_id": "<ahmad>", "project_id": "<login>",
  "status": "in_progress",          // todo | in_progress | blocked | done
  "deadline": null,
  "source_update_id": "...", "source": "gemini_extraction", "confidence": 0.92,
  "created_at": "...", "updated_at": "..."
}
```

### blockers
```json
{
  "_id": "...",
  "title": "Waiting for final design specs",
  "description": "Ahmad cannot finish login API without Sara's final specs",
  "blocked_user_id": "<ahmad>",
  "blocking_user_id": "<sara>",
  "project_id": "<login>", "task_id": "<login-api>",
  "status": "open",                 // open | resolved
  "severity": "moderate",           // low | moderate | high
  "expected_resolution": "2026-06-10T15:00",
  "suggested_action": "Ask Sara to confirm 3 PM delivery of specs",
  "source_update_id": "...", "source": "gemini_extraction", "confidence": 0.9,
  "created_at": "...", "updated_at": "..."
}
```

### decisions
```json
{
  "_id": "...", "title": "...", "description": "...",
  "decision_maker_id": "...", "project_id": "...", "rationale": "...",
  "source_update_id": "...", "created_at": "..."
}
```

### dependencies
```json
{
  "_id": "...",
  "source_type": "task", "source_id": "<login-api>",
  "target_type": "task", "target_id": "<login-screens>",
  "dependency_type": "waiting_on",
  "status": "active",               // active | resolved
  "created_at": "...", "updated_at": "..."
}
```

### company_graph  (typed edges; nodes live in their own collections)
```json
{
  "_id": "...",
  "from": { "type": "person", "id": "<ahmad>" },
  "to":   { "type": "task",   "id": "<login-api>" },
  "relationship": "works_on",       // works_on | owns | blocked_by | depends_on | member_of | decided
  "confidence": 0.95,
  "source": "gemini_extraction",
  "created_at": "...", "updated_at": "..."
}
```

### agent_memories  (pod simulation; private vs shared scopes)
```json
{
  "_id": "...", "user_id": "<ahmad>",
  "scope": "shared_work",           // private | shared_work
  "kind": "current_focus",
  "content": { "task": "Login API", "since": "2026-06-09" },
  "created_at": "...", "updated_at": "..."
}
```

### findings  (worker agent output)
```json
{
  "_id": "...",
  "worker": "blocker_monitor",
  "kind": "unresolved_blocker",     // unresolved_blocker | stale_task | deadline_risk
  "subject": { "type": "blocker", "id": "..." },
  "summary": "Login API blocked >4h; project deadline in 5 days",
  "risk": "moderate",
  "suggested_action": "Follow up with Sara about spec delivery",
  "status": "open",                 // open | acknowledged | resolved
  "created_at": "..."
}
```

---

## 2. REST API (agent service)

Base: `https://<cloud-run-url>`. All JSON. Header `X-Demo-User: <user_id>` identifies the acting demo
user (no real auth in MVP).

### `GET /health`
→ `{ "ok": true, "mcp": "connected", "model": "gemini-2.5-flash" }`

### `POST /api/updates` — submit an employee update (core flow step 1)
```json
// request
{ "user_id": "<ahmad>", "text": "I'm working on the login API...", "channel": "web" }
// response 200
{
  "update_id": "...",
  "extraction": {
    "summary": "...",
    "tasks":        [ { "title": "Login API", "status": "in_progress", "project": "Login Project" } ],
    "blockers":     [ { "title": "Waiting for final design specs", "blocking_person": "Sara", "severity": "moderate" } ],
    "dependencies": [ { "on_person": "Sara", "reason": "design specs" } ],
    "decisions":    [],
    "deadlines":    [],
    "risks":        [ "Backend implementation may slip if specs are late" ]
  },
  "stored": { "tasks": 1, "blockers": 1, "dependencies": 1, "graph_edges": 3 }
}
```

### `POST /api/ask` — Company Brain Q&A (core flow step 2)
```json
// request
{ "user_id": "<maria>", "question": "What is blocking the login project?" }
// response 200
{
  "answer": "The login project is currently blocked because Ahmad needs final design specs from Sara...",
  "reasoning": "Found 1 open blocker linked to task 'Login API'; Sara's latest update promises specs by 3 PM...",
  "sources": [ { "type": "blocker", "id": "..." }, { "type": "work_update", "id": "..." } ],
  "suggested_actions": [
    { "kind": "follow_up", "target_user": "<sara>", "blocker_id": "...",
      "label": "Ask Sara to confirm specs by 3 PM" }
  ]
}
```

### `POST /api/actions/follow-up` — draft a follow-up message (propose-only)
```json
// request
{ "blocker_id": "...", "requested_by": "<maria>", "instruction": null }
// response 200
{ "draft": "Hi Sara, Ahmad is blocked on the login API waiting for the final design specs. Can you confirm they'll be ready by 3 PM?" }
```

### `GET /api/dashboard`
```json
{
  "projects": [ { "id": "...", "name": "Login Project", "status": "active", "risk_level": "moderate", "deadline": "..." } ],
  "open_blockers": [ { "id": "...", "title": "...", "blocked_user": "Ahmad", "blocking_user": "Sara", "severity": "moderate", "age_hours": 4 } ],
  "latest_updates": [ { "id": "...", "user": "Sara", "summary": "...", "date": "..." } ],
  "people": [ { "id": "...", "name": "Ahmad", "role": "Backend Developer", "current_task": "Login API", "blocked": true } ],
  "findings": [ { "id": "...", "summary": "...", "risk": "moderate", "suggested_action": "..." } ]
}
```

### `POST /api/workers/blocker-monitor/run`
```json
// request
{ "scope": { "project_id": null, "since_hours": 48 } }
// response 200
{ "findings": [ { "kind": "unresolved_blocker", "summary": "...", "risk": "moderate", "suggested_action": "..." } ], "stored": 2 }
```

### Slack bonus mapping (no new logic)
- `/bob-update <text>` → `POST /api/updates` (user mapped via `slack_user_id`)
- `/bob-ask <question>` → `POST /api/ask`

---

## 3. Agent & Tool Architecture (ADK)

### Agents

```txt
root: company_brain  (Gemini, instructions = prompts/brain_system.md)
  tools:
    - McpToolset(mongodb-mcp-server)        # find, aggregate, insert-many, update-many, ...
    - extract_company_context (custom)      # wraps extraction prompt
    - generate_follow_up_message (custom)
  sub_agents:
    - blocker_monitor (instructions = prompts/blocker_monitor.md, MCP read tools + findings write)
```

### Custom tool signatures

```txt
extract_company_context(raw_text, user_context, known_projects) ->
  { summary, tasks[], blockers[], decisions[], dependencies[], deadlines[], risks[] }

generate_follow_up_message(blocker, recipient, project_context, instruction?) ->
  { draft }

run_blocker_monitor(scope) ->
  { findings[] }
```

### MongoDB MCP tools we rely on (from mongodb-mcp-server)
`find`, `aggregate`, `insert-many`, `update-many`, `count`, `collection-schema`
(read-write mode; restrict to database `bob` via connection string).

---

## 4. Prompt Templates (files in `agent-service/app/prompts/`)

### `extraction.md` (used by extract_company_context — request JSON output / structured output)

```txt
You are the extraction engine of BOB, a company operations brain.
Extract structured work signals from an employee's update.

EMPLOYEE CONTEXT: {name}, {role}, team {team}. Known projects: {projects_list}.
KNOWN PEOPLE: {people_list}

UPDATE:
"{raw_text}"

Return JSON with keys: summary (1 sentence), tasks[], blockers[], decisions[],
dependencies[], deadlines[], risks[].
Rules:
- Only extract what is stated or strongly implied. No invention.
- Match people/projects to KNOWN lists when possible (use their names exactly).
- blockers[]: {title, description, blocking_person|null, severity: low|moderate|high,
  expected_resolution|null}
- tasks[]: {title, status: todo|in_progress|blocked|done, project|null}
- dependencies[]: {on_person, reason}
- risks[]: short strings describing downstream impact.
- If nothing for a key, return [].
```

### `brain_system.md` (Company Brain agent instructions)

```txt
You are BOB's Company Brain: the central context agent of the organization.
You answer questions from managers and employees using ONLY company memory
retrieved through your MongoDB tools. Never invent facts.

When answering:
1. Query relevant collections (blockers, tasks, work_updates, dependencies,
   projects, company_graph) before answering.
2. Ground every claim in retrieved records; cite which records you used.
3. Assess risk briefly (low/moderate/high) when relevant.
4. End with at most 2 suggested actions. Actions are PROPOSALS — humans approve.
5. If memory is insufficient, say what is missing and which person's agent
   could be asked — do not guess.
Tone: concise, operational, no fluff. Audience: {user_name} ({user_role}).
```

### `qa_answer.md` (final answer formatting)

```txt
QUESTION (from {user_name}, {user_role}): "{question}"
RETRIEVED COMPANY MEMORY:
{retrieved_records_json}

Compose:
- answer: direct answer in 2-4 sentences, mentioning people, tasks, timing.
- reasoning: 1-2 sentences on how the memory supports the answer.
- suggested_actions: 0-2 items {kind, target_user, label}.
Return JSON: {answer, reasoning, suggested_actions}.
```

### `follow_up.md`

```txt
Draft a short, friendly Slack-style message.
FROM: {manager_name} TO: {recipient_name}
BLOCKER: {blocker_json}
PROJECT CONTEXT: {project_json}
EXTRA INSTRUCTION: {instruction}
Constraints: 1-3 sentences, polite, specific about what is needed and when,
no pressure language. Return plain text only.
```

### `blocker_monitor.md` (worker instructions)

```txt
You are the Blocker Monitor worker agent. Using MongoDB tools:
1. Find blockers with status "open" older than {since_hours}h.
2. Find tasks "in_progress" with no update in {since_hours}h.
3. Find projects whose deadline is within 7 days that have open blockers.
For each issue, produce a finding: {kind, subject, summary, risk, suggested_action}.
Write findings to the findings collection. Return the list. Do not notify anyone
directly — the Company Brain decides who is informed.
```

---

## 5. Seed Data (demo scenario)

| Entity | Values |
|---|---|
| Team | Product Engineering (manager: Maria) |
| Users | Ahmad — Backend Developer (employee) · Sara — Product Designer (employee) · Maria — Engineering Manager (manager) |
| Project | Login Project — owner Maria, deadline +5 days, status active |
| History | 1 resolved blocker + 2 processed updates from "yesterday" so dashboard has life |

Demo inputs (must extract perfectly — tune prompts against these):

1. **Ahmad:** "I'm working on the login API. I'm blocked because I need the final design specs from Sara."
2. **Sara:** "I'm finishing the login screens. I should have the final specs ready by 3 PM."
3. **Maria asks:** "What is blocking the login project?" → answer must connect Ahmad ← specs ← Sara,
   mention 3 PM, moderate risk, and propose the follow-up to Sara.
