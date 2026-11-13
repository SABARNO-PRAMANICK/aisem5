import type { Health } from "../types";

interface StatusBarProps {
  health: Health | null;
  healthError: string | null;
}

function Dot({ tone }: { tone: "ok" | "warn" | "bad" }) {
  const color =
    tone === "ok" ? "bg-success shadow-[0_0_8px_rgba(122,192,154,0.55)]" : tone === "warn" ? "bg-warn" : "bg-error";
  return <span className={`inline-block h-1.5 w-1.5 shrink-0 rounded-full ${color}`} aria-hidden="true" />;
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

  return (
    <div className="flex items-center gap-1.5 text-[0.7rem] text-fog">
      <Dot tone={tone} />
      <span className="text-mist">{label}</span>
    </div>
  );
}
