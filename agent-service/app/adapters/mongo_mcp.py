"""MongoDB MCP Server bridge (stdio via npx mongodb-mcp-server)."""

from __future__ import annotations

import asyncio
import concurrent.futures
import json
import logging
import os
import re
import threading
import time
from typing import Any

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.config import settings

logger = logging.getLogger(__name__)

_MCP_CACHE_TTL_S = 300.0
_MCP_TIMEOUT_S = 45.0
_MCP_WARMUP_TIMEOUT_S = 90.0

_executor_lock = threading.Lock()
_mcp_executor: concurrent.futures.ThreadPoolExecutor | None = None


def _database_name() -> str:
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


def _join_tool_text(result: Any) -> str:
    if not result.content:
        return ""
    parts: list[str] = []
    for block in result.content:
        parts.append(getattr(block, "text", None) or str(block))
    return "".join(parts)


def _extract_embedded_json(raw: str) -> Any:
    """Parse JSON from MongoDB MCP untrusted-user-data wrapper or plain body."""
    match = re.search(
        r"<untrusted-user-data-[^>]+>\s*(\[[\s\S]*?\]|\{[\s\S]*?\})\s*</untrusted-user-data",
        raw,
    )
    payload = match.group(1) if match else raw.strip()
    try:
        return json.loads(payload)
    except json.JSONDecodeError:
        return raw


def _parse_tool_result(result: Any) -> Any:
    if result.isError:
        text = _join_tool_text(result)
        raise RuntimeError(text or "MCP tool error")
    if not result.content:
        return None
    raw = _join_tool_text(result)
    return _extract_embedded_json(raw)


def _coerce_documents(out: Any) -> list[dict[str, Any]]:
    if isinstance(out, list):
        return [d for d in out if isinstance(d, dict)]
    if isinstance(out, dict):
        if "documents" in out and isinstance(out["documents"], list):
            return [d for d in out["documents"] if isinstance(d, dict)]
        return [out]
    return []


def _coerce_count(out: Any) -> int:
    if isinstance(out, int):
        return out
    if isinstance(out, dict):
        return int(out.get("count", out.get("n", 0)))
    if isinstance(out, str):
        match = re.search(r"\b(\d+)\b", out)
        if match:
            return int(match.group(1))
    return 0


def _get_executor() -> concurrent.futures.ThreadPoolExecutor:
    global _mcp_executor
    with _executor_lock:
        if _mcp_executor is None:
            _mcp_executor = concurrent.futures.ThreadPoolExecutor(
                max_workers=1,
                thread_name_prefix="mongodb-mcp",
            )
        return _mcp_executor


def _format_mcp_error(exc: BaseException) -> str:
    if isinstance(exc, BaseExceptionGroup) and exc.exceptions:
        sub = exc.exceptions[0]
        label = f"{type(sub).__name__}"
        return f"{label}: {sub}" if str(sub) else label
    label = type(exc).__name__
    return f"{label}: {exc}" if str(exc) else label


def _run_isolated(coro: Any, *, timeout: float = _MCP_TIMEOUT_S) -> Any:
    """Run MCP async work in a dedicated thread (avoids asyncio.run inside FastAPI/ADK loops)."""

    def _worker() -> Any:
        return asyncio.run(coro)

    global _mcp_status, _mcp_last_error
    try:
        future = _get_executor().submit(_worker)
        return future.result(timeout=timeout)
    except concurrent.futures.TimeoutError as exc:
        _mcp_status = "disconnected"
        _mcp_last_error = f"timeout after {timeout}s"
        raise TimeoutError(f"MongoDB MCP timed out after {timeout}s") from exc
    except Exception as exc:
        _mcp_status = "disconnected"
        _mcp_last_error = _format_mcp_error(exc)
        raise RuntimeError(_mcp_last_error) from exc


class MongoMcpClient:
    """Thin sync wrapper around MongoDB MCP tools for agent reads/writes."""

    async def _call(self, tool: str, arguments: dict[str, Any]) -> Any:
        logger.info(
            "MCP tool call: %s %s",
            tool,
            {k: v for k, v in arguments.items() if k != "documents"},
        )

        parsed: Any = None

        async def _session() -> Any:
            nonlocal parsed
            async with stdio_client(_server_params()) as (read, write):
                async with ClientSession(read, write) as session:
                    await session.initialize()
                    result = await session.call_tool(tool, arguments)
                    parsed = _parse_tool_result(result)
            return parsed

        try:
            return await asyncio.wait_for(_session(), timeout=_MCP_TIMEOUT_S)
        except BaseExceptionGroup as exc:
            if parsed is not None:
                logger.debug("MCP stdio shutdown after successful %s", tool)
                return parsed
            raise exc

    def _run(self, tool: str, arguments: dict[str, Any], *, timeout: float = _MCP_TIMEOUT_S) -> Any:
        return _run_isolated(self._call(tool, arguments), timeout=timeout)

    def ping(self) -> dict[str, Any]:
        db = _database_name()
        docs = self.find("users", {}, limit=3, timeout=_MCP_WARMUP_TIMEOUT_S)
        return {"database": db, "users_sample": len(docs) if isinstance(docs, list) else 0}

    def find(
        self,
        collection: str,
        filter_doc: dict[str, Any] | None = None,
        *,
        limit: int = 20,
        timeout: float = _MCP_TIMEOUT_S,
    ) -> list[dict[str, Any]]:
        db = _database_name()
        out = self._run(
            "find",
            {
                "database": db,
                "collection": collection,
                "filter": filter_doc or {},
                "limit": limit,
            },
            timeout=timeout,
        )
        return _coerce_documents(out)

    def count(
        self,
        collection: str,
        filter_doc: dict[str, Any] | None = None,
        *,
        timeout: float = _MCP_TIMEOUT_S,
    ) -> int:
        db = _database_name()
        out = self._run(
            "count",
            {
                "database": db,
                "collection": collection,
                "filter": filter_doc or {},
            },
            timeout=timeout,
        )
        return _coerce_count(out)

    def insert_many(
        self,
        collection: str,
        documents: list[dict[str, Any]],
        *,
        timeout: float = _MCP_TIMEOUT_S,
    ) -> Any:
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
            timeout=timeout,
        )

    def get_open_blockers(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.find("blockers", {"status": "open"}, limit=limit)

    def get_recent_updates(self, limit: int = 10) -> list[dict[str, Any]]:
        return self.find("work_updates", {}, limit=limit)

    def get_recent_tasks(self, limit: int = 20) -> list[dict[str, Any]]:
        return self.find("tasks", {}, limit=limit)


_mcp_client: MongoMcpClient | None = None
_mcp_status: str = "pending"
_mcp_last_error: str | None = None
_mcp_checked_at: float = 0.0
_mcp_last_success: dict[str, Any] | None = None


def get_mcp_client() -> MongoMcpClient | None:
    global _mcp_client
    if not settings.mongodb_uri or not settings.use_mcp:
        return None
    if _mcp_client is None:
        _mcp_client = MongoMcpClient()
    return _mcp_client


def mcp_last_success() -> dict[str, Any] | None:
    return _mcp_last_success


def record_mcp_success(tool: str, *, collection: str | None = None, count: int | None = None) -> None:
    global _mcp_last_success
    _mcp_last_success = {
        "tool": tool,
        "collection": collection,
        "count": count,
        "at": time.time(),
    }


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
        ping = client.ping()
        _mcp_status = "connected"
        _mcp_last_error = None
        record_mcp_success("find", collection="users", count=ping.get("users_sample"))
    except Exception as exc:
        _mcp_status = "disconnected"
        _mcp_last_error = _format_mcp_error(exc)
        logger.warning("MCP check failed: %s", _mcp_last_error)

    _mcp_checked_at = now
    return _mcp_status, _mcp_last_error


def mcp_status() -> str:
    return _mcp_status
