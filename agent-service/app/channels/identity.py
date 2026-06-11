from __future__ import annotations

from app.channels.types import ChannelKind, ResolvedUser
from app.core.ports import MemoryStore


def resolve_user(
    memory: MemoryStore,
    channel: ChannelKind,
    channel_user_ref: str,
) -> ResolvedUser | None:
    if channel in ("web_pod", "web_dashboard"):
        user = memory.get_user(channel_user_ref)
    elif channel.startswith("slack"):
        user = memory.get_user_by_slack_id(channel_user_ref)
    else:
        user = None

    if not user:
        return None
    return ResolvedUser(
        user_id=user["id"],
        name=user["name"],
        persona=user.get("persona", "employee"),
    )
