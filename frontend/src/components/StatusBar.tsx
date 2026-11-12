import type { Health } from "../types";

interface StatusBarProps {
  health: Health | null;
  healthError: string | null;
}

function Dot({ tone }: { tone: "ok" | "warn" | "bad" }) {
  const color =
    tone === "ok" ? "bg-teal shadow-[0_0_10px_rgba(79,209,197,0.7)]" : tone === "warn" ? "bg-amber" : "bg-rose";
  return <span className={`inline-block h-2 w-2 shrink-0 rounded-full ${color}`} aria-hidden="true" />;
}

export default function StatusBar({ health, healthError }: StatusBarProps) {
  let tone: "ok" | "warn" | "bad" = "bad";
  let label = "API offline";

  if (health) {
    if (health.provider.ok && health.index.ready) {
      tone = "ok";
      label = "Ready";
    } else if (health.provider.ok) {
      tone = "warn";
      label = "Knowledge base not built";
    } else {
      tone = "bad";
      label = health.provider_configured ? "Provider unreachable" : "No API key";
    }
  } else if (healthError) {
    label = "API offline";
  } else {
    tone = "warn";
    label = "Connecting";
  }

  const model = health?.model?.split("/").pop() ?? "—";

  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-fog">
      <span className="inline-flex items-center gap-1.5 rounded-full border border-line bg-ink-850 px-2.5 py-1">
        <Dot tone={tone} />
        <span className="text-mist">{label}</span>
      </span>
      <span className="hidden sm:inline" title={health?.model}>
        <span className="text-fog/70">model</span> <span className="font-mono text-mist">{model}</span>
      </span>
      {health?.index.ready ? (
        <span className="hidden md:inline">
          <span className="text-fog/70">index</span>{" "}
          <span className="font-mono text-mist">
            {health.index.docs} docs · {health.index.chunks} chunks
          </span>
        </span>
      ) : null}
      {health?.zdr ? (
        <span className="hidden rounded-full border border-teal/30 bg-teal/10 px-2 py-0.5 text-teal sm:inline">
          zero-retention
        </span>
      ) : null}
    </div>
  );
}
