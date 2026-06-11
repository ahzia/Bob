from functools import lru_cache

from app.adapters.gemini_client import GeminiReasoningProvider
from app.adapters.mongo_direct import MongoMemoryStore
from app.adapters.mongo_mcp import check_mcp_connection, mcp_last_success, mcp_status as _mcp_status
from app.config import settings
from app.core.mcp_bridge import COLLECTIONS
from app.core.models import ActivityEvent

@lru_cache
def get_memory() -> MongoMemoryStore:
    if not settings.mongodb_uri:
        raise RuntimeError("MONGODB_URI is not set")
    return MongoMemoryStore(settings.mongodb_uri)


@lru_cache
def get_reasoning() -> GeminiReasoningProvider:
    return GeminiReasoningProvider()


def emit_activity(event: ActivityEvent) -> None:
    try:
        get_memory().append_activity(event)
    except Exception:
        pass


def mcp_status() -> str:
    if not settings.mongodb_uri:
        return "disconnected"
    if not settings.use_mcp:
        return "disabled"
    return _mcp_status()


def mongodb_track_status() -> dict:
    memory = get_memory()
    counts = memory.collection_counts(COLLECTIONS)
    last = mcp_last_success()
    return {
        "atlas_connected": bool(settings.mongodb_uri),
        "use_mcp": settings.use_mcp,
        "mcp_status": mcp_status(),
        "last_mcp_success": last,
        "collections": counts,
        "agent_paths": {
            "reads": "Company Brain Q&A → MCP find (blockers, tasks, work_updates)",
            "writes": "Work updates → MCP insert-many (agent_operations audit collection)",
            "fallback": "PyMongo direct driver when MCP unavailable",
        },
    }
