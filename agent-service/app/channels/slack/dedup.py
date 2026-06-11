"""Slack inbound deduplication — event id, message id, in-flight lock, content fingerprint."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

_MENTION_RE = re.compile(r"<@[A-Z0-9]+>")

# Slack may redeliver the same user message within this window.
CONTENT_DEDUP_SECONDS = 90
# Another worker is handling this message; treat as duplicate unless stale.
IN_FLIGHT_SECONDS = 180


class SlackClaimDecision(str, Enum):
    CLAIMED = "claimed"
    SKIP_ALREADY_REPLIED = "skip_already_replied"
    SKIP_IN_FLIGHT = "skip_in_flight"
    SKIP_CONTENT_DUPLICATE = "skip_content_duplicate"
    SKIP_EVENT_DUPLICATE = "skip_event_duplicate"


@dataclass(frozen=True)
class SlackDedupContext:
    event_id: str | None
    message_key: str
    content_fingerprint: str
    inbound_text: str


def normalize_slack_text(text: str) -> str:
    cleaned = _MENTION_RE.sub("", text or "")
    return " ".join(cleaned.lower().split())


def slack_message_key(
    *,
    team_id: str,
    channel_id: str,
    slack_user_id: str,
    message_ts: str,
) -> str:
    """Stable per Slack message — use event `ts`, not client_msg_id (can differ on redelivery)."""
    return f"{team_id}:{channel_id}:{slack_user_id}:{message_ts}"


def slack_content_fingerprint(
    *,
    team_id: str,
    channel_id: str,
    slack_user_id: str,
    text: str,
) -> str:
    normalized = normalize_slack_text(text)
    return f"{team_id}:{channel_id}:{slack_user_id}:{normalized}"


def build_dedup_context(
    *,
    team_id: str,
    channel_id: str,
    slack_user_id: str,
    text: str,
    message_ts: str,
    event_id: str | None,
) -> SlackDedupContext:
    message_key = slack_message_key(
        team_id=team_id,
        channel_id=channel_id,
        slack_user_id=slack_user_id,
        message_ts=message_ts,
    )
    fingerprint = slack_content_fingerprint(
        team_id=team_id,
        channel_id=channel_id,
        slack_user_id=slack_user_id,
        text=text,
    )
    return SlackDedupContext(
        event_id=event_id,
        message_key=message_key,
        content_fingerprint=fingerprint,
        inbound_text=text,
    )


def _ensure_utc(value: datetime | str | None) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, str):
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return _ensure_utc(parsed)
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _is_recent(ts: datetime | str | None, *, within_seconds: int, now: datetime) -> bool:
    parsed = _ensure_utc(ts)
    if parsed is None:
        return False
    return (now - parsed).total_seconds() < within_seconds


def evaluate_slack_claim(
    existing_by_message: dict[str, Any] | None,
    existing_by_event: dict[str, Any] | None,
    recent_content_match: dict[str, Any] | None,
    *,
    message_key: str,
    now: datetime,
    content_dedup_seconds: int = CONTENT_DEDUP_SECONDS,
    in_flight_seconds: int = IN_FLIGHT_SECONDS,
) -> SlackClaimDecision:
    """Pure decision logic for whether to process an inbound Slack message."""
    if existing_by_event and existing_by_event.get("status") == "ok":
        return SlackClaimDecision.SKIP_EVENT_DUPLICATE

    if existing_by_message and existing_by_message.get("status") == "ok":
        return SlackClaimDecision.SKIP_ALREADY_REPLIED

    if recent_content_match and recent_content_match.get("message_key") != message_key:
        return SlackClaimDecision.SKIP_CONTENT_DUPLICATE

    for doc in (existing_by_event, existing_by_message):
        if not doc or doc.get("status") != "processing":
            continue
        if _is_recent(
            doc.get("claimed_at") or doc.get("created_at"),
            within_seconds=in_flight_seconds,
            now=now,
        ):
            return SlackClaimDecision.SKIP_IN_FLIGHT

    return SlackClaimDecision.CLAIMED


def should_allow_retry(existing: dict[str, Any] | None, *, now: datetime, in_flight_seconds: int) -> bool:
    """True when a failed/stale delivery should be retried (not a concurrent duplicate)."""
    if not existing:
        return True
    status = existing.get("status")
    if status == "error":
        return True
    if status == "processing":
        return not _is_recent(
            existing.get("claimed_at") or existing.get("created_at"),
            within_seconds=in_flight_seconds,
            now=now,
        )
    return False


def content_dedup_cutoff(now: datetime, *, seconds: int = CONTENT_DEDUP_SECONDS) -> datetime:
    return now - timedelta(seconds=seconds)
