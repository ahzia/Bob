#!/usr/bin/env python3
"""Inspect MongoDB collections for data issues."""

import json
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")

import os

URI = os.environ.get("MONGODB_URI", "")
if not URI:
    print("Set MONGODB_URI")
    sys.exit(1)

client = MongoClient(URI)
db = client.get_default_database()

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
]

print(f"Database: {db.name}\n")
for name in COLLECTIONS:
    col = db[name]
    count = col.count_documents({})
    print(f"=== {name} ({count}) ===")
    for doc in col.find().sort("_id", -1).limit(3):
        doc = {k: (str(v) if k == "_id" else v) for k, v in doc.items()}
        print(json.dumps(doc, default=str, indent=2)[:800])
    print()
