import type { PublicConfig } from "../types";

export default function PrivacyFooter({ config }: { config: PublicConfig | null }) {
  return (
    <div className="mt-2.5 text-center text-[0.68rem] leading-relaxed text-fog/70">
      <p className="inline-flex flex-wrap items-center justify-center gap-x-2 gap-y-1">
        <span>PrivacyPal cannot access your accounts.</span>
        {config ? (
          <span className="text-fog/50">{config.retention_notice}</span>
        ) : (
          <span className="text-fog/50">Educational information only, not legal advice.</span>
        )}
      </p>
    </div>
  );
}
