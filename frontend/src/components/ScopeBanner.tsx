import type { PublicConfig } from "../types";
import { ShieldIcon } from "./Icons";

export default function ScopeBanner({ config }: { config: PublicConfig | null }) {
  if (!config) return null;
  return (
    <div className="flex items-start gap-2.5 rounded-xl border border-line-soft bg-ink-900/60 px-3.5 py-2.5 text-xs leading-relaxed text-fog">
      <ShieldIcon className="mt-0.5 h-4 w-4 shrink-0 text-teal/80" />
      <p>
        <span className="font-medium text-mist">Scope.</span> {config.scope}
      </p>
    </div>
  );
}
