"""Live routing trace — step-by-step timeline for the realtime graph UI."""

from __future__ import annotations

import json
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any, Iterator

from app.config import settings
from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore

_session: ContextVar[RoutingSession | None] = ContextVar("routing_session", default=None)

_CHANNEL_LABELS = {
    "web_pod": "Web",
    "web_dashboard": "Web",
    "slack_dm": "Slack DM",
    "slack_mention": "Slack mention",
    "slack_slash": "Slack /bob",
}


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _truncate(value: Any, limit: int = 1200) -> Any:
    if isinstance(value, str):
        return value if len(value) <= limit else value[:limit] + "…"
    if isinstance(value, dict):
        raw = json.dumps(value, default=str)
        if len(raw) <= limit:
            return value
        return json.loads(raw[: limit - 1] + "}")
    return value


def get_routing_session() -> RoutingSession | None:
    return _session.get()


class _NullRoutingSession:
    """No-op session when live routing observability is disabled."""

    trace_id = ""

    def complete(self, result: dict[str, Any]) -> None:
        pass

    def fail(self, error: str) -> None:
        pass

    def add_step(self, **kwargs: Any) -> str:
        return ""


class RoutingSession:
    def __init__(
        self,
        memory: MemoryStore,
        *,
        user_id: str,
        user_name: str,
        channel: str,
        message: str,
        emit: EmitCallback | None = None,
    ):
        self.memory = memory
        self.trace_id = str(uuid.uuid4())
        self.user_id = user_id
        self.user_name = user_name
        self.channel = channel
        self.message = message
        self.emit = emit
        self.status = "running"
        self.started_at = _now_iso()
        self.updated_at = self.started_at
        self.active_node = "user"
        self.active_step_id: str | None = None
        self.steps: list[dict[str, Any]] = []
        self.reply: str | None = None
        self.graph: dict[str, Any] | None = None
        self._step_counter = 0

    def _next_id(self) -> str:
        self._step_counter += 1
        return f"step-{self._step_counter}"

    def _finish_active_steps(self) -> None:
        changed = False
        for step in self.steps:
            if step["status"] == "active":
                step["status"] = "done"
                changed = True
        if changed:
            self.updated_at = _now_iso()
            self._persist()

    def add_step(
        self,
        *,
        phase: str,
        node: str,
        title: str,
        detail: str = "",
        status: str = "done",
        request: Any | None = None,
        response: Any | None = None,
    ) -> str:
        if status != "active":
            self._finish_active_steps()
        step_id = self._next_id()
        step = {
            "id": step_id,
            "at": _now_iso(),
            "phase": phase,
            "node": node,
            "title": title,
            "detail": detail,
            "status": status,
            "request": _truncate(request) if request is not None else None,
            "response": _truncate(response) if response is not None else None,
        }
        self.steps.append(step)
        self.active_node = node
        self.active_step_id = step_id
        self.updated_at = step["at"]
        self._persist()

        if self.emit:
            self.emit(
                ActivityEvent(
                    type="routing_step",
                    message=title,
                    actor="BOB",
                    metadata={
                        "trace_id": self.trace_id,
                        "step": step,
                        "active_node": node,
                        "channel": self.channel,
                    },
                )
            )
        return step_id

    def start(self) -> None:
        channel_label = _CHANNEL_LABELS.get(self.channel, self.channel)
        self.add_step(
            phase="inbound",
            node="user",
            title="Message received",
            detail=f"{self.user_name} via {channel_label}",
            request={"text": self.message, "channel": self.channel},
        )
        self.add_step(
            phase="agent",
            node="bob",
            title=f"Routing to {self.user_name}'s personal agent",
            detail="BOB (Google ADK) evaluating message and choosing tools",
            status="active",
        )

    def complete(self, result: dict[str, Any]) -> None:
        meta = result.get("metadata") or {}
        self.graph = meta.get("routing_graph")
        self.reply = result.get("content")
        intent = meta.get("intent", "chat")

        if meta.get("internal_draft"):
            self.add_step(
                phase="polish",
                node="bob",
                title="Response polished for user",
                detail="Internal draft rewritten as BOB voice",
                request={"draft_preview": str(meta.get("internal_draft", ""))[:200]},
                response={"text_preview": (self.reply or "")[:200]},
            )

        self.add_step(
            phase="outbound",
            node="user",
            title="Reply delivered",
            detail=f"Intent: {intent}",
            response={"text": self.reply},
        )
        self.status = "complete"
        self.active_node = "user"
        self.updated_at = _now_iso()
        self._persist()

        if self.emit:
            self.emit(
                ActivityEvent(
                    type="routing_trace",
                    message=f"Routing complete for {self.user_name}",
                    actor="BOB",
                    metadata={
                        "trace_id": self.trace_id,
                        "routing_graph": self.graph,
                        "channel": self.channel,
                    },
                )
            )

    def fail(self, error: str) -> None:
        self.status = "error"
        self.add_step(
            phase="error",
            node="bob",
            title="Routing failed",
            detail=error,
            status="error",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.trace_id,
            "status": self.status,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "channel": self.channel,
            "message": self.message,
            "reply": self.reply,
            "started_at": self.started_at,
            "updated_at": self.updated_at,
            "active_node": self.active_node,
            "active_step_id": self.active_step_id,
            "steps": self.steps,
            "graph": self.graph,
        }

    def _persist(self) -> None:
        try:
            payload = self.to_dict()
            self.memory.upsert_routing_trace(payload)
            if settings.routing_live_enabled:
                from app.channels.routing_broadcast import notify_trace_update

                notify_trace_update(payload)
        except Exception:
            # Routing trace is observability-only — never block user replies.
            pass


@contextmanager
def routing_session_scope(
    memory: MemoryStore,
    *,
    user_id: str,
    user_name: str,
    channel: str,
    message: str,
    emit: EmitCallback | None = None,
) -> Iterator[RoutingSession | _NullRoutingSession]:
    if not settings.routing_live_enabled:
        yield _NullRoutingSession()
        return

    session = RoutingSession(
        memory,
        user_id=user_id,
        user_name=user_name,
        channel=channel,
        message=message,
        emit=emit,
    )
    token = _session.set(session)
    session.start()
    try:
        yield session
    except Exception as exc:
        session.fail(str(exc))
        raise
    finally:
        _session.reset(token)
