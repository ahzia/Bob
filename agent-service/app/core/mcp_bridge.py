"""MongoDB MCP integration for agent reads/writes (MongoDB hackathon track)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from app.adapters.mongo_mcp import get_mcp_client, mcp_status, record_mcp_success
from app.config import settings
from app.core.models import ActivityEvent
from app.core.ports import EmitCallback

logger = logging.getLogger(__name__)

COLLECTIONS = [
    "users",
    "teams",
    "projects",
    "work_updates",
    "tasks",
    "blockers",
    "dependencies",
    "company_graph",
    "agent_memories",
    "findings",
    "activity",
    "pod_conversations",
    "agent_operations",
    "routing_traces",
    "channel_events",
]


def mcp_enabled() -> bool:
    return bool(settings.use_mcp and settings.mongodb_uri and mcp_status() == "connected")


def trace_mongodb_access(
    *,
    operation: str,
    transport: str,
    tool: str,
    detail: str,
    collections: list[str] | None = None,
    request: dict[str, Any] | None = None,
    response: dict[str, Any] | None = None,
) -> None:
    """Record a MongoDB access in the live routing timeline (MCP vs PyMongo direct)."""
    from app.channels.routing_trace import get_routing_session

    session = get_routing_session()
    if not session:
        return

    via = "MongoDB MCP" if transport == "mcp" else "PyMongo (direct)"
    title = f"MongoDB {operation} via {via}"
    payload = {
        "transport": transport,
        "operation": operation,
        "tool": tool,
        "collections": collections or [],
        **(response or {}),
    }
    session.add_step(
        phase="mcp" if transport == "mcp" else "memory",
        node="mcp" if transport == "mcp" else "memory",
        title=title,
        detail=f"{tool} — {detail}",
        request=request,
        response=payload,
    )


def load_brain_context_via_mcp(question: str) -> dict[str, Any] | None:
    """Load blockers/tasks/updates through MongoDB MCP find tools. Never raises."""
    if not mcp_enabled():
        return None
    client = get_mcp_client()
    if not client:
        return None
    try:
        q = question.lower()
        blockers = client.get_open_blockers(limit=20)
        if "login" in q and blockers:
            blockers = [b for b in blockers if "login" in (b.get("title") or "").lower()]

        tasks = client.get_recent_tasks(limit=20)
        updates = client.get_recent_updates(limit=20)
        users = client.find("users", {}, limit=50)
        user_map = {str(u.get("_id", u.get("id", ""))): u.get("name", "") for u in users}

        def enrich_blocker(b: dict[str, Any]) -> dict[str, Any]:
            out = dict(b)
            out["blocked_user"] = user_map.get(str(b.get("blocked_user_id", "")), "")
            out["blocking_user"] = user_map.get(str(b.get("blocking_user_id", "")), "")
            return out

        enriched_updates = []
        for u in updates:
            s = dict(u)
            s["user"] = user_map.get(str(u.get("user_id", "")), "")
            enriched_updates.append(s)

        deps = client.find("dependencies", {}, limit=20)
        trace_mongodb_access(
            operation="read",
            transport="mcp",
            tool="find",
            detail="Company Brain context (blockers, tasks, updates, dependencies)",
            collections=["blockers", "tasks", "work_updates", "dependencies", "users"],
            response={
                "blockers": len(blockers),
                "tasks": len(tasks),
                "work_updates": len(enriched_updates),
                "dependencies": len(deps),
            },
        )
        return {
            "blockers": [enrich_blocker(b) for b in blockers],
            "tasks": tasks,
            "work_updates": enriched_updates,
            "dependencies": deps,
            "users": user_map,
            "source": "mongodb_mcp",
        }
    except Exception as exc:
        logger.warning("MCP brain context load failed: %s", exc)
        return None


def write_agent_operation_via_mcp(
    payload: dict[str, Any],
    *,
    emit: EmitCallback | None = None,
) -> bool:
    """Persist an agent operation audit row via MCP insert-many (visible to judges)."""
    client = get_mcp_client()
    if not client:
        return False
    doc = {
        **payload,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "via": "mongodb_mcp",
    }
    try:
        client.insert_many("agent_operations", [doc])
        record_mcp_success("insert-many", collection="agent_operations", count=1)
        trace_mongodb_access(
            operation="write",
            transport="mcp",
            tool="insert-many",
            detail="Agent operation audit log",
            collections=["agent_operations"],
            request={"operation": payload.get("operation")},
            response={"inserted": 1},
        )
        if emit:
            emit(
                ActivityEvent(
                    type="mcp_tool_call",
                    message="MCP insert-many: logged agent operation to agent_operations",
                    actor="MongoDB MCP",
                    metadata={"tool": "insert-many", "collection": "agent_operations"},
                )
            )
        return True
    except Exception as exc:
        logger.warning("MCP insert-many failed: %s", exc)
        if emit:
            emit(
                ActivityEvent(
                    type="mcp_tool_call",
                    message=f"MCP write fallback to direct driver: {exc}",
                    actor="MongoDB MCP",
                    metadata={"tool": "insert-many", "error": str(exc)},
                )
            )
        return False


def write_activity_via_mcp(event: ActivityEvent) -> bool:
    """Mirror activity feed rows through MCP when connected."""
    client = get_mcp_client()
    if not client:
        return False
    doc = {
        "type": event.type,
        "message": event.message,
        "actor": event.actor,
        "metadata": event.metadata,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "via": "mongodb_mcp",
    }
    try:
        client.insert_many("activity", [doc])
        record_mcp_success("insert-many", collection="activity", count=1)
        return True
    except Exception as exc:
        logger.debug("MCP activity insert failed: %s", exc)
        return False
