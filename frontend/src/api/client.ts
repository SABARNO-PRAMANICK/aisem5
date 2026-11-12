import type {
  ChatMeta,
  ChatResponse,
  Health,
  PublicConfig,
  Source,
  StreamEvent,
} from "../types";

const BASE = "/api";

export class ApiError extends Error {
  status: number;
  code?: string;

  constructor(message: string, status: number, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function parseError(response: Response): Promise<ApiError> {
  let message = `Request failed (${response.status})`;
  let code: string | undefined;
  try {
    const body = await response.json();
    const detail = body?.detail ?? body?.error?.message ?? body?.message;
    if (typeof detail === "string") message = detail;
    code = body?.code ?? body?.error?.code;
  } catch {
    /* keep generic message */
  }
  return new ApiError(message, response.status, code);
}

export async function getHealth(): Promise<Health> {
  const response = await fetch(`${BASE}/health`);
  if (!response.ok) throw await parseError(response);
  return response.json();
}

export async function getConfig(): Promise<PublicConfig> {
  const response = await fetch(`${BASE}/config`);
  if (!response.ok) throw await parseError(response);
  return response.json();
}

export async function getSources(): Promise<{
  documents: Array<Record<string, unknown>>;
  generated_at: string | null;
}> {
  const response = await fetch(`${BASE}/sources`);
  if (!response.ok) throw await parseError(response);
  return response.json();
}

export async function sendChat(
  sessionId: string | null,
  message: string,
): Promise<ChatResponse> {
  const response = await fetch(`${BASE}/chat`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ session_id: sessionId, message }),
  });
  if (!response.ok) throw await parseError(response);
  return response.json();
}

export async function clearSession(sessionId: string): Promise<void> {
  await fetch(`${BASE}/session/${sessionId}`, { method: "DELETE" });
}

export async function sendFeedback(payload: {
  session_id: string;
  message_id: string;
  rating: "up" | "down";
}): Promise<void> {
  await fetch(`${BASE}/feedback`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

interface StreamHandlers {
  onSession?: (sessionId: string) => void;
  onSources?: (sources: Source[]) => void;
  onToken?: (text: string) => void;
  onDone?: (meta: ChatMeta, messageId?: string) => void;
  onError?: (message: string, code?: string) => void;
}

/**
 * POST + ReadableStream SSE reader. EventSource cannot POST, so we parse the
 * newline-delimited `data: {json}` frames ourselves.
 */
export async function streamChat(
  sessionId: string | null,
  message: string,
  handlers: StreamHandlers,
  signal?: AbortSignal,
): Promise<void> {
  const response = await fetch(`${BASE}/chat/stream`, {
    method: "POST",
    headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
    body: JSON.stringify({ session_id: sessionId, message }),
    signal,
  });

  if (!response.ok) throw await parseError(response);
  if (!response.body) throw new ApiError("Streaming is not supported by this browser.", 0);

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  const dispatch = (frame: string) => {
    const dataLines = frame
      .split("\n")
      .filter((line) => line.startsWith("data:"))
      .map((line) => line.slice(5).trimStart());
    if (dataLines.length === 0) return;
    const raw = dataLines.join("\n");
    if (!raw || raw === "[DONE]") return;

    let event: StreamEvent;
    try {
      event = JSON.parse(raw) as StreamEvent;
    } catch {
      return;
    }

    switch (event.type) {
      case "session":
        handlers.onSession?.(event.session_id);
        break;
      case "sources":
        handlers.onSources?.(event.sources);
        break;
      case "token":
        handlers.onToken?.(event.text);
        break;
      case "done":
        handlers.onDone?.(event.meta, event.message_id);
        break;
      case "error":
        handlers.onError?.(event.message, event.code);
        break;
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const frame = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);
      dispatch(frame);
      boundary = buffer.indexOf("\n\n");
    }
  }

  if (buffer.trim()) dispatch(buffer);
}
