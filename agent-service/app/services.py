from functools import lru_cache

from app.adapters.gemini_client import GeminiReasoningProvider
from app.adapters.mongo_direct import MongoMemoryStore
from app.adapters.mongo_mcp import check_mcp_connection, mcp_status as _mcp_status
from app.config import settings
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
