import { useState } from "react";

import type { ChatMessage } from "../types";
import { ThumbDownIcon, ThumbUpIcon } from "./Icons";
import Markdown from "./Markdown";
import SourcesList from "./SourcesList";

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1" aria-label="Assistant is typing">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-1.5 w-1.5 animate-pulse rounded-full bg-amber-400"
          style={{ animationDelay: `${i * 140}ms` }}
        />
      ))}
    </span>
  );
}

export default function MessageBubble({ message, onRate }: { message: ChatMessage; onRate: (message: ChatMessage, rating: "up" | "down") => void }) {
  const [rated, setRated] = useState<"up" | "down" | null>(null);

  const rate = (rating: "up" | "down") => {
    setRated(rating);
    onRate(message, rating);
  };

  const waiting = message.pending && !message.content && !message.error;

  if (message.role === "user") {
    return (
      <div className="animate-rise flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md border-r-2 border-amber-500/70 bg-base-800 px-4 py-2.5 text-[0.95rem] leading-6 text-paper shadow-sm">
          {message.content}
        </div>
      </div>
    );
  }

  return (
    <div className="animate-rise">
      <div className="rounded-lg border-l-2 border-amber-500/60 bg-base-850 p-4 shadow-sm">
        <div className="mb-3 flex items-center gap-2 text-xs text-fog">
          <span className="flex h-5 w-5 items-center justify-center rounded bg-amber-500/10 text-[0.65rem] font-semibold text-amber-400 ring-1 ring-amber-500/25">
            PP
          </span>
          <span className="font-medium text-mist">PrivacyPal</span>
          <span className="text-fog/60">·</span>
          <span className="text-fog/60">Evidence-based answer</span>
        </div>

        {waiting ? (
          <div className="flex items-center gap-2 text-sm text-fog">
            <TypingDots />
            <span>Looking through the knowledge base…</span>
          </div>
        ) : null}

        {message.content ? <Markdown>{message.content}</Markdown> : null}

        {message.pending && message.content ? (
          <div className="mt-2 flex items-center gap-2 text-xs text-fog">
            <TypingDots />
            <span>writing</span>
          </div>
        ) : null}

        {!message.pending && message.meta?.truncated ? (
          <div className="mt-4 rounded-lg border border-warn/25 bg-warn-bg px-3 py-2 text-xs text-warn">
            This answer hit the output length limit and was cut short. Ask a narrower
            question for a complete response.
          </div>
        ) : null}

        {message.error ? (
          <div className="mt-3 rounded-lg border border-error/25 bg-error-bg px-3 py-2 text-sm text-error">
            {message.error}
          </div>
        ) : null}

        {message.sources?.length ? <SourcesList sources={message.sources} /> : null}

        {!message.pending && !message.error ? (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-base-750 pt-3 text-[0.68rem] text-fog">
            <span className="font-mono">
              {message.meta
                ? `retrieval ${message.meta.retrieval_ms}ms · answer ${(message.meta.llm_ms / 1000).toFixed(1)}s`
                : ""}
              {message.meta?.abstained ? " · insufficient evidence" : ""}
            </span>
            {message.serverId ? (
              <span className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => rate("up")}
                  aria-label="Helpful answer"
                  className={`rounded p-1 transition-colors hover:bg-base-800 hover:text-amber-400 ${
                    rated === "up" ? "text-amber-400" : ""
                  }`}
                >
                  <ThumbUpIcon className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => rate("down")}
                  aria-label="Unhelpful answer"
                  className={`rounded p-1 transition-colors hover:bg-base-800 hover:text-error ${
                    rated === "down" ? "text-error" : ""
                  }`}
                >
                  <ThumbDownIcon className="h-3.5 w-3.5" />
                </button>
              </span>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}
