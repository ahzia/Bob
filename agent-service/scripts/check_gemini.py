#!/usr/bin/env python3
import os
import sys
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
api_key = os.environ.get("GOOGLE_API_KEY", "")
project = os.environ.get("GOOGLE_CLOUD_PROJECT", "")
model = os.environ.get("GEMINI_FLASH_MODEL", "gemini-2.5-flash")

if api_key:
    client = genai.Client(api_key=api_key)
elif project:
    client = genai.Client(
        vertexai=True,
        project=project,
        location=os.environ.get("GOOGLE_CLOUD_LOCATION", "us-central1"),
    )
else:
    print("FAIL: set GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT")
    sys.exit(1)

resp = client.models.generate_content(model=model, contents="Reply with exactly: ok")
text = (resp.text or "").strip()
print(f"OK: Gemini model {model} responded: {text[:40]}")
