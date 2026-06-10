"""MongoDB MCP Server bridge (stdio via npx mongodb-mcp-server)."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import time
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import settings

logger = logging.getLogger(__name__)


def _database_name() -> str:
    # URI path segment is the database name (e.g. .../bob?...)
    uri = settings.mongodb_uri
    if not uri:
        return "bob"
    try:
        path = uri.split("?")[0].rstrip("/").split("/")[-1]
        return path or "bob"
    except Exception:
        return "bob"


def _server_params() -> StdioServerParameters:
    env = {**os.environ}
    if settings.mongodb_uri:
        env["MDB_MCP_CONNECTION_STRING"] = settings.mongodb_uri
    return StdioServerParameters(
        command="npx",
        args=["-y", "mongodb-mcp-server"],
        env=env,
    )


def _parse_tool_result(result: Any) -> Any:
    if result.isError:
        text = ""
        if result.content:
            text = getattr(result.content[0], "text", str(result.content[0]))
        raise RuntimeError(text or "MCP tool error")
    if not result.content:
        return None
    raw = getattr(result.content[0], "text", None) or str(result.content[0])
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return raw


class MongoMcpClient:
    """Thin sync wrapper around MongoDB MCP tools for smoke tests and Brain reads."""

    async def _call(self, tool: str, arguments: dict[str, Any]) -> Any:
        logger.info("MCP tool call: %s %s", tool, {k: v for k, v in arguments.items() if k != "documents"})

        async def _session() -> Any:
            async with stdio_client(_server_params()) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool, arguments)
                    return _parse_tool_result(result)

        return await asyncio.wait_for(_session(), timeout=_MCP_TIMEOUT_S)

    def _run(self, tool: str, arguments: dict[str, Any]) -> Any:
        return asyncio.run(self._call(tool, arguments))

    def ping(self) -> dict[str, Any]:
        """Verify MCP can read users collection."""
        db = _database_name()
        docs = self.find("users", {}, limit=3)
        return {"database": db, "users_sample": len(docs) if isinstance(docs, list) else 0}

    def find(self, collection: str, filter_doc: dict[str, Any] | None = None, *, limit: int = 20) -> list[dict[str, Any]]:
        db = _database_name()
        out = self._run(
            "find",
            {
                "database": db,
                "collection": collection,
                "filter": filter_doc or {},
                "limit": limit,
            },
        )
        if isinstance(out, list):
            return out
        if isinstance(out, dict) and "documents" in out:
            return out["documents"]
        return []

    def count(self, collection: str, filter_doc: dict[str, Any] | None = None) -> int:
        db = _database_name()
        out = self._run(
            "count",
            {
                "database": db,
                "collection": collection,
                "filter": filter_doc or {},
            },
        )
        if isinstance(out, int):
            return out
        if isinstance(out, dict):
            return int(out.get("count", out.get("n", 0)))
        return 0

    def insert_many(self, collection: str, documents: list[dict[str, Any]]) -> Any:
        if not documents:
            return {"inserted": 0}
        db = _database_name()
        return self._run(
            "insert-many",
            {
                "database": db,
                "collection": collection,
                "documents": documents,
            },
        )

    def get_open_blockers(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.find("blockers", {"status": "open"}, limit=limit)

    def get_recent_updates(self, limit: int = 10) -> list[dict[str, Any]]:
        return self.find("work_updates", {}, limit=limit)


_mcp_client: MongoMcpClient | None = None
_mcp_status: str = "pending"
_mcp_last_error: str | None = None
_mcp_checked_at: float = 0.0
_MCP_CACHE_TTL_S = 300.0
_MCP_TIMEOUT_S = 15.0


def get_mcp_client() -> MongoMcpClient | None:
    global _mcp_client
    if not settings.mongodb_uri or not settings.use_mcp:
        return None
    if _mcp_client is None:
        _mcp_client = MongoMcpClient()
    return _mcp_client


def check_mcp_connection(*, force: bool = False) -> tuple[str, str | None]:
    """Returns (status, error). status: connected | disconnected | disabled | pending."""
    global _mcp_status, _mcp_last_error, _mcp_checked_at
    if not settings.use_mcp:
        _mcp_status = "disabled"
        _mcp_last_error = None
        return _mcp_status, None
    if not settings.mongodb_uri:
        _mcp_status = "disconnected"
        _mcp_last_error = "MONGODB_URI not set"
        return _mcp_status, _mcp_last_error

    now = time.monotonic()
    if not force and _mcp_checked_at and (now - _mcp_checked_at) < _MCP_CACHE_TTL_S:
        return _mcp_status, _mcp_last_error

    try:
        client = MongoMcpClient()
        client.ping()
        _mcp_status = "connected"
        _mcp_last_error = None
    except Exception as exc:
        _mcp_status = "disconnected"
        _mcp_last_error = str(exc)
        logger.warning("MCP check failed: %s", exc)

    _mcp_checked_at = now
    return _mcp_status, _mcp_last_error


def mcp_status() -> str:
    return _mcp_status
