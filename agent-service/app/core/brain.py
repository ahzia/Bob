from typing import Any

from app.adapters.mongo_mcp import get_mcp_client, mcp_status, record_mcp_success
from app.config import settings
from app.core.mcp_bridge import load_brain_context_via_mcp, trace_mongodb_access
from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider


def _enrich_context_with_mcp(
    context: dict[str, Any],
    question: str,
    emit: EmitCallback | None,
) -> dict[str, Any]:
    """Prefer MongoDB MCP reads for Brain context; merge with direct driver fallback."""
    if not settings.use_mcp:
        return context
    client = get_mcp_client()
    if not client:
        return context

    try:
        mcp_context = load_brain_context_via_mcp(question)
    except Exception as exc:
        mcp_context = None
        if emit:
            emit(
                ActivityEvent(
                    type="mcp_tool_call",
                    message=f"MCP read fallback to direct driver: {exc}",
                    actor="MongoDB MCP",
                    metadata={"tool": "find", "error": str(exc)},
                )
            )

    if mcp_context:
        if emit:
            emit(
                ActivityEvent(
                    type="mcp_tool_call",
                    message=(
                        f"MCP find: {len(mcp_context.get('blockers', []))} blocker(s), "
                        f"{len(mcp_context.get('tasks', []))} task(s), "
                        f"{len(mcp_context.get('work_updates', []))} update(s)"
                    ),
                    actor="MongoDB MCP",
                    metadata={
                        "tool": "find",
                        "collections": ["blockers", "tasks", "work_updates", "dependencies"],
                    },
                )
            )
        record_mcp_success(
            "find",
            collection="blockers,tasks,work_updates",
            count=len(mcp_context.get("blockers", [])),
        )
        return {**context, **mcp_context, "mcp_enriched": True}

    if mcp_status() != "connected":
        return context

    try:
        mcp_blockers = client.get_open_blockers(limit=20)
        if mcp_blockers:
            context = {**context, "mcp_blockers": mcp_blockers, "mcp_enriched": True}
            record_mcp_success("find", collection="blockers", count=len(mcp_blockers))
            if emit:
                emit(
                    ActivityEvent(
                        type="mcp_tool_call",
                        message=f"MCP find: {len(mcp_blockers)} open blocker(s) retrieved",
                        actor="MongoDB MCP",
                        metadata={"tool": "find", "collection": "blockers"},
                    )
                )
    except Exception as exc:
        if emit:
            emit(
                ActivityEvent(
                    type="mcp_tool_call",
                    message=f"MCP read fallback to direct driver: {exc}",
                    actor="MongoDB MCP",
                    metadata={"tool": "find", "error": str(exc)},
                )
            )
    return context


def ask_company_brain(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    *,
    user_id: str,
    question: str,
    emit: EmitCallback | None = None,
) -> dict[str, Any]:
    user = memory.get_user(user_id)
    if not user:
        raise ValueError(f"Unknown user_id: {user_id}")

    context = memory.get_context_for_question(question)
    used_mcp = False
    if settings.use_mcp:
        context = _enrich_context_with_mcp(context, question, emit)
        used_mcp = bool(context.get("mcp_enriched"))

    if not used_mcp:
        trace_mongodb_access(
            operation="read",
            transport="direct",
            tool="pymongo",
            detail="Company Brain context (blockers, tasks, updates)",
            collections=["blockers", "tasks", "work_updates", "dependencies"],
            response={
                "blockers": len(context.get("blockers", [])),
                "tasks": len(context.get("tasks", [])),
                "work_updates": len(context.get("work_updates", [])),
            },
        )

    answer = reasoning.answer(question, user, context)

    if emit:
        emit(
            ActivityEvent(
                type="brain_answer",
                message=f"Company Brain answered: {question[:80]}",
                actor="Company Brain",
                metadata={
                    "sources": len(answer.sources),
                    "mcp": bool(context.get("mcp_enriched")),
                },
            )
        )

    return answer.model_dump()
