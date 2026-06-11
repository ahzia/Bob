#!/usr/bin/env python3
"""Seed demo data: Ahmad, Sara, Maria + Login Project."""

from __future__ import annotations

import os
import sys
from datetime import date, datetime, timedelta, timezone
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

client = MongoClient(URI)
db = client.get_default_database()
now = datetime.now(timezone.utc)
yesterday = (date.today() - timedelta(days=1)).isoformat()

COLLECTIONS = [
    "users",
    "teams",
    "projects",
    "work_updates",
    "tasks",
    "blockers",
    "decisions",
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

for name in COLLECTIONS:
    db[name].delete_many({})

team = db.teams.insert_one(
    {
        "name": "Product Engineering",
        "description": "Core product team",
        "created_at": now,
        "updated_at": now,
    }
)
team_id = team.inserted_id

maria = db.users.insert_one(
    {
        "name": "Maria",
        "role": "Engineering Manager",
        "persona": "manager",
        "team_id": team_id,
        "slack_user_id": None,
        "created_at": now,
        "updated_at": now,
    }
)
ahmad = db.users.insert_one(
    {
        "name": "Ahmad",
        "role": "Backend Developer",
        "persona": "employee",
        "team_id": team_id,
        "slack_user_id": None,
        "created_at": now,
        "updated_at": now,
    }
)
sara = db.users.insert_one(
    {
        "name": "Sara",
        "role": "Product Designer",
        "persona": "employee",
        "team_id": team_id,
        "slack_user_id": None,
        "created_at": now,
        "updated_at": now,
    }
)
db.teams.update_one({"_id": team_id}, {"$set": {"manager_id": maria.inserted_id}})

project = db.projects.insert_one(
    {
        "name": "Login Project",
        "description": "New login flow including API and screens",
        "owner_id": maria.inserted_id,
        "team_id": team_id,
        "status": "active",
        "deadline": (date.today() + timedelta(days=5)).isoformat(),
        "risk_level": "low",
        "created_at": now,
        "updated_at": now,
    }
)
project_id = project.inserted_id

# Historical resolved blocker for dashboard context
old_update = db.work_updates.insert_one(
    {
        "user_id": ahmad.inserted_id,
        "project_id": project_id,
        "raw_message": "Yesterday: finished auth token refresh spike.",
        "extracted_summary": "Completed auth token refresh spike.",
        "channel": "web",
        "date": yesterday,
        "status": "processed",
        "created_at": now - timedelta(days=1),
        "updated_at": now - timedelta(days=1),
    }
)

db.activity.insert_one(
    {
        "type": "seed",
        "message": "Demo data seeded for Login Project scenario",
        "actor": "system",
        "metadata": {},
        "created_at": now,
    }
)

print("Seeded successfully:")
print(f"  team_id={team_id}")
print(f"  maria_id={maria.inserted_id}")
print(f"  ahmad_id={ahmad.inserted_id}")
print(f"  sara_id={sara.inserted_id}")
print(f"  project_id={project_id}")
print(f"  sample_update_id={old_update.inserted_id}")
