from __future__ import annotations

import json
import logging
from urllib.parse import parse_qsl

from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response

from app.channels.service import handle_inbound
from app.channels.slack.adapter import parse_slack_event, parse_slash_command
from app.channels.slack.client import post_message, post_response_url
from app.channels.slack.dedup import SlackClaimDecision, build_dedup_context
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

    event = payload.get("event") or {}
    channel_id = inbound.metadata.get("channel_id", "")
    message_ts = str(event.get("ts") or inbound.thread_ref or inbound.external_id or "")

    dedup = build_dedup_context(
        team_id=team_id,
        channel_id=channel_id,
        slack_user_id=inbound.channel_user_ref,
        text=inbound.text,
        message_ts=message_ts,
        event_id=event_id,
    )

    try:
        decision = memory.claim_slack_inbound(
            event_id=dedup.event_id,
            message_key=dedup.message_key,
            content_fingerprint=dedup.content_fingerprint,
            inbound_text=dedup.inbound_text,
        )
    except Exception:
        logger.exception("Slack dedup claim failed for %s", dedup.message_key)
        raise

    if decision != SlackClaimDecision.CLAIMED.value:
        logger.info(
            "Skipping Slack delivery (%s) key=%s event_id=%s",
            decision,
            dedup.message_key,
            event_id,
        )
        return

    reply_posted = False
    try:
        outbound = handle_inbound(memory, get_reasoning(), inbound, emit=emit_activity)

        if inbound.delivery_target:
            slack_result = await post_message(
                inbound.delivery_target,
                outbound.text,
                thread_ts=inbound.thread_ref,
            )
            if not slack_result.get("ok"):
                raise RuntimeError(
                    f"Slack chat.postMessage failed: {slack_result.get('error', 'unknown')}"
                )
            reply_posted = True

        memory.mark_channel_event_processed(
            event_id or dedup.message_key,
            channel=inbound.channel,
            external_id=message_ts,
            message_key=dedup.message_key,
            status="ok",
            content_fingerprint=dedup.content_fingerprint,
            inbound_text=dedup.inbound_text,
            reply_text=outbound.text,
            reply_posted=True,
        )
    except Exception:
        logger.exception("Slack event processing failed for %s", dedup.message_key)
        memory.mark_channel_event_processed(
            event_id or dedup.message_key,
            channel=inbound.channel,
            external_id=message_ts,
            message_key=dedup.message_key,
            status="error",
            content_fingerprint=dedup.content_fingerprint,
            inbound_text=dedup.inbound_text,
            reply_posted=reply_posted,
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
    if not message_key:
        return

    decision = get_memory().claim_slack_inbound(
        event_id=trigger_id or None,
        message_key=message_key,
        content_fingerprint=message_key,
        inbound_text=inbound.text,
    )
    if decision != SlackClaimDecision.CLAIMED.value:
        logger.info("Skipping duplicate slash command: %s (%s)", message_key, decision)
        return

    reply_posted = False
    memory = get_memory()
    try:
        outbound = handle_inbound(memory, get_reasoning(), inbound, emit=emit_activity)

        response_url = inbound.metadata.get("response_url")
        if response_url:
            await post_response_url(response_url, outbound.text)
            reply_posted = True
        elif inbound.delivery_target:
            slack_result = await post_message(inbound.delivery_target, outbound.text)
            if not slack_result.get("ok"):
                raise RuntimeError(
                    f"Slack chat.postMessage failed: {slack_result.get('error', 'unknown')}"
                )
            reply_posted = True

        memory.mark_channel_event_processed(
            trigger_id or message_key,
            channel=inbound.channel,
            message_key=message_key,
            status="ok",
            inbound_text=inbound.text,
            reply_text=outbound.text,
            reply_posted=reply_posted,
        )
    except Exception:
        logger.exception("Slash command failed for %s", message_key)
        memory.mark_channel_event_processed(
            trigger_id or message_key,
            channel=inbound.channel,
            message_key=message_key,
            status="error",
            inbound_text=inbound.text,
            reply_posted=reply_posted,
        )
        raise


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
