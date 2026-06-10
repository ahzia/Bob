#!/usr/bin/env python3
"""Smoke test: MongoDB MCP server can find users in Atlas."""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

from app.adapters.mongo_mcp import check_mcp_connection, get_mcp_client
from app.config import settings


def main() -> None:
    if not settings.mongodb_uri:
        print("FAIL: MONGODB_URI not set")
        sys.exit(1)
    if not settings.use_mcp:
        print("SKIP: USE_MCP=false (set USE_MCP=true to test MCP)")
        sys.exit(0)

    print("Checking MongoDB MCP (may take up to 15s)…")
    status, err = check_mcp_connection(force=True)
    if status != "connected":
        print(f"FAIL: MCP {status}: {err}")
        print("Tip: ensure Node.js/npx is installed and MONGODB_URI is reachable")
        sys.exit(1)

    client = get_mcp_client()
    assert client is not None
    users = client.find("users", {}, limit=5)
    names = [u.get("name", "?") for u in users]
    print(f"OK: MongoDB MCP connected — users: {', '.join(names) or '(empty)'}")
    blockers = client.count("blockers", {"status": "open"})
    print(f"OK: MCP count open blockers = {blockers}")


if __name__ == "__main__":
    main()
