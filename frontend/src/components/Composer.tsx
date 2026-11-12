import { useEffect, useRef, useState } from "react";

import { SendIcon, StopIcon } from "./Icons";

interface ComposerProps {
  onSend: (text: string) => void;
  onStop: () => void;
  isStreaming: boolean;
  maxChars: number;
}

export default function Composer({ onSend, onStop, isStreaming, maxChars }: ComposerProps) {
  const [value, setValue] = useState("");
  const ref = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  const submit = () => {
    const text = value.trim();
    if (!text || isStreaming || text.length > maxChars) return;
    onSend(text);
    setValue("");
  };

  const nearLimit = value.length > maxChars * 0.8;

  return (
    <div className="rounded-2xl border border-line bg-ink-900/80 p-2 shadow-[0_10px_30px_-20px_rgba(0,0,0,0.9)] focus-within:border-teal/40">
      <div className="flex items-end gap-2">
        <textarea
          ref={ref}
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              submit();
            }
          }}
          rows={1}
          placeholder="Ask about app permissions, tracking, account security, or the DPDP Act…"
          aria-label="Your question"
          maxLength={maxChars + 200}
          className="max-h-[200px] flex-1 resize-none bg-transparent px-2 py-2 text-[0.92rem] leading-6 text-paper placeholder:text-fog/60 focus:outline-none"
        />
        {isStreaming ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Stop generating"
            className="mb-0.5 flex h-9 w-9 items-center justify-center rounded-xl border border-line bg-ink-800 text-mist transition-colors hover:border-rose/40 hover:text-rose"
          >
            <StopIcon className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={submit}
            disabled={!value.trim() || value.length > maxChars}
            aria-label="Send question"
            className="mb-0.5 flex h-9 w-9 items-center justify-center rounded-xl bg-teal text-ink-950 transition-all hover:bg-teal/90 disabled:cursor-not-allowed disabled:bg-ink-800 disabled:text-fog/40"
          >
            <SendIcon className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="flex items-center justify-between px-2 pt-1 text-[0.66rem] text-fog/60">
        <span>Enter to send · Shift+Enter for a new line</span>
        {nearLimit ? (
          <span className={value.length > maxChars ? "text-rose" : "text-amber"}>
            {value.length}/{maxChars}
          </span>
        ) : null}
      </div>
    </div>
  );
}
