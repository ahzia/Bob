#!/usr/bin/env python3
"""Detailed MCP diagnostics — writes mcp_diag_report.txt in agent-service/."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
OUT = ROOT / "mcp_diag_report.txt"

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

lines: list[str] = []


def log(msg: str = "") -> None:
    lines.append(msg)
    print(msg)


def main() -> None:
    log("=== BOB MongoDB MCP Diagnostics ===\n")

    log(f"Python: {sys.version}")
    log(f"node: {shutil.which('node')}")
    log(f"npx: {shutil.which('npx')}")
    try:
        log(f"node -v: {subprocess.check_output(['node', '-v'], text=True).strip()}")
    except Exception as exc:
        log(f"node -v failed: {exc}")
    try:
        log(f"npx -v: {subprocess.check_output(['npx', '-v'], text=True).strip()}")
    except Exception as exc:
        log(f"npx -v failed: {exc}")

    uri = os.environ.get("MONGODB_URI", "")
    log(f"\nMONGODB_URI set: {bool(uri)}")
    log(f"USE_MCP: {os.environ.get('USE_MCP', 'unset')}")
    log(f"MDB_MCP_CONNECTION_STRING in env: {bool(os.environ.get('MDB_MCP_CONNECTION_STRING'))}")

    log("\n--- Direct PyMongo ping ---")
    try:
        from pymongo import MongoClient

        client = MongoClient(uri, serverSelectionTimeoutMS=10000)
        client.admin.command("ping")
        db = client.get_default_database()
        users = db["users"].count_documents({})
        log(f"OK: Atlas reachable, database={db.name}, users={users}")
    except Exception as exc:
        log(f"FAIL: {exc}")
        log(traceback.format_exc())

    log("\n--- MCP client ping ---")
    os.environ["USE_MCP"] = "true"
    try:
        from app.adapters.mongo_mcp import MongoMcpClient, check_mcp_connection

        status, err = check_mcp_connection(force=True)
        log(f"check_mcp_connection: status={status!r} error={err!r}")

        client = MongoMcpClient()
        ping = client.ping()
        log(f"ping OK: {ping}")
        users = client.find("users", {}, limit=3)
        log(f"find users: {[u.get('name') for u in users]}")
        blockers = client.count("blockers", {"status": "open"})
        log(f"count open blockers: {blockers}")
        log("\nRESULT: MCP WORKING")
    except Exception as exc:
        log(f"FAIL: {type(exc).__name__}: {exc}")
        log(traceback.format_exc())
        log("\nRESULT: MCP NOT WORKING")

    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    log(f"\nReport written to {OUT}")


if __name__ == "__main__":
    main()
