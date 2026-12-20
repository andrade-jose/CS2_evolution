import type { MapStatRow } from "../types/coach";

/** Diagrama tático esquemático 100% offline/SVG comparando zonas e desempenho CT vs TR. */
export function MapSchematic({ maps }: { maps?: MapStatRow[] | null }) {
  const safeMaps = Array.isArray(maps) ? maps : [];
  const ctAvg =
    safeMaps.length > 0
      ? safeMaps.reduce((acc, m) => acc + (Number.isFinite(m?.ctWinRate) ? m.ctWinRate : 0), 0) / safeMaps.length
      : 0.5;
  const trAvg =
    safeMaps.length > 0
      ? safeMaps.reduce((acc, m) => acc + (Number.isFinite(m?.tWinRate) ? m.tWinRate : 0), 0) / safeMaps.length
      : 0.5;

  const zoneCounts = new Map<string, number>();
  for (const m of safeMaps) {
    const zones = Array.isArray(m?.hotZones) ? m.hotZones : [];
    for (const z of zones) {
      zoneCounts.set(z, (zoneCounts.get(z) ?? 0) + 1);
    }
  }
  const hasA = Array.from(zoneCounts.keys()).some((z) =>
    z.toLowerCase().includes("a")
  );
  const hasMid = Array.from(zoneCounts.keys()).some((z) =>
    z.toLowerCase().includes("mid") || z.toLowerCase().includes("meio")
  );
  const hasB = Array.from(zoneCounts.keys()).some((z) =>
    z.toLowerCase().includes("b")
  );

  const ctPct = Math.round(ctAvg * 100);
  const trPct = Math.round(trAvg * 100);

  return (
    <div className="hud-panel rounded-lg p-4">
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
            Esquema tático agregado ({safeMaps.length} mapa(s))
          </h3>
          <p className="text-[11px] text-stone-400">
            Leitura comparativa entre lanes principais, pressão CT vs TR e zonas quentes detectadas.
          </p>
        </div>
        <div className="tabular-nums flex items-center gap-3 text-[11px] font-semibold">
          <span className="text-[#5ea8e6]">CT médio {ctPct}%</span>
          <span className="text-stone-600">|</span>
          <span className="text-[#e5a93c]">TR médio {trPct}%</span>
        </div>
      </div>

      <div className="overflow-x-auto rounded-md border border-stone-800/90 bg-[#121110]/85 p-2">
        <svg
          viewBox="0 0 640 210"
          className="h-auto w-full min-w-[460px]"
          role="img"
          aria-label="Diagrama esquemático de controle CT vs TR entre Site A, Mid e Site B"
        >
          {/* Rotas / corredores */}
          <path
            d="M110 105 C180 105, 190 46, 295 46 L395 46 C460 46, 480 95, 535 105"
            fill="none"
            stroke="rgba(168,146,114,0.28)"
            strokeWidth="12"
            strokeLinecap="round"
          />
          <path
            d="M110 105 L535 105"
            fill="none"
            stroke="rgba(168,146,114,0.28)"
            strokeWidth="10"
            strokeLinecap="round"
            strokeDasharray="6 6"
          />
          <path
            d="M110 105 C180 105, 190 164, 295 164 L395 164 C460 164, 480 115, 535 105"
            fill="none"
            stroke="rgba(168,146,114,0.28)"
            strokeWidth="12"
            strokeLinecap="round"
          />

          {/* Conectores verticais entre bombsites e Mid */}
          <path
            d="M345 64 L345 146"
            fill="none"
            stroke="rgba(168,146,114,0.2)"
            strokeWidth="6"
          />

          {/* Base TR (âmbar) */}
          <rect
            x="24"
            y="72"
            width="92"
            height="66"
            rx="8"
            fill="rgba(229,169,60,0.12)"
            stroke="rgba(229,169,60,0.65)"
            strokeWidth="1.5"
          />
          <text
            x="70"
            y="101"
            textAnchor="middle"
            fill="#f2c46d"
            fontSize="12"
            fontWeight="700"
          >
            BASE TR
          </text>
          <text
            x="70"
            y="120"
            textAnchor="middle"
            fill="#d6d3d1"
            fontSize="11"
            fontWeight="600"
          >
            {trPct}% V
          </text>

          {/* Base CT (azul-aço) */}
          <rect
            x="524"
            y="72"
            width="92"
            height="66"
            rx="8"
            fill="rgba(94,168,230,0.12)"
            stroke="rgba(94,168,230,0.65)"
            strokeWidth="1.5"
          />
          <text
            x="570"
            y="101"
            textAnchor="middle"
            fill="#7cc0f5"
            fontSize="12"
            fontWeight="700"
          >
            BASE CT
          </text>
          <text
            x="570"
            y="120"
            textAnchor="middle"
            fill="#d6d3d1"
            fontSize="11"
            fontWeight="600"
          >
            {ctPct}% V
          </text>

          {/* Site A */}
          <rect
            x="275"
            y="22"
            width="140"
            height="46"
            rx="8"
            fill={hasA ? "rgba(229,169,60,0.2)" : "rgba(25,23,21,0.95)"}
            stroke={hasA ? "#e5a93c" : "rgba(168,146,114,0.45)"}
            strokeWidth="1.6"
          />
          <text
            x="345"
            y="43"
            textAnchor="middle"
            fill="#edeae4"
            fontSize="12"
            fontWeight="700"
          >
            SITE A
          </text>
          <text
            x="345"
            y="59"
            textAnchor="middle"
            fill={hasA ? "#f2c46d" : "#a8a29e"}
            fontSize="10"
          >
            {hasA ? "Zona quente" : "Monitorada"}
          </text>

          {/* Mid */}
          <rect
            x="285"
            y="84"
            width="120"
            height="42"
            rx="8"
            fill={hasMid ? "rgba(229,169,60,0.2)" : "rgba(25,23,21,0.95)"}
            stroke={hasMid ? "#e5a93c" : "rgba(168,146,114,0.45)"}
            strokeWidth="1.6"
          />
          <text
            x="345"
            y="103"
            textAnchor="middle"
            fill="#edeae4"
            fontSize="11"
            fontWeight="700"
          >
            MID / CONTROLE
          </text>
          <text
            x="345"
            y="117"
            textAnchor="middle"
            fill={hasMid ? "#f2c46d" : "#a8a29e"}
            fontSize="10"
          >
            {hasMid ? "Zona quente" : "Rotação"}
          </text>

          {/* Site B */}
          <rect
            x="275"
            y="142"
            width="140"
            height="46"
            rx="8"
            fill={hasB ? "rgba(229,169,60,0.2)" : "rgba(25,23,21,0.95)"}
            stroke={hasB ? "#e5a93c" : "rgba(168,146,114,0.45)"}
            strokeWidth="1.6"
          />
          <text
            x="345"
            y="163"
            textAnchor="middle"
            fill="#edeae4"
            fontSize="12"
            fontWeight="700"
          >
            SITE B
          </text>
          <text
            x="345"
            y="179"
            textAnchor="middle"
            fill={hasB ? "#f2c46d" : "#a8a29e"}
            fontSize="10"
          >
            {hasB ? "Zona quente" : "Monitorada"}
          </text>
        </svg>
      </div>
    </div>
  );
}
