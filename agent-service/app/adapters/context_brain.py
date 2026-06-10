"""Grounded Brain answers from MongoDB context when Gemini is unavailable."""

from __future__ import annotations

from typing import Any

from app.core.models import BrainAnswer, SuggestedAction


def answer_from_context(question: str, memory: dict[str, Any]) -> BrainAnswer | None:
    blockers = memory.get("blockers") or memory.get("mcp_blockers") or []
    tasks = memory.get("tasks") or []
    updates = memory.get("work_updates") or []
    deps = memory.get("dependencies") or []
    users = memory.get("users") or {}

    if not blockers and not tasks and not updates:
        return None

    q = question.lower()
    parts: list[str] = []
    sources: list[dict[str, str]] = []

    if blockers and ("block" in q or "login" in q or "status" in q or "update" in q):
        for b in blockers:
            blocked = b.get("blocked_user") or users.get(str(b.get("blocked_user_id")), "")
            blocking = b.get("blocking_user") or users.get(str(b.get("blocking_user_id")), "")
            parts.append(
                f"{blocked or 'Someone'} is blocked on \"{b.get('title')}\""
                + (f" waiting on {blocking}" if blocking else "")
                + f" (severity: {b.get('severity', 'moderate')})."
            )
            if b.get("id"):
                sources.append({"type": "blocker", "id": b["id"]})

    recent = updates[:5]
    if recent and ("update" in q or "latest" in q or "recent" in q or "login" in q or "task" in q):
        for u in recent:
            uid = str(u.get("user_id", ""))
            name = users.get(uid, "A team member")
            summary = u.get("extracted_summary") or u.get("raw_message", "")[:120]
            parts.append(f"{name}: {summary}")
            if u.get("id"):
                sources.append({"type": "work_update", "id": u["id"]})

    if tasks and ("task" in q or "work on" in q or "should i" in q):
        for t in tasks[:5]:
            owner = users.get(str(t.get("owner_id")), "")
            parts.append(
                f"Task \"{t.get('title')}\" ({t.get('status')})"
                + (f" — owner context: {owner}" if owner else "")
            )
            if t.get("id"):
                sources.append({"type": "task", "id": t["id"]})

    if deps and not parts:
        for d in deps[:3]:
            parts.append(f"Dependency: {d.get('reason', 'waiting')}")

    if not parts:
        return None

    answer = " ".join(parts[:6])
    actions: list[SuggestedAction] = []
    if blockers:
        b0 = blockers[0]
        blocking = b0.get("blocking_user") or ""
        if blocking:
            actions.append(
                SuggestedAction(
                    kind="follow_up",
                    target_user=blocking,
                    label=f"Follow up with {blocking} about {b0.get('title')}",
                    blocker_id=b0.get("id"),
                )
            )

    return BrainAnswer(
        answer=answer,
        reasoning=f"Answer built from {len(blockers)} blocker(s), {len(tasks)} task(s), {len(updates)} update(s) in company memory.",
        suggested_actions=actions[:2],
        sources=sources[:8],
    )
