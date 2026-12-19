import { ArrowRight, ChevronDown, ChevronUp, ExternalLink } from "lucide-react";
import { useState } from "react";
import type {
  CoachBarItem,
  CoachCallout,
  CoachTone,
  TechnicalAudit,
} from "../types/coach";
import { CrosshairTickIcon } from "./TacticalIcons";

const TONE_BADGE: Record<CoachTone, string> = {
  priority: "bg-red-500/15 text-red-300 border-red-500/35",
  attention: "bg-[#e5a93c]/15 text-[#f2c46d] border-[#e5a93c]/40",
  ok: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
  neutral: "bg-[#5ea8e6]/10 text-[#9bc9f0] border-[#5ea8e6]/30",
};

const TONE_BORDER: Record<CoachTone, string> = {
  priority: "border-l-red-500",
  attention: "border-l-[#e5a93c]",
  ok: "border-l-emerald-500",
  neutral: "border-l-[#5ea8e6]",
};

const TONE_BAR: Record<CoachTone, string> = {
  priority: "bg-red-500",
  attention: "bg-[#e5a93c]",
  ok: "bg-emerald-500",
  neutral: "bg-[#5ea8e6]",
};

export function CalloutCard({
  callout,
  onOpenMatch,
}: {
  callout: CoachCallout;
  onOpenMatch?: (sha: string, sid: string, ruleset: string) => void;
}) {
  return (
    <div
      className={`hud-panel rounded-lg border-l-[3px] p-4 ${TONE_BORDER[callout.tone]}`}
    >
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-bold tracking-tight text-slate-100">
          {callout.title}
        </h3>
        <span
          className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ${TONE_BADGE[callout.tone]}`}
        >
          {callout.badge}
        </span>
      </div>

      <div className="grid gap-2 text-xs text-slate-300 md:grid-cols-2">
        <div className="rounded-md border border-slate-800/80 bg-[#0d1117]/75 p-2.5">
          <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
            Causa
          </div>
          <p>{callout.cause}</p>
        </div>
        <div className="rounded-md border border-slate-800/80 bg-[#0d1117]/75 p-2.5">
          <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
            Impacto no round
          </div>
          <p>{callout.impact}</p>
        </div>
      </div>

      <div className="mt-2.5 flex items-start gap-2 rounded-md border border-[#5ea8e6]/30 bg-[#5ea8e6]/10 p-2.5">
        <ArrowRight className="mt-0.5 h-4 w-4 shrink-0 text-[#5ea8e6]" />
        <div className="text-xs">
          <span className="block text-[10px] font-semibold uppercase tracking-[0.12em] text-[#7cc0f5]">
            Próxima ação prática
          </span>
          <span className="text-slate-100">{callout.nextAction}</span>
        </div>
      </div>

      {callout.evidenceMoments && callout.evidenceMoments.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {callout.evidenceMoments.map((m) => (
            <span
              key={m}
              className="tabular-nums inline-flex items-center gap-1.5 rounded border border-slate-700/80 bg-[#0d1117] px-2.5 py-1 font-mono text-[11px] text-slate-200"
            >
              <CrosshairTickIcon className="h-3 w-3 text-[#e5a93c]" />
              {m}
            </span>
          ))}
        </div>
      )}

      {onOpenMatch &&
        callout.targetDemoSha &&
        callout.targetSteamId &&
        callout.targetRuleset && (
          <button
            type="button"
            onClick={() =>
              onOpenMatch(
                callout.targetDemoSha!,
                callout.targetSteamId!,
                callout.targetRuleset!
              )
            }
            className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#7cc0f5] transition-colors hover:text-[#a8d6fa]"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Abrir partida com esses lances
          </button>
        )}
    </div>
  );
}

export function BarGroupCard({
  title,
  items,
}: {
  title: string;
  items: CoachBarItem[];
}) {
  if (items.length === 0) return null;
  return (
    <div className="hud-panel rounded-lg p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
        {title}
      </h3>
      <div className="space-y-3">
        {items.map((item) => {
          const isCt = item.label.toLowerCase().includes("(ct)");
          const isTr = item.label.toLowerCase().includes("(t)");
          const barClass = isCt
            ? "bg-[#5ea8e6]"
            : isTr
              ? "bg-[#e5a93c]"
              : TONE_BAR[item.tone];
          return (
            <div key={item.label}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-slate-300">{item.label}</span>
                <span className="tabular-nums font-semibold text-slate-100">
                  {item.display}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-sm bg-slate-800/90">
                <div
                  className={`h-full rounded-sm transition-all ${barClass}`}
                  style={{ width: `${Math.max(0, Math.min(100, item.ratio * 100))}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function TechnicalAuditDrawer({ audit }: { audit: TechnicalAudit }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="mt-6 rounded-lg border border-slate-800/80 bg-[#0f141c]/80">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-2.5 text-[11px] font-medium text-slate-400 transition-colors hover:text-slate-200"
      >
        <span>Detalhes técnicos e auditoria (IC95%, L5, JSON bruto)</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="border-t border-slate-800/80 p-4 text-xs text-slate-400">
          <div className="mb-2 flex flex-wrap gap-4 font-mono">
            <span>SteamID: {audit.focusSteamId || "—"}</span>
            {audit.rulesetVersion && <span>Ruleset: {audit.rulesetVersion}</span>}
            {audit.payloadKind && <span>Tipo: {audit.payloadKind}</span>}
            {audit.demoSha256 && <span>SHA: {audit.demoSha256.slice(0, 12)}…</span>}
          </div>
          {audit.rawJson && (
            <pre className="max-h-72 overflow-auto rounded-md border border-slate-800 bg-[#0d1117] p-3 font-mono text-[11px] text-slate-300">
              {audit.rawJson}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
