from typing import Any

from app.core.models import ActivityEvent, ExtractionResult
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider


def ingest_update(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    *,
    user_id: str,
    text: str,
    channel: str = "web",
    emit: EmitCallback | None = None,
) -> dict[str, Any]:
    user = memory.get_user(user_id)
    if not user:
        raise ValueError(f"Unknown user_id: {user_id}")

    users = memory.list_users()
    projects = memory.list_projects()
    team_name = ""
    known = {
        "people": [u["name"] for u in users],
        "projects": [p["name"] for p in projects],
        "team_name": team_name,
    }

    update_id = memory.create_work_update(
        {
            "user_id": user_id,
            "raw_message": text,
            "channel": channel,
            "date": __import__("datetime").date.today().isoformat(),
        }
    )

    if emit:
        emit(
            ActivityEvent(
                type="update_received",
                message=f"Update received from {user['name']}",
                actor=user["name"],
                metadata={"update_id": update_id},
            )
        )

    extraction = reasoning.extract(text, user, known)

    if emit:
        emit(
            ActivityEvent(
                type="extraction_done",
                message=f"Extracted {len(extraction.tasks)} task(s), {len(extraction.blockers)} blocker(s)",
                actor="Company Brain",
                metadata={"update_id": update_id},
            )
        )

    stored = memory.save_extraction(update_id, user_id, None, extraction, raw_text=text)

    if emit and stored.get("blockers", 0):
        emit(
            ActivityEvent(
                type="blocker_created",
                message="New blocker linked to project memory",
                actor="Company Brain",
                metadata={"update_id": update_id},
            )
        )

    return {
        "update_id": update_id,
        "extraction": extraction.model_dump(),
        "stored": stored,
    }
