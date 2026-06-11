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


def _memory_access_from_steps(steps: list[dict[str, Any]] | None) -> dict[str, Any]:
    mcp_reads = 0
    mcp_writes = 0
    direct_reads = 0
    direct_writes = 0
    for step in steps or []:
        resp = step.get("response") or {}
        if not isinstance(resp, dict):
            continue
        transport = resp.get("transport")
        op = resp.get("operation")
        if transport == "mcp":
            if op == "write":
                mcp_writes += 1
            else:
                mcp_reads += 1
        elif transport == "direct":
            if op == "write":
                direct_writes += 1
            else:
                direct_reads += 1
    return {
        "mcp_reads": mcp_reads,
        "mcp_writes": mcp_writes,
        "direct_reads": direct_reads,
        "direct_writes": direct_writes,
        "used_mcp": (mcp_reads + mcp_writes) > 0,
        "used_direct": (direct_reads + direct_writes) > 0,
    }


def _append_memory_path(
    edges: list[dict[str, Any]],
    nodes: list[dict[str, Any]],
    *,
    from_node: str,
    access: dict[str, Any],
    intent: str,
) -> None:
    """Wire Brain → [MCP] → MongoDB and/or Brain → MongoDB direct."""
    if access.get("used_direct"):
        op = "write" if access.get("direct_writes") else "read"
        edges.append({"from": from_node, "to": "memory", "label": f"PyMongo {op}", "active": True})
    if access.get("used_mcp"):
        if not any(n["id"] == "mcp" for n in nodes):
            nodes.append({"id": "mcp", "label": "MongoDB MCP", "type": "mcp"})
        edges.append({"from": from_node, "to": "mcp", "label": "MCP tools", "active": True})
        label = "insert-many" if access.get("mcp_writes") else "find"
        edges.append({"from": "mcp", "to": "memory", "label": label, "active": True})
    if not access.get("used_mcp") and not access.get("used_direct"):
        edges.append(
            {
                "from": from_node,
                "to": "memory",
                "label": "read/write" if intent == "update" else "read",
                "active": True,
            }
        )


def build_routing_graph(
    *,
    user_name: str,
    channel: ChannelKind | str,
    tools_called: list[str],
    routed_to: str,
    intent: str,
    message_id: str | None = None,
    routing_steps: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Structured graph for dashboard realtime visualization."""
    channel_label = _CHANNEL_LABELS.get(str(channel), str(channel))
    access = _memory_access_from_steps(routing_steps)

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
        steps.append("BOB listed your open tasks (PyMongo direct)")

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

        nodes.append({"id": "memory", "label": "MongoDB Atlas", "type": "memory"})
        _append_memory_path(edges, nodes, from_node="brain", access=access, intent=intent)

        if access.get("used_mcp") and access.get("used_direct"):
            steps.append("Mixed: PyMongo direct + MongoDB MCP partner tools")
        elif access.get("used_mcp"):
            steps.append("MongoDB accessed via MCP server (find / insert-many)")
        elif access.get("used_direct"):
            steps.append("MongoDB accessed via PyMongo driver (direct)")
        else:
            steps.append("Company memory updated" if intent == "update" else "Company memory queried")
    elif access.get("used_direct") or "list_my_open_tasks" in tools_called:
        nodes.append({"id": "memory", "label": "MongoDB Atlas", "type": "memory"})
        edges.append({"from": "bob", "to": "memory", "label": "PyMongo read", "active": True})
        steps.append("MongoDB accessed via PyMongo driver (direct)")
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
        "memory_access": access,
    }
