"""Paced demo replay — Ahmad → Sara → Maria Q&A → Blocker Monitor (RelAI pattern)."""

from __future__ import annotations

import threading
import time
from typing import Any

from app.core.brain import ask_company_brain
from app.core.models import ActivityEvent
from app.core.pipeline import ingest_update
from app.core.workers.blocker_monitor import run_blocker_monitor
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider

AHMAD_UPDATE = (
    "I'm working on the login API. I'm blocked because I need the final design specs from Sara."
)
SARA_UPDATE = "I'm finishing the login screens. I should have the final specs ready by 3 PM."
MARIA_QUESTION = "What is blocking the login project?"

STEP_DELAY_S = 2.5

_replay_lock = threading.Lock()
_replay_state: dict[str, Any] = {
    "running": False,
    "step": "idle",
    "error": None,
    "completed": False,
}


def get_replay_status() -> dict[str, Any]:
    with _replay_lock:
        return dict(_replay_state)


def _set_step(step: str, *, error: str | None = None, completed: bool = False) -> None:
    with _replay_lock:
        _replay_state["step"] = step
        _replay_state["error"] = error
        _replay_state["completed"] = completed
        if error or completed:
            _replay_state["running"] = False


def _find_user_id(memory: MemoryStore, name: str) -> str:
    for user in memory.list_users():
        if user.get("name") == name:
            return user["id"]
    raise ValueError(f"Demo user {name} not found — run scripts/seed.py first")


def _run_replay(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    emit: EmitCallback,
) -> None:
    try:
        ahmad_id = _find_user_id(memory, "Ahmad")
        sara_id = _find_user_id(memory, "Sara")
        maria_id = _find_user_id(memory, "Maria")

        _set_step("ahmad_update")
        emit(ActivityEvent(type="demo", message="Demo replay started", actor="system"))
        ingest_update(memory, reasoning, user_id=ahmad_id, text=AHMAD_UPDATE, channel="demo", emit=emit)
        time.sleep(STEP_DELAY_S)

        _set_step("sara_update")
        ingest_update(memory, reasoning, user_id=sara_id, text=SARA_UPDATE, channel="demo", emit=emit)
        time.sleep(STEP_DELAY_S)

        _set_step("brain_qa")
        ask_company_brain(
            memory,
            reasoning,
            user_id=maria_id,
            question=MARIA_QUESTION,
            emit=emit,
        )
        time.sleep(STEP_DELAY_S)

        _set_step("blocker_monitor")
        run_blocker_monitor(memory, reasoning, since_hours=48, emit=emit)

        emit(ActivityEvent(type="demo", message="Demo replay complete", actor="system"))
        _set_step("complete", completed=True)
    except Exception as exc:
        emit(ActivityEvent(type="demo", message=f"Demo replay failed: {exc}", actor="system"))
        _set_step("error", error=str(exc))


def start_demo_replay(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    emit: EmitCallback,
) -> dict[str, Any]:
    with _replay_lock:
        if _replay_state["running"]:
            raise ValueError("Demo replay is already running")
        _replay_state.update(
            {"running": True, "step": "starting", "error": None, "completed": False}
        )

    thread = threading.Thread(
        target=_run_replay,
        args=(memory, reasoning, emit),
        daemon=True,
        name="demo-replay",
    )
    thread.start()
    return {"status": "started", "step": "starting"}
