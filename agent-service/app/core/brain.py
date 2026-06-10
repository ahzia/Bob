from typing import Any

from app.adapters.mongo_mcp import get_mcp_client
from app.config import settings
from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider


def _enrich_context_with_mcp(context: dict[str, Any], emit: EmitCallback | None) -> dict[str, Any]:
    """Merge MCP-retrieved blockers into Brain context (partner integration path)."""
    if not settings.use_mcp:
        return context
    client = get_mcp_client()
    if not client:
        return context
    try:
        mcp_blockers = client.get_open_blockers(limit=20)
        if mcp_blockers:
            context = {**context, "mcp_blockers": mcp_blockers}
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
    context = _enrich_context_with_mcp(context, emit)
    answer = reasoning.answer(question, user, context)

    if emit:
        emit(
            ActivityEvent(
                type="brain_answer",
                message=f"Company Brain answered: {question[:80]}",
                actor="Company Brain",
                metadata={"sources": len(answer.sources)},
            )
        )

    return answer.model_dump()
