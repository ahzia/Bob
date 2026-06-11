#!/usr/bin/env python3
"""Build Cloud Run env-vars YAML from agent-service/.env (handles special chars in URIs)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")

# Keys forwarded to Cloud Run (never commit the generated file).
CLOUDRUN_KEYS = [
    "MONGODB_URI",
    "GOOGLE_API_KEY",
    "GOOGLE_CLOUD_PROJECT",
    "GOOGLE_CLOUD_LOCATION",
    "GEMINI_FLASH_MODEL",
    "GEMINI_PRO_MODEL",
    "USE_MCP",
    "USE_ADK",
    "USE_DEMO_FALLBACK",
    "ROUTING_LIVE_ENABLED",
    "CORS_ORIGINS",
    "SLACK_ENABLED",
    "SLACK_BOT_TOKEN",
    "SLACK_SIGNING_SECRET",
    "SLACK_TEAM_ID",
]

DEFAULTS = {
    "GEMINI_FLASH_MODEL": "gemini-2.5-flash",
    "GEMINI_PRO_MODEL": "gemini-2.5-pro",
    "USE_MCP": "true",
    "USE_ADK": "true",
    "USE_DEMO_FALLBACK": "false",
    "ROUTING_LIVE_ENABLED": "true",
    "CORS_ORIGINS": "*",
    "SLACK_ENABLED": "false",
    "GOOGLE_CLOUD_LOCATION": "us-central1",
}


def main() -> None:
    out_path = ROOT / ".env.cloudrun.yaml"
    env: dict[str, str] = {}

    for key in CLOUDRUN_KEYS:
        val = os.environ.get(key, "").strip()
        if not val and key in DEFAULTS:
            val = DEFAULTS[key]
        if val:
            env[key] = val

    if not env.get("MONGODB_URI"):
        print("ERROR: MONGODB_URI missing in .env", file=sys.stderr)
        sys.exit(1)
    if not env.get("GOOGLE_API_KEY") and not env.get("GOOGLE_CLOUD_PROJECT"):
        print("ERROR: set GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT in .env", file=sys.stderr)
        sys.exit(1)

    lines = [f"{key}: {json.dumps(value)}" for key, value in env.items()]
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(env)} vars)")


if __name__ == "__main__":
    main()
