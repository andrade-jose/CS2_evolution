import { Sparkles } from "lucide-react";
import type { MetricSignal, SideFilter } from "../types/coach";

interface PositiveSignalsCardProps {
  signals?: MetricSignal[];
  side: SideFilter;
}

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

function categoryLabel(cat?: string): string {
  switch ((cat ?? "").toLowerCase()) {
    case "abertura":
      return "Abertura";
    case "arma":
      return "Arma";
    case "trocas":
      return "Trocas";
    case "utilitarias":
      return "Utilitárias";
    case "flash":
      return "Flash";
    case "economia":
      return "Economia";
    case "fases":
      return "Fases";
    default:
      return "Destaque";
  }
}

export function PositiveSignalsCard({ signals, side }: PositiveSignalsCardProps) {
  const safeSignals = Array.isArray(signals) ? signals : [];

  return (
    <section className="hud-panel space-y-3 rounded-lg p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-emerald-400" />
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-200">
              Pontos Positivos ({sideLabel(side)})
            </h2>
            <p className="mt-0.5 text-[11px] text-stone-400">
              Hábitos consistentes comprovados com amostra mínima — sem elogios forçados.
            </p>
          </div>
        </div>
        {safeSignals.length > 0 && (
          <span className="tabular-nums rounded border border-emerald-500/35 bg-emerald-500/12 px-2 py-0.5 text-[10px] font-semibold text-emerald-300">
            {safeSignals.length} sinal(is)
          </span>
        )}
      </div>

      {safeSignals.length === 0 ? (
        <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 px-3.5 py-2.5 text-xs text-stone-400">
          Ainda não há amostra suficiente ou destaque acima do limiar conservador neste recorte.
        </div>
      ) : (
        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
          {safeSignals.map((sig) => (
            <div
              key={sig.id}
              className="rounded-md border border-emerald-500/25 bg-[#121110]/85 p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="rounded border border-emerald-500/35 bg-emerald-500/12 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] text-emerald-300">
                  {categoryLabel(sig.category)}
                </span>
                <span className="tabular-nums text-[10px] text-stone-500">
                  amostra {sig.sample} · mín. {sig.minSample}
                </span>
              </div>
              <div className="mt-2 flex items-baseline justify-between gap-2">
                <div className="text-xs font-bold text-stone-100">{sig.title}</div>
              </div>
              <div className="mt-1 flex items-baseline gap-2">
                <span className="tabular-nums text-lg font-bold text-emerald-400">
                  {sig.value}
                </span>
                <span className="text-[10px] uppercase tracking-[0.08em] text-stone-400">
                  {sig.metric}
                </span>
              </div>
              <p className="mt-1 text-[11px] text-stone-400">{sig.detail}</p>
            </div>
          ))}
        </div>
      )}
    </section>
  );
}
