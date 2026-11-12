import type { PublicConfig } from "../types";

export default function PrivacyFooter({ config }: { config: PublicConfig | null }) {
  return (
    <details className="group mt-2 text-[0.68rem] text-fog/70">
      <summary className="cursor-pointer list-none text-center transition-colors hover:text-fog">
        Privacy &amp; limits
      </summary>
      <div className="mt-2 space-y-1.5 rounded-lg border border-line-soft bg-ink-900/40 px-3 py-2 leading-relaxed">
        {config ? (
          <>
            <p>
              <span className="text-fog">Data.</span> {config.retention_notice}
            </p>
            <p>
              <span className="text-fog">Limits.</span> {config.disclaimer}
            </p>
          </>
        ) : (
          <p>Educational information only, not legal advice.</p>
        )}
        <p className="text-fog/50">
          Never share passwords, OTPs, or recovery codes. PrivacyPal cannot access your accounts.
        </p>
      </div>
    </details>
  );
}
