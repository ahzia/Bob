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

## API (agent service)

| Endpoint | Purpose |
|---|---|
| `GET /health` | Health check |
| `POST /api/updates` | Submit employee update → extract → store |
| `POST /api/ask` | Company Brain Q&A |
| `POST /api/actions/follow-up` | Draft follow-up message |
| `GET /api/dashboard` | Dashboard data |
| `GET /api/activity` | Live activity feed |
| `POST /api/workers/blocker-monitor/run` | Run Blocker Monitor |

See `docs/07-data-model-and-contracts.md` for full contracts.

## Docs

Planning and architecture: [`docs/`](docs/)

## License

MIT — see [LICENSE](LICENSE)
