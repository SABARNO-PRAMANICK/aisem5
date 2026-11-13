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
    <div className="rounded-xl border border-base-700 bg-base-850 p-2 shadow-sm focus-within:border-amber-500/40 focus-within:ring-1 focus-within:ring-amber-500/20">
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
          className="max-h-[200px] flex-1 resize-none bg-transparent px-2 py-2.5 text-[0.95rem] leading-6 text-paper placeholder:text-fog/70 focus:outline-none"
        />
        {isStreaming ? (
          <button
            type="button"
            onClick={onStop}
            aria-label="Stop generating"
            className="mb-0.5 flex h-9 w-9 items-center justify-center rounded-lg border border-base-600 bg-base-800 text-mist transition-colors hover:border-error hover:text-error"
          >
            <StopIcon className="h-4 w-4" />
          </button>
        ) : (
          <button
            type="button"
            onClick={submit}
            disabled={!value.trim() || value.length > maxChars}
            aria-label="Send question"
            className="mb-0.5 flex h-9 w-9 items-center justify-center rounded-lg bg-amber-500 text-base-950 transition-all hover:bg-amber-400 disabled:cursor-not-allowed disabled:bg-base-700 disabled:text-fog"
          >
            <SendIcon className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="flex items-center justify-between px-2 pt-1 text-[0.68rem] text-fog">
        <span>Enter to send · Shift+Enter for a new line</span>
        {nearLimit ? (
          <span className={value.length > maxChars ? "text-error" : "text-warn"}>
            {value.length}/{maxChars}
          </span>
        ) : null}
      </div>
    </div>
  );
}
