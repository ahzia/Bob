import type { RoutingGraphData, RoutingTrace } from "@/lib/api";
import { memoryAccessFromSteps } from "@/lib/memoryAccess";

const CHANNEL_LABELS: Record<string, string> = {
  web_pod: "Web",
  slack_dm: "Slack",
  slack_mention: "Slack",
  slack_slash: "Slack /bob",
};

function appendMemoryPath(
  nodes: RoutingGraphData["nodes"],
  edges: RoutingGraphData["edges"],
  fromNode: string,
  access: ReturnType<typeof memoryAccessFromSteps>,
  activeNode: string
) {
  if (!nodes.some((n) => n.id === "memory")) {
    nodes.push({ id: "memory", label: "MongoDB Atlas", type: "memory" });
  }

  if (access.used_direct) {
    const op = access.direct_writes > 0 ? "write" : "read";
    edges.push({
      from: fromNode,
      to: "memory",
      label: `PyMongo ${op}`,
      active: activeNode === "memory",
    });
  }

  if (access.used_mcp) {
    if (!nodes.some((n) => n.id === "mcp")) {
      nodes.push({ id: "mcp", label: "MongoDB MCP", type: "mcp" });
    }
    edges.push({
      from: fromNode,
      to: "mcp",
      label: "MCP tools",
      active: activeNode === "mcp",
    });
    edges.push({
      from: "mcp",
      to: "memory",
      label: access.mcp_writes > 0 ? "insert-many" : "find",
      active: activeNode === "memory" || activeNode === "mcp",
    });
  }

  if (!access.used_mcp && !access.used_direct) {
    edges.push({
      from: fromNode,
      to: "memory",
      label: "read/write",
      active: activeNode === "memory",
    });
  }
}

/** Build a routing graph from incremental steps while the trace is still running. */
export function liveGraphFromTrace(trace: RoutingTrace): RoutingGraphData {
  if (trace.graph?.nodes?.length) return trace.graph;

  const channel = CHANNEL_LABELS[trace.channel] ?? trace.channel;
  const access = memoryAccessFromSteps(trace.steps);
  const nodes: RoutingGraphData["nodes"] = [
    { id: "user", label: trace.user_name.split(" ")[0], type: "user" },
    { id: "bob", label: "BOB", type: "personal_agent" },
  ];
  const edges: RoutingGraphData["edges"] = [
    { from: "user", to: "bob", label: channel, active: trace.active_node === "bob" },
  ];

  const usedBrain = trace.steps.some(
    (s) => s.node === "brain" || s.phase === "brain" || s.title.toLowerCase().includes("brain")
  );
  const usedMemory =
    access.used_mcp ||
    access.used_direct ||
    trace.steps.some((s) => s.node === "memory" || s.node === "mcp" || s.phase === "memory" || s.phase === "mcp");

  if (usedBrain) {
    nodes.push({ id: "brain", label: "Company Brain", type: "brain" });
    edges.push({
      from: "bob",
      to: "brain",
      label: "delegate",
      active: trace.active_node === "brain",
    });
  }

  if (usedMemory) {
    appendMemoryPath(nodes, edges, usedBrain ? "brain" : "bob", access, trace.active_node);
  }

  const hasOutbound = trace.steps.some((s) => s.phase === "outbound");
  if (hasOutbound || trace.status === "complete") {
    edges.push({ from: "bob", to: "user", label: "reply", active: trace.active_node === "user" });
  }

  return { nodes, edges, channel: trace.channel, memory_access: access };
}
