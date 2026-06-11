import json
from pathlib import Path
from typing import Any

from google import genai
from google.genai import types
from pydantic import ValidationError

from app.adapters.demo_fallback import stub_brain_answer, stub_extraction, stub_follow_up
from app.config import settings
from app.core.models import BrainAnswer, ExtractionResult


PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def _load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


def _client() -> genai.Client:
    if settings.google_api_key:
        return genai.Client(api_key=settings.google_api_key)
    if settings.google_cloud_project:
        return genai.Client(
            vertexai=True,
            project=settings.google_cloud_project,
            location=settings.google_cloud_location,
        )
    raise RuntimeError("Set GOOGLE_API_KEY or GOOGLE_CLOUD_PROJECT for Gemini access")


def _call_json(model: str, prompt: str, schema_model: type) -> Any:
    client = _client()
    last_error: Exception | None = None
    last_raw = ""

    for attempt in range(2):
        fix_hint = ""
        if attempt == 1:
            fix_hint = (
                f"\n\nYour previous output was invalid:\n{last_raw}\nError: {last_error}\n"
                "Return only valid JSON matching the schema. No prose, no markdown fences."
            )
        response = client.models.generate_content(
            model=model,
            contents=prompt + fix_hint,
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                temperature=0.2,
            ),
        )
        last_raw = (response.text or "").strip()
        try:
            data = json.loads(last_raw)
            return schema_model.model_validate(data)
        except (json.JSONDecodeError, ValidationError) as exc:
            last_error = exc

    raise ValueError(f"Gemini returned invalid JSON after retry: {last_error}")


class GeminiReasoningProvider:
    def extract(self, raw_text: str, user_context: dict[str, Any], known: dict[str, Any]) -> ExtractionResult:
        if settings.use_demo_fallback:
            return stub_extraction(raw_text, user_context.get("name", ""))
        try:
            prompt = _load_prompt("extraction.md").format(
                name=user_context.get("name", ""),
                role=user_context.get("role", ""),
                team=known.get("team_name", ""),
                projects_list=", ".join(known.get("projects", [])),
                people_list=", ".join(known.get("people", [])),
                raw_text=raw_text,
            )
            return _call_json(settings.gemini_flash_model, prompt, ExtractionResult)
        except Exception:
            return stub_extraction(raw_text, user_context.get("name", ""))

    def answer(self, question: str, user_context: dict[str, Any], memory: dict[str, Any]) -> BrainAnswer:
        if settings.use_demo_fallback:
            return stub_brain_answer(question, memory)

        from app.adapters.context_brain import answer_from_context

        for model in (settings.gemini_pro_model, settings.gemini_flash_model):
            try:
                prompt = _load_prompt("qa_answer.md").format(
                    user_name=user_context.get("name", ""),
                    user_role=user_context.get("role", ""),
                    question=question,
                    retrieved_records_json=json.dumps(memory, default=str)[:12000],
                )
                return _call_json(model, prompt, BrainAnswer)
            except Exception:
                continue

        grounded = answer_from_context(question, memory)
        if grounded:
            return grounded
        return stub_brain_answer(question, memory)

    def draft_follow_up(
        self,
        blocker: dict[str, Any],
        manager: dict[str, Any],
        recipient: dict[str, Any],
        project: dict[str, Any] | None,
        instruction: str | None,
    ) -> str:
        if settings.use_demo_fallback:
            return stub_follow_up()
        prompt = _load_prompt("follow_up.md").format(
            manager_name=manager.get("name", "Manager"),
            recipient_name=recipient.get("name", "Colleague"),
            blocker_json=json.dumps(blocker, default=str),
            project_json=json.dumps(project or {}, default=str),
            instruction=instruction or "none",
        )
        client = _client()
        response = client.models.generate_content(
            model=settings.gemini_flash_model,
            contents=prompt,
            config=types.GenerateContentConfig(temperature=0.4),
        )
        return (response.text or stub_follow_up()).strip()

    def pod_chat_reply(
        self,
        *,
        user_name: str,
        user_message: str,
        private_context: dict[str, Any] | None = None,
    ) -> str:
        focus = (private_context or {}).get("current_focus", {})
        if focus.get("summary"):
            return (
                f"Hi {user_name}! I'm BOB. Last time we talked about: {focus['summary']}. "
                "Share a work update or ask me anything about your team and projects."
            )
        return (
            f"Hi {user_name}! I'm BOB — I can help you log work updates, track blockers, "
            "and answer questions about what's happening on your team. What are you working on?"
        )

    def polish_user_reply(
        self,
        *,
        raw_reply: str,
        user_name: str,
        channel: str,
        intent: str,
    ) -> str:
        if settings.use_demo_fallback:
            from app.channels.presentation import fallback_polish

            return fallback_polish(raw_reply, user_name, intent)
        try:
            prompt = _load_prompt("bob_user_voice.md").format(
                user_name=user_name,
                channel=channel,
                intent=intent,
                draft=raw_reply[:6000],
            )
            client = _client()
            response = client.models.generate_content(
                model=settings.gemini_flash_model,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.4),
            )
            text = (response.text or "").strip()
            if text:
                return text
        except Exception:
            pass
        from app.channels.presentation import fallback_polish

        return fallback_polish(raw_reply, user_name, intent)

    def pod_reply(
        self,
        *,
        user_name: str,
        user_role: str,
        intent: str,
        user_message: str,
        brain_result: dict[str, Any],
        private_context: dict[str, Any] | None = None,
    ) -> str:
        if settings.use_demo_fallback:
            if intent == "update":
                summary = brain_result.get("extraction", {}).get("summary", "Update logged.")
                blockers = brain_result.get("extraction", {}).get("blockers", [])
                extra = ""
                if blockers:
                    extra = f" I flagged a blocker: {blockers[0].get('title', '')}."
                return (
                    f"Thanks {user_name} — I've shared that with the Company Brain and saved it to MongoDB. "
                    f"{summary}{extra}"
                )
            answer = brain_result.get("answer", "I couldn't find enough context yet.")
            return (
                f"I asked the Company Brain on your behalf. Here's what it found:\n\n{answer}"
            )

        try:
            prompt = _load_prompt("pod_agent.md").format(
                user_name=user_name,
                user_role=user_role,
                intent=intent,
                user_message=user_message,
                brain_result_json=json.dumps(brain_result, default=str)[:8000],
            )
            client = _client()
            response = client.models.generate_content(
                model=settings.gemini_flash_model,
                contents=prompt,
                config=types.GenerateContentConfig(temperature=0.5),
            )
            text = (response.text or "").strip()
            if text:
                return text
        except Exception:
            pass

        if intent == "update":
            summary = brain_result.get("extraction", {}).get("summary", "Update logged.")
            return f"Got it — I've logged that with the Company Brain. {summary}"
        return f"Here's what the Company Brain found:\n\n{brain_result.get('answer', '')}"

    def phrase_findings(self, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
        if not issues:
            return []
        if settings.use_demo_fallback:
            return [
                {
                    **issue,
                    "summary": issue.get("summary") or "Open blocker needs attention",
                    "suggested_action": issue.get("suggested_action")
                    or "Follow up with the blocking person",
                }
                for issue in issues
            ]
        prompt = (
            "For each issue JSON object, add concise summary and suggested_action fields. "
            f"Return JSON array only.\nIssues:\n{json.dumps(issues, default=str)}"
        )
        client = _client()
        response = client.models.generate_content(
            model=settings.gemini_flash_model,
            contents=prompt,
            config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2),
        )
        return json.loads(response.text or "[]")
