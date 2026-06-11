"""ADK function tools for per-user Agent Pods (Pattern A)."""

from __future__ import annotations

import json
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from app.core.agent_memory import load_private_context, remember_conversation_turn, remember_focus, remember_interaction
from app.core.brain import ask_company_brain
from app.core.models import ActivityEvent
from app.core.pipeline import ingest_update
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider

APP_NAME = "bob_hackathon"


@dataclass
class PodRunContext:
    memory: MemoryStore
    reasoning: ReasoningProvider
    user_id: str
    user: dict[str, Any]
    channel: str = "web_pod"
    emit: EmitCallback | None = None
    tools_called: list[str] = field(default_factory=list)
    brain_result: dict[str, Any] = field(default_factory=dict)
    extraction: dict[str, Any] | None = None
    brain_answer: dict[str, Any] | None = None
    routed_to: str = "pod_only"


_pod_ctx: ContextVar[PodRunContext | None] = ContextVar("pod_ctx", default=None)


def set_pod_context(ctx: PodRunContext) -> None:
    _pod_ctx.set(ctx)


def get_pod_context() -> PodRunContext:
    ctx = _pod_ctx.get()
    if ctx is None:
        raise RuntimeError("Pod context not set")
    return ctx


def recall_private_memory() -> str:
    """Load this user's private pod memory (focus, last interaction, conversation summary)."""
    ctx = get_pod_context()
    ctx.tools_called.append("recall_private_memory")
    private = load_private_context(ctx.memory, ctx.user_id)
    if ctx.emit:
        ctx.emit(
            ActivityEvent(
                type="pod_tool",
                message=f"{ctx.user['name']}'s Pod recalled private memory",
                actor=f"{ctx.user['name']}'s Pod",
                metadata={"tool": "recall_private_memory", "keys": list(private.keys())},
            )
        )
    return json.dumps(private, default=str)


def share_work_update(update_text: str) -> str:
    """Share a structured work update with the Company Brain. Use when the user reports progress, blockers, or completions."""
    ctx = get_pod_context()
    ctx.tools_called.append("share_work_update")
    ctx.routed_to = "company_brain"
    if ctx.emit:
        ctx.emit(
            ActivityEvent(
                type="pod_tool",
                message=f"{ctx.user['name']}'s Pod delegated work update to Company Brain",
                actor=f"{ctx.user['name']}'s Pod",
                metadata={"tool": "share_work_update"},
            )
        )
    result = ingest_update(
        ctx.memory,
        ctx.reasoning,
        user_id=ctx.user_id,
        text=update_text.strip(),
        channel=ctx.channel,
        emit=ctx.emit,
    )
    ctx.brain_result = result
    ctx.extraction = result.get("extraction")
    ext = ctx.extraction or {}
    remember_focus(
        ctx.memory,
        ctx.user_id,
        summary=ext.get("summary", ""),
        tasks=[t.get("title", "") for t in ext.get("tasks", [])],
        blockers=[b.get("title", "") for b in ext.get("blockers", [])],
    )
    return json.dumps(result, default=str)


def ask_company_brain(question: str) -> str:
    """Ask the Company Brain a question about company-wide memory (tasks, blockers, projects). Use for status questions."""
    ctx = get_pod_context()
    ctx.tools_called.append("ask_company_brain")
    ctx.routed_to = "company_brain"
    if ctx.emit:
        ctx.emit(
            ActivityEvent(
                type="pod_tool",
                message=f"{ctx.user['name']}'s Pod asked Company Brain: {question[:60]}",
                actor=f"{ctx.user['name']}'s Pod",
                metadata={"tool": "ask_company_brain"},
            )
        )
    answer = ask_company_brain(
        ctx.memory,
        ctx.reasoning,
        user_id=ctx.user_id,
        question=question.strip(),
        emit=ctx.emit,
    )
    ctx.brain_result = answer
    ctx.brain_answer = answer
    return json.dumps(answer, default=str)


def list_my_open_tasks() -> str:
    """List this user's open and in-progress tasks from company memory."""
    ctx = get_pod_context()
    ctx.tools_called.append("list_my_open_tasks")
    dashboard = ctx.memory.get_dashboard()
    user_name = ctx.user["name"]
    tasks = [
        t
        for t in dashboard.get("tasks", [])
        if t.get("owner_name") == user_name and t.get("status") in ("todo", "in_progress", "blocked")
    ]
    return json.dumps(tasks[:10], default=str)


POD_TOOLS = [
    recall_private_memory,
    share_work_update,
    ask_company_brain,
    list_my_open_tasks,
]
