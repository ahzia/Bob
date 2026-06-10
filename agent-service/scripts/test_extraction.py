#!/usr/bin/env python3
"""Run extraction against fixed demo messages (RelAI prompt-test pattern)."""

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
load_dotenv(ROOT / ".env")
os.environ.setdefault("USE_DEMO_FALLBACK", "true")

from app.adapters.gemini_client import GeminiReasoningProvider

CASES = [
    ("Ahmad", "I'm working on the login API. I'm blocked because I need the final design specs from Sara."),
    ("Sara", "I'm finishing the login screens. I should have the final specs ready by 3 PM."),
]

provider = GeminiReasoningProvider()
known = {
    "people": ["Ahmad", "Sara", "Maria"],
    "projects": ["Login Project"],
    "team_name": "Product Engineering",
}

for name, text in CASES:
    ctx = {"name": name, "role": "demo", "team": "Product Engineering"}
    result = provider.extract(text, ctx, known)
    print(f"\n=== {name} ===")
    print(result.model_dump_json(indent=2))
    assert result.summary
    if name == "Ahmad":
        assert result.blockers, "Ahmad update should extract a blocker"
    if name == "Sara":
        assert result.tasks, "Sara update should extract a task"

print("\nOK: extraction tests passed")
