import type { Source } from "../types";
import { ExternalIcon } from "./Icons";

const CATEGORY_LABEL: Record<string, string> = {
  laws: "Law",
  cyber: "Cyber safety",
  accounts: "Accounts",
  platforms: "Platform",
  "browser-web": "Web & browser",
  "ai-privacy": "AI privacy",
  "data-protection": "Data protection",
  incidents: "Incident response",
};

function SourceRow({ source }: { source: Source }) {
  const place = [source.section, source.page ? `p. ${source.page}` : null].filter(Boolean).join(" · ");
  return (
    <li className="group flex gap-2.5 rounded-lg border border-line-soft bg-ink-900/50 p-2.5">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-md bg-teal/12 font-mono text-[0.7rem] font-semibold text-teal">
        {source.n}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          {source.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="line-clamp-2 text-[0.82rem] font-medium leading-snug text-paper underline decoration-line underline-offset-2 hover:decoration-teal"
            >
              {source.title}
            </a>
          ) : (
            <span className="line-clamp-2 text-[0.82rem] font-medium leading-snug text-paper">
              {source.title}
            </span>
          )}
          {source.url ? (
            <ExternalIcon className="mt-0.5 h-3.5 w-3.5 shrink-0 text-fog/60 group-hover:text-teal" />
          ) : null}
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[0.7rem] text-fog">
          {source.publisher ? <span className="truncate">{source.publisher}</span> : null}
          {source.category ? (
            <span className="rounded border border-line px-1.5 py-px text-fog/80">
              {CATEGORY_LABEL[source.category] ?? source.category}
            </span>
          ) : null}
          {place ? <span className="font-mono text-fog/70">{place}</span> : null}
          {source.trust_level === "official" ? (
            <span className="text-teal/80">official</span>
          ) : null}
        </div>
      </div>
    </li>
  );
}

export default function SourcesList({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;
  return (
    <details className="group/src mt-3" open>
      <summary className="flex cursor-pointer list-none items-center gap-1.5 text-[0.72rem] font-medium uppercase tracking-wider text-fog transition-colors hover:text-mist">
        <span className="transition-transform group-open/src:rotate-90">›</span>
        Sources
        <span className="rounded-full border border-line px-1.5 py-px font-mono text-[0.65rem] font-normal normal-case tracking-normal">
          {sources.length}
        </span>
      </summary>
      <ul className="mt-2 grid gap-1.5 sm:grid-cols-2">
        {sources.map((source) => (
          <SourceRow key={`${source.n}-${source.id}`} source={source} />
        ))}
      </ul>
    </details>
  );
}
