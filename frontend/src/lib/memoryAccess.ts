import type { RoutingGraphData, RoutingStep } from "@/lib/api";

export type MemoryAccess = {
  mcp_reads: number;
  mcp_writes: number;
  direct_reads: number;
  direct_writes: number;
  used_mcp: boolean;
  used_direct: boolean;
};

export function memoryAccessFromSteps(steps: RoutingStep[]): MemoryAccess {
  let mcp_reads = 0;
  let mcp_writes = 0;
  let direct_reads = 0;
  let direct_writes = 0;

  for (const step of steps) {
    const resp = step.response as Record<string, unknown> | undefined;
    if (!resp || typeof resp !== "object") continue;
    const transport = resp.transport as string | undefined;
    const operation = resp.operation as string | undefined;
    if (transport === "mcp") {
      if (operation === "write") mcp_writes += 1;
      else mcp_reads += 1;
    } else if (transport === "direct") {
      if (operation === "write") direct_writes += 1;
      else direct_reads += 1;
    }
  }

  return {
    mcp_reads,
    mcp_writes,
    direct_reads,
    direct_writes,
    used_mcp: mcp_reads + mcp_writes > 0,
    used_direct: direct_reads + direct_writes > 0,
  };
}

export function transportLabel(access: MemoryAccess): string {
  if (access.used_mcp && access.used_direct) return "MCP + PyMongo direct";
  if (access.used_mcp) return "MongoDB MCP";
  if (access.used_direct) return "PyMongo direct";
  return "MongoDB";
}

export function graphMemoryAccess(graph?: RoutingGraphData | null): MemoryAccess | null {
  if (!graph?.memory_access) return null;
  const a = graph.memory_access;
  return {
    mcp_reads: a.mcp_reads ?? 0,
    mcp_writes: a.mcp_writes ?? 0,
    direct_reads: a.direct_reads ?? 0,
    direct_writes: a.direct_writes ?? 0,
    used_mcp: Boolean(a.used_mcp),
    used_direct: Boolean(a.used_direct),
  };
}
