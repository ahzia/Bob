from __future__ import annotations

import re
from typing import Any

from app.channels.types import ChannelKind, InboundMessage

_MENTION_RE = re.compile(r"<@[A-Z0-9]+>\s*")


def _clean_slack_text(text: str) -> str:
    return _MENTION_RE.sub("", text).strip()


def parse_message_im(event: dict[str, Any], team_id: str) -> InboundMessage | None:
    # Ignore bot/app messages (including our own replies echoed back)
    if event.get("bot_id") or event.get("app_id") or event.get("subtype"):
        return None
    if event.get("bot_profile"):
        return None
    text = (event.get("text") or "").strip()
    if not text:
        return None
    return InboundMessage(
        channel="slack_dm",
        channel_user_ref=event["user"],
        text=text,
        thread_ref=event.get("thread_ts") or event.get("ts"),
        external_id=event.get("client_msg_id") or event.get("ts"),
        delivery_target=event.get("channel"),
        metadata={"team_id": team_id, "channel_id": event.get("channel")},
    )


def parse_app_mention(event: dict[str, Any], team_id: str) -> InboundMessage | None:
    text = _clean_slack_text((event.get("text") or "").strip())
    if not text:
        return None
    return InboundMessage(
        channel="slack_mention",
        channel_user_ref=event["user"],
        text=text,
        thread_ref=event.get("thread_ts") or event.get("ts"),
        external_id=event.get("ts"),
        delivery_target=event.get("channel"),
        metadata={"team_id": team_id, "channel_id": event.get("channel")},
    )


def parse_slash_command(form: dict[str, str]) -> InboundMessage | None:
    text = (form.get("text") or "").strip()
    if not text:
        return None
    return InboundMessage(
        channel="slack_slash",
        channel_user_ref=form["user_id"],
        text=text,
        thread_ref=None,
        external_id=form.get("trigger_id"),
        delivery_target=form.get("channel_id"),
        metadata={
            "team_id": form.get("team_id", ""),
            "response_url": form.get("response_url", ""),
            "command": form.get("command", ""),
        },
    )


def parse_slack_event(payload: dict[str, Any]) -> tuple[ChannelKind, InboundMessage] | None:
    team_id = payload.get("team_id", "")
    event = payload.get("event") or {}
    event_type = event.get("type")

    if event_type == "message" and event.get("channel_type") == "im":
        inbound = parse_message_im(event, team_id)
        return ("slack_dm", inbound) if inbound else None

    if event_type == "app_mention":
        inbound = parse_app_mention(event, team_id)
        return ("slack_mention", inbound) if inbound else None

    return None
