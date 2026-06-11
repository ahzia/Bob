from __future__ import annotations

from typing import Any

from app.channels.identity import resolve_user
from app.channels.routing_trace import routing_session_scope
from app.config import settings
from app.channels.types import InboundMessage, OutboundMessage
from app.core.models import ActivityEvent
from app.core.pod_agent import handle_pod_message
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider

UNKNOWN_USER_REPLY = (
    "Hi! I'm BOB. I don't have your account linked yet — "
    "please ask your admin to connect your Slack profile to the team roster."
)


def handle_inbound(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    msg: InboundMessage,
    *,
    emit: EmitCallback | None = None,
) -> OutboundMessage:
    if emit:
        emit(
            ActivityEvent(
                type="channel_inbound",
                message=f"Inbound via {msg.channel}",
                actor=msg.channel_user_ref,
                metadata={
                    "channel": msg.channel,
                    "thread_ref": msg.thread_ref,
                    "external_id": msg.external_id,
                },
            )
        )

    user = resolve_user(memory, msg.channel, msg.channel_user_ref)
    if not user:
        if emit:
            emit(
                ActivityEvent(
                    type="channel_identity_missing",
                    message=f"Unknown user on {msg.channel}: {msg.channel_user_ref}",
                    actor="Channel Gateway",
                    metadata={"channel": msg.channel, "channel_user_ref": msg.channel_user_ref},
                )
            )
        return OutboundMessage(
            text=UNKNOWN_USER_REPLY,
            thread_ref=msg.thread_ref,
            metadata={"error": "identity_missing", "channel_user_ref": msg.channel_user_ref},
        )

    with routing_session_scope(
        memory,
        user_id=user.user_id,
        user_name=user.name,
        channel=msg.channel,
        message=msg.text,
        emit=emit,
    ) as session:
        result = handle_pod_message(
            memory,
            reasoning,
            user_id=user.user_id,
            message=msg.text,
            channel=msg.channel,
            thread_ref=msg.thread_ref,
            external_id=msg.external_id,
            emit=emit,
        )
        try:
            session.complete(result)
        except Exception:
            pass
        trace_id = session.trace_id if settings.routing_live_enabled else None
    outbound = OutboundMessage(
        text=result["content"],
        thread_ref=msg.thread_ref,
        metadata={
            "intent": result["metadata"].get("intent"),
            "routed_to": result["metadata"].get("routed_to"),
            "tools_called": result["metadata"].get("tools_called", []),
            "framework": result["metadata"].get("framework"),
            "message_id": result.get("message_id"),
            "channel": msg.channel,
            "routing_graph": result["metadata"].get("routing_graph"),
            "trace_id": trace_id,
        },
    )

    if emit:
        emit(
            ActivityEvent(
                type="channel_outbound",
                message=f"BOB replied to {user.name} via {msg.channel}",
                actor="BOB",
                metadata=outbound.metadata,
            )
        )

    return outbound


def pod_result_from_outbound(outbound: OutboundMessage) -> dict[str, Any]:
    """Shape OutboundMessage for web JSON responses."""
    return {
        "role": "pod",
        "content": outbound.text,
        "metadata": outbound.metadata,
    }
