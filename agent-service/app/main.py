import asyncio
import json
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.channels.service import handle_inbound
from app.channels.slack.router import router as slack_router
from app.channels.types import InboundMessage
from app.config import settings
from app.core.brain import ask_company_brain
from app.core.pipeline import ingest_update
from app.core.workers.blocker_monitor import run_blocker_monitor
from app.core.demo_replay import get_replay_status, start_demo_replay
from app.adapters.mongo_mcp import check_mcp_connection
from app.services import emit_activity, get_memory, get_reasoning, mongodb_track_status, mcp_status

@asynccontextmanager
async def lifespan(_app: FastAPI):
    if settings.use_mcp and settings.mongodb_uri:
        try:
            await asyncio.to_thread(check_mcp_connection, force=True)
        except Exception:
            pass
    yield


app = FastAPI(title="BOB Agent Service", version="0.1.0", lifespan=lifespan)
app.include_router(slack_router)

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


class PodChatRequest(BaseModel):
    user_id: str
    message: str


class FollowUpRequest(BaseModel):
    blocker_id: str
    requested_by: str
    instruction: str | None = None


class WorkerScope(BaseModel):
    project_id: str | None = None
    since_hours: int = 48


class WorkerRequest(BaseModel):
    scope: WorkerScope = Field(default_factory=WorkerScope)


@app.get("/api/mongodb/status")
def mongodb_status(refresh_mcp: bool = False) -> dict[str, Any]:
    """MongoDB track demo endpoint — Atlas collections + MCP connection for judges."""
    if refresh_mcp:
        check_mcp_connection(force=True)
    return mongodb_track_status()


@app.get("/health")
def health(refresh_mcp: bool = False) -> dict[str, Any]:
    if refresh_mcp:
        check_mcp_connection(force=True)
    model = settings.gemini_flash_model
    mongo_ok = bool(settings.mongodb_uri)
    return {
        "ok": mongo_ok,
        "mcp": mcp_status(),
        "model": model,
        "agent_framework": "google-adk" if settings.use_adk else "keyword-router",
        "demo_fallback": settings.use_demo_fallback,
        "use_mcp": settings.use_mcp,
        "use_adk": settings.use_adk,
        "slack_enabled": settings.slack_enabled,
        "slack_configured": bool(settings.slack_bot_token and settings.slack_signing_secret),
    }


@app.post("/api/demo/replay")
def demo_replay() -> dict[str, Any]:
    try:
        return start_demo_replay(get_memory(), get_reasoning(), emit_activity)
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.get("/api/demo/replay/status")
def demo_replay_status() -> dict[str, Any]:
    return get_replay_status()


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


@app.get("/api/routing/config")
def routing_config() -> dict[str, Any]:
    return {"enabled": settings.routing_live_enabled}


@app.get("/api/routing/stream")
async def routing_stream(since: str | None = None) -> StreamingResponse:
    """SSE stream of routing trace updates — one event per step persist."""

    async def event_generator():
        if not settings.routing_live_enabled:
            yield "event: disabled\ndata: {}\n\n"
            return

        from app.channels.routing_broadcast import subscribe, trace_event_payload, unsubscribe

        q = subscribe()
        try:
            yield "event: connected\ndata: {}\n\n"
            while True:
                await asyncio.sleep(0.12)
                while True:
                    try:
                        trace = q.get_nowait()
                    except Exception:
                        break
                    if since and trace.get("started_at", "") < since:
                        continue
                    yield f"event: trace\ndata: {trace_event_payload(trace)}\n\n"
        finally:
            unsubscribe(q)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.get("/api/routing/traces")
def list_routing_traces(limit: int = 15, since: str | None = None) -> dict[str, Any]:
    """Live routing traces. Use `since` (ISO) to only return traces started after page load."""
    if not settings.routing_live_enabled:
        return {"enabled": False, "traces": []}
    return {
        "enabled": True,
        "traces": get_memory().list_routing_traces(
            limit=min(limit, 50),
            since=since,
        ),
    }


@app.get("/api/routing/traces/{trace_id}")
def get_routing_trace(trace_id: str) -> dict[str, Any]:
    if not settings.routing_live_enabled:
        raise HTTPException(404, "Live routing is disabled")
    trace = get_memory().get_routing_trace(trace_id)
    if not trace:
        raise HTTPException(404, "Routing trace not found")
    return {"trace": trace}


@app.get("/api/routing/latest")
def routing_latest(limit: int = 10) -> dict[str, Any]:
    """Recent routing graphs for dashboard realtime UI."""
    if not settings.routing_live_enabled:
        return {"enabled": False, "traces": []}
    return {
        "enabled": True,
        "traces": get_memory().list_routing_traces(limit=min(limit, 20)),
    }


@app.get("/api/users")
def list_users() -> dict[str, Any]:
    return {"users": get_memory().list_users()}


@app.get("/api/agents")
def list_agents() -> dict[str, Any]:
    """Agent roster — per-user ADK Pods + Company Brain + Workers."""
    memory = get_memory()
    users = memory.list_users()
    pods = [
        {
            "id": f"pod_{u['id']}",
            "name": f"{u['name']}'s Agent Pod",
            "type": "LlmAgent",
            "framework": "google-adk" if settings.use_adk else "simulated",
            "model": settings.gemini_flash_model,
            "user_id": u["id"],
            "role": u.get("role"),
        }
        for u in users
    ]
    return {
        "framework": "google-adk" if settings.use_adk else "keyword-router",
        "agents": [
            *pods,
            {
                "id": "company_brain",
                "name": "Company Brain",
                "type": "LlmAgent",
                "framework": "google-adk" if settings.use_adk else "google-genai",
                "model": settings.gemini_pro_model,
                "tools": ["extract", "answer", "mongodb", "mcp"],
            },
            {
                "id": "blocker_monitor",
                "name": "Blocker Monitor Worker",
                "type": "LoopAgent",
                "framework": "scheduled",
                "description": "Scans for stale blockers and proposes follow-ups",
            },
        ],
    }


@app.post("/api/pod/chat")
def pod_chat(body: PodChatRequest) -> dict[str, Any]:
    try:
        inbound = InboundMessage(
            channel="web_pod",
            channel_user_ref=body.user_id,
            text=body.message,
        )
        outbound = handle_inbound(
            get_memory(),
            get_reasoning(),
            inbound,
            emit=emit_activity,
        )
        return {
            "message_id": outbound.metadata.get("message_id", ""),
            "role": "pod",
            "content": outbound.text,
            "metadata": outbound.metadata,
        }
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.get("/api/pod/messages")
def pod_messages(user_id: str, limit: int = 100) -> dict[str, Any]:
    if not user_id:
        raise HTTPException(400, "user_id required")
    try:
        return {"messages": get_memory().list_pod_messages(user_id, limit=limit)}
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.get("/api/pod/memory")
def pod_memory(user_id: str) -> dict[str, Any]:
    if not user_id:
        raise HTTPException(400, "user_id required")
    try:
        memory = get_memory()
        return {
            "private": memory.list_agent_memories(user_id, scope="private"),
            "note": "Private pod memory is per-user. Shared company memory lives in work_updates, tasks, blockers, etc.",
        }
    except Exception as exc:
        raise HTTPException(500, str(exc)) from exc


@app.post("/api/workers/blocker-monitor/run")
def blocker_monitor_run(body: WorkerRequest) -> dict[str, Any]:
    return run_blocker_monitor(
        get_memory(),
        get_reasoning(),
        since_hours=body.scope.since_hours,
        emit=emit_activity,
    )
