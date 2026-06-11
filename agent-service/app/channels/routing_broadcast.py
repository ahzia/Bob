"""In-process broadcast for live routing trace updates (observability only)."""

from __future__ import annotations

import json
import queue
import threading
from typing import Any

_lock = threading.Lock()
_subscribers: list[queue.Queue[dict[str, Any]]] = []


def subscribe(maxsize: int = 64) -> queue.Queue[dict[str, Any]]:
    q: queue.Queue[dict[str, Any]] = queue.Queue(maxsize=maxsize)
    with _lock:
        _subscribers.append(q)
    return q


def unsubscribe(q: queue.Queue[dict[str, Any]]) -> None:
    with _lock:
        try:
            _subscribers.remove(q)
        except ValueError:
            pass


def notify_trace_update(trace: dict[str, Any]) -> None:
    """Called after each trace persist. Never raises."""
    with _lock:
        subs = list(_subscribers)
    for q in subs:
        try:
            q.put_nowait(trace)
        except queue.Full:
            pass


def trace_event_payload(trace: dict[str, Any]) -> str:
    return json.dumps(trace, default=str)
