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
    <div className="mx-auto flex h-dvh w-full max-w-3xl flex-col">
      <header className="flex shrink-0 items-center justify-between border-b border-base-750 px-5 py-3.5">
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-amber-500/10 text-amber-400 ring-1 ring-amber-500/25">
            <ShieldIcon className="h-[18px] w-[18px]" />
          </div>
          <div className="min-w-0">
            <h1 className="text-paper text-sm font-semibold tracking-tight">PrivacyPal</h1>
            <StatusBar health={health} healthError={healthError} />
          </div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void clear()}
            disabled={!messages.length}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-md border border-base-700 bg-base-850 px-3 py-1.5 text-xs text-mist transition-colors hover:border-base-600 hover:bg-base-800 disabled:cursor-not-allowed disabled:opacity-40"
            aria-label="Clear conversation"
          >
            <TrashIcon className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Clear</span>
          </button>
        </div>
      </header>

      <div className="shrink-0 border-b border-base-750/50 bg-base-900/40 px-5 py-2">
        <ScopeBanner config={config} />
      </div>

      <main className="min-h-0 flex-1 overflow-y-auto px-5 py-5" aria-label="Conversation">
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

      <footer className="shrink-0 border-t border-base-750 bg-base-900/60 px-5 pb-4 pt-3 backdrop-blur-sm">
        <Composer onSend={send} onStop={stop} isStreaming={isStreaming} maxChars={maxChars} />
        <PrivacyFooter config={config} />
      </footer>
    </div>
  );
}
