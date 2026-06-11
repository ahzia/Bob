# BOB — Slack Channel Implementation

> **Date:** June 10, 2026  
> **Status:** Implementation spec — ready to build  
> **Reads with:** `15-channels.md` (channel architecture), `07-data-model-and-contracts.md`,
> `14-decision-and-execution-plan.md`

---

## 1. Goal

Let employees and managers talk to **their ADK Agent Pod** from Slack — same intelligence as the web `/pod` page, same MongoDB memory, same Company Brain routing.

**Demo story:** Ahmad posts in Slack DM: *"I'm blocked on login API waiting for Sara's specs."* → Pod calls `share_work_update` → Maria asks in Slack: *"What's blocking login?"* → Pod calls `ask_company_brain` → Activity feed shows `channel: slack_dm`.

---

## 2. Scope (hackathon + day-after)

### In scope

| Feature | Priority |
|---------|----------|
| Slack app (bot token + signing secret) | P0 |
| **DM conversations** with bot (Events API) | P0 |
| Map `slack_user_id` → `users._id` | P0 |
| Route messages through `ChannelService` → `handle_pod_message` (ADK) | P0 |
| Reply in thread (threaded DM) | P1 |
| `/bob` slash command (single entry: forwards to Pod) | P1 |
| Link 3 demo users to Slack test accounts | P0 |
| Activity events `channel_inbound` / `slack_dm` | P1 |

### Out of scope (for now)

- Slack OAuth **install flow** for arbitrary workspaces (manual install to dev workspace is fine)
- App Home tab, Block Kit approvals, interactive buttons
- Posting to public channels without @mention (can add `@BOB` mention handler later)
- Autonomous outbound messages (worker proposes → human approves in web first)
- Enterprise Grid / multiple workspaces

---

## 3. Architecture

```txt
┌──────────────────┐         ┌─────────────────────────────────────────┐
│  Slack Workspace │         │  BOB Agent Service (Cloud Run / ngrok)  │
│                  │         │                                         │
│  User DMs @BOB   │─HTTPS──▶│  POST /api/channels/slack/events        │
│  or /bob cmd     │         │    ├─ verify signing secret             │
│                  │◀────────│    ├─ dedup event_id                    │
│                  │         │    ├─ SlackAdapter.parse_inbound()        │
│                  │         │    ├─ ChannelService.handle_inbound()    │
│                  │         │    │     └─ handle_pod_message (ADK)    │
│                  │         │    └─ SlackClient.post_message()          │
└──────────────────┘         └─────────────────────────────────────────┘
                                          │
                                          ▼
                                    MongoDB Atlas
```

**No separate Slack service.** The adapter lives inside `agent-service` — one deploy, one secret store, same ADK runtime.

---

## 4. Slack app setup

### 4.1 Create app

1. Go to [api.slack.com/apps](https://api.slack.com/apps) → **Create New App** → From scratch.
2. Name: `BOB` (or `BOB Dev`).
3. Pick your hackathon/dev workspace.

### 4.2 OAuth & scopes

**Bot Token Scopes** (`OAuth & Permissions`):

| Scope | Why |
|-------|-----|
| `app_mentions:read` | @BOB in channels (phase 2) |
| `chat:write` | Send replies |
| `im:history` | Read DM history (if needed) |
| `im:read` | DM metadata |
| `users:read` | Resolve display names |
| `commands` | `/bob` slash command |

Install to workspace → copy **Bot User OAuth Token** → `SLACK_BOT_TOKEN=xoxb-...`

### 4.3 Signing secret

**Basic Information** → **App Credentials** → **Signing Secret** → `SLACK_SIGNING_SECRET=...`

### 4.3.1 App Home — enable DMs (required)

Slack disables bot DMs by default. Without this step the DM composer shows:

> **Sending messages to this app has been turned off.**

1. In your app dashboard go to **Features → App Home**
2. Under **Show Tabs**, turn **Messages Tab** **ON**
3. Check **Allow users to send Slash commands and messages from the messages tab**
4. **Save**
5. Go to **OAuth & Permissions** → **Reinstall to Workspace** (required after tab/scope changes)
6. In Slack: open **Apps** in the sidebar → select **BOB** → use the **Messages** tab (not a random DM search)

Optional manifest snippet:

```json
"features": {
  "app_home": {
    "home_tab_enabled": false,
    "messages_tab_enabled": true,
    "messages_tab_read_only_enabled": false
  }
}
```

**Workaround before DMs work:** use slash command `/bob your message` in any channel.

### 4.4 Event subscriptions

Enable **Event Subscriptions**:

- Request URL: `https://<your-tunnel-host>/api/channels/slack/events`

> **Important:** This is `/events` — **not** `/commands`.  
> `/commands` is only for the `/bob` slash command (§4.5). Using `/commands` here causes  
> `challenge_failed` / "Your URL didn't respond with the value of the challenge parameter."
- Subscribe to bot events:
  - `message.im` — DMs to the bot (P0)
  - `app_mention` — @BOB in channels (P2)

Slack sends a URL verification challenge on save — endpoint must echo `challenge`.

### 4.5 Slash command (optional but recommended)

**Slash Commands** → Create `/bob`:

- Request URL: `https://<host>/api/channels/slack/commands`
- Description: `Talk to your BOB Agent Pod`
- Usage hint: `[your message]`

### 4.6 Local dev tunnel

```bash
# Terminal 1: agent-service on 8080
uvicorn app.main:app --reload --port 8080

# Terminal 2: public URL for Slack webhooks
./scripts/start_tunnel.sh              # ngrok if authtoken configured, else cloudflared
./scripts/start_tunnel.sh cloudflared  # no account needed
./scripts/start_tunnel.sh ngrok        # needs: ngrok config add-authtoken TOKEN
```

Put `https://<tunnel-host>/api/channels/slack/events` in Slack Event Subscriptions.

For stable demo: deploy to Cloud Run first, use production URL in Slack app.

See also `README.md` → **Helper scripts** and **Slack bot (quick setup)**.

---

## 5. Environment variables

Add to `agent-service/.env` and Cloud Run:

```bash
# Slack channel
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...
SLACK_ENABLED=true

# Optional: restrict to one workspace
SLACK_TEAM_ID=T0XXXXXX
```

Add to `app/config.py`:

```python
slack_bot_token: str = ""
slack_signing_secret: str = ""
slack_enabled: bool = False
slack_team_id: str = ""
```

---

## 6. Identity mapping

### Database

`users.slack_user_id` already exists (`07-data-model-and-contracts.md`). Populate on seed:

```python
# scripts/seed.py — after creating users, set placeholders or real IDs from your workspace
db.users.update_one({"name": "Ahmad"}, {"$set": {"slack_user_id": "U0AHMAD_ID"}})
db.users.update_one({"name": "Sara"},  {"$set": {"slack_user_id": "U0SARA_ID"}})
db.users.update_one({"name": "Maria"}, {"$set": {"slack_user_id": "U0MARIA_ID"}})
```

**Find Slack user IDs:** Slack → profile → ⋮ → Copy member ID.

### Resolver

```python
def resolve_slack_user(slack_user_id: str) -> dict | None:
    return memory.get_user_by_slack_id(slack_user_id)  # new MemoryStore method
```

### Unknown users

Reply in Slack (do not crash):

> Hi! I don't have your BOB account linked yet. Your Slack ID is `U0XXX` — ask your admin to add it to the team roster.

Emit `channel_identity_missing` activity event.

---

## 7. Implementation plan

### Phase S0 — Channel foundation (~2h)

Refactor without Slack yet — unblocks clean integration.

| Task | File |
|------|------|
| Add `InboundMessage`, `OutboundMessage`, `ChannelKind` | `app/channels/types.py` |
| Add `ChannelService.handle_inbound()` | `app/channels/service.py` |
| Wire `POST /api/pod/chat` through ChannelService | `app/main.py` |
| Pass `channel="web_pod"` into `ingest_update` / pod metadata | `adk_tools.py`, `pod_agent.py` |
| Add `get_user_by_slack_id()` | `mongo_direct.py` |

### Phase S1 — Slack adapter core (~3h)

| Task | File |
|------|------|
| HMAC signature verification | `app/channels/slack/verify.py` |
| Parse `message.im` events → `InboundMessage` | `app/channels/slack/adapter.py` |
| `chat.postMessage` client | `app/channels/slack/client.py` |
| Events router + URL verification | `app/channels/slack/router.py` |
| Register router in `main.py` | `app/main.py` |
| Dedup by `event_id` | `channel_events` collection or in-memory TTL cache |

### Phase S2 — Conversational DM (~1h)

| Task | Detail |
|------|--------|
| Ignore bot's own messages | `event.bot_id` / `event.subtype == bot_message` |
| Reply in thread | `thread_ts=event.thread_ts or event.ts` |
| Typing indicator | Optional `chat.postEphemeral` or "BOB is thinking…" placeholder |
| Timeout | Slack requires 3s ack for events — **ack immediately**, process async |

**Critical Slack pattern:**

```python
@router.post("/api/channels/slack/events")
async def slack_events(request: Request, background_tasks: BackgroundTasks):
    body = await request.body()
    verify_slack_signature(body, request.headers, settings.slack_signing_secret)
    payload = json.loads(body)

    if payload.get("type") == "url_verification":
        return {"challenge": payload["challenge"]}

    # ACK within 3 seconds
    background_tasks.add_task(process_slack_event, payload)
    return Response(status_code=200)
```

### Phase S3 — Slash command (~1h)

`/bob I'm blocked on the login API` → same `ChannelService` path, `channel="slack_slash"`.

Slash commands must respond within 3s — for long ADK runs:

1. Immediate: `{"response_type": "ephemeral", "text": "On it…"}`
2. Or use `response_url` to post full reply when ADK finishes (recommended for >3s).

### Phase S4 — Polish (~2h)

- Seed script links real Slack IDs
- Activity feed shows Slack icon/metadata
- README section: Slack setup steps
- Demo script: Ahmad DM → Maria DM → dashboard updates

---

## 8. Code sketches

### 8.1 Slack adapter — parse DM

```python
def parse_message_im(event: dict, team_id: str) -> InboundMessage | None:
    if event.get("bot_id") or event.get("subtype"):
        return None
    text = (event.get("text") or "").strip()
    if not text:
        return None
    return InboundMessage(
        channel="slack_dm",
        channel_user_ref=event["user"],
        text=text,
        thread_ref=event.get("thread_ts") or event.get("ts"),
        external_id=event.get("client_msg_id") or event["ts"],
        metadata={"team_id": team_id, "channel_id": event.get("channel")},
    )
```

### 8.2 Slack client — reply

```python
async def post_message(channel: str, text: str, thread_ts: str | None = None) -> None:
    async with httpx.AsyncClient() as client:
        await client.post(
            "https://slack.com/api/chat.postMessage",
            headers={"Authorization": f"Bearer {settings.slack_bot_token}"},
            json={
                "channel": channel,
                "text": text,
                "thread_ts": thread_ts,
            },
        )
```

### 8.3 Process event (background)

```python
async def process_slack_event(payload: dict) -> None:
    event = payload.get("event", {})
    if event.get("type") != "message" or event.get("channel_type") != "im":
        return

    inbound = parse_message_im(event, payload.get("team_id", ""))
    if not inbound:
        return

    outbound = handle_inbound(get_memory(), get_reasoning(), inbound, emit=emit_activity)

    await post_message(
        channel=event["channel"],
        text=outbound.text,
        thread_ts=inbound.thread_ref,
    )
```

### 8.4 Signature verification

```python
import hmac, hashlib, time

def verify_slack_signature(body: bytes, headers: dict, secret: str, max_age: int = 300) -> None:
    ts = headers.get("X-Slack-Request-Timestamp", "")
    sig = headers.get("X-Slack-Signature", "")
    if abs(time.time() - int(ts)) > max_age:
        raise HTTPException(401, "Stale request")
    base = f"v0:{ts}:{body.decode()}"
    expected = "v0=" + hmac.new(secret.encode(), base.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, sig):
        raise HTTPException(401, "Invalid signature")
```

---

## 9. API routes

| Method | Path | Purpose |
|--------|------|---------|
| `POST` | `/api/channels/slack/events` | Events API (DMs, mentions) |
| `POST` | `/api/channels/slack/commands` | `/bob` slash command |
| `GET` | `/api/channels/slack/health` | `{ "enabled": true, "team_id": "..." }` |

Existing routes unchanged for web:

| Method | Path | Channel |
|--------|------|---------|
| `POST` | `/api/pod/chat` | `web_pod` |

---

## 10. Dependencies

Add to `requirements.txt`:

```txt
httpx>=0.27.0   # already present — used for Slack Web API
```

No `slack-sdk` required for MVP (raw HTTP keeps deps minimal). Optional later: `slack-bolt` if event handling grows complex.

---

## 11. Security checklist

- [ ] Verify `X-Slack-Signature` on **every** Slack POST
- [ ] Reject events if `SLACK_TEAM_ID` set and `team_id` mismatches
- [ ] Never log `SLACK_BOT_TOKEN`
- [ ] Dedup `event_id` to prevent double-processing on retries
- [ ] Ignore messages from unlinked users (no default user fallback)
- [ ] Rate limit `/api/channels/slack/*` per `slack_user_id` (optional)

---

## 12. Testing

### Manual

1. Link Ahmad's `slack_user_id` in MongoDB.
2. DM the bot: `hi` → expect Pod greeting with private memory context.
3. DM: `I'm blocked on login API waiting for Sara's specs` → expect extraction + dashboard blocker.
4. DM as Maria: `What is blocking the login project?` → Brain Q&A reply.
5. Check `/api/activity` for `channel_inbound` / `slack_dm`.

### curl (URL verification)

```bash
curl -X POST http://localhost:8080/api/channels/slack/events \
  -H "Content-Type: application/json" \
  -d '{"type":"url_verification","challenge":"test_challenge"}'
# → {"challenge":"test_challenge"}
```

Note: real events need valid signature headers — use Slack's **Request URL test** or DM the bot.

---

## 13. Demo script (video)

| Step | Who | Slack | Expected |
|------|-----|-------|----------|
| 1 | Ahmad | DM: blocker update | Pod confirms share with Company Brain |
| 2 | Web | Maria opens dashboard | Blocker visible |
| 3 | Maria | DM: "What's blocking login?" | Pod answers from Brain |
| 4 | Sara | DM: "I finished the login screen" | Task → done, blocker resolved |
| 5 | Web | Activity feed | Shows `slack_dm` + ADK `tools_called` |

**Narration line:** *"Same Agent Pod, whether Sara uses Slack or the web — one brain, one memory graph."*

---

## 14. Failure modes & fallbacks

| Failure | Behavior |
|---------|----------|
| *Sending messages to this app has been turned off* (UI) | Enable **App Home → Messages Tab** + *Allow users to send…* → Reinstall app (§4.3.1) |
| `messages_tab_disabled` (API) | Same fix as above |
| ADK timeout (>3s Slack ack) | Ack event; post reply via `chat.postMessage` in background |
| Unknown `slack_user_id` | Friendly link request message |
| `SLACK_ENABLED=false` | Return 503 on Slack routes; web unaffected |
| Gemini API error | ADK falls back to keyword router; still reply in Slack |
| MongoDB down | Ephemeral error in Slack; log to activity |

---

## 15. Future Slack enhancements

| Enhancement | When |
|-------------|------|
| `@BOB` in project channels | Phase 2 — `app_mention` handler |
| Block Kit approval buttons | With propose-then-approve UX |
| Slack Connect / shared channels | Post-hackathon |
| Passive thread ingestion | `startup-strategy-notes.md` capture strategy |
| `slack-sdk` / Bolt | If event surface grows beyond 2 endpoints |

---

## 16. File checklist

```txt
agent-service/app/
  channels/
    types.py
    service.py
    identity.py
    slack/
      __init__.py
      adapter.py
      router.py
      verify.py
      client.py
  config.py                 # + slack_* settings
  main.py                   # include slack router

agent-service/scripts/
  seed.py                   # + slack_user_id for demo users
  link_slack_users.py       # optional CLI: --name Ahmad --slack-id U0XXX

docs/
  15-channels.md            # architecture (this doc's parent)
  16-slack-implementation.md
```

---

## 17. Implementation order (recommended)

```
S0 ChannelService refactor (web still works)
  → S1 Slack events + verify + DM
    → link demo Slack IDs (seed)
      → S3 slash command
        → S4 activity + demo polish
```

**Estimated total:** ~8–10 hours for solid Slack DM Pod integration.

---

*Slack is where work already happens. The Pod should meet employees there — through the same ADK agent, not a separate hack.*
