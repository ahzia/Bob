"""Routing graph for dashboard / realtime UI — internal architecture, not shown to Slack users."""

from __future__ import annotations

from typing import Any

from app.channels.types import ChannelKind

_CHANNEL_LABELS: dict[str, str] = {
    "web_pod": "Web",
    "web_dashboard": "Web",
    "slack_dm": "Slack",
    "slack_mention": "Slack",
    "slack_slash": "Slack",
}


def _tool_label(tool: str) -> str:
    return {
        "recall_private_memory": "Recall private context",
        "share_work_update": "Log work update",
        "ask_company_brain": "Query company memory",
        "list_my_open_tasks": "List open tasks",
    }.get(tool, tool)


def build_routing_graph(
    *,
    user_name: str,
    channel: ChannelKind | str,
    tools_called: list[str],
    routed_to: str,
    intent: str,
    message_id: str | None = None,
) -> dict[str, Any]:
    """Structured graph for dashboard realtime visualization."""
    channel_label = _CHANNEL_LABELS.get(str(channel), str(channel))
    nodes = [
        {"id": "user", "label": user_name, "type": "user"},
        {"id": "bob", "label": "BOB", "type": "personal_agent"},
    ]
    edges: list[dict[str, Any]] = [
        {"from": "user", "to": "bob", "label": f"via {channel_label}", "active": True},
    ]
    steps = [f"{user_name} sent a message via {channel_label}"]

    if "recall_private_memory" in tools_called:
        steps.append("BOB checked your private context")
        edges.append({"from": "bob", "to": "bob", "label": "private memory", "active": True})

    if "list_my_open_tasks" in tools_called:
        steps.append("BOB listed your open tasks")

    used_brain = routed_to == "company_brain" or any(
        t in tools_called for t in ("share_work_update", "ask_company_brain")
    )

    if used_brain:
        nodes.append({"id": "brain", "label": "Company Brain", "type": "brain"})
        edges.append({"from": "bob", "to": "brain", "label": intent or "delegate", "active": True})
        if "share_work_update" in tools_called:
            steps.append("Company Brain extracted structured signals from the update")
        if "ask_company_brain" in tools_called:
            steps.append("Company Brain answered from company memory")

        nodes.append({"id": "memory", "label": "MongoDB", "type": "memory"})
        edges.append({"from": "brain", "to": "memory", "label": "read/write", "active": True})
        steps.append("Company memory updated" if intent == "update" else "Company memory queried")
    else:
        steps.append("BOB answered locally")

    for tool in tools_called:
        if tool not in ("recall_private_memory", "share_work_update", "ask_company_brain", "list_my_open_tasks"):
            steps.append(_tool_label(tool))

    steps.append("BOB replied to user")
    edges.append({"from": "bob", "to": "user", "label": "reply", "active": True})

    return {
        "message_id": message_id,
        "channel": channel,
        "intent": intent,
        "nodes": nodes,
        "edges": edges,
        "steps": steps,
        "tools_called": tools_called,
    }
