import {
  AlertTriangle,
  Crosshair,
  Flame,
  Loader2,
  Map as MapIcon,
  MapPin,
  RotateCcw,
  SlidersHorizontal,
  UserCheck,
} from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { getMapMovementPoints } from "../lib/bridge";
import type { RadarPoint, RadarValidationOverlay } from "../types/coach";

interface MovementHeatmapViewProps {
  defaultMap?: string;
  focusSteamId?: string;
}

interface RadarCalib {
  offsetX: number; // em % (-30..30)
  offsetY: number; // em % (-30..30)
  scaleX: number;  // multiplicador (0.6..2.0)
  scaleY: number;  // multiplicador (0.6..2.0)
}

interface MapMeta {
  label: string;
  width: number;
  height: number;
  maxWidthPx: number;
  isMultiFloor?: boolean;
  defaultCalib: RadarCalib;
  fallbackPaths: string[];
}

interface ProjectedPoint {
  pt: RadarPoint;
  xPct: number;
  yPct: number;
  isFocusDeath: boolean;
}

interface DeathCluster {
  id: string;
  label: string;
  floor: string;
  cx: number;
  cy: number;
  count: number;
  focusCount: number;
  ctCount: number;
  trCount: number;
  pct: number;
}

interface DeathDiagnosis {
  headline: string;
  tone: "attention" | "ok" | "neutral";
  cause: string;
  nextTests: string[];
}

const CALIB_STORAGE_PREFIX = "cs2evo_radar_calib_v1_";

const MOVEMENT_MAPS = [
  "de_mirage",
  "de_inferno",
  "de_dust2",
  "de_nuke",
  "de_ancient",
] as const;

const MAP_META: Record<string, MapMeta> = {
  de_mirage: {
    label: "de_mirage",
    width: 536,
    height: 373,
    maxWidthPx: 680,
    defaultCalib: { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 },
    fallbackPaths: [
      "M14,12 H34 V32 H14 Z",
      "M44,72 H64 V92 H44 Z",
      "M48,26 H68 V64 H48 Z",
      "M14,32 V78 H44",
      "M68,20 H88 V86 H64",
    ],
  },
  de_inferno: {
    label: "de_inferno",
    width: 239,
    height: 211,
    maxWidthPx: 590,
    defaultCalib: { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 },
    fallbackPaths: [
      "M40,10 H58 V28 H40 Z",
      "M72,62 H90 V84 H72 Z",
      "M42,28 V74 H72",
      "M8,64 H42 V84 H8 Z",
      "M58,20 H88 V62",
    ],
  },
  de_dust2: {
    label: "de_dust2",
    width: 456,
    height: 438,
    maxWidthPx: 560,
    defaultCalib: { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 },
    fallbackPaths: [
      "M12,8 H32 V26 H12 Z",
      "M70,8 H90 V26 H70 Z",
      "M42,24 H54 V78 H42 Z",
      "M12,26 V72 H42",
      "M90,26 V68 H54",
      "M26,78 H64 V94 H26 Z",
    ],
  },
  de_nuke: {
    label: "de_nuke",
    width: 445,
    height: 449,
    maxWidthPx: 580,
    isMultiFloor: true,
    defaultCalib: { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 },
    fallbackPaths: [
      "M10,10 H90 V46 H10 Z",
      "M46,16 H66 V36 H46 Z",
      "M10,54 H90 V94 H10 Z",
      "M46,64 H66 V84 H46 Z",
    ],
  },
  de_ancient: {
    label: "de_ancient",
    width: 482,
    height: 414,
    maxWidthPx: 590,
    defaultCalib: { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 },
    fallbackPaths: [
      "M20,14 H38 V32 H20 Z",
      "M68,32 H86 V50 H68 Z",
      "M40,26 H60 V68 H40 Z",
      "M18,32 V68 H40",
      "M60,50 H84 V78",
      "M38,76 H62 V94 H38 Z",
    ],
  },
};

function clampNum(v: number, min: number, max: number): number {
  if (!Number.isFinite(v)) return min;
  return Math.max(min, Math.min(max, v));
}

function loadCalib(mapName: string): RadarCalib {
  const def = MAP_META[mapName]?.defaultCalib ?? { offsetX: 0, offsetY: 0, scaleX: 1, scaleY: 1 };
  try {
    const raw = window.localStorage.getItem(CALIB_STORAGE_PREFIX + mapName);
    if (!raw) return { ...def };
    const parsed = JSON.parse(raw) as Partial<RadarCalib>;
    return {
      offsetX: clampNum(Number(parsed.offsetX ?? def.offsetX), -30, 30),
      offsetY: clampNum(Number(parsed.offsetY ?? def.offsetY), -30, 30),
      scaleX: clampNum(Number(parsed.scaleX ?? def.scaleX), 0.6, 2.0),
      scaleY: clampNum(Number(parsed.scaleY ?? def.scaleY), 0.6, 2.0),
    };
  } catch {
    return { ...def };
  }
}

function saveCalib(mapName: string, calib: RadarCalib) {
  try {
    window.localStorage.setItem(CALIB_STORAGE_PREFIX + mapName, JSON.stringify(calib));
  } catch {
    // Ignora falha de storage em modo restrito.
  }
}

function projectPointToPct(
  pt: RadarPoint,
  calib: RadarCalib,
  isMultiFloor: boolean
): { xPct: number; yPct: number } {
  const rawX = (pt.u * 100 - 50) * calib.scaleX + 50 + calib.offsetX;
  const baseY = (pt.v * 100 - 50) * calib.scaleY + 50 + calib.offsetY;
  if (!isMultiFloor) {
    return { xPct: rawX, yPct: baseY };
  }
  // No de_nuke real: metade superior (0–49.5%) = lower (B); metade inferior (50.5–100%) = upper (A).
  if (pt.floor === "lower") {
    return { xPct: rawX, yPct: baseY * 0.495 };
  }
  return { xPct: rawX, yPct: 50.5 + baseY * 0.495 };
}

// Agrupamento determinístico por raio espacial no radar, respeitando o andar no de_nuke.
function clusterDeaths(deaths: ProjectedPoint[], isMultiFloor: boolean): DeathCluster[] {
  if (deaths.length === 0) return [];
  const radius = isMultiFloor ? 7.5 : 9.0;

  interface MutableCluster {
    floor: string;
    sumX: number;
    sumY: number;
    count: number;
    focusCount: number;
    ctCount: number;
    trCount: number;
    labelHits: Record<string, number>;
  }

  const ordered = [...deaths].sort((a, b) => {
    if (a.pt.floor !== b.pt.floor) return a.pt.floor.localeCompare(b.pt.floor);
    if (Math.abs(a.xPct - b.xPct) > 0.01) return a.xPct - b.xPct;
    return a.yPct - b.yPct;
  });

  const groups: MutableCluster[] = [];
  for (const item of ordered) {
    const fl = isMultiFloor ? item.pt.floor : "default";
    let bestIdx = -1;
    let bestDist = Infinity;

    for (let i = 0; i < groups.length; i++) {
      const g = groups[i];
      if (g.floor !== fl) continue;
      const cx = g.sumX / g.count;
      const cy = g.sumY / g.count;
      const d = Math.hypot(item.xPct - cx, item.yPct - cy);
      if (d <= radius && d < bestDist) {
        bestDist = d;
        bestIdx = i;
      }
    }

    const lbl = (item.pt.label || "").trim();
    const sideUpper = (item.pt.side || "").toUpperCase();
    if (bestIdx >= 0) {
      const g = groups[bestIdx];
      g.sumX += item.xPct;
      g.sumY += item.yPct;
      g.count++;
      if (item.isFocusDeath) g.focusCount++;
      if (sideUpper === "CT") g.ctCount++;
      else if (sideUpper === "TR" || sideUpper === "T") g.trCount++;
      if (lbl && lbl !== "Morte") {
        g.labelHits[lbl] = (g.labelHits[lbl] ?? 0) + 1;
      }
    } else {
      groups.push({
        floor: fl,
        sumX: item.xPct,
        sumY: item.yPct,
        count: 1,
        focusCount: item.isFocusDeath ? 1 : 0,
        ctCount: sideUpper === "CT" ? 1 : 0,
        trCount: sideUpper === "TR" || sideUpper === "T" ? 1 : 0,
        labelHits: lbl && lbl !== "Morte" ? { [lbl]: 1 } : {},
      });
    }
  }

  const total = deaths.length;
  return groups
    .map((g, idx) => {
      const topLabel = Object.entries(g.labelHits).sort((a, b) => b[1] - a[1])[0]?.[0];
      return {
        id: `cl-${g.floor}-${idx}`,
        label: topLabel || `Setor ${idx + 1}`,
        floor: g.floor,
        cx: g.sumX / g.count,
        cy: g.sumY / g.count,
        count: g.count,
        focusCount: g.focusCount,
        ctCount: g.ctCount,
        trCount: g.trCount,
        pct: (g.count / total) * 100,
      };
    })
    .sort((a, b) => {
      if (b.count !== a.count) return b.count - a.count;
      if (b.focusCount !== a.focusCount) return b.focusCount - a.focusCount;
      return a.label.localeCompare(b.label);
    })
    .slice(0, 5);
}

function buildDeathDiagnosis(
  clusters: DeathCluster[],
  totalDeaths: number,
  onlyFocusDeaths: boolean,
  isMultiFloor: boolean
): DeathDiagnosis {
  if (totalDeaths === 0) {
    return {
      headline: "Nenhuma morte visível neste recorte",
      tone: "neutral",
      cause: "Ative o filtro de Mortes ou escolha outra partida/andar para analisar pontos críticos.",
      nextTests: [
        "Selecione outra demo ou clique em \"Apenas mortes\" para isolar os locais de queda.",
      ],
    };
  }
  if (totalDeaths < 4 || clusters.length === 0) {
    return {
      headline: "Amostra baixa para apontar padrão fixo",
      tone: "neutral",
      cause: `Apenas ${totalDeaths} morte(s) visível(eis) — insuficientes para concluir repetição de erro.`,
      nextTests: [
        "Consolide mais partidas do mapa antes de mudar seu posicionamento padrão.",
        "Use os pontos acima apenas para revisar se a queda ocorreu em ângulo exposto.",
      ],
    };
  }

  const top = clusters[0];
  const floorTag =
    isMultiFloor && (top.floor === "lower" || top.floor === "upper")
      ? ` (${top.floor === "lower" ? "Lower / B" : "Upper / A"})`
      : "";
  const subject = onlyFocusDeaths ? "suas quedas" : "as mortes do recorte";
  const top2Pct =
    clusters.length >= 2 ? clusters[0].pct + clusters[1].pct : clusters[0].pct;

  if (top.pct >= 32) {
    return {
      headline: `Alta concentração em ${top.label}${floorTag}`,
      tone: "attention",
      cause: `${top.count} de ${totalDeaths} (${top.pct.toFixed(0)}%) de ${subject} se repetem no mesmo setor.`,
      nextTests: [
        `Evite re-peek no mesmo ângulo em ${top.label}: após o 1º contato, recue 2 segundos ou mude de lado.`,
        "No próximo jogo, alterne entre uma posição avançada (com flash de apoio) e uma posição recuada de troca.",
      ],
    };
  }

  if (top2Pct >= 50 && clusters.length >= 2) {
    const second = clusters[1];
    return {
      headline: `Dois focos disputados: ${top.label} e ${second.label}`,
      tone: "attention",
      cause: `Essas duas regiões concentram ${top2Pct.toFixed(0)}% de ${subject} no mapa.`,
      nextTests: [
        `Use smoke ou molotov para quebrar a entrada antes de segurar ${top.label} ou ${second.label}.`,
        "Combine rotação com um companheiro para garantir troca imediata em vez de cair isolado.",
      ],
    };
  }

  return {
    headline: "Mortes bem distribuídas pelo mapa",
    tone: "ok",
    cause: `O ponto mais frequente (${top.label}${floorTag}) concentra ${top.pct.toFixed(0)}% de ${subject} — sem vício claro em um único pixel.`,
    nextTests: [
      "Mantenha a variação de posição entre rounds para seguir imprevisível.",
      "Foque em revisar se houve suporte/flash nas quedas do Top 3 ao lado.",
    ],
  };
}

// Rampa térmica contida (âmbar -> laranja -> carmesim) com opacidade máxima limitada (<= 0.72).
function mapHeatColor(norm: number): [number, number, number, number] {
  const t = Math.max(0, Math.min(1, norm));
  if (t < 0.08) return [0, 0, 0, 0];
  let r: number;
  let g: number;
  let b: number;
  if (t < 0.45) {
    const k = (t - 0.08) / 0.37;
    r = 229 + (245 - 229) * k;
    g = 179 + (115 - 179) * k;
    b = 70 + (45 - 70) * k;
  } else {
    const k = (t - 0.45) / 0.55;
    r = 245 + (220 - 245) * k;
    g = 115 + (42 - 115) * k;
    b = 45 + (55 - 45) * k;
  }
  const alpha = Math.min(0.72, 0.14 + Math.pow(t, 0.85) * 0.58);
  return [Math.round(r), Math.round(g), Math.round(b), Math.round(alpha * 255)];
}

export function MovementHeatmapView({
  defaultMap = "",
  focusSteamId = "",
}: MovementHeatmapViewProps) {
  const initialMap = MOVEMENT_MAPS.includes(defaultMap as (typeof MOVEMENT_MAPS)[number])
    ? defaultMap
    : "de_mirage";

  const [mapName, setMapName] = useState(initialMap);
  const [selectedDemoSha, setSelectedDemoSha] = useState("");
  const [viewMode, setViewMode] = useState<"points" | "heatmap">("points");
  const [floorFilter, setFloorFilter] = useState<"all" | "upper" | "lower">("all");
  const [showDeaths, setShowDeaths] = useState(true);
  const [showPlants, setShowPlants] = useState(true);
  const [showSpawnCT, setShowSpawnCT] = useState(false);
  const [showSpawnTR, setShowSpawnTR] = useState(false);
  const [focusFilterMode, setFocusFilterMode] = useState<"auto" | "only" | "all">("auto");
  const [selectedClusterId, setSelectedClusterId] = useState<string | null>(null);
  const [showCalib, setShowCalib] = useState(false);
  const [calib, setCalib] = useState<RadarCalib>(() => loadCalib(initialMap));
  const [radarImgFailed, setRadarImgFailed] = useState(false);

  const [overlay, setOverlay] = useState<RadarValidationOverlay | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const canvasRef = useRef<HTMLCanvasElement | null>(null);

  useEffect(() => {
    setRadarImgFailed(false);
    setFloorFilter("all");
    setSelectedDemoSha("");
    setSelectedClusterId(null);
    setCalib(loadCalib(mapName));
  }, [mapName]);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    getMapMovementPoints(mapName, selectedDemoSha)
      .then((res) => {
        if (!active) return;
        setOverlay(res);
      })
      .catch((err) => {
        if (!active) return;
        setOverlay(null);
        setError(err instanceof Error ? err.message : "Erro ao carregar pontos da demo.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [mapName, selectedDemoSha]);

  const meta = MAP_META[mapName] ?? MAP_META.de_mirage;
  const isMultiFloor = Boolean(meta.isMultiFloor);
  const allPoints = Array.isArray(overlay?.points) ? overlay!.points : [];
  const availableDemos = Array.isArray(overlay?.availableDemos) ? overlay!.availableDemos : [];
  const cleanFocusID = focusSteamId.trim();
  const legacyDemosExcluded = Number.isFinite(overlay?.legacyDemosWithoutSteamId)
    ? Math.max(0, overlay!.legacyDemosWithoutSteamId ?? 0)
    : 0;

  useEffect(() => {
    setFocusFilterMode("auto");
  }, [mapName, selectedDemoSha, cleanFocusID]);

  const hasFocusDeaths = useMemo(() => {
    if (!cleanFocusID) return false;
    return allPoints.some((pt) => pt.type === "death" && pt.steamId === cleanFocusID);
  }, [allPoints, cleanFocusID]);

  const isStrictFocusActive =
    Boolean(cleanFocusID) &&
    hasFocusDeaths &&
    (focusFilterMode === "auto" || focusFilterMode === "only");

  const legacyDeathsExcluded = useMemo(() => {
    if (!isStrictFocusActive) return 0;
    let count = 0;
    for (const pt of allPoints) {
      if (isMultiFloor && floorFilter !== "all" && pt.floor !== floorFilter) continue;
      if (pt.type === "death" && !pt.steamId?.trim()) count++;
    }
    return count;
  }, [allPoints, isStrictFocusActive, isMultiFloor, floorFilter]);

  const filteredPoints = useMemo(() => {
    return allPoints.filter((pt) => {
      if (isMultiFloor && floorFilter !== "all" && pt.floor !== floorFilter) {
        return false;
      }
      if (pt.type === "death") {
        if (!showDeaths) return false;
        if (isStrictFocusActive && pt.steamId !== cleanFocusID) {
          return false;
        }
        return true;
      }
      if (pt.type === "plant") return showPlants;
      if (pt.type === "spawn_ct") return showSpawnCT;
      if (pt.type === "spawn_tr") return showSpawnTR;
      return false;
    });
  }, [
    allPoints,
    isMultiFloor,
    floorFilter,
    showDeaths,
    isStrictFocusActive,
    cleanFocusID,
    showPlants,
    showSpawnCT,
    showSpawnTR,
  ]);

  const projectedPoints = useMemo<ProjectedPoint[]>(
    () =>
      filteredPoints.map((pt) => ({
        pt,
        ...projectPointToPct(pt, calib, isMultiFloor),
        isFocusDeath:
          pt.type === "death" && Boolean(cleanFocusID) && pt.steamId === cleanFocusID,
      })),
    [filteredPoints, calib, isMultiFloor, cleanFocusID]
  );

  const visibleDeaths = useMemo(
    () => projectedPoints.filter((item) => item.pt.type === "death"),
    [projectedPoints]
  );

  const clusters = useMemo(
    () => clusterDeaths(visibleDeaths, isMultiFloor),
    [visibleDeaths, isMultiFloor]
  );

  const diagnosis = useMemo(
    () =>
      buildDeathDiagnosis(
        clusters,
        visibleDeaths.length,
        isStrictFocusActive,
        isMultiFloor
      ),
    [clusters, visibleDeaths.length, isStrictFocusActive, isMultiFloor]
  );

  // Mapa de calor em grade normalizada por percentil 95 / pico (evita estourar em branco).
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;

    const gw = 160;
    const gh = Math.max(96, Math.round((meta.height / meta.width) * gw));
    canvas.width = gw;
    canvas.height = gh;
    ctx.clearRect(0, 0, gw, gh);

    const heatSource = visibleDeaths.length > 0 ? visibleDeaths : projectedPoints;
    if (viewMode !== "heatmap" || heatSource.length === 0) {
      return;
    }

    const density = new Float32Array(gw * gh);
    const radius = Math.max(7, Math.round(Math.min(gw, gh) * (isMultiFloor ? 0.068 : 0.085)));
    const sigma2 = 2 * Math.pow(radius * 0.48, 2);

    for (const item of heatSource) {
      const cx = (item.xPct / 100) * gw;
      const cy = (item.yPct / 100) * gh;
      const weight = item.isFocusDeath ? 1.55 : 1.0;

      const minX = Math.max(0, Math.floor(cx - radius));
      const maxX = Math.min(gw - 1, Math.ceil(cx + radius));
      const minY = Math.max(0, Math.floor(cy - radius));
      const maxY = Math.min(gh - 1, Math.ceil(cy + radius));

      for (let y = minY; y <= maxY; y++) {
        const dy = y - cy;
        for (let x = minX; x <= maxX; x++) {
          const dx = x - cx;
          const d2 = dx * dx + dy * dy;
          if (d2 > radius * radius) continue;
          density[y * gw + x] += Math.exp(-d2 / sigma2) * weight;
        }
      }
    }

    const nonZero: number[] = [];
    let maxVal = 0;
    for (let i = 0; i < density.length; i++) {
      const v = density[i];
      if (v > 0.01) {
        nonZero.push(v);
        if (v > maxVal) maxVal = v;
      }
    }
    if (maxVal <= 0 || nonZero.length === 0) return;

    nonZero.sort((a, b) => a - b);
    const p95 = nonZero[Math.floor(nonZero.length * 0.95)] ?? maxVal;
    const refMax = Math.max(p95, maxVal * 0.65);

    const img = ctx.createImageData(gw, gh);
    const data = img.data;
    for (let i = 0; i < density.length; i++) {
      const [r, g, b, a] = mapHeatColor(density[i] / refMax);
      const off = i * 4;
      data[off] = r;
      data[off + 1] = g;
      data[off + 2] = b;
      data[off + 3] = a;
    }
    ctx.putImageData(img, 0, 0);
  }, [viewMode, visibleDeaths, projectedPoints, meta.width, meta.height, isMultiFloor]);

  const counts = useMemo(() => {
    let deaths = 0;
    let focusDeaths = 0;
    let plants = 0;
    let spawnsCT = 0;
    let spawnsTR = 0;
    for (const pt of allPoints) {
      if (isMultiFloor && floorFilter !== "all" && pt.floor !== floorFilter) continue;
      if (pt.type === "death") {
        deaths++;
        if (cleanFocusID && pt.steamId === cleanFocusID) focusDeaths++;
      } else if (pt.type === "plant") {
        plants++;
      } else if (pt.type === "spawn_ct") {
        spawnsCT++;
      } else if (pt.type === "spawn_tr") {
        spawnsTR++;
      }
    }
    return { deaths, focusDeaths, plants, spawnsCT, spawnsTR };
  }, [allPoints, isMultiFloor, floorFilter, cleanFocusID]);

  const isOnlyDeaths = showDeaths && !showPlants && !showSpawnCT && !showSpawnTR;

  function applyOnlyDeaths() {
    setShowDeaths(true);
    setShowPlants(false);
    setShowSpawnCT(false);
    setShowSpawnTR(false);
  }

  function updateCalib(patch: Partial<RadarCalib>) {
    setCalib((prev) => {
      const next = { ...prev, ...patch };
      saveCalib(mapName, next);
      return next;
    });
  }

  function resetCalib() {
    const def = { ...meta.defaultCalib };
    setCalib(def);
    saveCalib(mapName, def);
  }

  const activeCluster = clusters.find((c) => c.id === selectedClusterId) ?? null;

  return (
    <div className="space-y-4">
      {/* Cabeçalho */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg border border-[#c8a97e]/40 bg-[#c8a97e]/12 text-[#e6cfab]">
            <MapIcon className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-stone-100">
              Pontos de Morte
            </h1>
            <p className="text-xs text-stone-400">
              Clusters reais de quedas projetados via WorldToRadar (1024×1024) para ajustar posicionamento e rotação.
            </p>
          </div>
        </div>

        <div
          role="group"
          aria-label="Modo de visualização"
          className="inline-flex items-center rounded-md border border-stone-700/80 bg-[#121110] p-0.5"
        >
          <button
            type="button"
            onClick={() => setViewMode("points")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-semibold transition-colors ${
              viewMode === "points"
                ? "bg-[#c8a97e]/20 text-[#e6cfab] ring-1 ring-[#c8a97e]/45"
                : "text-stone-400 hover:text-stone-200"
            }`}
          >
            <MapPin className="h-3.5 w-3.5" />
            Pontos
          </button>
          <button
            type="button"
            onClick={() => setViewMode("heatmap")}
            className={`inline-flex items-center gap-1.5 rounded px-3 py-1.5 text-xs font-semibold transition-colors ${
              viewMode === "heatmap"
                ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/45"
                : "text-stone-400 hover:text-stone-200"
            }`}
          >
            <Flame className="h-3.5 w-3.5" />
            Calor
          </button>
        </div>
      </div>

      {/* Filtros principais */}
      <div className="hud-panel flex flex-wrap items-end gap-3 rounded-lg p-3.5">
        <div>
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Mapa
          </label>
          <select
            value={mapName}
            onChange={(e) => setMapName(e.target.value)}
            className="rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
          >
            {MOVEMENT_MAPS.map((mp) => (
              <option key={mp} value={mp}>
                {mp}
              </option>
            ))}
          </select>
        </div>

        <div className="min-w-[200px] flex-1">
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Partida
          </label>
          <select
            value={selectedDemoSha}
            onChange={(e) => setSelectedDemoSha(e.target.value)}
            className="w-full rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
          >
            <option value="">
              Todas as partidas do mapa ({availableDemos.length})
            </option>
            {availableDemos.map((d) => (
              <option key={d.demoSha256} value={d.demoSha256}>
                {d.sourceFile} ({d.pointsCount} pts){d.hasSteamId === false ? " [sem SteamID]" : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={applyOnlyDeaths}
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              isOnlyDeaths
                ? "border-rose-400/70 bg-rose-500/20 text-rose-100"
                : "border-stone-700 bg-[#121110] text-stone-300 hover:border-rose-400/50"
            }`}
          >
            <Crosshair className="h-3.5 w-3.5" />
            Apenas mortes
          </button>

          {hasFocusDeaths && (
            <button
              type="button"
              onClick={() => {
                setShowDeaths(true);
                setFocusFilterMode(isStrictFocusActive ? "all" : "only");
              }}
              className={`inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
                isStrictFocusActive
                  ? "border-[#e5a93c]/70 bg-[#e5a93c]/20 text-[#f2c46d]"
                  : "border-stone-700 bg-[#121110] text-stone-300 hover:border-[#e5a93c]/50"
              }`}
              title="Filtrar estritamente apenas as mortes do jogador selecionado em Quem sou eu"
            >
              <UserCheck className="h-3.5 w-3.5" />
              Só minhas ({counts.focusDeaths})
            </button>
          )}

          <button
            type="button"
            onClick={() => setShowDeaths((v) => !v)}
            className={`rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              showDeaths
                ? "border-rose-400/55 bg-rose-500/15 text-rose-200"
                : "border-stone-700 bg-[#121110] text-stone-500"
            }`}
          >
            Mortes ({counts.deaths})
          </button>
          <button
            type="button"
            onClick={() => setShowPlants((v) => !v)}
            className={`rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              showPlants
                ? "border-red-400/45 bg-red-500/10 text-red-200"
                : "border-stone-700 bg-[#121110] text-stone-500"
            }`}
          >
            Plants ({counts.plants})
          </button>
          <button
            type="button"
            onClick={() => setShowSpawnCT((v) => !v)}
            className={`rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              showSpawnCT
                ? "border-[#5ea8e6]/45 bg-[#5ea8e6]/10 text-[#7cc0f5]"
                : "border-stone-700 bg-[#121110] text-stone-500"
            }`}
          >
            Spawn CT ({counts.spawnsCT})
          </button>
          <button
            type="button"
            onClick={() => setShowSpawnTR((v) => !v)}
            className={`rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              showSpawnTR
                ? "border-[#e5a93c]/45 bg-[#e5a93c]/10 text-[#f2c46d]"
                : "border-stone-700 bg-[#121110] text-stone-500"
            }`}
          >
            Spawn TR ({counts.spawnsTR})
          </button>
          <button
            type="button"
            onClick={() => setShowCalib((v) => !v)}
            className={`inline-flex items-center gap-1 rounded border px-2.5 py-1.5 text-[11px] font-semibold transition-colors ${
              showCalib
                ? "border-[#c8a97e]/60 bg-[#c8a97e]/15 text-[#e6cfab]"
                : "border-stone-700 bg-[#121110] text-stone-400 hover:text-stone-200"
            }`}
          >
            <SlidersHorizontal className="h-3.5 w-3.5" />
            Calibração
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-md border border-red-500/40 bg-red-500/10 px-3.5 py-2.5 text-xs text-red-300">
          {error}
        </div>
      )}

      {/* Área principal: Radar analítico + Análise de Mortes */}
      <div className="grid gap-4 lg:grid-cols-[1fr_320px]">
        <section className="hud-panel space-y-3 rounded-lg p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-semibold text-stone-100">{mapName}</span>
              {overlay?.sourceFile && (
                <>
                  <span className="text-stone-500">·</span>
                  <span className="font-mono text-[11px] text-stone-400">
                    {overlay.sourceFile}
                  </span>
                </>
              )}
              <span
                className={`tabular-nums rounded border px-2 py-0.5 text-[10px] font-semibold ${
                  isStrictFocusActive
                    ? "border-[#e5a93c]/45 bg-[#e5a93c]/15 text-[#f2c46d]"
                    : "border-stone-700 bg-[#121110] text-stone-300"
                }`}
              >
                {isStrictFocusActive
                  ? `${visibleDeaths.length} ${visibleDeaths.length === 1 ? "sua morte" : "suas mortes"}`
                  : `${visibleDeaths.length} morte(s)`}{" "}
                · {projectedPoints.length} pt(s)
              </span>
              {cleanFocusID &&
                !hasFocusDeaths &&
                legacyDemosExcluded > 0 && (
                  <span
                    className="rounded border border-[#e5a93c]/45 bg-[#e5a93c]/12 px-2 py-0.5 text-[10px] font-medium text-[#f2c46d]"
                    title="Reimporte esta demo para gravar steamId nas mortes e habilitar o filtro estrito Só minhas."
                  >
                    Demo(s) legada(s) sem SteamID — exibindo mortes de todos os jogadores
                  </span>
                )}
              {cleanFocusID &&
                hasFocusDeaths &&
                (legacyDemosExcluded > 0 || (isStrictFocusActive && legacyDeathsExcluded > 0)) && (
                  <span
                    className="rounded border border-stone-700/80 bg-[#121110] px-2 py-0.5 text-[10px] text-stone-400"
                    title="Demos antigas sem steamId nos eventos de morte não são misturadas ao filtro estrito do jogador foco."
                  >
                    {legacyDemosExcluded > 0
                      ? `${legacyDemosExcluded} demo(s) legada(s) sem SteamID excluída(s)`
                      : `${legacyDeathsExcluded} morte(s) sem SteamID excluída(s)`}
                  </span>
                )}
            </div>

            {isMultiFloor && (
              <div className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] p-0.5 text-[10px]">
                {(
                  [
                    { key: "all", label: "Todos" },
                    { key: "lower", label: "Lower (B)" },
                    { key: "upper", label: "Upper (A)" },
                  ] as const
                ).map((opt) => (
                  <button
                    key={opt.key}
                    type="button"
                    onClick={() => setFloorFilter(opt.key)}
                    className={`rounded px-2 py-0.5 font-semibold transition-colors ${
                      floorFilter === opt.key
                        ? opt.key === "lower"
                          ? "bg-[#e5a93c]/25 text-[#f2c46d]"
                          : opt.key === "upper"
                            ? "bg-[#5ea8e6]/25 text-[#7cc0f5]"
                            : "bg-stone-700 text-stone-100"
                        : "text-stone-400 hover:text-stone-200"
                    }`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            )}
          </div>

          <div className="flex items-center justify-center rounded-lg border border-stone-800/90 bg-[#100f0d] p-2.5 sm:p-3">
            <div
              onClick={() => setSelectedClusterId(null)}
              style={{
                aspectRatio: `${meta.width} / ${meta.height}`,
                maxWidth: `${meta.maxWidthPx}px`,
              }}
              className={`relative w-full select-none overflow-hidden rounded-md border ${
                radarImgFailed
                  ? "border-stone-700/90 bg-[#12110f]"
                  : "border-[#c8a97e]/30 bg-[#857e72]"
              }`}
            >
              {!radarImgFailed && (
                <img
                  src={`/radars/${mapName}.png`}
                  alt={`Radar de ${mapName}`}
                  onError={() => setRadarImgFailed(true)}
                  className="pointer-events-none absolute inset-0 h-full w-full object-contain mix-blend-multiply brightness-[1.16] contrast-[1.08] saturate-[1.3]"
                />
              )}

              {radarImgFailed && (
                <svg
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  aria-hidden="true"
                >
                  <rect width="100" height="100" fill="#12110f" />
                  {meta.fallbackPaths.map((d, idx) => (
                    <path
                      key={idx}
                      d={d}
                      fill={idx < 2 ? "rgba(200,169,126,0.1)" : "rgba(200,169,126,0.03)"}
                      stroke="#6b5e4c"
                      strokeWidth="0.9"
                    />
                  ))}
                </svg>
              )}

              {/* Divisória vertical explícita de andares no de_nuke */}
              {isMultiFloor && (
                <>
                  <div
                    style={{ top: "49.5%" }}
                    className="pointer-events-none absolute inset-x-2 border-t border-dashed border-stone-950/60"
                  />
                  <span className="pointer-events-none absolute left-2 top-1.5 rounded bg-black/75 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.08em] text-[#f2c46d]">
                    LOWER · BOMB B
                  </span>
                  <span
                    style={{ top: "51%" }}
                    className="pointer-events-none absolute left-2 rounded bg-black/75 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.08em] text-[#7cc0f5]"
                  >
                    UPPER · BOMB A
                  </span>
                </>
              )}

              {/* Camada de Calor normalizada por percentil (suave e sem estouro branco) */}
              <canvas
                ref={canvasRef}
                className={`pointer-events-none absolute inset-0 h-full w-full ${
                  viewMode === "heatmap" ? "opacity-95" : "opacity-0"
                }`}
                style={{ imageRendering: "auto" }}
              />

              {/* Halo do cluster crítico selecionado */}
              {activeCluster && (
                <span
                  style={{
                    left: `${activeCluster.cx.toFixed(2)}%`,
                    top: `${activeCluster.cy.toFixed(2)}%`,
                    width: isMultiFloor ? "15%" : "18%",
                    aspectRatio: "1 / 1",
                  }}
                  className="pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded-full border-2 border-dashed border-[#f2c46d] bg-[#f2c46d]/12 shadow-lg"
                />
              )}

              {/* Pontos com destaque visual claro para Mortes */}
              {viewMode === "points" &&
                projectedPoints.map(({ pt, xPct, yPct, isFocusDeath }, idx) => {
                  const left = `${xPct.toFixed(2)}%`;
                  const top = `${yPct.toFixed(2)}%`;
                  const title = `${
                    isFocusDeath ? "SUA MORTE" : pt.type
                  }${pt.label ? ` · ${pt.label}` : ""}${pt.round ? ` (R${pt.round})` : ""}${
                    isMultiFloor ? ` [${pt.floor}]` : ""
                  } · u=${pt.u.toFixed(3)} v=${pt.v.toFixed(3)}`;

                  if (pt.type === "plant") {
                    return (
                      <span
                        key={`mv-pt-${idx}`}
                        style={{ left, top, zIndex: 12 }}
                        title={title}
                        className="absolute h-2 w-2 -translate-x-1/2 -translate-y-1/2 rotate-45 border border-white/70 bg-red-500/60"
                      />
                    );
                  }
                  if (pt.type === "spawn_ct" || pt.type === "spawn_tr") {
                    return (
                      <span
                        key={`mv-pt-${idx}`}
                        style={{ left, top, zIndex: 10 }}
                        title={title}
                        className={`absolute h-1.5 w-1.5 -translate-x-1/2 -translate-y-1/2 rounded-[1px] ${
                          pt.type === "spawn_ct" ? "bg-[#5ea8e6]/55" : "bg-[#e5a93c]/55"
                        }`}
                      />
                    );
                  }
                  return (
                    <span
                      key={`mv-pt-${idx}`}
                      style={{ left, top, zIndex: isFocusDeath ? 22 : 18 }}
                      title={title}
                      className={`absolute -translate-x-1/2 -translate-y-1/2 rounded-full ${
                        isFocusDeath
                          ? "h-3 w-3 border border-black/80 bg-rose-500 ring-2 ring-[#f2c46d] shadow-md"
                          : "h-2.5 w-2.5 border border-black/75 bg-rose-400/90 shadow-sm"
                      }`}
                    />
                  );
                })}

              {loading && (
                <div className="absolute inset-0 flex items-center justify-center bg-black/35">
                  <Loader2 className="h-6 w-6 animate-spin text-[#e6cfab]" />
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-4 text-[10px] text-stone-400">
            {hasFocusDeaths && (
              <span className="inline-flex items-center gap-1.5 text-[#f2c46d]">
                <span className="h-2.5 w-2.5 rounded-full bg-rose-500 ring-1 ring-[#f2c46d]" />
                Sua morte
              </span>
            )}
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-rose-400" />
              Morte
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-2 w-2 rotate-45 border border-white/70 bg-red-500/65" />
              Plant
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-[1px] bg-[#5ea8e6]/65" />
              Spawn CT
            </span>
            <span className="inline-flex items-center gap-1.5">
              <span className="h-1.5 w-1.5 rounded-[1px] bg-[#e5a93c]/65" />
              Spawn TR
            </span>
          </div>

          {!loading && allPoints.length === 0 && (
            <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/80 px-3.5 py-2.5 text-center text-xs text-[#f2c46d]">
              {overlay?.note ||
                "Sem pontos reais para este mapa. Importe ou reimporte uma demo na aba Partidas."}
            </div>
          )}
        </section>

        {/* Painel de Análise de Mortes + Diagnóstico & Próximo Teste */}
        <aside className="space-y-3">
          <div className="hud-panel space-y-2.5 rounded-lg p-3.5">
            <div className="flex items-center justify-between gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                Top pontos críticos
              </h2>
              <span className="tabular-nums text-[10px] text-stone-500">
                {visibleDeaths.length} morte(s)
              </span>
            </div>

            {clusters.length === 0 ? (
              <p className="text-xs text-stone-400">
                Nenhuma morte visível para agrupar neste filtro.
              </p>
            ) : (
              <div className="space-y-1.5">
                {clusters.map((cl, idx) => {
                  const selected = selectedClusterId === cl.id;
                  return (
                    <button
                      key={cl.id}
                      type="button"
                      onClick={() => setSelectedClusterId(selected ? null : cl.id)}
                      className={`w-full rounded-md border px-2.5 py-2 text-left transition-colors ${
                        selected
                          ? "border-[#e5a93c]/65 bg-[#e5a93c]/12"
                          : "border-stone-800/90 bg-[#121110]/75 hover:border-stone-600"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 text-xs">
                        <span className="flex min-w-0 items-center gap-1.5 font-semibold text-stone-100">
                          <span className="tabular-nums text-[10px] text-[#e6cfab]">
                            #{idx + 1}
                          </span>
                          <span className="truncate">{cl.label}</span>
                          {isMultiFloor && (cl.floor === "lower" || cl.floor === "upper") && (
                            <span
                              className={`shrink-0 rounded px-1 py-0.5 text-[9px] font-bold uppercase ${
                                cl.floor === "lower"
                                  ? "bg-[#e5a93c]/20 text-[#f2c46d]"
                                  : "bg-[#5ea8e6]/20 text-[#7cc0f5]"
                              }`}
                            >
                              {cl.floor === "lower" ? "Lower" : "Upper"}
                            </span>
                          )}
                        </span>
                        <span className="tabular-nums shrink-0 text-[11px] font-semibold text-rose-300">
                          {cl.count} ({cl.pct.toFixed(0)}%)
                        </span>
                      </div>
                      {(cl.ctCount > 0 || cl.trCount > 0) && (
                        <div className="tabular-nums mt-1 flex flex-wrap items-center gap-1.5 text-[10px]">
                          {cl.ctCount > 0 && (
                            <span className="rounded bg-[#5ea8e6]/15 px-1.5 py-0.5 font-medium text-[#7cc0f5]">
                              CT {cl.ctCount}
                            </span>
                          )}
                          {cl.trCount > 0 && (
                            <span className="rounded bg-[#e5a93c]/15 px-1.5 py-0.5 font-medium text-[#f2c46d]">
                              TR {cl.trCount}
                            </span>
                          )}
                        </div>
                      )}
                      <div className="mt-1.5 h-1 w-full overflow-hidden rounded-sm bg-stone-800">
                        <div
                          className="h-full bg-rose-400/85"
                          style={{ width: `${Math.min(100, cl.pct)}%` }}
                        />
                      </div>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          <div
            className={`hud-panel space-y-2 rounded-lg border-l-[3px] p-3.5 ${
              diagnosis.tone === "attention"
                ? "border-l-[#e5a93c]"
                : diagnosis.tone === "ok"
                  ? "border-l-emerald-500"
                  : "border-l-stone-600"
            }`}
          >
            <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-[0.12em] text-[#e6cfab]">
              <AlertTriangle className="h-3.5 w-3.5" />
              Diagnóstico &amp; Próximo Teste
            </div>
            <h3 className="text-sm font-bold text-stone-100">{diagnosis.headline}</h3>
            <p className="text-xs text-stone-300">{diagnosis.cause}</p>
            <ul className="space-y-1.5 border-t border-stone-800/80 pt-2 text-[11px] text-stone-200">
              {diagnosis.nextTests.map((step, i) => (
                <li key={i} className="flex items-start gap-1.5">
                  <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#e5a93c]" />
                  <span>{step}</span>
                </li>
              ))}
            </ul>
          </div>

          {showCalib && (
            <div className="hud-panel space-y-2.5 rounded-lg p-3.5">
              <div className="flex items-center justify-between">
                <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#e6cfab]">
                  Calibração ({mapName})
                </h2>
                <button
                  type="button"
                  onClick={resetCalib}
                  className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] px-2 py-0.5 text-[10px] font-semibold text-stone-300 hover:border-[#c8a97e]"
                >
                  <RotateCcw className="h-3 w-3" />
                  Resetar
                </button>
              </div>
              <p className="text-[10px] text-stone-500">
                Ajuste fino salvo localmente por mapa caso a borda do PNG difira da projeção 1024×1024.
              </p>

              {(
                [
                  { key: "offsetX", label: "Offset X (%)", min: -30, max: 30, step: 0.5 },
                  { key: "offsetY", label: "Offset Y (%)", min: -30, max: 30, step: 0.5 },
                  { key: "scaleX", label: "Scale X (×)", min: 0.6, max: 2.0, step: 0.02 },
                  { key: "scaleY", label: "Scale Y (×)", min: 0.6, max: 2.0, step: 0.02 },
                ] as const
              ).map((ctrl) => (
                <label key={ctrl.key} className="block space-y-1 text-[11px]">
                  <div className="flex justify-between text-stone-300">
                    <span>{ctrl.label}</span>
                    <span className="tabular-nums font-mono text-[#f2c46d]">
                      {calib[ctrl.key].toFixed(ctrl.key.startsWith("scale") ? 2 : 1)}
                    </span>
                  </div>
                  <input
                    type="range"
                    min={ctrl.min}
                    max={ctrl.max}
                    step={ctrl.step}
                    value={calib[ctrl.key]}
                    onChange={(e) =>
                      updateCalib({ [ctrl.key]: Number(e.target.value) })
                    }
                    className="w-full accent-[#e5a93c]"
                  />
                </label>
              ))}
            </div>
          )}
        </aside>
      </div>
    </div>
  );
}
