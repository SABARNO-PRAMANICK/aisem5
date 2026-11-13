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
    <li className="flex gap-3 py-1.5">
      <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-sm bg-amber-500/10 font-mono text-[0.7rem] font-semibold text-amber-400 ring-1 ring-amber-500/20">
        {source.n}
      </span>
      <div className="min-w-0 flex-1">
        <div className="flex items-start justify-between gap-2">
          {source.url ? (
            <a
              href={source.url}
              target="_blank"
              rel="noopener noreferrer"
              className="group flex items-start gap-1 text-[0.84rem] font-medium leading-snug text-mist hover:text-paper"
            >
              <span className="underline decoration-base-500 underline-offset-2 transition-colors group-hover:decoration-amber-500/60">
                {source.title}
              </span>
              <ExternalIcon className="mt-0.5 h-3 w-3 shrink-0 text-fog/60 transition-colors group-hover:text-amber-400" />
            </a>
          ) : (
            <span className="text-[0.84rem] font-medium leading-snug text-mist">{source.title}</span>
          )}
        </div>
        <div className="mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[0.7rem] text-fog">
          {source.publisher ? <span className="truncate">{source.publisher}</span> : null}
          {source.category ? (
            <span className="rounded border border-base-700 px-1.5 py-px text-fog/80">
              {CATEGORY_LABEL[source.category] ?? source.category}
            </span>
          ) : null}
          {place ? <span className="font-mono text-fog/70">{place}</span> : null}
          {source.trust_level === "official" ? (
            <span className="text-amber-400/90">official</span>
          ) : null}
        </div>
      </div>
    </li>
  );
}

export default function SourcesList({ sources }: { sources: Source[] }) {
  if (!sources.length) return null;
  return (
    <div className="mt-4 border-t border-base-750 pt-3">
      <h4 className="mb-2 flex items-center gap-2 text-[0.72rem] font-semibold uppercase tracking-wider text-fog">
        <span className="h-px w-4 bg-amber-500/40" />
        Sources
        <span className="rounded-sm border border-base-700 px-1 py-px font-mono text-[0.65rem] font-normal normal-case tracking-normal text-fog/70">
          {sources.length}
        </span>
      </h4>
      <ol className="list-none divide-y divide-base-750/60">
        {sources.map((source) => (
          <SourceRow key={`${source.n}-${source.id}`} source={source} />
        ))}
      </ol>
    </div>
  );
}
