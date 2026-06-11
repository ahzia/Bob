"""Personal Agent Pod — routes user chat to Company Brain and MongoDB."""

from __future__ import annotations

import re
from typing import Any, Literal

from app.channels.presentation import finalize_pod_result
from app.config import settings
from app.core.agent_memory import (
    load_private_context,
    remember_conversation_turn,
    remember_focus,
    remember_interaction,
)
from app.core.brain import ask_company_brain
from app.core.models import ActivityEvent
from app.core.pipeline import ingest_update
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider

Intent = Literal["update", "question", "chat"]

UPDATE_SIGNALS = (
    "i'm working",
    "i am working",
    "working on",
    "blocked",
    "finished",
    "completed",
    "shipped",
    "done with",
    "finshed",
    "update:",
    "today i",
    "this morning",
    "blocked because",
    "waiting on",
    "waiting for",
    "pushed",
    "deployed",
)
QUESTION_SIGNALS = (
    "?",
    "what is",
    "what are",
    "what's",
    "who is",
    "why is",
    "how is",
    "when will",
    "when is",
    "is there",
    "are there",
    "tell me",
    "show me",
    "any blockers",
    "any updates",
    "any update",
    "latest",
    "status of",
    "should i work",
)
GREETING_RE = re.compile(
    r"^(hi|hello|hey|good morning|good afternoon|thanks|thank you|ok|okay|yo)[\s!.?]*$",
    re.IGNORECASE,
)


def classify_intent(message: str, user: dict[str, Any]) -> Intent:
    lower = message.lower().strip()
    if GREETING_RE.match(lower):
        return "chat"
    if re.search(r"\?\s*$", lower) or any(s in lower for s in QUESTION_SIGNALS):
        return "question"
    if any(s in lower for s in UPDATE_SIGNALS):
        return "update"
    if len(lower.split()) < 4:
        return "chat"
    if user.get("persona") == "manager":
        return "question"
    return "update"


def handle_pod_message(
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
    result: dict[str, Any] | None = None
    if settings.use_adk:
        try:
            from app.adapters.adk_runtime import run_pod_agent

            result = run_pod_agent(
                memory,
                reasoning,
                user_id=user_id,
                message=message,
                channel=channel,
                thread_ref=thread_ref,
                external_id=external_id,
                emit=emit,
            )
        except Exception as exc:
            if emit:
                user = memory.get_user(user_id)
                emit(
                    ActivityEvent(
                        type="pod_fallback",
                        message=f"ADK failed, using keyword router: {exc}",
                        actor=user["name"] if user else "BOB",
                        metadata={"error": str(exc)},
                    )
                )

    if result is None:
        result = _handle_pod_message_legacy(
            memory,
            reasoning,
            user_id=user_id,
            message=message,
            channel=channel,
            thread_ref=thread_ref,
            external_id=external_id,
            emit=emit,
        )

    user = memory.get_user(user_id)
    if not user:
        return result

    result = finalize_pod_result(result, reasoning, user_name=user["name"], channel=channel)
    msg_id = memory.save_pod_message(
        user_id,
        "pod",
        result["content"],
        result["metadata"],
        channel=channel,
        thread_ref=thread_ref,
    )
    result["message_id"] = msg_id

    if emit:
        emit(
            ActivityEvent(
                type="pod_reply",
                message=f"BOB replied to {user['name']}",
                actor="BOB",
                metadata={
                    "intent": result["metadata"].get("intent"),
                    "message_id": msg_id,
                    "routing_graph": result["metadata"].get("routing_graph"),
                    "channel": channel,
                },
            )
        )
        graph = result["metadata"].get("routing_graph")
        if graph:
            emit(
                ActivityEvent(
                    type="routing_trace",
                    message=f"Message routed for {user['name']}",
                    actor="BOB",
                    metadata={"routing_graph": graph, "channel": channel},
                )
            )

    return result


def _handle_pod_message_legacy(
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
    user = memory.get_user(user_id)
    if not user:
        raise ValueError(f"Unknown user_id: {user_id}")

    text = message.strip()
    if not text:
        raise ValueError("Message cannot be empty")

    private_ctx = load_private_context(memory, user_id)
    memory.save_pod_message(
        user_id, "user", text, channel=channel, thread_ref=thread_ref, external_id=external_id
    )

    if emit:
        emit(
            ActivityEvent(
                type="pod_message",
                message=f"{user['name']}'s Agent Pod received a message",
                actor=user["name"],
                metadata={"intent_pending": True},
            )
        )

    from app.channels.routing_trace import get_routing_session

    intent = classify_intent(text, user)
    routing = get_routing_session()
    if routing:
        routing.add_step(
            phase="agent",
            node="bob",
            title="Intent classified",
            detail=f"Keyword router: {intent}",
            response={"intent": intent},
        )
    trace = [
        f"{user['name']}'s Agent Pod received your message",
        f"Loaded private pod memory ({len(private_ctx)} record(s))",
        f"Classified as: {intent}",
    ]

    brain_result: dict[str, Any] = {}
    extraction = None
    brain_answer = None

    if intent == "chat":
        trace.append("Handled locally in Agent Pod (no Company Brain write)")
        if routing:
            routing.add_step(
                phase="agent",
                node="bob",
                title="Handled locally",
                detail="No Company Brain delegation",
            )
        pod_content = reasoning.pod_chat_reply(
            user_name=user["name"],
            user_message=text,
            private_context=private_ctx,
        )
        brain_result = {"chat": True, "private_context": private_ctx}
    elif intent == "update":
        trace.append("Routing work update to Company Brain…")
        trace.append("Company Brain extracting structured signals…")
        if routing:
            routing.add_step(
                phase="tool",
                node="bob",
                title="Delegating work update",
                request={"text": text[:500]},
            )
        result = ingest_update(
            memory,
            reasoning,
            user_id=user_id,
            text=text,
            channel=channel,
            emit=emit,
        )
        extraction = result.get("extraction")
        brain_result = result
        trace.append(f"Stored shared memory in MongoDB: {result.get('stored', {})}")
        if routing:
            ext = extraction or {}
            routing.add_step(
                phase="brain",
                node="brain",
                title="Extracted structured signals",
                response={
                    "summary": ext.get("summary", ""),
                    "stored": result.get("stored"),
                },
            )
            routing.add_step(
                phase="memory",
                node="memory",
                title="Stored in company memory",
                response=result.get("stored"),
            )

        ext = extraction or {}
        remember_focus(
            memory,
            user_id,
            summary=ext.get("summary", ""),
            tasks=[t.get("title", "") for t in ext.get("tasks", [])],
            blockers=[b.get("title", "") for b in ext.get("blockers", [])],
        )
        trace.append("Updated private pod memory (current_focus)")

        pod_content = reasoning.pod_reply(
            user_name=user["name"],
            user_role=user.get("role", ""),
            intent=intent,
            user_message=text,
            brain_result=brain_result,
            private_context=private_ctx,
        )
    else:
        trace.append("Routing question to Company Brain…")
        trace.append("Company Brain querying MongoDB memory…")
        if routing:
            routing.add_step(
                phase="tool",
                node="bob",
                title="Querying Company Brain",
                request={"question": text[:500]},
            )
        brain_answer = ask_company_brain(
            memory,
            reasoning,
            user_id=user_id,
            question=text,
            emit=emit,
        )
        brain_result = brain_answer
        trace.append(f"Retrieved context from {len(brain_answer.get('sources', []))} source(s)")
        if routing:
            routing.add_step(
                phase="brain",
                node="brain",
                title="Company Brain answered",
                response={
                    "answer": (brain_answer.get("answer") or "")[:400],
                    "sources": len(brain_answer.get("sources", [])),
                },
            )

        pod_content = reasoning.pod_reply(
            user_name=user["name"],
            user_role=user.get("role", ""),
            intent=intent,
            user_message=text,
            brain_result=brain_result,
            private_context=private_ctx,
        )

    remember_interaction(
        memory,
        user_id,
        message=text,
        intent=intent,
        pod_reply=pod_content,
        brain_summary=(extraction or {}).get("summary") if extraction else (brain_answer or {}).get("answer"),
    )
    remember_conversation_turn(memory, user_id, text, pod_content)
    trace.append("Saved private pod memory (last_interaction, conversation_summary)")

    metadata = {
        "intent": intent,
        "channel": channel,
        "routed_to": "company_brain" if intent != "chat" else "pod_only",
        "trace": trace,
        "extraction": extraction,
        "brain_answer": brain_answer,
        "private_memory_keys": list(private_ctx.keys()),
    }
    return {
        "message_id": "",
        "role": "pod",
        "content": pod_content,
        "metadata": metadata,
    }
