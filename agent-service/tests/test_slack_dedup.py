from datetime import datetime, timedelta, timezone

from app.channels.slack.dedup import (
    SlackClaimDecision,
    build_dedup_context,
    evaluate_slack_claim,
    normalize_slack_text,
    should_allow_retry,
)


def test_normalize_slack_text_strips_mentions():
    assert normalize_slack_text("<@U123> Hello  world") == "hello world"


def test_same_message_same_fingerprint():
    a = build_dedup_context(
        team_id="T1",
        channel_id="D1",
        slack_user_id="U1",
        text="What's blocking login?",
        message_ts="1234.5678",
        event_id="Ev1",
    )
    b = build_dedup_context(
        team_id="T1",
        channel_id="D1",
        slack_user_id="U1",
        text="  what's blocking login? ",
        message_ts="1234.5678",
        event_id="Ev2",
    )
    assert a.content_fingerprint == b.content_fingerprint
    assert a.message_key == b.message_key


def test_skip_when_already_replied():
    now = datetime.now(timezone.utc)
    decision = evaluate_slack_claim(
        {"status": "ok", "message_key": "k1"},
        None,
        None,
        message_key="k1",
        now=now,
    )
    assert decision == SlackClaimDecision.SKIP_ALREADY_REPLIED


def test_skip_in_flight_while_processing():
    now = datetime.now(timezone.utc)
    decision = evaluate_slack_claim(
        {
            "status": "processing",
            "message_key": "k1",
            "claimed_at": now - timedelta(seconds=10),
        },
        None,
        None,
        message_key="k1",
        now=now,
    )
    assert decision == SlackClaimDecision.SKIP_IN_FLIGHT


def test_allow_retry_after_error():
    now = datetime.now(timezone.utc)
    existing = {"status": "error", "message_key": "k1"}
    assert should_allow_retry(existing, now=now) is True


def test_allow_retry_after_stale_processing():
    now = datetime.now(timezone.utc)
    existing = {
        "status": "processing",
        "claimed_at": now - timedelta(seconds=300),
    }
    assert should_allow_retry(existing, now=now, in_flight_seconds=180) is True


def test_skip_content_duplicate_for_recent_reply():
    now = datetime.now(timezone.utc)
    decision = evaluate_slack_claim(
        None,
        None,
        {
            "status": "ok",
            "message_key": "other-key",
            "processed_at": now - timedelta(seconds=30),
        },
        message_key="k-new",
        now=now,
    )
    assert decision == SlackClaimDecision.SKIP_CONTENT_DUPLICATE
