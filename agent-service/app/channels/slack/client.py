from __future__ import annotations

import logging
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger(__name__)


async def post_message(
    channel: str,
    text: str,
    *,
    thread_ts: str | None = None,
) -> dict[str, Any]:
    if not settings.slack_bot_token:
        raise RuntimeError("SLACK_BOT_TOKEN not configured")

    payload: dict[str, Any] = {"channel": channel, "text": text, "mrkdwn": True}
    if thread_ts:
        payload["thread_ts"] = thread_ts

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(
            "https://slack.com/api/chat.postMessage",
            headers={"Authorization": f"Bearer {settings.slack_bot_token}"},
            json=payload,
        )
        data = response.json()
        if not data.get("ok"):
            logger.warning("Slack chat.postMessage failed: %s", data.get("error"))
        return data


async def post_response_url(response_url: str, text: str) -> dict[str, Any]:
    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.post(response_url, json={"text": text, "response_type": "in_channel"})
        return {"status_code": response.status_code}
