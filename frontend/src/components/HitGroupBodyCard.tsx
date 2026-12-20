import type { HitGroupRegionStat, HitGroupStats, SideFilter } from "../types/coach";

interface HitGroupBodyCardProps {
  stats?: HitGroupStats;
  side: SideFilter;
}

const DEFAULT_REGIONS: HitGroupRegionStat[] = [
  { key: "head", label: "Cabeça", hits: 0, damage: 0, hitPct: 0, damagePct: 0 },
  { key: "chest", label: "Peito", hits: 0, damage: 0, hitPct: 0, damagePct: 0 },
  { key: "stomach", label: "Estômago", hits: 0, damage: 0, hitPct: 0, damagePct: 0 },
  { key: "arms", label: "Braços", hits: 0, damage: 0, hitPct: 0, damagePct: 0 },
  { key: "legs", label: "Pernas", hits: 0, damage: 0, hitPct: 0, damagePct: 0 },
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

function heatFill(pct: number, maxPct: number): string {
  if (pct <= 0 || maxPct <= 0) return "#22201d";
  const ratio = Math.max(0, Math.min(1, pct / maxPct));
  if (ratio >= 0.72) return "#e5a93c";
  if (ratio >= 0.45) return "#c88d3a";
  if (ratio >= 0.22) return "#8d6a3e";
  return "#4b3e2e";
}

function heatStroke(pct: number, maxPct: number): string {
  if (pct <= 0 || maxPct <= 0) return "#3d3933";
  const ratio = Math.max(0, Math.min(1, pct / maxPct));
  return ratio >= 0.45 ? "#f2c46d" : "#8d7657";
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

export function HitGroupBodyCard({ stats, side }: HitGroupBodyCardProps) {
  const hasData = Boolean(stats?.hasData);
  const regions =
    Array.isArray(stats?.regions) && stats!.regions.length > 0
      ? stats!.regions
      : DEFAULT_REGIONS;

  const byKey = Object.fromEntries(
    regions.map((r) => [r.key, r])
  ) as Record<string, HitGroupRegionStat>;

  const maxHitPct = regions.reduce(
    (acc, r) => (Number.isFinite(r.hitPct) && r.hitPct > acc ? r.hitPct : acc),
    0
  );

  const headPct = byKey.head?.hitPct ?? 0;
  const chestPct = byKey.chest?.hitPct ?? 0;
  const stomachPct = byKey.stomach?.hitPct ?? 0;
  const armsPct = byKey.arms?.hitPct ?? 0;
  const legsPct = byKey.legs?.hitPct ?? 0;

  return (
    <section className="hud-panel space-y-4 rounded-lg p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
            Posicionamento de Mira (Região do Corpo)
          </h2>
          <p className="mt-0.5 text-[11px] text-stone-400">
            Apenas disparos de armas de fogo (ignora HE, molotov, faca e queda) · Lado: {sideLabel(side)}
          </p>
        </div>
        {hasData && (
          <div className="tabular-nums rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] text-stone-300">
            {stats?.totalHits ?? 0} acertos · {stats?.totalDamage ?? 0} dano
          </div>
        )}
      </div>

      {!hasData ? (
        <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 p-4 text-xs text-stone-400">
          {stats?.insight ||
            "Sem mapa de dano por região neste recorte. Reimporte a demo para coletar os 5 hitgroups."}
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-[190px_1fr] md:items-center">
          <div className="flex flex-col items-center justify-center rounded-md border border-stone-800/90 bg-[#121110]/80 p-3">
            <svg
              viewBox="0 0 160 220"
              className="h-48 w-36"
              role="img"
              aria-label="Silhueta corporal com intensidade de acertos por região"
            >
              {/* Cabeça */}
              <circle
                cx="80"
                cy="30"
                r="17"
                fill={heatFill(headPct, maxHitPct)}
                stroke={heatStroke(headPct, maxHitPct)}
                strokeWidth="2"
              />
              {/* Pescoço discreto */}
              <rect x="74" y="47" width="12" height="7" rx="3" fill="#2c2925" />
              {/* Braços */}
              <rect
                x="26"
                y="57"
                width="22"
                height="72"
                rx="10"
                fill={heatFill(armsPct, maxHitPct)}
                stroke={heatStroke(armsPct, maxHitPct)}
                strokeWidth="2"
              />
              <rect
                x="112"
                y="57"
                width="22"
                height="72"
                rx="10"
                fill={heatFill(armsPct, maxHitPct)}
                stroke={heatStroke(armsPct, maxHitPct)}
                strokeWidth="2"
              />
              {/* Peito */}
              <rect
                x="52"
                y="54"
                width="56"
                height="44"
                rx="10"
                fill={heatFill(chestPct, maxHitPct)}
                stroke={heatStroke(chestPct, maxHitPct)}
                strokeWidth="2"
              />
              {/* Estômago */}
              <rect
                x="55"
                y="101"
                width="50"
                height="35"
                rx="8"
                fill={heatFill(stomachPct, maxHitPct)}
                stroke={heatStroke(stomachPct, maxHitPct)}
                strokeWidth="2"
              />
              {/* Pernas */}
              <rect
                x="55"
                y="140"
                width="22"
                height="68"
                rx="9"
                fill={heatFill(legsPct, maxHitPct)}
                stroke={heatStroke(legsPct, maxHitPct)}
                strokeWidth="2"
              />
              <rect
                x="83"
                y="140"
                width="22"
                height="68"
                rx="9"
                fill={heatFill(legsPct, maxHitPct)}
                stroke={heatStroke(legsPct, maxHitPct)}
                strokeWidth="2"
              />
            </svg>
            <div className="mt-1 flex items-center gap-1.5 text-[10px] text-stone-500">
              <span>Menor</span>
              <span className="h-2 w-3 rounded-sm bg-[#22201d] ring-1 ring-stone-700" />
              <span className="h-2 w-3 rounded-sm bg-[#4b3e2e]" />
              <span className="h-2 w-3 rounded-sm bg-[#8d6a3e]" />
              <span className="h-2 w-3 rounded-sm bg-[#c88d3a]" />
              <span className="h-2 w-3 rounded-sm bg-[#e5a93c]" />
              <span>Maior</span>
            </div>
          </div>

          <div className="space-y-2.5">
            {regions.map((r) => {
              const hitPct = Number.isFinite(r.hitPct) ? Math.max(0, Math.min(100, r.hitPct)) : 0;
              const dmgPct = Number.isFinite(r.damagePct) ? Math.max(0, Math.min(100, r.damagePct)) : 0;
              return (
                <div
                  key={r.key}
                  className="rounded-md border border-stone-800/80 bg-[#121110]/70 px-3 py-2"
                >
                  <div className="mb-1 flex flex-wrap items-center justify-between gap-2 text-xs">
                    <span className="font-semibold text-stone-200">{r.label}</span>
                    <div className="tabular-nums flex flex-wrap items-center gap-3 text-[11px]">
                      <span className="text-[#f2c46d]">
                        {hitPct.toFixed(1)}% acertos ({r.hits})
                      </span>
                      <span className="text-stone-400">
                        {dmgPct.toFixed(1)}% dano ({r.damage})
                      </span>
                    </div>
                  </div>
                  <div className="h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
                    <div
                      className="h-full transition-all duration-300"
                      style={{
                        width: `${hitPct}%`,
                        backgroundColor: heatFill(hitPct, maxHitPct),
                      }}
                    />
                  </div>
                </div>
              );
            })}

            {stats?.insight && (
              <div
                className={`rounded-md border px-3 py-2 text-xs ${insightClass(
                  stats.insightTone
                )}`}
              >
                {stats.insight}
              </div>
            )}
          </div>
        </div>
      )}
    </section>
  );
}
