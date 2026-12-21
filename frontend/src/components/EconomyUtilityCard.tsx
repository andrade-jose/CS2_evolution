import type { BuyTierRow, EconomyUtilitySummary, SideFilter } from "../types/coach";
import { DefuseKitIcon } from "./TacticalIcons";

interface EconomyUtilityCardProps {
  summary?: EconomyUtilitySummary;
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

export function EconomyUtilityCard({ summary, side }: EconomyUtilityCardProps) {
  const buyTiers: BuyTierRow[] = Array.isArray(summary?.buyTiers) ? summary!.buyTiers : [];
  const hasUtil = Boolean(summary?.hasUtilityData);
  const hasFlash = Boolean(summary?.hasFlashData);
  const hasKit = Boolean(summary?.hasKitData);

  const utilRatePct = Number.isFinite(summary?.utilLostDeathRate)
    ? (summary!.utilLostDeathRate * 100).toFixed(0)
    : "0";
  const flashPerRound = Number.isFinite(summary?.flashAssistsPerRound)
    ? summary!.flashAssistsPerRound.toFixed(2)
    : "0.00";
  const kitRatePct = Number.isFinite(summary?.ctKitRate)
    ? (summary!.ctKitRate * 100).toFixed(0)
    : "0";

  const utilTone =
    !hasUtil
      ? "text-stone-400"
      : summary!.utilLostDeathRate <= 0.25
        ? "text-emerald-400"
        : summary!.utilLostDeathRate >= 0.45
          ? "text-[#f2c46d]"
          : "text-stone-100";

  const kitTone =
    !hasKit || side === "tr"
      ? "text-stone-400"
      : summary!.ctKitRate >= 0.7 && summary!.zeroTeamKitRounds === 0
        ? "text-emerald-400"
        : summary!.ctKitRate < 0.5 || summary!.zeroTeamKitRounds > 0
          ? "text-[#f2c46d]"
          : "text-stone-100";

  return (
    <section className="hud-panel space-y-4 rounded-lg p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <DefuseKitIcon className="h-4 w-4 text-[#5ea8e6]" />
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-200">
              Resumo de Economia, Kits &amp; Granadas ({sideLabel(side)})
            </h2>
            <p className="mt-0.5 text-[11px] text-stone-400">
              Eficiência de uso antes de cair, impacto de flashes por round e desempenho por faixa de compra.
            </p>
          </div>
        </div>
      </div>

      <div className="grid gap-2.5 sm:grid-cols-3">
        <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-3">
          <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
            Morte com utilitária sobrando
          </div>
          <div className={`tabular-nums mt-1 text-xl font-bold ${utilTone}`}>
            {hasUtil ? `${utilRatePct}%` : "—"}
          </div>
          <div className="tabular-nums mt-0.5 text-[11px] text-stone-400">
            {hasUtil
              ? `${summary!.utilLostDeaths}/${summary!.utilEligibleDeaths} morte(s) · ${summary!.utilTotalLost} granada(s) perdida(s)`
              : "Sem dados de sobra na morte neste recorte"}
          </div>
        </div>

        <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-3">
          <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
            Flash assists / round
          </div>
          <div className="tabular-nums mt-1 text-xl font-bold text-stone-100">
            {hasFlash ? flashPerRound : "—"}
          </div>
          <div className="tabular-nums mt-0.5 text-[11px] text-stone-400">
            {hasFlash
              ? `${summary!.flashAssists} assist. · ${summary!.enemiesFlashed} inimigos · ${summary!.teamFlashed} aliados`
              : "Reimporte a demo para medir flashes"}
          </div>
        </div>

        <div className="rounded-md border border-stone-800/90 bg-[#121110]/80 p-3">
          <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
            Disciplina de Kit (CT)
          </div>
          <div className={`tabular-nums mt-1 text-xl font-bold ${kitTone}`}>
            {hasKit && side !== "tr" ? `${kitRatePct}%` : "—"}
          </div>
          <div className="tabular-nums mt-0.5 text-[11px] text-stone-400">
            {side === "tr"
              ? "Aplicável apenas ao lado CT"
              : hasKit
                ? `${summary!.ctKitRounds}/${summary!.ctBuyRounds} rounds comprados · ${summary!.zeroTeamKitRounds} sem kit no time`
                : "Sem rounds de compra CT neste recorte"}
          </div>
        </div>
      </div>

      <div className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-[11px] font-semibold uppercase tracking-[0.1em] text-stone-300">
            Desempenho por Tipo de Compra
          </h3>
          <span className="text-[10px] text-stone-500">
            Eco (&lt; $1.700) · Forçado · Compra Cheia
          </span>
        </div>

        {!summary?.hasBuyTierData || buyTiers.length === 0 ? (
          <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 px-3.5 py-2.5 text-xs text-stone-400">
            Sem dados de compra por faixa (eco/forçado/full) neste recorte. Reimporte a demo para ativar este comparativo.
          </div>
        ) : (
          <div className="overflow-x-auto rounded-md border border-stone-800/90 bg-[#121110]/75">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-stone-800 text-[10px] uppercase tracking-[0.1em] text-stone-500">
                <tr>
                  <th className="px-3 py-2">Faixa</th>
                  <th className="px-3 py-2 text-right">Rounds</th>
                  <th className="px-3 py-2 text-right">Vitórias</th>
                  <th className="px-3 py-2 text-right">K / D</th>
                  <th className="px-3 py-2 text-right">K/D</th>
                  <th className="px-3 py-2 text-right">ADR</th>
                </tr>
              </thead>
              <tbody className="tabular-nums divide-y divide-stone-800/70">
                {buyTiers.map((row) => {
                  const wr = Number.isFinite(row.winRate) ? row.winRate * 100 : 0;
                  const kd = Number.isFinite(row.kd) ? row.kd : 0;
                  const adr = Number.isFinite(row.adr) ? row.adr : 0;
                  return (
                    <tr key={row.key}>
                      <td className="px-3 py-2 font-semibold text-stone-100">
                        <span>{row.label}</span>
                        {row.lowSample && (
                          <span className="ml-2 rounded border border-[#e5a93c]/35 bg-[#e5a93c]/10 px-1.5 py-0.5 text-[9px] font-medium text-[#f2c46d]">
                            Amostra baixa
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2 text-right text-stone-300">
                        {row.roundsPlayed}
                      </td>
                      <td className="px-3 py-2 text-right text-stone-300">
                        {row.roundsPlayed > 0
                          ? `${row.roundsWon} (${wr.toFixed(0)}%)`
                          : "—"}
                      </td>
                      <td className="px-3 py-2 text-right text-stone-300">
                        {row.roundsPlayed > 0 ? `${row.kills} / ${row.deaths}` : "—"}
                      </td>
                      <td className="px-3 py-2 text-right font-semibold text-stone-100">
                        {row.roundsPlayed > 0 ? kd.toFixed(2) : "—"}
                      </td>
                      <td className="px-3 py-2 text-right text-stone-300">
                        {row.roundsPlayed > 0 ? adr.toFixed(0) : "—"}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </section>
  );
}
