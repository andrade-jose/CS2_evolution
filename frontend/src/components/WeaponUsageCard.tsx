import { ChevronDown, ChevronUp, Map as MapIcon } from "lucide-react";
import { useState } from "react";
import type {
  BestMapWeapon,
  SideFilter,
  WeaponClassRow,
  WeaponDetailRow,
  WeaponUsageReport,
} from "../types/coach";
import { RifleIcon } from "./TacticalIcons";

interface WeaponUsageCardProps {
  stats?: WeaponUsageReport;
  side: SideFilter;
  isAllMaps?: boolean;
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

export function WeaponUsageCard({ stats, side, isAllMaps = false }: WeaponUsageCardProps) {
  const [showPerWeapon, setShowPerWeapon] = useState(true);
  const hasData = Boolean(stats?.hasData);
  const categories: WeaponClassRow[] = Array.isArray(stats?.categories)
    ? stats!.categories
    : [];
  const bestByMap: BestMapWeapon[] = Array.isArray(stats?.bestByMap)
    ? stats!.bestByMap
    : [];
  const hasAnyWeaponDetail = categories.some(
    (c) => Array.isArray(c.weapons) && c.weapons.length > 0
  );

  return (
    <div className="space-y-4">
      <section className="hud-panel space-y-3.5 rounded-lg p-4">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            <RifleIcon className="h-4 w-8 text-[#c8a97e]" />
            <div>
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                Uso por Tipo de Arma
              </h2>
              <p className="mt-0.5 text-[11px] text-stone-400">
                Abates, dano, HS%, precisão e aberturas por classe e arma específica ({sideLabel(side)}).
              </p>
            </div>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            {hasData && hasAnyWeaponDetail && (
              <button
                type="button"
                onClick={() => setShowPerWeapon((v) => !v)}
                className="inline-flex items-center gap-1 rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] font-medium text-stone-300 transition-colors hover:border-[#c8a97e] hover:text-[#e6cfab]"
              >
                {showPerWeapon ? (
                  <ChevronUp className="h-3.5 w-3.5" />
                ) : (
                  <ChevronDown className="h-3.5 w-3.5" />
                )}
                {showPerWeapon ? "Ocultar armas" : "Detalhar armas"}
              </button>
            )}
            {hasData && (
              <div className="tabular-nums rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] text-stone-300">
                {stats?.totalKills ?? 0} abate(s) · {stats?.totalDamage ?? 0} dano
              </div>
            )}
          </div>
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
                    <th className="py-2 pr-3">Categoria / Arma</th>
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
                    const weapons: WeaponDetailRow[] = Array.isArray(row.weapons)
                      ? row.weapons
                      : [];
                    return (
                      <ClassRowsGroup
                        key={row.key}
                        row={row}
                        share={share}
                        kd={kd}
                        hs={hs}
                        acc={acc}
                        kdClass={kdClass}
                        weapons={weapons}
                        showPerWeapon={showPerWeapon}
                      />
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

      {isAllMaps && bestByMap.length > 0 && (
        <section className="hud-panel space-y-3 rounded-lg p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <MapIcon className="h-4 w-4 text-[#e5a93c]" />
              <div>
                <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                  Melhor Arma por Mapa
                </h2>
                <p className="mt-0.5 text-[11px] text-stone-400">
                  Destaque por eficiência (K/D e abates) no recorte {sideLabel(side)} sem precisar trocar o filtro de mapa.
                </p>
              </div>
            </div>
            <span className="rounded border border-stone-700/80 bg-[#121110] px-2 py-0.5 text-[10px] text-stone-400">
              {bestByMap.length} mapa(s)
            </span>
          </div>

          <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
            {bestByMap.map((entry) => {
              const kd = Number.isFinite(entry.kd) ? entry.kd : 0;
              const hs = Number.isFinite(entry.headshotPct) ? entry.headshotPct : 0;
              const kdTone = entry.lowSample
                ? "text-[#f2c46d]"
                : kd >= 1.25
                  ? "text-emerald-400"
                  : kd < 0.85
                    ? "text-[#f2c46d]"
                    : "text-stone-100";
              return (
                <div
                  key={entry.mapName}
                  className="rounded-md border border-stone-800/90 bg-[#121110]/85 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-[#e6cfab]">
                      {entry.mapName}
                    </span>
                    <span className="tabular-nums text-[10px] text-stone-500">
                      {entry.matchesCount} jogo(s)
                    </span>
                  </div>
                  <div className="mt-1.5 flex items-baseline justify-between gap-2">
                    <div className="min-w-0">
                      <div className="truncate text-sm font-bold text-stone-100">
                        {entry.weaponName}
                      </div>
                      <div className="text-[10px] text-stone-400">{entry.category}</div>
                    </div>
                    <div className={`tabular-nums text-lg font-bold ${kdTone}`}>
                      {kd.toFixed(2)}
                      <span className="ml-1 text-[10px] font-normal text-stone-500">K/D</span>
                    </div>
                  </div>
                  <div className="tabular-nums mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-stone-800/80 pt-2 text-[10px] text-stone-400">
                    <span>
                      {entry.kills}K / {entry.deaths}D
                    </span>
                    <span>HS {entry.kills > 0 ? `${hs.toFixed(0)}%` : "—"}</span>
                    <span>{entry.damage} dano</span>
                  </div>
                  {entry.lowSample && (
                    <div className="mt-1.5 inline-flex rounded border border-[#e5a93c]/35 bg-[#e5a93c]/10 px-1.5 py-0.5 text-[10px] text-[#f2c46d]">
                      {entry.note || "Amostra baixa"}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}

interface ClassRowsGroupProps {
  row: WeaponClassRow;
  share: number;
  kd: number;
  hs: number;
  acc: number;
  kdClass: string;
  weapons: WeaponDetailRow[];
  showPerWeapon: boolean;
}

function ClassRowsGroup({
  row,
  share,
  kd,
  hs,
  acc,
  kdClass,
  weapons,
  showPerWeapon,
}: ClassRowsGroupProps) {
  return (
    <>
      <tr>
        <td className="py-2.5 pr-3 font-semibold text-stone-100">{row.label}</td>
        <td className="min-w-[140px] py-2.5 pr-3">
          <div className="mb-1 flex justify-between text-[10px] text-stone-300">
            <span>{row.damage}</span>
            <span className="text-stone-400">{share.toFixed(0)}%</span>
          </div>
          <div className="h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
            <div className={`h-full ${barColor(row.key)}`} style={{ width: `${share}%` }} />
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
        <td className="py-2.5 text-right text-stone-400">{row.roundsUsed}</td>
      </tr>
      {showPerWeapon &&
        weapons.map((w) => {
          const wKd = Number.isFinite(w.kd) ? w.kd : 0;
          const wHs = Number.isFinite(w.headshotPct) ? w.headshotPct : 0;
          const wAcc = Number.isFinite(w.accuracyPct) ? w.accuracyPct : 0;
          const wShare =
            row.damage > 0 && Number.isFinite(w.damage)
              ? Math.max(0, Math.min(100, (w.damage / row.damage) * 100))
              : 0;
          return (
            <tr key={`${row.key}-${w.name}`} className="bg-[#121110]/55 text-[11px]">
              <td className="py-1.5 pl-4 pr-3 text-stone-300">
                <span className="mr-1.5 text-stone-600">└</span>
                {w.name}
              </td>
              <td className="py-1.5 pr-3 text-stone-400">
                <div className="flex items-center gap-2">
                  <span>{w.damage}</span>
                  <div className="h-1 flex-1 overflow-hidden rounded-sm bg-stone-800/80">
                    <div
                      className={`h-full opacity-70 ${barColor(row.key)}`}
                      style={{ width: `${wShare}%` }}
                    />
                  </div>
                </div>
              </td>
              <td className="py-1.5 pr-3 text-right text-stone-400">
                {w.kills} / {w.deaths}
              </td>
              <td className="py-1.5 pr-3 text-right text-stone-300">{wKd.toFixed(2)}</td>
              <td className="py-1.5 pr-3 text-right text-stone-400">
                {w.kills > 0 ? `${wHs.toFixed(0)}%` : "—"}
              </td>
              <td className="py-1.5 pr-3 text-right text-stone-500">
                {w.shots > 0 ? `${wAcc.toFixed(0)}%` : "—"}
              </td>
              <td className="py-1.5 pr-3 text-right text-stone-400">
                {w.openingDiff > 0 ? `+${w.openingDiff}` : w.openingDiff}
              </td>
              <td className="py-1.5 text-right text-stone-500">{w.roundsUsed}</td>
            </tr>
          );
        })}
    </>
  );
}
