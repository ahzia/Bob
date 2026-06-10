from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.config import settings
from app.core.brain import ask_company_brain
from app.core.pipeline import ingest_update
from app.core.workers.blocker_monitor import run_blocker_monitor
from app.services import emit_activity, get_memory, get_reasoning, mcp_status

app = FastAPI(title="BOB Agent Service", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class UpdateRequest(BaseModel):
    user_id: str
    text: str
    channel: str = "web"


class AskRequest(BaseModel):
    user_id: str
    question: str


class FollowUpRequest(BaseModel):
    blocker_id: str
    requested_by: str
    instruction: str | None = None


class WorkerScope(BaseModel):
    project_id: str | None = None
    since_hours: int = 48


class WorkerRequest(BaseModel):
    scope: WorkerScope = Field(default_factory=WorkerScope)


@app.get("/health")
def health() -> dict[str, Any]:
    model = settings.gemini_flash_model
    mongo_ok = bool(settings.mongodb_uri)
    return {
        "ok": mongo_ok,
        "mcp": mcp_status(),
        "model": model,
        "demo_fallback": settings.use_demo_fallback,
    }


@app.post("/api/updates")
def submit_update(body: UpdateRequest, x_demo_user: str | None = Header(default=None)) -> dict[str, Any]:
    user_id = body.user_id or x_demo_user
    if not user_id:
        raise HTTPException(400, "user_id required")
    try:
        return ingest_update(
            get_memory(),
            get_reasoning(),
            user_id=user_id,
            text=body.text,
            channel=body.channel,
            emit=emit_activity,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/api/ask")
def ask_brain(body: AskRequest) -> dict[str, Any]:
    try:
        return ask_company_brain(
            get_memory(),
            get_reasoning(),
            user_id=body.user_id,
            question=body.question,
            emit=emit_activity,
        )
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/api/actions/follow-up")
def follow_up(body: FollowUpRequest) -> dict[str, str]:
    memory = get_memory()
    reasoning = get_reasoning()
    blocker = memory.get_blocker(body.blocker_id)
    if not blocker:
        raise HTTPException(404, "Blocker not found")
    manager = memory.get_user(body.requested_by)
    if not manager:
        raise HTTPException(404, "Manager not found")
    recipient_id = blocker.get("blocking_user_id")
    recipient = memory.get_user(recipient_id) if recipient_id else None
    if not recipient:
        raise HTTPException(404, "Recipient not found")
    draft = reasoning.draft_follow_up(blocker, manager, recipient, None, body.instruction)
    return {"draft": draft}


@app.get("/api/dashboard")
def dashboard() -> dict[str, Any]:
    try:
        return get_memory().get_dashboard()
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.get("/api/activity")
def activity(limit: int = 50) -> dict[str, Any]:
    return {"events": get_memory().list_activity(limit=limit)}


@app.get("/api/users")
def list_users() -> dict[str, Any]:
    return {"users": get_memory().list_users()}


@app.post("/api/workers/blocker-monitor/run")
def blocker_monitor_run(body: WorkerRequest) -> dict[str, Any]:
    return run_blocker_monitor(
        get_memory(),
        get_reasoning(),
        since_hours=body.scope.since_hours,
        emit=emit_activity,
    )
