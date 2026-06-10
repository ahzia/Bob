# Pod chat issues — analysis (2026-06-10)

## What you saw (`01_messages.md`)

| Message | User | Problem |
|---------|------|---------|
| `hi` | Sara | Treated as work update → fake "login screens / 3 PM" extraction |
| `I finshed the Login screen task…` | Sara | Re-extracted demo template instead of "done" |
| `what are the latest updates?` | Ahmad | "Not enough memory" despite data in MongoDB |
| `is there any task I should work on?` | Ahmad | Same empty answer |
| `any update about the login page?` | Ahmad | Same empty answer |

## Root causes (verified against DB)

### 1. Intent misclassification
Employees defaulted to **update** for any short message. `hi` → `ingest_update` → Company Brain write.

### 2. Demo extraction keyed on user name
Fallback/stub extraction returned Sara's **demo template** for any Sara message, even `hi`.

### 3. Brain Q&A fallback ignored MongoDB
`gemini-2.5-pro` JSON calls failed silently → narrow stub only matched `"block" + "login"`.
MongoDB actually had **1 blocker, 8 tasks, 9 updates** — context was never used.

### 4. No per-user private pod memory
`agent_memories` collection was **empty (0 docs)**. Only `pod_conversations` stored chat text.
Architecture doc defines private vs shared memory — only shared was partially implemented.

## DB state at time of report

- `pod_conversations`: 10 messages (chat UI history)
- `agent_memories`: 0 (private pod memory — **not implemented yet**)
- `work_updates`: 9 (including `hi` and finished message as bogus extractions)
- Duplicate "Login Screens" tasks from repeated demo extractions

## Fixes applied

1. **Intent**: greetings + short chitchat → `chat` (pod only, no Brain write)
2. **Extraction stub**: requires substantive content, not just user name
3. **Brain fallback**: `context_brain.py` builds answers from MongoDB; Gemini tries flash after pro fails
4. **Private pod memory**: `agent_memories` with scopes `private` — `current_focus`, `last_interaction`, `conversation_summary`
5. **API**: `GET /api/pod/memory?user_id=` to inspect per-user private memory

Restart agent service after pulling these changes.
