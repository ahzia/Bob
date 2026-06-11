"""Google ADK runtime — per-user LlmAgent Pods (Pattern A)."""

from __future__ import annotations

import asyncio
import logging
import os
from functools import lru_cache
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from app.adapters.adk_tools import APP_NAME, POD_TOOLS, PodRunContext, set_pod_context
from app.config import settings
from app.core.agent_memory import remember_conversation_turn, remember_interaction
from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider

logger = logging.getLogger(__name__)


def _ensure_adk_credentials() -> None:
    """ADK reads Gemini credentials from env; sync from pydantic settings."""
    if settings.google_api_key:
        os.environ.setdefault("GOOGLE_API_KEY", settings.google_api_key)
    if settings.google_cloud_project:
        project = settings.google_cloud_project.removeprefix("projects/")
        os.environ.setdefault("GOOGLE_CLOUD_PROJECT", project)
        if not settings.google_api_key:
            os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "true")
    if settings.google_cloud_location:
        os.environ.setdefault("GOOGLE_CLOUD_LOCATION", settings.google_cloud_location)


def _pod_instruction(user: dict[str, Any], channel: str = "web_pod") -> str:
    external = channel.startswith("slack")
    voice = (
        "Speak as BOB in first person. Never mention Agent Pod, Company Brain, MongoDB, tools, or routing.\n"
        if external
        else ""
    )
    return (
        f"You are BOB, the workplace assistant for {user['name']} ({user.get('role', 'employee')}).\n\n"
        f"{voice}"
        "Use your tools silently to decide what to do:\n"
        "- Greetings / casual chat: use recall_private_memory if helpful; do NOT call share_work_update "
        "or ask_company_brain.\n"
        "- Work progress, blockers, completions: call share_work_update with the user's message.\n"
        "- Team/project/status questions: call ask_company_brain.\n"
        "- Optionally recall_private_memory or list_my_open_tasks before acting.\n\n"
        "Rules:\n"
        "- Never invent facts not returned by tools.\n"
        "- Never expose another person's private data.\n"
        "- Final reply: 2-4 friendly sentences with outcomes only (what was logged, blockers, answers).\n"
        "- Plain text only. No JSON."
    )


@lru_cache
def _session_service() -> InMemorySessionService:
    return InMemorySessionService()


def _build_agent(user: dict[str, Any], channel: str = "web_pod") -> LlmAgent:
    return LlmAgent(
        name=f"pod_{user['id']}",
        model=settings.gemini_flash_model,
        instruction=_pod_instruction(user, channel),
        tools=POD_TOOLS,
    )


def _extract_response_text(events: list[Any]) -> str:
    texts: list[str] = []
    for event in events:
        content = getattr(event, "content", None)
        if not content or not getattr(content, "parts", None):
            continue
        author = getattr(event, "author", "") or ""
        if author == "user":
            continue
        part_text = "".join(p.text or "" for p in content.parts if hasattr(p, "text"))
        if part_text.strip():
            texts.append(part_text.strip())
    if texts:
        return texts[-1]
    return "I processed your message but couldn't form a reply. Please try again."


def _intent_from_tools(tools_called: list[str]) -> str:
    if "share_work_update" in tools_called:
        return "update"
    if "ask_company_brain" in tools_called:
        return "question"
    return "chat"


async def _ensure_session(user_id: str) -> str:
    service = _session_service()
    session_id = f"pod_{user_id}"
    try:
        session = await service.get_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)
        if session:
            return session.id
    except Exception:
        pass
    session = await service.create_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)
    return session.id


async def _run_async(
    user: dict[str, Any],
    message: str,
    ctx: PodRunContext,
) -> tuple[str, list[Any]]:
    set_pod_context(ctx)
    agent = _build_agent(user, ctx.channel)
    runner = Runner(
        app_name=APP_NAME,
        agent=agent,
        session_service=_session_service(),
    )
    session_id = await _ensure_session(ctx.user_id)
    user_content = types.Content(role="user", parts=[types.Part(text=message)])
    events: list[Any] = []
    async for event in runner.run_async(
        user_id=ctx.user_id,
        session_id=session_id,
        new_message=user_content,
    ):
        events.append(event)
    return _extract_response_text(events), events


def run_pod_agent(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    *,
    user_id: str,
    message: str,
    channel: str = "web_pod",
    thread_ref: str | None = None,
    external_id: str | None = None,
    emit: EmitCallback | None = None,
) -> dict[str, Any]:
    """Run per-user ADK LlmAgent; returns same shape as handle_pod_message."""
    user = memory.get_user(user_id)
    if not user:
        raise ValueError(f"Unknown user_id: {user_id}")

    text = message.strip()
    if not text:
        raise ValueError("Message cannot be empty")

    memory.save_pod_message(
        user_id, "user", text, channel=channel, thread_ref=thread_ref, external_id=external_id
    )
    if emit:
        emit(
            ActivityEvent(
                type="pod_message",
                message=f"{user['name']}'s Agent Pod received a message (ADK)",
                actor=user["name"],
                metadata={"framework": "google-adk", "channel": channel},
            )
        )

    _ensure_adk_credentials()
    ctx = PodRunContext(
        memory=memory,
        reasoning=reasoning,
        user_id=user_id,
        user=user,
        channel=channel,
        emit=emit,
    )
    trace = [
        f"{user['name']}'s ADK Agent Pod received your message",
        f"Model: {settings.gemini_flash_model}",
        "Agent deciding which tools to call…",
    ]

    from app.channels.routing_trace import get_routing_session

    session = get_routing_session()
    if session:
        session.add_step(
            phase="agent",
            node="bob",
            title="ADK agent reasoning",
            detail=f"Model {settings.gemini_flash_model} — selecting tools",
            status="active",
        )

    try:
        pod_content, events = asyncio.run(_run_async(user, text, ctx))
    except Exception as exc:
        logger.exception("ADK pod run failed: %s", exc)
        raise

    intent = _intent_from_tools(ctx.tools_called)
    if ctx.tools_called:
        trace.append(f"Tools called: {', '.join(ctx.tools_called)}")
    else:
        trace.append("Handled locally (no Company Brain tools)")
    trace.append(f"Classified outcome: {intent}")

    remember_interaction(
        memory,
        user_id,
        message=text,
        intent=intent,
        pod_reply=pod_content,
        brain_summary=(ctx.extraction or {}).get("summary")
        if ctx.extraction
        else (ctx.brain_answer or {}).get("answer"),
    )
    remember_conversation_turn(memory, user_id, text, pod_content)
    trace.append("Updated private pod memory")

    metadata = {
        "intent": intent,
        "channel": channel,
        "routed_to": ctx.routed_to,
        "framework": "google-adk",
        "agent_name": f"pod_{user_id}",
        "tools_called": ctx.tools_called,
        "trace": trace,
        "extraction": ctx.extraction,
        "brain_answer": ctx.brain_answer,
        "event_count": len(events),
    }

    return {
        "message_id": "",
        "role": "pod",
        "content": pod_content,
        "metadata": metadata,
    }
