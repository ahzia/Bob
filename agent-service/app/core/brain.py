from typing import Any

from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider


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
