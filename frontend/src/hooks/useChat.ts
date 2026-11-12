import { useCallback, useRef, useState } from "react";

import { clearSession, sendFeedback, streamChat } from "../api/client";
import type { ChatMessage } from "../types";

const uid = (): string =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2);

export function useChat() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const sessionRef = useRef<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const patch = useCallback((id: string, changes: Partial<ChatMessage>) => {
    setMessages((prev) => prev.map((m) => (m.id === id ? { ...m, ...changes } : m)));
  }, []);

  const send = useCallback(
    async (raw: string) => {
      const text = raw.trim();
      if (!text || isStreaming) return;

      setError(null);
      const assistantId = uid();
      setMessages((prev) => [
        ...prev,
        { id: uid(), role: "user", content: text },
        { id: assistantId, role: "assistant", content: "", pending: true },
      ]);
      setIsStreaming(true);

      const controller = new AbortController();
      abortRef.current = controller;

      try {
        await streamChat(
          sessionRef.current,
          text,
          {
            onSession: (id) => {
              sessionRef.current = id;
              setSessionId(id);
            },
            onSources: (sources) => patch(assistantId, { sources }),
            onToken: (token) =>
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId ? { ...m, content: m.content + token } : m,
                ),
              ),
            onDone: (meta, messageId) => patch(assistantId, { meta, serverId: messageId }),
            onError: (message) => patch(assistantId, { error: message, pending: false }),
          },
          controller.signal,
        );
      } catch (err) {
        if ((err as Error)?.name === "AbortError") {
          patch(assistantId, { pending: false });
        } else {
          const message =
            err instanceof Error ? err.message : "Could not reach the assistant.";
          setError(message);
          patch(assistantId, { error: message, pending: false });
        }
      } finally {
        setIsStreaming(false);
        abortRef.current = null;
        setMessages((prev) =>
          prev.map((m) => (m.id === assistantId && m.pending ? { ...m, pending: false } : m)),
        );
      }
    },
    [isStreaming, patch],
  );

  const stop = useCallback(() => {
    abortRef.current?.abort();
  }, []);

  const clear = useCallback(async () => {
    abortRef.current?.abort();
    const id = sessionRef.current;
    sessionRef.current = null;
    setSessionId(null);
    setMessages([]);
    setError(null);
    if (id) {
      try {
        await clearSession(id);
      } catch {
        /* local state is already cleared */
      }
    }
  }, []);

  const rate = useCallback(
    async (message: ChatMessage, rating: "up" | "down") => {
      if (!sessionRef.current || !message.serverId) return;
      try {
        await sendFeedback({
          session_id: sessionRef.current,
          message_id: message.serverId,
          rating,
        });
      } catch {
        /* feedback is best-effort */
      }
    },
    [],
  );

  return { messages, sessionId, isStreaming, error, send, stop, clear, rate };
}
