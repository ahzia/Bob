from __future__ import annotations

import hashlib
import hmac
import time

from fastapi import HTTPException


def verify_slack_signature(
    body: bytes,
    timestamp: str,
    signature: str,
    secret: str,
    *,
    max_age_seconds: int = 300,
) -> None:
    if not secret:
        raise HTTPException(503, "Slack signing secret not configured")
    if not timestamp or not signature:
        raise HTTPException(401, "Missing Slack signature headers")

    try:
        if abs(time.time() - int(timestamp)) > max_age_seconds:
            raise HTTPException(401, "Stale Slack request")
    except ValueError as exc:
        raise HTTPException(401, "Invalid Slack timestamp") from exc

    base = f"v0:{timestamp}:{body.decode('utf-8')}"
    expected = "v0=" + hmac.new(secret.encode(), base.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, signature):
        raise HTTPException(401, "Invalid Slack signature")
