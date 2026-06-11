from typing import Any, Callable, Protocol

from app.core.models import ActivityEvent, BrainAnswer, ExtractionResult


class MemoryStore(Protocol):
    def get_user(self, user_id: str) -> dict[str, Any] | None: ...
    def get_user_by_slack_id(self, slack_user_id: str) -> dict[str, Any] | None: ...
    def list_users(self) -> list[dict[str, Any]]: ...
    def list_projects(self) -> list[dict[str, Any]]: ...
    def create_work_update(self, doc: dict[str, Any]) -> str: ...
    def save_extraction(
        self,
        update_id: str,
        user_id: str,
        project_id: str | None,
        extraction: ExtractionResult,
        raw_text: str = "",
    ) -> dict[str, int]: ...
    def get_context_for_question(self, question: str) -> dict[str, Any]: ...
    def get_blocker(self, blocker_id: str) -> dict[str, Any] | None: ...
    def get_dashboard(self) -> dict[str, Any]: ...
    def append_activity(self, event: ActivityEvent) -> None: ...
    def list_activity(self, limit: int = 50) -> list[dict[str, Any]]: ...
    def save_findings(self, findings: list[dict[str, Any]]) -> int: ...
    def detect_blocker_issues(self, since_hours: int = 48) -> list[dict[str, Any]]: ...
    def save_pod_message(
        self,
        user_id: str,
        role: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        *,
        channel: str | None = None,
        thread_ref: str | None = None,
        external_id: str | None = None,
    ) -> str: ...
    def is_channel_event_processed(self, event_id: str) -> bool: ...
    def claim_slack_inbound(
        self,
        *,
        event_id: str | None,
        message_key: str,
        content_fingerprint: str,
        inbound_text: str,
    ) -> str: ...
    def try_claim_slack_delivery(self, message_key: str, *, event_id: str | None = None) -> bool: ...
    def upsert_routing_trace(self, trace: dict[str, Any]) -> None: ...
    def get_routing_trace(self, trace_id: str) -> dict[str, Any] | None: ...
    def list_routing_traces(
        self, limit: int = 10, *, since: str | None = None
    ) -> list[dict[str, Any]]: ...
    def mark_channel_event_processed(
        self,
        event_id: str,
        *,
        channel: str,
        external_id: str | None = None,
        message_key: str | None = None,
        status: str = "ok",
        content_fingerprint: str | None = None,
        inbound_text: str | None = None,
        reply_text: str | None = None,
        reply_posted: bool | None = None,
    ) -> None: ...
    def list_pod_messages(self, user_id: str, limit: int = 100) -> list[dict[str, Any]]: ...
    def list_agent_memories(self, user_id: str, scope: str | None = None) -> list[dict[str, Any]]: ...
    def get_agent_memory(self, user_id: str, scope: str, kind: str) -> dict[str, Any] | None: ...
    def upsert_agent_memory(
        self, user_id: str, scope: str, kind: str, content: dict[str, Any]
    ) -> str: ...


class ReasoningProvider(Protocol):
    def extract(self, raw_text: str, user_context: dict[str, Any], known: dict[str, Any]) -> ExtractionResult: ...
    def answer(self, question: str, user_context: dict[str, Any], memory: dict[str, Any]) -> BrainAnswer: ...
    def draft_follow_up(
        self,
        blocker: dict[str, Any],
        manager: dict[str, Any],
        recipient: dict[str, Any],
        project: dict[str, Any] | None,
        instruction: str | None,
    ) -> str: ...
    def phrase_findings(self, issues: list[dict[str, Any]]) -> list[dict[str, Any]]: ...
    def pod_reply(
        self,
        *,
        user_name: str,
        user_role: str,
        intent: str,
        user_message: str,
        brain_result: dict[str, Any],
        private_context: dict[str, Any] | None = None,
    ) -> str: ...
    def pod_chat_reply(
        self,
        *,
        user_name: str,
        user_message: str,
        private_context: dict[str, Any] | None = None,
    ) -> str: ...
    def polish_user_reply(
        self,
        *,
        raw_reply: str,
        user_name: str,
        channel: str,
        intent: str,
    ) -> str: ...


EmitCallback = Callable[[ActivityEvent], None]
