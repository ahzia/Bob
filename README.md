# BOB — Business Operations Brain

> Personal agents for every employee. One living brain for the company.

BOB turns daily work updates into structured company memory so managers and AI agents can see what is
blocked, what changed, and what needs action.

**Hackathon:** [Google Cloud Rapid Agent Hackathon](https://rapid-agent.devpost.com/) — **MongoDB track**

This folder (`rapid-agent-hackthon/`) is the **hackathon project root** — code, docs, and submission assets live here.

## Architecture

```txt
Next.js Web App  →  BOB Agent Service (FastAPI + Gemini)  →  MongoDB Atlas
                              ↓
                    Company Brain · Blocker Monitor · Pod Simulator
```

- **Gemini** — reasoning and structured extraction
- **Google GenAI / Agent Builder ecosystem** — agent orchestration path (ADK integration in progress)
- **MongoDB Atlas** — persistent company memory
- **MongoDB MCP Server** — partner tool bridge (see `agent-service/scripts/check_mcp.py`)

## Quick start

Run all commands from this directory (`rapid-agent-hackthon/`).

### 1. Agent service

```bash
cd agent-service
cp .env.example .env
# Edit .env: MONGODB_URI, GOOGLE_API_KEY (or Vertex project)

python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

python scripts/check_mongo.py
python scripts/check_gemini.py   # optional if using demo fallback only
python scripts/seed.py

USE_DEMO_FALLBACK=true uvicorn app.main:app --reload --port 8080
```

### 2. Frontend

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

Open http://localhost:3000

### Smoke tests

```bash
cd agent-service && source .venv/bin/activate
python3 scripts/check_mongo.py
python3 scripts/check_gemini.py
python3 scripts/check_mcp.py      # requires Node.js/npx
BOB_API_URL=http://127.0.0.1:8080 python3 scripts/check_api.py
```

### Play demo (paced replay)

From the **Dashboard** → **Play Demo**, or via CLI:

```bash
BOB_API_URL=http://127.0.0.1:8080 python3 scripts/demo_replay.py
```

### Deploy to Cloud Run

```bash
cd agent-service
export GCP_PROJECT_ID=your-project
./scripts/deploy_cloud_run.sh
```

## Helper scripts (`agent-service/scripts/`)

Run from `agent-service/` with venv active unless noted.

### Health & connectivity

| Script | Purpose |
|--------|---------|
| `check_mongo.py` | Verify `MONGODB_URI` and list collections |
| `check_gemini.py` | Test Gemini API key / Vertex config |
| `check_mcp.py` | Smoke-test MongoDB MCP server (`npx mongodb-mcp-server`) |
| `check_api.py` | `GET /health` against running service (`BOB_API_URL` env, default `http://127.0.0.1:8080`) |

```bash
python3 scripts/check_mongo.py
python3 scripts/check_gemini.py
python3 scripts/check_mcp.py
BOB_API_URL=http://127.0.0.1:8080 python3 scripts/check_api.py
```

### Data & demo

| Script | Purpose |
|--------|---------|
| `seed.py` | Reset and seed demo users (Ahmad, Sara, Maria) + Login Project |
| `inspect_db.py` | Print collection counts and sample documents |
| `fix_datetimes.py` | Normalize timezone-naive datetimes (dashboard age fix) |
| `test_extraction.py` | Run Gemini extraction on fixed demo messages |
| `demo_replay.py` | Paced demo replay via API (`BOB_API_URL`) |

```bash
python3 scripts/seed.py
python3 scripts/inspect_db.py
BOB_API_URL=http://127.0.0.1:8080 python3 scripts/demo_replay.py
```

### Slack channel

| Script | Purpose |
|--------|---------|
| `link_slack_users.py` | Link a BOB user to a Slack member ID |
| `start_tunnel.sh` | Expose port 8080 for Slack webhooks (ngrok or cloudflared) |

```bash
# Link your Slack member ID (profile → ⋮ → Copy member ID)
python3 scripts/link_slack_users.py --name Ahmad --slack-id U0XXXXXXXX

# Terminal 1: agent service
uvicorn app.main:app --reload --port 8080

# Terminal 2: public tunnel for Slack Request URLs
./scripts/start_tunnel.sh              # auto: ngrok if authtoken set, else cloudflared
./scripts/start_tunnel.sh cloudflared  # force cloudflared (no account)
./scripts/start_tunnel.sh ngrok        # force ngrok (needs: ngrok config add-authtoken TOKEN)
```

Paste tunnel URLs into your Slack app (**two different places**):

| Slack setting | URL path |
|---------------|----------|
| **Event Subscriptions → Request URL** | `https://<tunnel-host>/api/channels/slack/events` |
| **Slash Commands → `/bob` → Request URL** | `https://<tunnel-host>/api/channels/slack/commands` |

Do **not** put `/commands` in Event Subscriptions — Slack will fail URL verification.

Full Slack setup: [`docs/16-slack-implementation.md`](docs/16-slack-implementation.md)

### Deploy

| Script | Purpose |
|--------|---------|
| `deploy_cloud_run.sh` | Build and deploy agent-service to Google Cloud Run |

---

## Slack bot (quick setup)

1. Create app at [api.slack.com/apps](https://api.slack.com/apps) — add bot scopes: `chat:write`, `im:history`, `im:read`, `commands`, `users:read`
2. **App Home → Show Tabs → Messages Tab** — turn **on**, and check **Allow users to send Slash commands and messages from the messages tab** (required for DMs)
3. **Event Subscriptions** — enable, subscribe to `message.im`, set Request URL to your tunnel `/api/channels/slack/events`
4. Add tokens to `agent-service/.env`:

```bash
SLACK_ENABLED=true
SLACK_BOT_TOKEN=xoxb-...
SLACK_SIGNING_SECRET=...
```

5. Reinstall app to workspace after scope changes (**OAuth & Permissions → Reinstall**)
6. Link your Slack ID: `python3 scripts/link_slack_users.py --name Ahmad --slack-id U0XXX`
7. Open the bot under **Apps** in Slack → **Messages** tab → send a DM

**Until DMs work:** use `/bob your message here` in any channel where the command is installed.

### Troubleshooting

| Symptom | Fix |
|---------|-----|
| *Sending messages to this app has been turned off* | **App Home → Messages Tab → ON** + check *Allow users to send…* → Reinstall app → reopen DM from **Apps** sidebar |
| Slack URL verification fails | Keep `uvicorn` + tunnel running; `SLACK_ENABLED=true`; check tunnel URL ends with `/api/channels/slack/events` |
| Bot doesn't know who you are | Run `link_slack_users.py` with your Slack member ID |
| `messages_tab_disabled` API error | Same as first row — enable Messages Tab in App Home |
| ngrok `ERR_NGROK_4018` | `ngrok config add-authtoken TOKEN` from [dashboard.ngrok.com](https://dashboard.ngrok.com) or use `./scripts/start_tunnel.sh cloudflared` |

## API (agent service)

| Endpoint | Purpose |
|---|---|
| `GET /health` | Health check |
| `POST /api/pod/chat` | Talk to your ADK Agent Pod (web channel) |
| `POST /api/updates` | Submit employee update → extract → store |
| `POST /api/ask` | Company Brain Q&A |
| `POST /api/actions/follow-up` | Draft follow-up message |
| `GET /api/dashboard` | Dashboard data |
| `GET /api/activity` | Live activity feed |
| `GET /api/agents` | Agent roster (Pods + Brain + Workers) |
| `GET /api/channels/slack/health` | Slack channel status |
| `POST /api/channels/slack/events` | Slack Events API webhook |
| `POST /api/channels/slack/commands` | `/bob` slash command |
| `POST /api/workers/blocker-monitor/run` | Run Blocker Monitor |

See `docs/07-data-model-and-contracts.md` for full contracts.

## Docs

Planning and architecture: [`docs/`](docs/)

## License

MIT — see [LICENSE](LICENSE)
