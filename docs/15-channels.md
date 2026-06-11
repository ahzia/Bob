# BOB — Channels Architecture (Expandable)

> **Date:** June 10, 2026  
> **Status:** Architecture spec — **Slack is next to implement** (see `16-slack-implementation.md`)  
> **Reads with:** `04-full-product-architecture.md` (L1 Channel Layer), `07-data-model-and-contracts.md`,
> `14-decision-and-execution-plan.md`, `12-agent-framework-and-multi-agent-architecture.md`

---

## 1. What is a “channel”?

A **channel** is any surface where a human (or, later, another AI) talks to **their** Agent Pod or the Company Brain.

| Channel | User experience | Status |
|---------|-----------------|--------|
| **Web dashboard** | Browser UI: pod chat, update form, manager dashboard, Brain Q&A | ✅ Built (demo-user picker) |
| **Slack bot** | DM or mention the bot in Slack; natural work updates and questions | 📋 Next (`16-slack-implementation.md`) |
| **Teams** | Same pattern as Slack | Future |
| **Email** | Reply-to-agent threads | Future |
| **Mobile app** | Native or PWA | Future |
| **Context API** | Other AI agents query BOB (not human chat, but same gateway) | Post-hackathon (`startup-strategy-notes.md`) |

**Key rule:** Channels are **thin adapters**. They translate platform-specific events into one internal message shape, call the **same** agent core, then translate the reply back. Adding Slack must not fork Pod/Brain logic.

---

## 2. Current state (honest)

### Web dashboard today

```
User picks "Sara" in dropdown → frontend sends user_id → POST /api/pod/chat
```

Problems (known, planned fixes):

| Gap | Risk | Target fix |
|-----|------|------------|
| No real login | Anyone can impersonate any demo user | Session auth; `user_id` from JWT/session, not client body |
| Shared dashboard | Maria sees everything (OK for manager demo); employees shouldn't switch users | Role-based routes: employees → `/pod` only; managers → `/dashboard` |
| `channel` field | `work_updates.channel` = `"web"` / `"pod_chat"` only | Normalize to `web_dashboard`, `web_pod`, `slack_dm`, etc. |
| No channel registry | Each API endpoint is channel-specific | Unified `ChannelService` (below) |

The web app is **channel 1**. It needs auth hardening, not a rewrite.

---

## 3. Target architecture

```txt
┌─────────────────────────────────────────────────────────────────────────┐
│  L1 · CHANNEL ADAPTERS (platform-specific, no agent logic)              │
│                                                                         │
│   WebAdapter          SlackAdapter        (future: Teams, Email, …)     │
│   - session/JWT       - Events API                                      │
│   - Next.js pages     - slash commands                                  │
│   - REST client       - signature verify                                │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │  InboundMessage / OutboundMessage
┌───────────────────────────────▼─────────────────────────────────────────┐
│  L2 · CHANNEL GATEWAY (FastAPI — single entry for all channels)         │
│                                                                         │
│   ChannelService.handle_inbound(msg)                                    │
│     1. resolve_identity(channel_ref) → user_id                          │
│     2. authorize(user, action)          [stub → real RBAC later]        │
│     3. route to agent core                                              │
│     4. persist conversation (channel + thread_ref)                      │
│     5. emit activity                                                    │
│     6. return OutboundMessage                                           │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────────┐
│  L3 · AGENT CORE (channel-agnostic — already built)                     │
│                                                                         │
│   handle_pod_message()  →  ADK LlmAgent per user (Pattern A)            │
│   ingest_update()       →  Company Brain extraction                     │
│   ask_company_brain()   →  Company Brain Q&A                            │
└───────────────────────────────┬─────────────────────────────────────────┘
                                │
┌───────────────────────────────▼─────────────────────────────────────────┐
│  L6 · MEMORY (MongoDB)                                                  │
│   work_updates.channel · pod_conversations · agent_memories · activity    │
└─────────────────────────────────────────────────────────────────────────┘
```

### Design principles

1. **One agent core, many adapters** — Pods and Brain never import Slack SDK or Next.js types.
2. **Identity is per-channel, user is canonical** — `slack_user_id` maps to `users._id`; web uses `session.user_id`.
3. **Every message is tagged** — `channel`, `thread_ref`, `external_message_id` for audit and threading.
4. **Fail closed on identity** — unknown Slack user → link-or-reject flow, never default to Ahmad.
5. **Managers vs employees** — same Pod entrypoint; authorization differs (e.g. dashboard scope).

---

## 4. Core types (ports)

Add to `app/channels/types.py` (or `app/core/ports.py`):

```python
from dataclasses import dataclass
from typing import Any, Literal

ChannelKind = Literal[
    "web_dashboard",   # update form, legacy flows
    "web_pod",         # /pod chat UI
    "slack_dm",        # Slack DM with bot
    "slack_mention",   # @BOB in channel
    "slack_slash",     # /bob command
    # future: "teams_dm", "email", "mobile", "context_api"
]

@dataclass
class InboundMessage:
    channel: ChannelKind
    channel_user_ref: str       # slack U123, session sub, api key id
    text: str
    thread_ref: str | None      # slack thread_ts, web conversation id
    external_id: str | None     # slack event ts — dedup
    metadata: dict[str, Any]    # raw platform payload (adapter only)

@dataclass
class OutboundMessage:
    text: str
    thread_ref: str | None
    metadata: dict[str, Any]    # blocks, markdown mode, etc.

@dataclass
class ResolvedUser:
    user_id: str
    name: str
    persona: str                # employee | manager | admin
```

### ChannelAdapter protocol

```python
class ChannelAdapter(Protocol):
    kind: ChannelKind

    def parse_inbound(self, raw: Any) -> InboundMessage: ...
    def format_outbound(self, msg: OutboundMessage, inbound: InboundMessage) -> Any: ...
    def deliver(self, formatted: Any) -> None: ...   # Slack: chat.postMessage; Web: HTTP response
```

Web is special: **inbound** is already parsed by FastAPI/Next.js; the adapter mainly **formats** the JSON response. Slack needs full parse + deliver.

---

## 5. ChannelService (unified handler)

Single function all channels call:

```python
def handle_inbound(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    msg: InboundMessage,
    *,
    emit: EmitCallback | None = None,
) -> OutboundMessage:
    user = resolve_user(msg.channel, msg.channel_user_ref)
    if not user:
        return OutboundMessage(
            text="I don't know who you are yet. Ask your admin to link your account.",
            thread_ref=msg.thread_ref,
            metadata={},
        )

    # Primary path: Agent Pod (ADK) — same for web and Slack
    result = handle_pod_message(
        memory,
        reasoning,
        user_id=user.user_id,
        message=msg.text,
        emit=emit,
    )

    return OutboundMessage(
        text=result["content"],
        thread_ref=msg.thread_ref,
        metadata={
            "intent": result["metadata"].get("intent"),
            "tools_called": result["metadata"].get("tools_called", []),
            "framework": result["metadata"].get("framework"),
        },
    )
```

**Identity resolver** (`app/channels/identity.py`):

| Channel | Lookup |
|---------|--------|
| `web_pod`, `web_dashboard` | `session.user_id` or `X-Demo-User` (until auth ships) |
| `slack_*` | `users.slack_user_id == channel_user_ref` |

---

## 6. Data model extensions

### `users` (existing)

```json
{
  "slack_user_id": "U0XXXX",
  "slack_team_id": "T0XXXX",
  "channel_links": {
    "slack": { "user_id": "U0XXXX", "linked_at": "..." }
  }
}
```

Prefer top-level `slack_user_id` (already in schema) for hackathon; `channel_links` when we add Teams/email.

### `work_updates.channel` (normalize)

| Value | Meaning |
|-------|---------|
| `web_dashboard` | Update form on `/update` |
| `web_pod` | Pod chat on `/pod` |
| `slack_dm` | Slack direct message |
| `slack_slash` | `/bob` slash command |
| `demo` | Demo replay |

### `pod_conversations` (extend)

```json
{
  "user_id": "...",
  "role": "user|pod",
  "content": "...",
  "channel": "slack_dm",
  "thread_ref": "1234567890.123456",
  "external_id": "1234567891.123456",
  "metadata": { "tools_called": ["share_work_update"] }
}
```

Enables **one conversation history per user per channel** (Slack thread ≠ web pod history).

### `channel_events` (optional, recommended for Slack)

Dedup and debug:

```json
{
  "channel": "slack_dm",
  "external_id": "Ev123",
  "processed_at": "...",
  "user_id": "...",
  "status": "ok|ignored|error"
}
```

---

## 7. Web dashboard — auth roadmap

Not blocking Slack, but channels architecture assumes this upgrade:

| Phase | What | Effort |
|-------|------|--------|
| **W0 (now)** | Demo user picker; document as dev-only | Done |
| **W1** | NextAuth (or Clerk) with 3 demo accounts; JWT → agent-service | ~4h |
| **W2** | Route guard: employees → `/pod`; managers → `/dashboard`, `/brain` | ~2h |
| **W3** | API: reject `user_id` in body when session present; derive from token | ~1h |

```txt
Browser → Next.js (session) → Authorization: Bearer <token>
         → FastAPI middleware → user_id from claims → ChannelService
```

Until W1 ships, web remains a **trusted dev channel**; Slack uses **platform identity** (`slack_user_id`) which is closer to production behavior.

---

## 8. Adding a new channel (checklist)

1. Define `ChannelKind` value in `types.py`.
2. Implement `ChannelAdapter` in `app/channels/<name>/adapter.py`.
3. Register adapter in `app/channels/registry.py`.
4. Add FastAPI router (e.g. `app/channels/slack/router.py`) — verify signatures/webhooks.
5. Extend `resolve_user()` for the new `channel_user_ref` format.
6. Add env vars to `config.py` + `.env.example`.
7. Update `work_updates.channel` + `pod_conversations.channel` on write paths.
8. Seed/link test identities in `scripts/seed.py`.
9. Document in `docs/16-<channel>-implementation.md`.
10. Activity feed: emit `channel_inbound` / `channel_outbound` events.

**Zero changes** required in: `adk_runtime.py`, `adk_tools.py`, `brain.py`, `pipeline.py` (except passing `channel=` through).

---

## 9. Channel comparison

| | Web dashboard | Slack bot |
|--|---------------|-----------|
| **Identity** | Session JWT (target) / demo picker (now) | `slack_user_id` |
| **Interaction** | Rich UI, routing trace, dashboard | Text, threads, optional Block Kit |
| **Best for** | Demo video, manager overview | Daily check-ins, “where work happens” |
| **Inbound transport** | REST `POST /api/pod/chat` | Slack Events API + slash commands |
| **Outbound** | JSON in HTTP response | `chat.postMessage` |
| **Auth complexity** | App login | Slack signing secret + OAuth install |
| **Hackathon priority** | Must work | High value, build after web stable |

---

## 10. File layout (target)

```txt
agent-service/app/
  channels/
    __init__.py
    types.py              # InboundMessage, OutboundMessage, ChannelKind
    identity.py           # resolve_user()
    service.py            # ChannelService.handle_inbound()
    registry.py
    web/
      adapter.py          # JSON format for REST responses
    slack/
      adapter.py          # parse Slack events → InboundMessage
      router.py           # POST /api/channels/slack/events, /commands
      verify.py           # HMAC signing secret
      client.py           # chat.postMessage wrapper
  main.py                 # include slack router
```

REST endpoints evolve to:

| Endpoint | Channel | Notes |
|----------|---------|-------|
| `POST /api/pod/chat` | `web_pod` | Thin wrapper → `ChannelService` |
| `POST /api/updates` | `web_dashboard` | Keep for update form |
| `POST /api/channels/slack/events` | `slack_*` | Events API |
| `POST /api/channels/slack/commands` | `slack_slash` | Slash commands |

---

## 11. Activity & observability

Every inbound message should emit:

```json
{
  "type": "channel_inbound",
  "actor": "Sara",
  "message": "Message via slack_dm",
  "metadata": { "channel": "slack_dm", "thread_ref": "...", "tools_called": [] }
}
```

Dashboard `/api/activity` becomes a **cross-channel audit trail** — strong demo narrative: “same Pod, web or Slack.”

---

## 12. Sequence (any channel)

```mermaid
sequenceDiagram
    participant U as User
    participant C as Channel Adapter
    participant G as ChannelService
    participant I as Identity Resolver
    participant P as ADK Agent Pod
    participant B as Company Brain
    participant M as MongoDB

    U->>C: message (web or Slack)
    C->>G: InboundMessage
    G->>I: resolve(channel_ref)
    I-->>G: user_id
    G->>P: handle_pod_message
    P->>P: recall_private_memory (optional)
    alt work update or question
        P->>B: share_work_update / ask_company_brain
        B->>M: read/write
    end
    P-->>G: pod reply
    G-->>C: OutboundMessage
    C-->>U: formatted response
```

---

## 13. What we are NOT building in channels layer

- Per-channel agent logic (one Pod per user, all channels)
- Autonomous outbound Slack DMs without human trigger (propose-then-approve stays)
- Full Slack workspace ingestion (passive capture — post-hackathon)
- Multi-workspace SaaS install flow (single workspace demo is enough)

---

## 14. Next step

**Implement Slack** per `16-slack-implementation.md`:

1. `ChannelService` + types (small refactor of `/api/pod/chat`)
2. Slack Events API for DMs (conversational Pod)
3. Optional `/bob` slash command as fallback
4. Link demo users ↔ Slack test accounts in seed script

---

*Channels are how users reach their agents. Agents are how the company gets smarter. Keep the boundary clean.*
