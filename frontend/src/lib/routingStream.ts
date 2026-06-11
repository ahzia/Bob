import type { RoutingTrace } from "@/lib/api";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8080";

export function connectRoutingStream(
  since: string,
  onTrace: (trace: RoutingTrace) => void,
  onError?: () => void
): () => void {
  const url = `${API_URL}/api/routing/stream?since=${encodeURIComponent(since)}`;
  const es = new EventSource(url);

  es.addEventListener("trace", (event) => {
    try {
      const trace = JSON.parse((event as MessageEvent).data) as RoutingTrace;
      onTrace(trace);
    } catch {
      /* ignore malformed observability payloads */
    }
  });

  es.onerror = () => {
    onError?.();
  };

  return () => es.close();
}
