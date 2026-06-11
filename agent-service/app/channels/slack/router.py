from __future__ import annotations

import json
import logging
from urllib.parse import parse_qsl

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response

from app.channels.service import handle_inbound
from app.channels.slack.adapter import parse_slack_event, parse_slash_command
from app.channels.slack.client import post_message, post_response_url
from app.channels.slack.verify import verify_slack_signature
from app.config import settings
from app.services import emit_activity, get_memory, get_reasoning

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/channels/slack", tags=["slack"])


def _require_slack_enabled() -> None:
    if not settings.slack_enabled:
        raise HTTPException(503, "Slack channel is disabled (SLACK_ENABLED=false)")


async def _verify_request(request: Request) -> bytes:
    body = await request.body()
    verify_slack_signature(
        body,
        request.headers.get("X-Slack-Request-Timestamp", ""),
        request.headers.get("X-Slack-Signature", ""),
        settings.slack_signing_secret,
    )
    return body


def _team_allowed(team_id: str) -> bool:
    if not settings.slack_team_id:
        return True
    return team_id == settings.slack_team_id


def _slack_message_key(inbound, team_id: str) -> str:
    channel_id = inbound.metadata.get("channel_id", "")
    external = inbound.external_id or inbound.thread_ref or ""
    return f"{team_id}:{channel_id}:{inbound.channel_user_ref}:{external}"


async def _process_event_payload(payload: dict) -> None:
    event_id = payload.get("event_id")
    memory = get_memory()

    parsed = parse_slack_event(payload)
    if not parsed:
        return

    _, inbound = parsed
    team_id = inbound.metadata.get("team_id", "")
    if not _team_allowed(team_id):
        logger.warning("Ignoring Slack event from team %s", team_id)
        return

    message_key = _slack_message_key(inbound, team_id)
    if not memory.try_claim_slack_delivery(message_key, event_id=event_id):
        logger.info("Skipping duplicate Slack delivery: %s", message_key)
        return

    try:
        outbound = handle_inbound(memory, get_reasoning(), inbound, emit=emit_activity)

        if inbound.delivery_target:
            await post_message(
                inbound.delivery_target,
                outbound.text,
                thread_ts=inbound.thread_ref,
            )

        memory.mark_channel_event_processed(
            event_id or message_key,
            channel=inbound.channel,
            external_id=inbound.external_id,
            message_key=message_key,
            status="ok",
        )
    except Exception:
        memory.mark_channel_event_processed(
            event_id or message_key,
            channel=inbound.channel,
            external_id=inbound.external_id,
            message_key=message_key,
            status="error",
        )
        raise


async def _process_slash_command(form: dict[str, str]) -> None:
    inbound = parse_slash_command(form)
    if not inbound:
        return

    team_id = inbound.metadata.get("team_id", "")
    if not _team_allowed(team_id):
        return

    trigger_id = form.get("trigger_id", "")
    message_key = f"slash:{team_id}:{trigger_id}" if trigger_id else ""
    if message_key and not get_memory().try_claim_slack_delivery(message_key):
        logger.info("Skipping duplicate slash command: %s", message_key)
        return

    outbound = handle_inbound(get_memory(), get_reasoning(), inbound, emit=emit_activity)

    response_url = inbound.metadata.get("response_url")
    if response_url:
        await post_response_url(response_url, outbound.text)
    elif inbound.delivery_target:
        await post_message(inbound.delivery_target, outbound.text)


@router.get("/health")
def slack_health() -> dict:
    return {
        "enabled": settings.slack_enabled,
        "configured": bool(settings.slack_bot_token and settings.slack_signing_secret),
        "team_id": settings.slack_team_id or None,
    }


@router.post("/events")
async def slack_events(request: Request, background_tasks: BackgroundTasks) -> Response:
    """Slack Event Subscriptions — paste THIS URL in Slack (not /commands)."""
    _require_slack_enabled()
    body = await _verify_request(request)
    payload = json.loads(body)

    if payload.get("type") == "url_verification":
        challenge = payload.get("challenge", "")
        return Response(
            content=json.dumps({"challenge": challenge}),
            media_type="application/json",
            status_code=200,
        )

    background_tasks.add_task(_process_event_payload, payload)
    return Response(status_code=200)


@router.post("/commands")
async def slack_commands(request: Request, background_tasks: BackgroundTasks) -> Response:
    """Slash command /bob only — do NOT use this URL for Event Subscriptions."""
    _require_slack_enabled()
    body = await _verify_request(request)

    # Common mistake: Event Subscriptions URL pointed at /commands
    try:
        maybe_json = json.loads(body)
        if maybe_json.get("type") == "url_verification":
            return Response(
                content=json.dumps(
                    {
                        "error": "wrong_endpoint",
                        "message": (
                            "Event Subscriptions must use "
                            "/api/channels/slack/events — not /commands"
                        ),
                    }
                ),
                media_type="application/json",
                status_code=400,
            )
    except json.JSONDecodeError:
        pass

    form = dict(parse_qsl(body.decode(), keep_blank_values=True))

    background_tasks.add_task(_process_slash_command, form)
    return Response(
        content=json.dumps({"response_type": "ephemeral", "text": "On it…"}),
        media_type="application/json",
    )
