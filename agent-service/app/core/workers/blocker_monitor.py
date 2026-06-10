from typing import Any

from app.core.models import ActivityEvent
from app.core.ports import EmitCallback, MemoryStore, ReasoningProvider


def run_blocker_monitor(
    memory: MemoryStore,
    reasoning: ReasoningProvider,
    *,
    since_hours: int = 48,
    emit: EmitCallback | None = None,
) -> dict[str, Any]:
    issues = memory.detect_blocker_issues(since_hours=since_hours)
    findings = reasoning.phrase_findings(issues)
    stored = memory.save_findings(findings) if findings else 0

    if emit:
        emit(
            ActivityEvent(
                type="worker_finding",
                message=f"Blocker Monitor found {len(findings)} issue(s)",
                actor="Blocker Monitor",
                metadata={"stored": stored},
            )
        )

    return {"findings": findings, "stored": stored}
