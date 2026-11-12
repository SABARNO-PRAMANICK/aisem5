import { useState } from "react";

import type { ChatMessage } from "../types";
import { ThumbDownIcon, ThumbUpIcon } from "./Icons";
import Markdown from "./Markdown";
import SourcesList from "./SourcesList";

interface MessageBubbleProps {
  message: ChatMessage;
  onRate: (message: ChatMessage, rating: "up" | "down") => void;
}

function TypingDots() {
  return (
    <span className="inline-flex items-center gap-1" aria-label="Assistant is typing">
      {[0, 1, 2].map((i) => (
        <span
          key={i}
          className="h-1.5 w-1.5 animate-pulse rounded-full bg-teal/70"
          style={{ animationDelay: `${i * 140}ms` }}
        />
      ))}
    </span>
  );
}

export default function MessageBubble({ message, onRate }: MessageBubbleProps) {
  const [rated, setRated] = useState<"up" | "down" | null>(null);

  if (message.role === "user") {
    return (
      <div className="animate-rise flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap rounded-2xl rounded-br-md border border-line bg-ink-800 px-4 py-2.5 text-[0.92rem] leading-6 text-paper">
          {message.content}
        </div>
      </div>
    );
  }

  const waiting = message.pending && !message.content && !message.error;
  const meta = message.meta;

  const rate = (rating: "up" | "down") => {
    setRated(rating);
    onRate(message, rating);
  };

  return (
    <div className="animate-rise">
      <div className="mb-1.5 flex items-center gap-2 text-[0.68rem] font-medium uppercase tracking-[0.12em] text-fog">
        <span className="flex h-5 w-5 items-center justify-center rounded-md border border-teal/25 bg-teal/10 font-mono text-[0.62rem] text-teal">
          PP
        </span>
        PrivacyPal
      </div>

      <div className="rounded-2xl rounded-tl-md border border-line bg-ink-900/70 px-4 py-3">
        {waiting ? (
          <div className="flex items-center gap-2 text-sm text-fog">
            <TypingDots />
            <span>Looking through the knowledge base…</span>
          </div>
        ) : null}

        {message.content ? <Markdown>{message.content}</Markdown> : null}

        {message.pending && message.content ? (
          <div className="mt-2 flex items-center gap-2 text-xs text-fog/80">
            <TypingDots />
            <span>writing</span>
          </div>
        ) : null}

        {!message.pending && meta?.truncated ? (
          <div className="mt-3 rounded-lg border border-amber/30 bg-amber/10 px-3 py-2 text-xs text-amber">
            This answer hit the output length limit and was cut short. Ask a narrower
            question for a complete response.
          </div>
        ) : null}

        {message.error ? (
          <div className="mt-1 rounded-lg border border-rose/30 bg-rose/10 px-3 py-2 text-sm text-rose">
            {message.error}
          </div>
        ) : null}

        {message.sources?.length ? <SourcesList sources={message.sources} /> : null}

        {!message.pending && !message.error ? (
          <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-line-soft pt-2 text-[0.68rem] text-fog/70">
            <span className="font-mono">
              {meta
                ? `retrieval ${meta.retrieval_ms}ms · answer ${(meta.llm_ms / 1000).toFixed(1)}s`
                : ""}
              {meta?.abstained ? " · insufficient evidence" : ""}
            </span>
            {message.serverId ? (
              <span className="flex items-center gap-1">
                <button
                  type="button"
                  onClick={() => rate("up")}
                  aria-label="Helpful answer"
                  className={`rounded-md p-1 transition-colors hover:bg-ink-800 hover:text-teal ${
                    rated === "up" ? "text-teal" : ""
                  }`}
                >
                  <ThumbUpIcon className="h-3.5 w-3.5" />
                </button>
                <button
                  type="button"
                  onClick={() => rate("down")}
                  aria-label="Unhelpful answer"
                  className={`rounded-md p-1 transition-colors hover:bg-ink-800 hover:text-rose ${
                    rated === "down" ? "text-rose" : ""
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
