import type { StreamEvent } from "./types";

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

// The backend streams Server-Sent Events over a POST request (EventSource can't send a
// POST body), so we read the raw response stream ourselves and split it on SSE's blank-line
// frame delimiter ("\n\n"), same wire format api.py writes with `_sse()`.
export async function streamPlan(
  query: string,
  threadId: string,
  onEvent: (event: StreamEvent) => void,
  signal?: AbortSignal
): Promise<void> {
  const response = await fetch(`${API_URL}/plan/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, thread_id: threadId }),
    signal,
  });

  if (!response.ok || !response.body) {
    throw new Error(`Backend request failed: ${response.status}`);
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split("\n\n");
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      const line = frame.trim();
      if (!line.startsWith("data:")) continue;
      const jsonStr = line.slice(5).trim();
      if (!jsonStr) continue;
      onEvent(JSON.parse(jsonStr) as StreamEvent);
    }
  }
}

export async function approvePlan(threadId: string, approve: boolean): Promise<{ status: string; final_message?: string }> {
  const response = await fetch(`${API_URL}/plan/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ thread_id: threadId, approve }),
  });

  if (!response.ok) {
    throw new Error(`Approval request failed: ${response.status}`);
  }

  return response.json();
}
