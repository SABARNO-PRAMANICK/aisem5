import type { PublicConfig } from "../types";
import { SparkIcon } from "./Icons";

interface EmptyStateProps {
  config: PublicConfig | null;
  onPick: (question: string) => void;
  indexReady: boolean;
}

export default function EmptyState({ config, onPick, indexReady }: EmptyStateProps) {
  return (
    <div className="flex h-full flex-col justify-center py-8">
      <div className="mx-auto max-w-xl text-center">
        <div className="mx-auto mb-5 flex h-14 w-14 items-center justify-center rounded-2xl border border-amber-500/20 bg-amber-500/10 text-amber-400">
          <SparkIcon className="h-7 w-7" />
        </div>
        <h2 className="text-balance text-2xl font-semibold tracking-tight text-paper sm:text-[1.75rem]">
          Understand what your apps and data are really doing
        </h2>
        <p className="mx-auto mt-3 max-w-lg text-pretty text-[0.95rem] leading-7 text-fog">
          Evidence-backed answers about permissions, tracking, account security, phishing, AI
          privacy, and India&apos;s DPDP Act — with the official source for every claim.
        </p>
      </div>

      {config ? (
        <div className="mx-auto mt-8 w-full max-w-xl">
          <p className="mb-2.5 text-center text-xs font-medium uppercase tracking-wider text-fog">
            Try asking
          </p>
          <div className="flex flex-wrap justify-center gap-2">
            {config.suggested_questions.map((question) => (
              <button
                key={question}
                type="button"
                onClick={() => onPick(question)}
                disabled={!indexReady}
                className="group rounded-full border border-base-700 bg-base-850 px-4 py-2 text-left text-sm text-mist transition-colors hover:border-amber-500/40 hover:bg-base-800 disabled:cursor-not-allowed disabled:opacity-50"
              >
                <span className="flex items-center gap-1.5">
                  <span className="text-fog/60 transition-colors group-hover:text-amber-400">›</span>
                  {question}
                </span>
              </button>
            ))}
          </div>
        </div>
      ) : null}

      {!indexReady ? (
        <p className="mx-auto mt-6 max-w-md rounded-lg border border-warn/25 bg-warn-bg px-3.5 py-2.5 text-sm text-warn">
          The knowledge base is empty. Run <code className="font-mono text-xs">make fetch &amp;&amp; make ingest</code>{" "}
          to build it before asking questions.
        </p>
      ) : null}
    </div>
  );
}
