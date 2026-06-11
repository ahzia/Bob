"""User-facing message presentation — BOB voice for external channels; internals stay in metadata."""

from __future__ import annotations

import re
from typing import Any

from app.channels.types import ChannelKind

_EXTERNAL_CHANNELS = frozenset({"slack_dm", "slack_mention", "slack_slash"})

_JARGON_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\bCompany Brain\b", re.I), ""),
    (re.compile(r"\bAgent Pod\b", re.I), "BOB"),
    (re.compile(r"\bpersonal [Aa]gent [Pp]od\b"), "BOB"),
    (re.compile(r"\bMongoDB\b", re.I), "company records"),
    (re.compile(r"\bADK\b"), ""),
    (re.compile(r"I shared that with the [^.]+\.\s*", re.I), ""),
    (re.compile(r"I asked the [^.]+\.\s*", re.I), ""),
    (re.compile(r"I(?:'ve| have) shared (?:that |it )?with [^.]+\.\s*", re.I), ""),
    (re.compile(r"\s{2,}"), " "),
]


def is_external_channel(channel: ChannelKind | str) -> bool:
    return str(channel) in _EXTERNAL_CHANNELS


def sanitize_jargon(text: str) -> str:
    out = text.strip()
    for pattern, repl in _JARGON_PATTERNS:
        out = pattern.sub(repl, out)
    return out.strip()


def default_greeting(user_name: str) -> str:
    return (
        f"Hi {user_name}! I'm *BOB*. I can help you log work updates, check what's blocking your team, "
        "and answer questions about projects and tasks. What are you working on today?"
    )


def fallback_polish(draft: str, user_name: str, intent: str) -> str:
    """Rule-based polish when Gemini is unavailable."""
    cleaned = sanitize_jargon(draft)
    if not cleaned:
        if intent == "chat":
            return default_greeting(user_name).replace("*", "")
        return "Got it — I've noted that. Let me know if you need anything else."
    if intent == "chat" and len(cleaned) < 30:
        return default_greeting(user_name).replace("*", "")
    return cleaned


def finalize_pod_result(
    result: dict[str, Any],
    reasoning: Any,
    *,
    user_name: str,
    channel: ChannelKind | str,
) -> dict[str, Any]:
    """Polish user-facing text; attach routing graph for dashboard (internals in metadata)."""
    from app.channels.routing_graph import build_routing_graph

    metadata = dict(result.get("metadata") or {})
    draft = result.get("content", "")
    intent = metadata.get("intent", "chat")
    tools_called = metadata.get("tools_called", [])
    routed_to = metadata.get("routed_to", "pod_only")

    user_text = present_user_message(
        reasoning,
        draft=draft,
        user_name=user_name,
        channel=channel,
        intent=intent,
    )
    from app.channels.routing_trace import get_routing_session

    session = get_routing_session()
    graph = build_routing_graph(
        user_name=user_name,
        channel=channel,
        tools_called=tools_called,
        routed_to=routed_to,
        intent=intent,
        message_id=result.get("message_id"),
        routing_steps=session.steps if session else None,
    )

    metadata["internal_draft"] = draft
    metadata["routing_graph"] = graph
    metadata["trace"] = graph["steps"]

    return {
        **result,
        "content": user_text,
        "metadata": metadata,
    }


def present_user_message(
    reasoning: Any,
    *,
    draft: str,
    user_name: str,
    channel: ChannelKind | str,
    intent: str,
) -> str:
    """Return user-facing text; external channels always get BOB voice."""
    if not draft.strip():
        return fallback_polish("", user_name, intent)

    try:
        polished = reasoning.polish_user_reply(
            raw_reply=draft,
            user_name=user_name,
            channel=str(channel),
            intent=intent,
        )
        if polished.strip():
            text = polished.strip()
            if is_external_channel(channel):
                return text
            return sanitize_jargon(text)
    except Exception:
        pass

    return fallback_polish(draft, user_name, intent)
