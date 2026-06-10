#!/usr/bin/env python3
"""CLI: trigger paced demo replay via REST API."""

import os
import sys
import time

import httpx

BASE = os.environ.get("BOB_API_URL", "http://127.0.0.1:8080")


def main() -> None:
    print(f"Starting demo replay at {BASE}…")
    try:
        r = httpx.post(f"{BASE}/api/demo/replay", timeout=30)
        r.raise_for_status()
        print("Started:", r.json())
    except Exception as exc:
        print("FAIL: could not start replay:", exc)
        sys.exit(1)

    for _ in range(60):
        time.sleep(1)
        try:
            status = httpx.get(f"{BASE}/api/demo/replay/status", timeout=10).json()
        except Exception as exc:
            print("FAIL: status poll:", exc)
            sys.exit(1)
        step = status.get("step", "?")
        print(f"  step: {step}")
        if status.get("error"):
            print("FAIL:", status["error"])
            sys.exit(1)
        if status.get("completed"):
            print("OK: demo replay complete")
            sys.exit(0)
        if not status.get("running") and step not in ("starting", "idle"):
            break

    print("FAIL: replay timed out")
    sys.exit(1)


if __name__ == "__main__":
    main()
