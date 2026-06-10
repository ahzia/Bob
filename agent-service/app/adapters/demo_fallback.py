from app.core.models import (
    BrainAnswer,
    ExtractionResult,
    ExtractedBlocker,
    ExtractedDependency,
    ExtractedTask,
    SuggestedAction,
)


def _has_substance(text: str) -> bool:
    lower = text.lower().strip()
    if len(lower.split()) < 3:
        return False
    signals = (
        "working", "blocked", "finished", "completed", "login", "api", "screen",
        "spec", "task", "done with", "waiting",
    )
    return any(s in lower for s in signals)


def stub_extraction(raw_text: str, user_name: str) -> ExtractionResult:
    text = raw_text.lower()
    if not _has_substance(raw_text):
        return ExtractionResult(
            summary=raw_text[:120] or "Brief message noted.",
            tasks=[],
            blockers=[],
            dependencies=[],
            risks=[],
        )
    if ("ahmad" in user_name.lower() and "login api" in text) or "login api" in text:
        return ExtractionResult(
            summary="Working on login API; blocked on Sara's design specs.",
            tasks=[ExtractedTask(title="Login API", status="blocked", project="Login Project")],
            blockers=[
                ExtractedBlocker(
                    title="Waiting for final design specs",
                    description="Blocked on Sara's final design specs",
                    blocking_person="Sara",
                    severity="moderate",
                )
            ],
            dependencies=[ExtractedDependency(on_person="Sara", reason="design specs")],
            risks=["Backend implementation may slip if specs are late"],
        )
    if ("sara" in user_name.lower() and ("login screen" in text or "spec" in text)) or "login screens" in text:
        return ExtractionResult(
            summary="Finishing login screens; specs expected by 3 PM.",
            tasks=[ExtractedTask(title="Login Screens", status="in_progress", project="Login Project")],
            deadlines=["3 PM today"],
            dependencies=[ExtractedDependency(on_person="Ahmad", reason="login API depends on specs")],
            risks=["If specs slip past 3 PM, backend may be delayed"],
        )
    return ExtractionResult(summary=raw_text[:120], tasks=[], blockers=[], dependencies=[], risks=[])


def stub_brain_answer(question: str, memory: dict | None = None) -> BrainAnswer:
    if memory:
        from app.adapters.context_brain import answer_from_context

        grounded = answer_from_context(question, memory)
        if grounded:
            return grounded

    q = question.lower()
    if "login" in q or "block" in q or "update" in q or "task" in q:
        return BrainAnswer(
            answer=(
                "The login project is currently blocked because Ahmad needs final design specs "
                "from Sara before completing the login API. Sara expects to finish the specs by 3 PM. "
                "Current risk is moderate — if specs are delayed beyond today, backend implementation may slip."
            ),
            reasoning=(
                "Found an open blocker on Ahmad's Login API task and Sara's update promising specs by 3 PM."
            ),
            suggested_actions=[
                SuggestedAction(
                    kind="follow_up",
                    target_user="Sara",
                    label="Ask Sara to confirm specs will be ready by 3 PM",
                )
            ],
            sources=[{"type": "blocker", "id": "demo"}, {"type": "work_update", "id": "demo"}],
        )
    return BrainAnswer(
        answer="I don't have enough company memory to answer that yet. Try submitting team updates first.",
        reasoning="No matching blockers or updates in context.",
        suggested_actions=[],
    )


def stub_follow_up() -> str:
    return (
        "Hi Sara, Ahmad is blocked on the login API and waiting for the final design specs. "
        "Can you confirm if they'll be ready by 3 PM?"
    )
