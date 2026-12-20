import { Clock } from "lucide-react";
import type { RoundPhaseBucket, RoundPhaseSummary, SideFilter } from "../types/coach";

interface RoundPhasesCardProps {
  phases?: RoundPhaseSummary;
  side: SideFilter;
}

const DEFAULT_PHASES: RoundPhaseBucket[] = [
  { key: "early", label: "Início", timeSpan: "1:55–1:35", kills: 0, deaths: 0, diff: 0, tone: "neutral" },
  { key: "mid", label: "Meio", timeSpan: "1:35–0:50", kills: 0, deaths: 0, diff: 0, tone: "neutral" },
  { key: "late", label: "Fim", timeSpan: "0:50–0:00", kills: 0, deaths: 0, diff: 0, tone: "neutral" },
];

function sideLabel(side: SideFilter): string {
  switch (side) {
    case "ct":
      return "CT";
    case "tr":
      return "TR";
    default:
      return "Geral";
  }
}

export function RoundPhasesCard({ phases, side }: RoundPhasesCardProps) {
  const hasData = Boolean(phases?.hasData);
  const items =
    Array.isArray(phases?.phases) && phases!.phases.length > 0
      ? phases!.phases
      : DEFAULT_PHASES;

  return (
    <section className="hud-panel space-y-3 rounded-lg p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
          <Clock className="h-3.5 w-3.5 text-[#c8a97e]" />
          Fases do Round ({sideLabel(side)})
        </h2>
        <span className="text-[11px] text-stone-500">
          Abates e mortes por janela de tempo
        </span>
      </div>

      {!hasData ? (
        <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 p-3.5 text-xs text-stone-400">
          {phases?.summary ||
            "Sem registros de fase do round neste recorte. Reimporte a demo para analisar início, meio e fim."}
        </div>
      ) : (
        <>
          <div className="grid gap-3 md:grid-cols-3">
            {items.map((p) => {
              const total = p.kills + p.deaths;
              const killShare = total > 0 ? (p.kills / total) * 100 : 50;
              const diffColor =
                p.diff > 0
                  ? "text-emerald-400"
                  : p.diff < 0
                    ? "text-[#f2c46d]"
                    : "text-stone-300";
              return (
                <div
                  key={p.key}
                  className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <div>
                      <div className="text-xs font-bold text-stone-100">{p.label}</div>
                      <div className="tabular-nums text-[10px] text-stone-500">
                        {p.timeSpan}
                      </div>
                    </div>
                    <span className={`tabular-nums text-base font-bold ${diffColor}`}>
                      {p.diff >= 0 ? `+${p.diff}` : p.diff}
                    </span>
                  </div>
                  <div className="tabular-nums mt-2 flex items-center justify-between text-[11px] text-stone-400">
                    <span>{p.kills} abate(s)</span>
                    <span>{p.deaths} morte(s)</span>
                  </div>
                  <div className="mt-1.5 flex h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
                    <div
                      className="h-full bg-emerald-500/80"
                      style={{ width: `${total > 0 ? killShare : 0}%` }}
                    />
                    <div
                      className="h-full bg-[#e5a93c]/75"
                      style={{ width: `${total > 0 ? 100 - killShare : 0}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
          {phases?.summary && (
            <p className="text-xs text-stone-300">{phases.summary}</p>
          )}
        </>
      )}
    </section>
  );
}
