#!/usr/bin/env python3
"""Normalize naive UTC datetimes in MongoDB (fixes dashboard age calculation)."""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

URI = os.environ.get("MONGODB_URI", "")
if not URI:
    print("Set MONGODB_URI")
    sys.exit(1)

DATE_FIELDS = ("created_at", "updated_at")
COLLECTIONS = [
    "users",
    "teams",
    "projects",
    "work_updates",
    "tasks",
    "blockers",
    "dependencies",
    "company_graph",
    "findings",
    "activity",
    "pod_conversations",
]

client = MongoClient(URI)
db = client.get_default_database()
fixed = 0

for name in COLLECTIONS:
    col = db[name]
    for doc in col.find():
        updates = {}
        for field in DATE_FIELDS:
            val = doc.get(field)
            if isinstance(val, datetime) and val.tzinfo is None:
                updates[field] = val.replace(tzinfo=timezone.utc)
        if updates:
            col.update_one({"_id": doc["_id"]}, {"$set": updates})
            fixed += 1

print(f"OK: normalized datetimes on {fixed} document(s)")
