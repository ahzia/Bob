#!/usr/bin/env python3
import os
import sys

import httpx

base = os.environ.get("BOB_API_URL", "http://127.0.0.1:8080")
try:
    r = httpx.get(f"{base}/health", timeout=10)
    r.raise_for_status()
    print("OK:", r.json())
except Exception as exc:
    print("FAIL:", exc)
    sys.exit(1)
