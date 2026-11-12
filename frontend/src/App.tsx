import { useCallback, useEffect, useRef, useState } from "react";

import { getConfig, getHealth } from "./api/client";
import Composer from "./components/Composer";
import EmptyState from "./components/EmptyState";
import { ShieldIcon, TrashIcon } from "./components/Icons";
import MessageBubble from "./components/MessageBubble";
import PrivacyFooter from "./components/PrivacyFooter";
import ScopeBanner from "./components/ScopeBanner";
import StatusBar from "./components/StatusBar";
import { useChat } from "./hooks/useChat";
import type { Health, PublicConfig } from "./types";

export default function App() {
  const [health, setHealth] = useState<Health | null>(null);
  const [healthError, setHealthError] = useState<string | null>(null);
  const [config, setConfig] = useState<PublicConfig | null>(null);

  const { messages, isStreaming, send, stop, clear, rate } = useChat();
  const endRef = useRef<HTMLDivElement>(null);

  const refreshHealth = useCallback(async () => {
    try {
      const next = await getHealth();
      setHealth(next);
      setHealthError(null);
    } catch {
      setHealthError("API offline");
    }
  }, []);

  useEffect(() => {
    void refreshHealth();
    getConfig()
      .then(setConfig)
      .catch(() => setConfig(null));
    const timer = window.setInterval(() => void refreshHealth(), 30_000);
    return () => window.clearInterval(timer);
  }, [refreshHealth]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ block: "end" });
  }, [messages]);

  const indexReady = health?.index.ready ?? false;
  const maxChars = config?.max_message_chars ?? 4000;

  return (
    <div className="mx-auto flex h-dvh w-full max-w-3xl flex-col px-4 sm:px-6">
      <header className="flex items-center justify-between gap-3 border-b border-line-soft py-3.5">
        <div className="flex min-w-0 items-center gap-2.5">
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-teal/25 bg-teal/10 text-teal">
            <ShieldIcon className="h-5 w-5" />
          </span>
          <div className="min-w-0">
            <div className="flex items-baseline gap-2">
              <h1 className="truncate text-[0.98rem] font-semibold tracking-tight text-paper">
                PrivacyPal
              </h1>
              <span className="hidden text-[0.66rem] uppercase tracking-[0.14em] text-fog/60 sm:inline">
                digital privacy assistant
              </span>
            </div>
            <StatusBar health={health} healthError={healthError} />
          </div>
        </div>
        <button
          type="button"
          onClick={() => void clear()}
          disabled={!messages.length}
          className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-line px-2.5 py-1.5 text-xs text-fog transition-colors hover:border-line hover:bg-ink-850 hover:text-mist disabled:cursor-not-allowed disabled:opacity-40"
          aria-label="Clear conversation"
        >
          <TrashIcon className="h-3.5 w-3.5" />
          <span className="hidden sm:inline">Clear</span>
        </button>
      </header>

      <div className="pt-3">
        <ScopeBanner config={config} />
      </div>

      <main className="min-h-0 flex-1 overflow-y-auto py-5" aria-label="Conversation">
        {messages.length === 0 ? (
          <EmptyState
            config={config}
            indexReady={indexReady}
            onPick={(question) => void send(question)}
          />
        ) : (
          <div className="space-y-6" role="log" aria-live="polite" aria-relevant="additions text">
            {messages.map((message) => (
              <MessageBubble key={message.id} message={message} onRate={rate} />
            ))}
            <div ref={endRef} />
          </div>
        )}
      </main>

      <footer className="border-t border-line-soft pb-3 pt-3">
        <Composer onSend={send} onStop={stop} isStreaming={isStreaming} maxChars={maxChars} />
        <PrivacyFooter config={config} />
      </footer>
    </div>
  );
}
