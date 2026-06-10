"""Per-user Agent Pod private memory (separate from shared MongoDB company memory)."""

from __future__ import annotations

from typing import Any, Literal

from app.core.ports import MemoryStore

MemoryScope = Literal["private", "shared_work"]
MemoryKind = Literal[
    "current_focus",
    "last_interaction",
    "conversation_summary",
    "preferences",
]


def load_private_context(memory: MemoryStore, user_id: str) -> dict[str, Any]:
    records = memory.list_agent_memories(user_id, scope="private")
    return {r["kind"]: r.get("content", {}) for r in records}


def remember_interaction(
    memory: MemoryStore,
    user_id: str,
    *,
    message: str,
    intent: str,
    pod_reply: str,
    brain_summary: str | None = None,
) -> None:
    memory.upsert_agent_memory(
        user_id,
        scope="private",
        kind="last_interaction",
        content={
            "message": message,
            "intent": intent,
            "pod_reply": pod_reply[:500],
            "brain_summary": brain_summary,
        },
    )


def remember_focus(
    memory: MemoryStore,
    user_id: str,
    *,
    summary: str,
    tasks: list[str],
    blockers: list[str],
) -> None:
    memory.upsert_agent_memory(
        user_id,
        scope="private",
        kind="current_focus",
        content={
            "summary": summary,
            "tasks": tasks,
            "blockers": blockers,
        },
    )


def remember_conversation_turn(
    memory: MemoryStore,
    user_id: str,
    user_message: str,
    pod_reply: str,
) -> None:
    """Append to rolling conversation summary (last 5 turns)."""
    existing = memory.get_agent_memory(user_id, scope="private", kind="conversation_summary")
    turns: list[dict[str, str]] = []
    if existing and isinstance(existing.get("content"), dict):
        turns = list(existing["content"].get("turns", []))
    turns.append({"user": user_message[:300], "pod": pod_reply[:300]})
    turns = turns[-5:]
    memory.upsert_agent_memory(
        user_id,
        scope="private",
        kind="conversation_summary",
        content={"turns": turns},
    )
