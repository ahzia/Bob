#!/usr/bin/env python3
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from pymongo import MongoClient

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
uri = os.environ.get("MONGODB_URI", "")
if not uri:
    print("FAIL: MONGODB_URI not set")
    sys.exit(1)
client = MongoClient(uri, serverSelectionTimeoutMS=5000)
client.admin.command("ping")
print("OK: MongoDB reachable")
