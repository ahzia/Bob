from typing import Any, Literal

from pydantic import BaseModel, Field


class ExtractedTask(BaseModel):
    title: str
    status: Literal["todo", "in_progress", "blocked", "done"] = "in_progress"
    project: str | None = None


class ExtractedBlocker(BaseModel):
    title: str
    description: str | None = None
    blocking_person: str | None = None
    severity: Literal["low", "moderate", "high"] = "moderate"
    expected_resolution: str | None = None


class ExtractedDependency(BaseModel):
    on_person: str
    reason: str


class ExtractedDecision(BaseModel):
    title: str
    description: str | None = None
    rationale: str | None = None


class ExtractionResult(BaseModel):
    summary: str
    tasks: list[ExtractedTask] = Field(default_factory=list)
    blockers: list[ExtractedBlocker] = Field(default_factory=list)
    decisions: list[ExtractedDecision] = Field(default_factory=list)
    dependencies: list[ExtractedDependency] = Field(default_factory=list)
    deadlines: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


class SuggestedAction(BaseModel):
    kind: str = "follow_up"
    target_user: str | None = None
    blocker_id: str | None = None
    label: str


class BrainAnswer(BaseModel):
    answer: str
    reasoning: str
    suggested_actions: list[SuggestedAction] = Field(default_factory=list)
    sources: list[dict[str, Any]] = Field(default_factory=list)


class ActivityEvent(BaseModel):
    type: str
    message: str
    actor: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
