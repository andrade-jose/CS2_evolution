import type { CoachOverview, SideFilter } from "../../types/coach";
import { BarGroupCard, CalloutCard } from "../CoachCards";
import { EconomyUtilityCard } from "../EconomyUtilityCard";
import { GrenadeSmokeIcon } from "../TacticalIcons";
import { ScopeBadge, sideLabel } from "./shared";

interface EconomySectionProps {
  overview: CoachOverview;
  selectedSide: SideFilter;
  selectedMap: string;
}

export function EconomySection({
  overview,
  selectedSide,
  selectedMap,
}: EconomySectionProps) {
  const safeMatches = Array.isArray(overview.matches) ? overview.matches : [];
  const safeEconomyHighlights = Array.isArray(overview.economyHighlights)
    ? overview.economyHighlights
    : [];

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <GrenadeSmokeIcon className="h-6 w-6 text-[#e5a93c]" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-stone-100">
              Economia & Granadas
            </h1>
            <p className="text-sm text-stone-400">
              Kit CT unificado com compras de equipe e aproveitamento de utilitárias.
            </p>
          </div>
        </div>
        <ScopeBadge
          matchesCount={safeMatches.length}
          side={selectedSide}
          mapName={selectedMap}
        />
      </div>

      <EconomyUtilityCard summary={overview.economyUtility} side={selectedSide} />

      <div className="space-y-3">
        {safeEconomyHighlights.map((c, i) => (
          <CalloutCard key={i} callout={c} />
        ))}
      </div>
      <div className="grid gap-3 md:grid-cols-2">
        <BarGroupCard title="Kit CT e alinhamento de compras" items={overview.economyBars} />
        <BarGroupCard title="Granadas guardadas ao cair" items={overview.utilityBars} />
      </div>

      <section className="hud-panel space-y-3 rounded-lg p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
            Flash & Utilitárias ({sideLabel(selectedSide)})
          </h2>
          <span className="text-[11px] text-stone-500">Impacto real e sobras na morte</span>
        </div>
        {!overview.flashSummary?.hasData ? (
          <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 p-3.5 text-xs text-stone-400">
            {overview.flashSummary?.summary ||
              "Sem métricas de flash neste recorte. Reimporte a demo para contabilizar inimigos/aliados cegos."}
          </div>
        ) : (
          <>
            <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  Inimigos cegos
                </div>
                <div className="tabular-nums mt-1 text-xl font-bold text-emerald-400">
                  {overview.flashSummary.enemiesFlashed}
                </div>
              </div>
              <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  Aliados cegos
                </div>
                <div
                  className={`tabular-nums mt-1 text-xl font-bold ${
                    overview.flashSummary.teamFlashed > overview.flashSummary.enemiesFlashed
                      ? "text-[#f2c46d]"
                      : "text-stone-100"
                  }`}
                >
                  {overview.flashSummary.teamFlashed}
                </div>
              </div>
              <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  Assistências de flash
                </div>
                <div className="tabular-nums mt-1 text-xl font-bold text-stone-100">
                  {overview.flashSummary.flashAssists}
                </div>
              </div>
              <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  Sobras na morte
                </div>
                <div className="tabular-nums mt-1 text-xl font-bold text-[#f2c46d]">
                  {overview.flashSummary.utilLostTotal}
                </div>
                <div className="tabular-nums text-[10px] text-stone-500">
                  em {overview.flashSummary.utilLostDeaths} morte(s)
                </div>
              </div>
            </div>
            <p className="text-xs text-stone-300">{overview.flashSummary.summary}</p>
          </>
        )}
      </section>
    </div>
  );
}
