import type { SideFilter, WeaponClassRow, WeaponUsageReport } from "../types/coach";
import { RifleIcon } from "./TacticalIcons";

interface WeaponUsageCardProps {
  stats?: WeaponUsageReport;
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

function insightClass(tone?: string): string {
  switch (tone) {
    case "ok":
      return "border-emerald-500/35 bg-emerald-500/10 text-emerald-300";
    case "attention":
      return "border-[#e5a93c]/40 bg-[#e5a93c]/12 text-[#f2c46d]";
    default:
      return "border-stone-700/80 bg-[#121110] text-stone-300";
  }
}

function barColor(key: string): string {
  switch (key) {
    case "sniper":
      return "bg-[#5ea8e6]";
    case "rifle":
      return "bg-[#e5a93c]";
    case "smg":
      return "bg-[#c8a97e]";
    case "pistol":
      return "bg-emerald-400/85";
    case "shotgun":
      return "bg-orange-400/85";
    case "heavy":
      return "bg-rose-400/80";
    default:
      return "bg-stone-500";
  }
}

export function WeaponUsageCard({ stats, side }: WeaponUsageCardProps) {
  const hasData = Boolean(stats?.hasData);
  const categories: WeaponClassRow[] = Array.isArray(stats?.categories)
    ? stats!.categories
    : [];

  return (
    <section className="hud-panel space-y-3.5 rounded-lg p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="flex items-center gap-2">
          <RifleIcon className="h-4 w-8 text-[#c8a97e]" />
          <div>
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
              Uso por Tipo de Arma
            </h2>
            <p className="mt-0.5 text-[11px] text-stone-400">
              Abates, dano, HS%, precisão e aberturas por classe ({sideLabel(side)}).
            </p>
          </div>
        </div>
        {hasData && (
          <div className="tabular-nums rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] text-stone-300">
            {stats?.totalKills ?? 0} abate(s) · {stats?.totalDamage ?? 0} dano
          </div>
        )}
      </div>

      {!hasData || categories.length === 0 ? (
        <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 p-4 text-xs text-stone-400">
          {stats?.insight ||
            "Sem dados por tipo de arma neste recorte. Reimporte a demo para coletar Rifle, AWP/Sniper, SMG e Pistol."}
        </div>
      ) : (
        <>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-stone-800 text-[10px] uppercase tracking-[0.1em] text-stone-500">
                <tr>
                  <th className="py-2 pr-3">Categoria</th>
                  <th className="py-2 pr-3">Dano (%)</th>
                  <th className="py-2 pr-3 text-right">K / D</th>
                  <th className="py-2 pr-3 text-right">K/D</th>
                  <th className="py-2 pr-3 text-right">HS%</th>
                  <th className="py-2 pr-3 text-right">Prec.</th>
                  <th className="py-2 pr-3 text-right">FK–FD</th>
                  <th className="py-2 text-right">Rounds</th>
                </tr>
              </thead>
              <tbody className="tabular-nums divide-y divide-stone-800/70">
                {categories.map((row) => {
                  const share = Number.isFinite(row.damageSharePct)
                    ? Math.max(0, Math.min(100, row.damageSharePct))
                    : 0;
                  const kd = Number.isFinite(row.kd) ? row.kd : 0;
                  const hs = Number.isFinite(row.headshotPct) ? row.headshotPct : 0;
                  const acc = Number.isFinite(row.accuracyPct) ? row.accuracyPct : 0;
                  const kdClass =
                    row.deaths > 0 && kd < 0.8
                      ? "text-[#f2c46d]"
                      : kd >= 1.25
                        ? "text-emerald-400"
                        : "text-stone-100";
                  return (
                    <tr key={row.key}>
                      <td className="py-2.5 pr-3 font-semibold text-stone-100">
                        {row.label}
                      </td>
                      <td className="min-w-[140px] py-2.5 pr-3">
                        <div className="mb-1 flex justify-between text-[10px] text-stone-300">
                          <span>{row.damage}</span>
                          <span className="text-stone-400">{share.toFixed(0)}%</span>
                        </div>
                        <div className="h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
                          <div
                            className={`h-full ${barColor(row.key)}`}
                            style={{ width: `${share}%` }}
                          />
                        </div>
                      </td>
                      <td className="py-2.5 pr-3 text-right text-stone-300">
                        {row.kills} / {row.deaths}
                      </td>
                      <td className={`py-2.5 pr-3 text-right font-semibold ${kdClass}`}>
                        {kd.toFixed(2)}
                      </td>
                      <td className="py-2.5 pr-3 text-right text-stone-300">
                        {row.kills > 0 ? `${hs.toFixed(0)}%` : "—"}
                      </td>
                      <td className="py-2.5 pr-3 text-right text-stone-400">
                        {row.shots > 0 ? `${acc.toFixed(0)}%` : "—"}
                      </td>
                      <td
                        className={`py-2.5 pr-3 text-right font-medium ${
                          row.openingDiff > 0
                            ? "text-emerald-400"
                            : row.openingDiff < 0
                              ? "text-[#f2c46d]"
                              : "text-stone-400"
                        }`}
                      >
                        {row.openingDiff > 0 ? `+${row.openingDiff}` : row.openingDiff}
                      </td>
                      <td className="py-2.5 text-right text-stone-400">
                        {row.roundsUsed}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {stats?.insight && (
            <div className={`rounded-md border px-3 py-2 text-xs ${insightClass(stats.insightTone)}`}>
              {stats.insight}
            </div>
          )}
        </>
      )}
    </section>
  );
}
