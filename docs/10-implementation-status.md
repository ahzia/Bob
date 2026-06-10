# BOB — Implementation Status

> Updated: June 10, 2026 — initial scaffold landed.
> **Project root:** `rapid-agent-hackthon/` (run commands from there unless noted).

## Done (Milestone A partial)

| Item | Location |
|---|---|
| Repo structure (`agent-service/`, `frontend/`, MIT LICENSE) | `rapid-agent-hackthon/` |
| FastAPI agent service with core loop | `agent-service/app/` |
| Ports & adapters (core vs `gemini_client`, `mongo_direct`) | `agent-service/app/core/`, `adapters/` |
| REST API per doc 07 | `agent-service/app/main.py` |
| Demo fallbacks (RelAI pattern) | `adapters/demo_fallback.py` |
| Gemini JSON validate + retry | `adapters/gemini_client.py` |
| Seed script | `agent-service/scripts/seed.py` |
| Smoke tests | `scripts/check_mongo.py`, `check_gemini.py`, `check_api.py` |
| Extraction acceptance test | `scripts/test_extraction.py` |
| Next.js UI (landing, update, brain, dashboard + activity poll) | `frontend/src/app/` |
| Dockerfile | `agent-service/Dockerfile` |

## You need to configure (blocking full loop)

1. **`agent-service/.env`**
   ```bash
   cp agent-service/.env.example agent-service/.env
   ```
   - `MONGODB_URI` — Atlas connection string (database name `bob` in URI)
   - `GOOGLE_API_KEY` — or `GOOGLE_CLOUD_PROJECT` + Vertex
   - Optional: `USE_DEMO_FALLBACK=true` for demo without live Gemini

2. **`frontend/.env.local`**
   ```bash
   cp frontend/.env.example frontend/.env.local
   ```
   - `NEXT_PUBLIC_API_URL=http://127.0.0.1:8080`

3. **Seed MongoDB**
   ```bash
   cd agent-service && source .venv/bin/activate
   python scripts/check_mongo.py
   python scripts/seed.py
   ```

4. **Run locally**
   ```bash
   # terminal 1
   cd agent-service && source .venv/bin/activate
   uvicorn app.main:app --reload --port 8080

   # terminal 2
   cd frontend && npm run dev
   ```

## Next (Milestone B–E)

- [x] **MongoDB MCP** bridge (`app/adapters/mongo_mcp.py`, `scripts/check_mcp.py`) — Brain reads blockers via MCP
- [x] **Demo replay** (`app/core/demo_replay.py`, `POST /api/demo/replay`, dashboard Play Demo button)
- [x] **Cloud Run deploy script** (`scripts/deploy_cloud_run.sh`)
- [x] Frontend theme + demo user picker in nav
- [x] **Agent Pod chat** (`/pod`) — conversational UI routing to Company Brain + MongoDB
- [x] Dashboard 500 fix (timezone-aware datetime handling)
- [ ] First **Cloud Run** deploy (run deploy script with your GCP project)
- [ ] Live Gemini extraction tuned on Ahmad/Sara (set `USE_DEMO_FALLBACK=false`)
- [ ] ADK agent wrapper (optional upgrade from direct GenAI)
- [ ] Record submission video + Devpost

## Quick verify

```bash
cd agent-service && source .venv/bin/activate
python scripts/test_extraction.py
BOB_API_URL=http://127.0.0.1:8080 python scripts/check_api.py
```
