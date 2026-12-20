import { ArrowRight, ChevronDown, ChevronUp, ExternalLink } from "lucide-react";
import { useState } from "react";
import type {
  CoachBarItem,
  CoachCallout,
  CoachTone,
  TechnicalAudit,
} from "../types/coach";

const TONE_BADGE: Record<CoachTone, string> = {
  priority: "bg-red-500/15 text-red-300 border-red-500/35",
  attention: "bg-[#e5a93c]/15 text-[#f2c46d] border-[#e5a93c]/40",
  ok: "bg-emerald-500/15 text-emerald-300 border-emerald-500/35",
  neutral: "bg-[#c8a97e]/12 text-[#e6cfab] border-[#c8a97e]/35",
};

const TONE_BORDER: Record<CoachTone, string> = {
  priority: "border-l-red-500",
  attention: "border-l-[#e5a93c]",
  ok: "border-l-emerald-500",
  neutral: "border-l-[#c8a97e]",
};

const TONE_BAR: Record<CoachTone, string> = {
  priority: "bg-red-500",
  attention: "bg-[#e5a93c]",
  ok: "bg-emerald-500",
  neutral: "bg-[#c8a97e]",
};

function safeTone(tone: CoachTone | undefined): CoachTone {
  if (tone && tone in TONE_BADGE) return tone;
  return "neutral";
}

export function CalloutCard({
  callout,
  onOpenMatch,
}: {
  callout?: CoachCallout | null;
  onOpenMatch?: (sha: string, sid: string, ruleset: string) => void;
}) {
  if (!callout) return null;
  const tone = safeTone(callout.tone);
  const evidence = Array.isArray(callout.evidenceMoments)
    ? callout.evidenceMoments
    : [];

  return (
    <div
      className={`hud-panel rounded-lg border-l-[3px] p-4 ${TONE_BORDER[tone]}`}
    >
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-base font-bold tracking-tight text-stone-100">
          {callout.title || "Recomendação"}
        </h3>
        <span
          className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ${TONE_BADGE[tone]}`}
        >
          {callout.badge || "Coach"}
        </span>
      </div>

      <div className="grid gap-2 text-xs text-stone-300 md:grid-cols-2">
        <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-2.5">
          <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-500">
            Causa
          </div>
          <p>{callout.cause || "—"}</p>
        </div>
        <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-2.5">
          <div className="mb-0.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-500">
            Impacto no round
          </div>
          <p>{callout.impact || "—"}</p>
        </div>
      </div>

      <div className="mt-2.5 flex items-start gap-2 rounded-md border border-[#c8a97e]/35 bg-[#c8a97e]/10 p-2.5">
        <ArrowRight className="mt-0.5 h-4 w-4 shrink-0 text-[#c8a97e]" />
        <div className="text-xs">
          <span className="block text-[10px] font-semibold uppercase tracking-[0.12em] text-[#e6cfab]">
            Próxima ação prática
          </span>
          <span className="text-stone-100">{callout.nextAction || "—"}</span>
        </div>
      </div>

      {evidence.length > 0 && (
        <div className="mt-3 flex flex-wrap gap-1.5">
          {evidence.map((m, idx) => (
            <span
              key={`${m}-${idx}`}
              className="tabular-nums inline-flex items-center gap-1.5 rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] font-medium text-stone-200"
            >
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
            className="mt-3 inline-flex items-center gap-1.5 text-xs font-semibold text-[#e6cfab] transition-colors hover:text-[#f5e4c8]"
          >
            <ExternalLink className="h-3.5 w-3.5" />
            Abrir partida com essas ocorrências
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
  items?: CoachBarItem[] | null;
}) {
  const safeItems = Array.isArray(items) ? items : [];
  if (safeItems.length === 0) return null;
  return (
    <div className="hud-panel rounded-lg p-4">
      <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
        {title}
      </h3>
      <div className="space-y-3">
        {safeItems.map((item, idx) => {
          const label = item?.label ?? "";
          const lower = label.toLowerCase();
          const isCt = lower.includes("(ct)") || lower.includes("kit ct");
          const isTr = lower.includes("(t)") || lower.includes("(tr)");
          const barClass = isCt
            ? "bg-[#5ea8e6]"
            : isTr
              ? "bg-[#e5a93c]"
              : TONE_BAR[safeTone(item?.tone)];
          const ratio = Number.isFinite(item?.ratio) ? item.ratio : 0;
          return (
            <div key={`${label}-${idx}`}>
              <div className="mb-1 flex items-center justify-between text-xs">
                <span className="text-stone-300">{label}</span>
                <span className="tabular-nums font-semibold text-stone-100">
                  {item?.display ?? "—"}
                </span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-sm bg-stone-800/90">
                <div
                  className={`h-full rounded-sm transition-all ${barClass}`}
                  style={{ width: `${Math.max(0, Math.min(100, ratio * 100))}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}

export function TechnicalAuditDrawer({ audit }: { audit?: TechnicalAudit | null }) {
  const [open, setOpen] = useState(false);
  if (!audit) return null;
  const rawMoments = Array.isArray(audit.rawMoments) ? audit.rawMoments : [];
  return (
    <div className="mt-6 rounded-lg border border-stone-800/90 bg-[#151412]/90">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-4 py-2.5 text-[11px] font-medium text-stone-400 transition-colors hover:text-stone-200"
      >
        <span>Detalhes técnicos e auditoria (IC95%, L5, ticks brutos, JSON)</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="space-y-3 border-t border-stone-800/90 p-4 text-xs text-stone-400">
          <div className="flex flex-wrap gap-4 font-mono">
            <span>SteamID: {audit.focusSteamId || "—"}</span>
            {audit.rulesetVersion && <span>Ruleset: {audit.rulesetVersion}</span>}
            {audit.payloadKind && <span>Tipo: {audit.payloadKind}</span>}
            {audit.demoSha256 && <span>SHA: {audit.demoSha256.slice(0, 12)}…</span>}
          </div>
          {rawMoments.length > 0 && (
            <div>
              <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-500">
                Referências brutas (Round / frame)
              </div>
              <div className="flex flex-wrap gap-1.5 font-mono text-[11px]">
                {rawMoments.map((rm, idx) => (
                  <span
                    key={`${rm}-${idx}`}
                    className="rounded border border-stone-800 bg-[#121110] px-2 py-0.5 text-stone-300"
                  >
                    {rm}
                  </span>
                ))}
              </div>
            </div>
          )}
          {audit.rawJson && (
            <pre className="max-h-72 overflow-auto rounded-md border border-stone-800 bg-[#121110] p-3 font-mono text-[11px] text-stone-300">
              {audit.rawJson}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}
