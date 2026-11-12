import type { PublicConfig } from "../types";
import { SparkIcon } from "./Icons";

interface EmptyStateProps {
  config: PublicConfig | null;
  onPick: (question: string) => void;
  indexReady: boolean;
}

export default function EmptyState({ config, onPick, indexReady }: EmptyStateProps) {
  return (
    <div className="mx-auto max-w-2xl py-10 text-center">
      <div className="mx-auto mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-teal/25 bg-teal/10 text-teal">
        <SparkIcon className="h-6 w-6" />
      </div>
      <h1 className="text-balance text-2xl font-semibold leading-tight text-paper sm:text-[1.7rem]">
        Understand what your apps and data are really doing
      </h1>
      <p className="mx-auto mt-2 max-w-xl text-pretty text-sm leading-6 text-fog">
        Evidence-backed answers about permissions, tracking, account security, phishing, AI
        privacy, and India&apos;s DPDP Act — with the official source for every claim.
      </p>

      {config ? (
        <div className="mt-7 grid gap-2 text-left sm:grid-cols-2">
          {config.suggested_questions.map((question) => (
            <button
              key={question}
              type="button"
              onClick={() => onPick(question)}
              disabled={!indexReady}
              className="group rounded-xl border border-line bg-ink-900/60 px-3.5 py-3 text-left text-[0.84rem] leading-5 text-mist transition-colors hover:border-teal/35 hover:bg-ink-850 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span className="flex items-start gap-2">
                <span className="mt-0.5 text-teal/60 transition-colors group-hover:text-teal">›</span>
                {question}
              </span>
            </button>
          ))}
        </div>
      ) : null}

      {!indexReady ? (
        <p className="mt-6 rounded-xl border border-amber/25 bg-amber/8 px-3 py-2 text-xs text-amber">
          The knowledge base is empty. Run <code className="font-mono">make fetch &amp;&amp; make ingest</code>{" "}
          to build it before asking questions.
        </p>
      ) : null}
    </div>
  );
}
