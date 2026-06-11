#!/usr/bin/env python3
"""Link BOB demo users to Slack member IDs."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

URI = os.environ.get("MONGODB_URI", "")
if not URI:
    print("Set MONGODB_URI in agent-service/.env")
    sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(description="Link a BOB user to a Slack member ID")
    parser.add_argument("--name", required=True, help="User name (e.g. Ahmad, Sara, Maria)")
    parser.add_argument("--slack-id", required=True, help="Slack member ID (e.g. U0XXXX)")
    parser.add_argument("--team-id", default="", help="Optional Slack workspace team ID")
    args = parser.parse_args()

    client = MongoClient(URI)
    db = client.get_default_database()
    update: dict = {"slack_user_id": args.slack_id}
    if args.team_id:
        update["slack_team_id"] = args.team_id

    result = db.users.update_one({"name": args.name}, {"$set": update})
    if result.matched_count == 0:
        print(f"No user found with name={args.name!r}")
        sys.exit(1)
    print(f"Linked {args.name} → slack_user_id={args.slack_id}")


if __name__ == "__main__":
    main()
