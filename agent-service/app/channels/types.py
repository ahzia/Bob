from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

ChannelKind = Literal[
    "web_dashboard",
    "web_pod",
    "slack_dm",
    "slack_mention",
    "slack_slash",
]


@dataclass
class InboundMessage:
    channel: ChannelKind
    channel_user_ref: str
    text: str
    thread_ref: str | None = None
    external_id: str | None = None
    delivery_target: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class OutboundMessage:
    text: str
    thread_ref: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResolvedUser:
    user_id: str
    name: str
    persona: str
