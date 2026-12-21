import {
  ChevronLeft,
  ChevronRight,
  Copy,
  Eye,
  EyeOff,
  Flame,
  Layers,
  Loader2,
  Pause,
  Play,
  Plus,
  RotateCcw,
  Save,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useRef, useState, type PointerEvent as ReactPointerEvent } from "react";
import type {
  BoardKeyframe,
  BoardPlayerToken,
  BoardUtilityMarker,
  Tactic,
  TacticalBoardData,
  TacticSide,
  UtilityMarkerKind,
} from "../types/coach";
import { CtShieldIcon, TrStarIcon } from "./TacticalIcons";

interface TacticalBoardProps {
  tactics: Tactic[];
  selectedTacticId: number | null;
  onSelectTactic: (id: number) => void;
  onSaveBoard: (tactic: Tactic, boardJson: string) => Promise<void>;
}

const DEFAULT_CT_ROLES = ["Âncora A", "Suporte A", "AWPer Mid", "Rotação B", "Âncora B"];
const DEFAULT_TR_ROLES = ["Entry", "Trade", "Suporte", "AWPer", "Lurker"];

interface Coord {
  x: number;
  y: number;
}

interface RadarCallout {
  label: string;
  x: number;
  y: number;
  kind?: "site" | "spawn" | "zone";
}

interface MapRadarConfig {
  width: number;
  height: number;
  maxWidthPx: number;
  compactTokens?: boolean;
  floorDividerY?: number;
  floorLabels?: { top: string; bottom: string };
  callouts: RadarCallout[];
  templates: Record<
    TacticSide,
    {
      spawn: Coord[];
      control: Coord[];
      exec: Coord[];
      controlUtils: BoardUtilityMarker[];
      execUtils: BoardUtilityMarker[];
    }
  >;
}

// Coordenadas calibradas diretamente sobre as imagens reais em frontend/public/radars/.
const MAP_RADAR_CONFIG: Record<string, MapRadarConfig> = {
  de_mirage: {
    width: 536,
    height: 373,
    maxWidthPx: 660,
    callouts: [
      { label: "B", x: 23, y: 19, kind: "site" },
      { label: "A", x: 54, y: 86, kind: "site" },
      { label: "MID", x: 58, y: 41, kind: "zone" },
      { label: "CT", x: 29, y: 74, kind: "spawn" },
      { label: "TR", x: 85, y: 31, kind: "spawn" },
      { label: "PALÁCIO", x: 76, y: 87, kind: "zone" },
      { label: "APPS B", x: 34, y: 7, kind: "zone" },
    ],
    templates: {
      CT: {
        spawn: [
          { x: 25, y: 70 },
          { x: 32, y: 76 },
          { x: 38, y: 69 },
          { x: 28, y: 82 },
          { x: 35, y: 84 },
        ],
        control: [
          { x: 47, y: 76 },
          { x: 43, y: 58 },
          { x: 40, y: 39 },
          { x: 33, y: 27 },
          { x: 20, y: 29 },
        ],
        exec: [
          { x: 45, y: 84 },
          { x: 48, y: 72 },
          { x: 60, y: 82 },
          { x: 43, y: 60 },
          { x: 52, y: 92 },
        ],
        controlUtils: [{ id: "u-mir-ct-1", kind: "smoke", x: 58, y: 42 }],
        execUtils: [
          { id: "u-mir-ct-2", kind: "smoke", x: 64, y: 84 },
          { id: "u-mir-ct-3", kind: "flash", x: 50, y: 78 },
        ],
      },
      TR: {
        spawn: [
          { x: 83, y: 24 },
          { x: 87, y: 31 },
          { x: 86, y: 38 },
          { x: 81, y: 35 },
          { x: 83, y: 43 },
        ],
        control: [
          { x: 73, y: 74 },
          { x: 68, y: 60 },
          { x: 63, y: 42 },
          { x: 66, y: 20 },
          { x: 56, y: 12 },
        ],
        exec: [
          { x: 58, y: 82 },
          { x: 62, y: 88 },
          { x: 69, y: 79 },
          { x: 52, y: 67 },
          { x: 78, y: 83 },
        ],
        controlUtils: [{ id: "u-mir-tr-1", kind: "smoke", x: 41, y: 39 }],
        execUtils: [
          { id: "u-mir-tr-2", kind: "smoke", x: 45, y: 74 },
          { id: "u-mir-tr-3", kind: "molotov", x: 54, y: 85 },
          { id: "u-mir-tr-4", kind: "flash", x: 66, y: 76 },
        ],
      },
    },
  },
  de_inferno: {
    width: 239,
    height: 211,
    maxWidthPx: 580,
    callouts: [
      { label: "B", x: 49, y: 19, kind: "site" },
      { label: "A", x: 82, y: 72, kind: "site" },
      { label: "BANANA", x: 46, y: 45, kind: "zone" },
      { label: "MID", x: 55, y: 70, kind: "zone" },
      { label: "CT", x: 81, y: 27, kind: "spawn" },
      { label: "TR", x: 11, y: 71, kind: "spawn" },
    ],
    templates: {
      CT: {
        spawn: [
          { x: 76, y: 24 },
          { x: 84, y: 25 },
          { x: 86, y: 33 },
          { x: 79, y: 35 },
          { x: 87, y: 41 },
        ],
        control: [
          { x: 54, y: 16 },
          { x: 45, y: 24 },
          { x: 64, y: 65 },
          { x: 77, y: 58 },
          { x: 87, y: 69 },
        ],
        exec: [
          { x: 60, y: 14 },
          { x: 51, y: 29 },
          { x: 44, y: 16 },
          { x: 49, y: 38 },
          { x: 71, y: 68 },
        ],
        controlUtils: [{ id: "u-inf-ct-1", kind: "molotov", x: 46, y: 46 }],
        execUtils: [
          { id: "u-inf-ct-2", kind: "smoke", x: 47, y: 34 },
          { id: "u-inf-ct-3", kind: "flash", x: 52, y: 21 },
        ],
      },
      TR: {
        spawn: [
          { x: 9, y: 64 },
          { x: 11, y: 71 },
          { x: 13, y: 78 },
          { x: 18, y: 72 },
          { x: 16, y: 80 },
        ],
        control: [
          { x: 44, y: 51 },
          { x: 41, y: 61 },
          { x: 48, y: 74 },
          { x: 56, y: 78 },
          { x: 72, y: 86 },
        ],
        exec: [
          { x: 49, y: 25 },
          { x: 46, y: 35 },
          { x: 54, y: 22 },
          { x: 43, y: 46 },
          { x: 65, y: 70 },
        ],
        controlUtils: [{ id: "u-inf-tr-1", kind: "smoke", x: 56, y: 24 }],
        execUtils: [
          { id: "u-inf-tr-2", kind: "smoke", x: 58, y: 17 },
          { id: "u-inf-tr-3", kind: "molotov", x: 44, y: 15 },
          { id: "u-inf-tr-4", kind: "flash", x: 47, y: 30 },
        ],
      },
    },
  },
  de_dust2: {
    width: 456,
    height: 438,
    maxWidthPx: 540,
    callouts: [
      { label: "B", x: 20, y: 11, kind: "site" },
      { label: "A", x: 79, y: 15, kind: "site" },
      { label: "MID", x: 46, y: 46, kind: "zone" },
      { label: "CT", x: 62, y: 21, kind: "spawn" },
      { label: "TR", x: 42, y: 91, kind: "spawn" },
      { label: "FUNDO A", x: 85, y: 37, kind: "zone" },
      { label: "TÚNEL B", x: 14, y: 45, kind: "zone" },
    ],
    templates: {
      CT: {
        spawn: [
          { x: 55, y: 20 },
          { x: 62, y: 21 },
          { x: 67, y: 18 },
          { x: 59, y: 26 },
          { x: 65, y: 26 },
        ],
        control: [
          { x: 78, y: 18 },
          { x: 70, y: 15 },
          { x: 51, y: 25 },
          { x: 29, y: 16 },
          { x: 12, y: 22 },
        ],
        exec: [
          { x: 75, y: 14 },
          { x: 72, y: 20 },
          { x: 61, y: 18 },
          { x: 85, y: 26 },
          { x: 48, y: 38 },
        ],
        controlUtils: [{ id: "u-d2-ct-1", kind: "smoke", x: 19, y: 24 }],
        execUtils: [
          { id: "u-d2-ct-2", kind: "smoke", x: 83, y: 35 },
          { id: "u-d2-ct-3", kind: "flash", x: 75, y: 19 },
        ],
      },
      TR: {
        spawn: [
          { x: 35, y: 89 },
          { x: 41, y: 91 },
          { x: 47, y: 89 },
          { x: 52, y: 91 },
          { x: 44, y: 84 },
        ],
        control: [
          { x: 83, y: 58 },
          { x: 73, y: 61 },
          { x: 45, y: 56 },
          { x: 43, y: 42 },
          { x: 16, y: 46 },
        ],
        exec: [
          { x: 84, y: 24 },
          { x: 79, y: 19 },
          { x: 71, y: 15 },
          { x: 62, y: 19 },
          { x: 47, y: 44 },
        ],
        controlUtils: [{ id: "u-d2-tr-1", kind: "smoke", x: 48, y: 33 }],
        execUtils: [
          { id: "u-d2-tr-2", kind: "smoke", x: 67, y: 19 },
          { id: "u-d2-tr-3", kind: "molotov", x: 84, y: 16 },
          { id: "u-d2-tr-4", kind: "flash", x: 78, y: 28 },
        ],
      },
    },
  },
  de_nuke: {
    width: 445,
    height: 449,
    maxWidthPx: 560,
    compactTokens: true,
    floorDividerY: 49.5,
    floorLabels: {
      top: "LOWER · BOMB B",
      bottom: "UPPER · BOMB A",
    },
    callouts: [
      { label: "B", x: 56, y: 28, kind: "site" },
      { label: "SECRET", x: 66, y: 38, kind: "zone" },
      { label: "A", x: 57, y: 75, kind: "site" },
      { label: "LOBBY", x: 45, y: 76, kind: "zone" },
      { label: "OUTSIDE", x: 62, y: 92, kind: "zone" },
      { label: "RAMP", x: 56, y: 58, kind: "zone" },
      { label: "TR", x: 11, y: 77, kind: "spawn" },
      { label: "CT", x: 93, y: 75, kind: "spawn" },
    ],
    templates: {
      CT: {
        spawn: [
          { x: 89, y: 71 },
          { x: 93, y: 75 },
          { x: 87, y: 79 },
          { x: 83, y: 73 },
          { x: 91, y: 80 },
        ],
        control: [
          { x: 55, y: 70 },
          { x: 62, y: 76 },
          { x: 55, y: 58 },
          { x: 68, y: 88 },
          { x: 56, y: 29 },
        ],
        exec: [
          { x: 54, y: 72 },
          { x: 61, y: 74 },
          { x: 57, y: 83 },
          { x: 64, y: 66 },
          { x: 56, y: 25 },
        ],
        controlUtils: [{ id: "u-nuk-ct-1", kind: "molotov", x: 47, y: 76 }],
        execUtils: [
          { id: "u-nuk-ct-2", kind: "smoke", x: 48, y: 72 },
          { id: "u-nuk-ct-3", kind: "flash", x: 58, y: 74 },
        ],
      },
      TR: {
        spawn: [
          { x: 9, y: 74 },
          { x: 13, y: 76 },
          { x: 17, y: 77 },
          { x: 12, y: 80 },
          { x: 16, y: 73 },
        ],
        control: [
          { x: 42, y: 75 },
          { x: 46, y: 79 },
          { x: 35, y: 79 },
          { x: 48, y: 89 },
          { x: 58, y: 92 },
        ],
        exec: [
          { x: 54, y: 75 },
          { x: 58, y: 79 },
          { x: 61, y: 72 },
          { x: 56, y: 29 },
          { x: 65, y: 36 },
        ],
        controlUtils: [{ id: "u-nuk-tr-1", kind: "smoke", x: 61, y: 88 }],
        execUtils: [
          { id: "u-nuk-tr-2", kind: "smoke", x: 60, y: 82 },
          { id: "u-nuk-tr-3", kind: "molotov", x: 57, y: 70 },
          { id: "u-nuk-tr-4", kind: "flash", x: 49, y: 75 },
        ],
      },
    },
  },
  de_ancient: {
    width: 482,
    height: 414,
    maxWidthPx: 580,
    callouts: [
      { label: "A", x: 29, y: 22, kind: "site" },
      { label: "B", x: 76, y: 40, kind: "site" },
      { label: "MID", x: 48, y: 47, kind: "zone" },
      { label: "DONUT", x: 30, y: 35, kind: "zone" },
      { label: "CAVE", x: 67, y: 43, kind: "zone" },
      { label: "CT", x: 50, y: 11, kind: "spawn" },
      { label: "TR", x: 49, y: 90, kind: "spawn" },
    ],
    templates: {
      CT: {
        spawn: [
          { x: 46, y: 9 },
          { x: 51, y: 11 },
          { x: 55, y: 12 },
          { x: 47, y: 15 },
          { x: 54, y: 17 },
        ],
        control: [
          { x: 23, y: 20 },
          { x: 31, y: 33 },
          { x: 48, y: 29 },
          { x: 68, y: 36 },
          { x: 79, y: 32 },
        ],
        exec: [
          { x: 69, y: 28 },
          { x: 68, y: 42 },
          { x: 76, y: 34 },
          { x: 79, y: 48 },
          { x: 55, y: 25 },
        ],
        controlUtils: [{ id: "u-anc-ct-1", kind: "smoke", x: 50, y: 42 }],
        execUtils: [
          { id: "u-anc-ct-2", kind: "smoke", x: 74, y: 50 },
          { id: "u-anc-ct-3", kind: "flash", x: 74, y: 38 },
        ],
      },
      TR: {
        spawn: [
          { x: 45, y: 86 },
          { x: 50, y: 89 },
          { x: 47, y: 93 },
          { x: 52, y: 83 },
          { x: 47, y: 80 },
        ],
        control: [
          { x: 20, y: 63 },
          { x: 45, y: 62 },
          { x: 51, y: 55 },
          { x: 64, y: 57 },
          { x: 74, y: 74 },
        ],
        exec: [
          { x: 74, y: 42 },
          { x: 77, y: 47 },
          { x: 66, y: 43 },
          { x: 53, y: 48 },
          { x: 31, y: 36 },
        ],
        controlUtils: [{ id: "u-anc-tr-1", kind: "smoke", x: 49, y: 31 }],
        execUtils: [
          { id: "u-anc-tr-2", kind: "smoke", x: 71, y: 28 },
          { id: "u-anc-tr-3", kind: "molotov", x: 76, y: 37 },
          { id: "u-anc-tr-4", kind: "flash", x: 72, y: 49 },
        ],
      },
    },
  },
};

const GENERIC_RADAR_CONFIG: MapRadarConfig = {
  width: 500,
  height: 500,
  maxWidthPx: 540,
  callouts: [
    { label: "A", x: 24, y: 28, kind: "site" },
    { label: "B", x: 76, y: 28, kind: "site" },
    { label: "MID", x: 50, y: 46, kind: "zone" },
    { label: "CT", x: 50, y: 12, kind: "spawn" },
    { label: "TR", x: 50, y: 82, kind: "spawn" },
  ],
  templates: {
    CT: {
      spawn: [
        { x: 30, y: 20 },
        { x: 38, y: 26 },
        { x: 50, y: 22 },
        { x: 64, y: 26 },
        { x: 72, y: 20 },
      ],
      control: [
        { x: 22, y: 34 },
        { x: 34, y: 40 },
        { x: 50, y: 46 },
        { x: 66, y: 40 },
        { x: 78, y: 34 },
      ],
      exec: [
        { x: 20, y: 26 },
        { x: 28, y: 32 },
        { x: 38, y: 30 },
        { x: 34, y: 42 },
        { x: 50, y: 44 },
      ],
      controlUtils: [{ id: "u-gen-ct-1", kind: "smoke", x: 50, y: 48 }],
      execUtils: [
        { id: "u-gen-ct-2", kind: "smoke", x: 18, y: 40 },
        { id: "u-gen-ct-3", kind: "flash", x: 30, y: 36 },
      ],
    },
    TR: {
      spawn: [
        { x: 30, y: 80 },
        { x: 40, y: 82 },
        { x: 50, y: 84 },
        { x: 60, y: 82 },
        { x: 70, y: 80 },
      ],
      control: [
        { x: 26, y: 58 },
        { x: 34, y: 63 },
        { x: 50, y: 56 },
        { x: 56, y: 66 },
        { x: 74, y: 58 },
      ],
      exec: [
        { x: 22, y: 26 },
        { x: 28, y: 34 },
        { x: 36, y: 42 },
        { x: 48, y: 46 },
        { x: 64, y: 50 },
      ],
      controlUtils: [{ id: "u-gen-tr-1", kind: "smoke", x: 50, y: 48 }],
      execUtils: [
        { id: "u-gen-tr-2", kind: "smoke", x: 32, y: 22 },
        { id: "u-gen-tr-3", kind: "molotov", x: 18, y: 28 },
        { id: "u-gen-tr-4", kind: "flash", x: 26, y: 42 },
      ],
    },
  },
};

function getRadarConfig(mapName: string): MapRadarConfig {
  return MAP_RADAR_CONFIG[mapName.toLowerCase()] ?? GENERIC_RADAR_CONFIG;
}

function buildPlayers(coords: Coord[], side: TacticSide): BoardPlayerToken[] {
  const roles = side === "CT" ? DEFAULT_CT_ROLES : DEFAULT_TR_ROLES;
  return coords.map((pt, idx) => ({
    id: idx + 1,
    role: roles[idx] ?? `P${idx + 1}`,
    x: pt.x,
    y: pt.y,
  }));
}

function buildDefaultBoard(mapName: string, side: TacticSide): TacticalBoardData {
  const cfg = getRadarConfig(mapName);
  const tpl = cfg.templates[side];
  return {
    version: 1,
    side,
    steps: [
      {
        id: "step-1",
        name: "Spawn / Início",
        note: "Saída inicial da base e leitura dos melhores spawns.",
        players: buildPlayers(tpl.spawn, side),
        utilities: [],
      },
      {
        id: "step-2",
        name: "Default / Controle",
        note: "Ganho de informação no Meio e preparação das pontas.",
        players: buildPlayers(tpl.control, side),
        utilities: tpl.controlUtils.map((u) => ({ ...u })),
      },
      {
        id: "step-3",
        name: side === "CT" ? "Retake / Fechamento" : "Execute / Pós-plant",
        note:
          side === "CT"
            ? "Sincronize entrada com smoke + flash para retomar o bombsite."
            : "Entrada conjunta após smokes e molotov nos ângulos fortes.",
        players: buildPlayers(tpl.exec, side),
        utilities: tpl.execUtils.map((u) => ({ ...u })),
      },
    ],
  };
}

function clampCoord(val: number): number {
  if (!Number.isFinite(val)) return 50;
  return Math.max(4, Math.min(96, Math.round(val * 10) / 10));
}

function parseBoardJson(
  raw: string | undefined,
  mapName: string,
  fallbackSide: TacticSide
): TacticalBoardData {
  if (!raw || !raw.trim()) {
    return buildDefaultBoard(mapName, fallbackSide);
  }
  try {
    const parsed = JSON.parse(raw) as Partial<TacticalBoardData>;
    if (!Array.isArray(parsed.steps) || parsed.steps.length === 0) {
      return buildDefaultBoard(mapName, fallbackSide);
    }
    const side: TacticSide =
      parsed.side === "TR" ? "TR" : parsed.side === "CT" ? "CT" : fallbackSide;
    const cfg = getRadarConfig(mapName);
    const defaultSpawn = buildPlayers(cfg.templates[side].spawn, side);
    const steps: BoardKeyframe[] = parsed.steps.map((s, idx) => ({
      id: typeof s?.id === "string" && s.id.trim() ? s.id : `step-${idx + 1}`,
      name: typeof s?.name === "string" && s.name.trim() ? s.name : `Passo ${idx + 1}`,
      note: typeof s?.note === "string" ? s.note : "",
      players:
        Array.isArray(s?.players) && s.players.length > 0
          ? s.players.slice(0, 5).map((p, pIdx) => ({
              id: typeof p?.id === "number" ? p.id : pIdx + 1,
              role: typeof p?.role === "string" ? p.role : `P${pIdx + 1}`,
              x: clampCoord(Number(p?.x)),
              y: clampCoord(Number(p?.y)),
            }))
          : defaultSpawn.map((p) => ({ ...p })),
      utilities: Array.isArray(s?.utilities)
        ? s.utilities.map((u, uIdx) => ({
            id: typeof u?.id === "string" && u.id.trim() ? u.id : `u-${idx}-${uIdx}`,
            kind:
              u?.kind === "flash" || u?.kind === "molotov" || u?.kind === "smoke"
                ? u.kind
                : "smoke",
            x: clampCoord(Number(u?.x)),
            y: clampCoord(Number(u?.y)),
          }))
        : [],
    }));
    return { version: 1, side, steps };
  } catch {
    return buildDefaultBoard(mapName, fallbackSide);
  }
}

// Fallback esquemático SVG utilizado apenas quando o PNG real não existir em public/radars/.
function getFallbackBlueprintPaths(mapName: string): string[] {
  switch (mapName.toLowerCase()) {
    case "de_mirage":
      return [
        "M14,12 H34 V32 H14 Z",
        "M44,72 H64 V92 H44 Z",
        "M48,26 H68 V64 H48 Z",
        "M14,32 V78 H44",
        "M68,20 H88 V86 H64",
      ];
    case "de_inferno":
      return [
        "M40,10 H58 V28 H40 Z",
        "M72,62 H90 V84 H72 Z",
        "M42,28 V74 H72",
        "M8,64 H42 V84 H8 Z",
        "M58,20 H88 V62",
      ];
    case "de_dust2":
      return [
        "M12,8 H32 V26 H12 Z",
        "M70,8 H90 V26 H70 Z",
        "M42,24 H54 V78 H42 Z",
        "M12,26 V72 H42",
        "M90,26 V68 H54",
        "M26,78 H64 V94 H26 Z",
      ];
    case "de_nuke":
      return [
        "M10,10 H90 V46 H10 Z",
        "M46,16 H66 V36 H46 Z",
        "M10,54 H90 V94 H10 Z",
        "M46,64 H66 V84 H46 Z",
      ];
    case "de_ancient":
      return [
        "M20,14 H38 V32 H20 Z",
        "M68,32 H86 V50 H68 Z",
        "M40,26 H60 V68 H40 Z",
        "M18,32 V68 H40",
        "M60,50 H84 V78",
        "M38,76 H62 V94 H38 Z",
      ];
    default:
      return [
        "M14,18 H34 V38 H14 Z",
        "M66,18 H86 V38 H66 Z",
        "M40,24 H60 V70 H40 Z",
        "M20,38 V68 H40",
        "M80,38 V68 H60",
        "M28,74 H72 V88 H28 Z",
      ];
  }
}

function UtilityIcon({ kind, className }: { kind: UtilityMarkerKind; className?: string }) {
  if (kind === "smoke") {
    return (
      <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
        <path
          d="M7.5 17.5h9a4 4 0 0 0 .8-7.92A5.5 5.5 0 0 0 6.8 8.3a3.7 3.7 0 0 0 .7 9.2Z"
          fill="rgba(231, 229, 228, 0.32)"
          stroke="rgba(245, 245, 244, 0.85)"
          strokeWidth="1.4"
          strokeDasharray="2.6 1.8"
          strokeLinejoin="round"
        />
      </svg>
    );
  }
  if (kind === "flash") {
    return (
      <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
        <path
          d="M12 2.5 14.3 9.2 21 12l-6.7 2.8L12 21.5l-2.3-6.7L3 12l6.7-2.8Z"
          fill="#fef3c7"
          stroke="#f59e0b"
          strokeWidth="1.4"
          strokeLinejoin="round"
        />
        <circle cx="12" cy="12" r="2.2" fill="#ffffff" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 24 24" className={className} aria-hidden="true">
      <path
        d="M12.6 2.8c.5 3.1-1.1 5-2.6 6.7-1.1 1.2-2.2 2.4-2.2 4.4A4.6 4.6 0 0 0 12.4 19a4.5 4.5 0 0 0 4.5-4.7c0-2.6-1.4-4.7-2.7-6.3-.1 1.5-.8 2.5-1.7 3 .6-2.4.8-5.1.1-8.2Z"
        fill="#fb923c"
        stroke="#ffedd5"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
      <path
        d="M12.2 12.4c-1 .9-1.6 1.9-1.6 3.1a1.9 1.9 0 0 0 3.8 0c0-1.2-.8-2.2-2.2-3.1Z"
        fill="#fef08a"
      />
    </svg>
  );
}

interface TrailStyle {
  dash: string;
  opacity: number;
  width: number;
  color: string;
}

function getTrailStyle(playerId: number, side: TacticSide): TrailStyle {
  const ctColors = ["#7cc0f5", "#93c5fd", "#60a5fa", "#38bdf8", "#a5d8ff"];
  const trColors = ["#f2c46d", "#fbbf24", "#f59e0b", "#fdba74", "#fde68a"];
  const dashes = ["1.6 1.1", "3.2 1.2", "0.9 1.1", "3.0 1.0 0.8 1.0", "2.2 1.8"];
  const idx = Math.max(0, (playerId - 1) % 5);
  return {
    dash: dashes[idx],
    opacity: 0.72,
    width: idx === 0 ? 0.65 : 0.56,
    color: side === "CT" ? ctColors[idx] : trColors[idx],
  };
}

function avoidPlayerOverlap(
  pt: Coord,
  players: BoardPlayerToken[],
  kind: UtilityMarkerKind
): Coord {
  if (kind === "smoke") return pt;
  for (const p of players) {
    const dx = pt.x - p.x;
    const dy = pt.y - p.y;
    const dist = Math.hypot(dx, dy);
    if (dist < 3.5) {
      const shiftX = dx >= 0 ? 4.2 : -4.2;
      const shiftY = dy >= 0 ? 3.2 : -3.2;
      return { x: clampCoord(p.x + shiftX), y: clampCoord(p.y + shiftY) };
    }
  }
  return pt;
}

export function TacticalBoard({
  tactics,
  selectedTacticId,
  onSelectTactic,
  onSaveBoard,
}: TacticalBoardProps) {
  const safeTactics = Array.isArray(tactics) ? tactics : [];
  const activeTactic =
    safeTactics.find((t) => t.id === selectedTacticId) ?? safeTactics[0] ?? null;

  const initialMap = activeTactic?.map ?? "de_mirage";
  const initialSide: TacticSide = activeTactic?.side === "TR" ? "TR" : "CT";

  const [board, setBoard] = useState<TacticalBoardData>(() =>
    buildDefaultBoard(initialMap, initialSide)
  );
  const [stepIndex, setStepIndex] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [saving, setSaving] = useState(false);
  const [showCallouts, setShowCallouts] = useState(true);
  const [utilitiesOnTop, setUtilitiesOnTop] = useState(false);
  const [selectedTokenKey, setSelectedTokenKey] = useState<string | null>(null);
  const [saveNotice, setSaveNotice] = useState<{ tone: "ok" | "error"; text: string } | null>(
    null
  );
  const [radarImgFailed, setRadarImgFailed] = useState(false);
  const [draggingKey, setDraggingKey] = useState<string | null>(null);

  const stageRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setPlaying(false);
    setStepIndex(0);
    setDirty(false);
    setSaveNotice(null);
    setRadarImgFailed(false);
    setSelectedTokenKey(null);
    if (activeTactic) {
      setBoard(parseBoardJson(activeTactic.boardJson, activeTactic.map, activeTactic.side));
    }
  }, [activeTactic?.id, activeTactic?.map, activeTactic?.side, activeTactic?.boardJson]);

  useEffect(() => {
    if (!playing) return;
    if (board.steps.length <= 1) {
      setPlaying(false);
      return;
    }
    const timer = window.setInterval(() => {
      setStepIndex((curr) => {
        if (curr >= board.steps.length - 1) {
          setPlaying(false);
          return curr;
        }
        return curr + 1;
      });
    }, 1250);
    return () => window.clearInterval(timer);
  }, [playing, board.steps.length]);

  const currentStep = board.steps[stepIndex] ?? board.steps[0];
  const prevStep = stepIndex > 0 ? board.steps[stepIndex - 1] : null;
  const side: TacticSide = activeTactic?.side === "TR" ? "TR" : "CT";
  const mapName = activeTactic?.map ?? "de_mirage";
  const radarCfg = getRadarConfig(mapName);
  const fallbackPaths = getFallbackBlueprintPaths(mapName);

  const playerTokenSize = radarCfg.compactTokens
    ? "h-6 w-6 text-[10px]"
    : "h-7 w-7 text-[11px]";
  const smokeCloudSize = radarCfg.compactTokens ? "h-10 w-10" : "h-12 w-12";
  const utilIconSize = radarCfg.compactTokens ? "h-5 w-5" : "h-6 w-6";

  function updateCurrentStep(updater: (step: BoardKeyframe) => BoardKeyframe) {
    setBoard((prev) => ({
      ...prev,
      steps: prev.steps.map((s, idx) => (idx === stepIndex ? updater(s) : s)),
    }));
    setDirty(true);
    setSaveNotice(null);
  }

  function pointerToPct(e: ReactPointerEvent<HTMLDivElement | HTMLButtonElement>) {
    const rect = stageRef.current?.getBoundingClientRect();
    if (!rect || rect.width <= 0 || rect.height <= 0) return null;
    const x = ((e.clientX - rect.left) / rect.width) * 100;
    const y = ((e.clientY - rect.top) / rect.height) * 100;
    return { x: clampCoord(x), y: clampCoord(y) };
  }

  function startDrag(key: string, e: ReactPointerEvent<HTMLButtonElement>) {
    if (playing) setPlaying(false);
    e.stopPropagation();
    setSelectedTokenKey(key);
    e.currentTarget.setPointerCapture(e.pointerId);
    setDraggingKey(key);
  }

  function movePlayer(playerId: number, e: ReactPointerEvent<HTMLButtonElement>) {
    if (draggingKey !== `p-${playerId}`) return;
    const pt = pointerToPct(e);
    if (!pt) return;
    updateCurrentStep((step) => ({
      ...step,
      players: step.players.map((p) =>
        p.id === playerId ? { ...p, x: pt.x, y: pt.y } : p
      ),
    }));
  }

  function moveUtility(utilId: string, e: ReactPointerEvent<HTMLButtonElement>) {
    if (draggingKey !== `u-${utilId}`) return;
    const pt = pointerToPct(e);
    if (!pt) return;
    updateCurrentStep((step) => ({
      ...step,
      utilities: step.utilities.map((u) =>
        u.id === utilId ? { ...u, x: pt.x, y: pt.y } : u
      ),
    }));
  }

  function endDrag() {
    if (draggingKey && draggingKey.startsWith("u-")) {
      const utilId = draggingKey.slice(2);
      const util = currentStep.utilities.find((u) => u.id === utilId);
      if (util && util.kind !== "smoke") {
        const adjusted = avoidPlayerOverlap({ x: util.x, y: util.y }, currentStep.players, util.kind);
        if (adjusted.x !== util.x || adjusted.y !== util.y) {
          updateCurrentStep((step) => ({
            ...step,
            utilities: step.utilities.map((u) =>
              u.id === utilId ? { ...u, x: adjusted.x, y: adjusted.y } : u
            ),
          }));
        }
      }
    }
    setDraggingKey(null);
  }

  function handleAddUtility(kind: UtilityMarkerKind) {
    if (playing) setPlaying(false);
    const id = `u-${Date.now()}-${Math.floor(Math.random() * 1000)}`;
    const anchor = currentStep.players[0] ?? { x: 50, y: 50 };
    const offset = (currentStep.utilities.length % 5) * 3.5;
    const rawPos = {
      x: clampCoord(anchor.x + 7 + offset),
      y: clampCoord(anchor.y - 5 + offset),
    };
    const safePos = avoidPlayerOverlap(rawPos, currentStep.players, kind);
    updateCurrentStep((step) => ({
      ...step,
      utilities: [
        ...step.utilities,
        { id, kind, x: safePos.x, y: safePos.y },
      ],
    }));
    setSelectedTokenKey(`u-${id}`);
  }

  function handleRemoveUtility(utilId: string) {
    updateCurrentStep((step) => ({
      ...step,
      utilities: step.utilities.filter((u) => u.id !== utilId),
    }));
  }

  function handleUpdateRole(playerId: number, role: string) {
    setBoard((prev) => ({
      ...prev,
      steps: prev.steps.map((s) => ({
        ...s,
        players: s.players.map((p) => (p.id === playerId ? { ...p, role } : p)),
      })),
    }));
    setDirty(true);
    setSaveNotice(null);
  }

  function handleAddStep() {
    setPlaying(false);
    const clonePlayers = currentStep.players.map((p) => ({ ...p }));
    const newStep: BoardKeyframe = {
      id: `step-${Date.now()}`,
      name: `Passo ${board.steps.length + 1}`,
      note: "",
      players: clonePlayers,
      utilities: [],
    };
    const nextSteps = [...board.steps, newStep];
    setBoard((prev) => ({ ...prev, steps: nextSteps }));
    setStepIndex(nextSteps.length - 1);
    setDirty(true);
    setSaveNotice(null);
  }

  function handleDuplicateStep() {
    setPlaying(false);
    const dup: BoardKeyframe = {
      id: `step-${Date.now()}`,
      name: `${currentStep.name} (cópia)`,
      note: currentStep.note ?? "",
      players: currentStep.players.map((p) => ({ ...p })),
      utilities: currentStep.utilities.map((u, idx) => ({
        ...u,
        id: `u-dup-${Date.now()}-${idx}`,
      })),
    };
    const nextSteps = [...board.steps];
    nextSteps.splice(stepIndex + 1, 0, dup);
    setBoard((prev) => ({ ...prev, steps: nextSteps }));
    setStepIndex(stepIndex + 1);
    setDirty(true);
    setSaveNotice(null);
  }

  function handleRemoveStep() {
    if (board.steps.length <= 1) return;
    setPlaying(false);
    const nextSteps = board.steps.filter((_, idx) => idx !== stepIndex);
    setBoard((prev) => ({ ...prev, steps: nextSteps }));
    setStepIndex(Math.max(0, Math.min(stepIndex, nextSteps.length - 1)));
    setDirty(true);
    setSaveNotice(null);
  }

  function handleTogglePlay() {
    if (board.steps.length <= 1) return;
    if (!playing && stepIndex >= board.steps.length - 1) {
      setStepIndex(0);
    }
    setPlaying((v) => !v);
  }

  async function handleSave() {
    if (!activeTactic) return;
    setSaving(true);
    setSaveNotice(null);
    try {
      const payload: TacticalBoardData = {
        ...board,
        version: 1,
        side: activeTactic.side,
      };
      await onSaveBoard(activeTactic, JSON.stringify(payload));
      setDirty(false);
      setSaveNotice({ tone: "ok", text: "Quadro tático salvo no banco local." });
    } catch (err) {
      const msg = err instanceof Error ? err.message : "Falha ao salvar quadro tático.";
      setSaveNotice({ tone: "error", text: msg });
    } finally {
      setSaving(false);
    }
  }

  if (!activeTactic) {
    return (
      <div className="hud-panel rounded-lg border-dashed border-stone-700 p-8 text-center text-xs text-stone-400">
        Selecione ou crie pelo menos uma tática no Playbook para abrir o Quadro Tático 2D.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* Seleção da tática + ações de utilitária e salvamento */}
      <div className="hud-panel flex flex-wrap items-end justify-between gap-3 rounded-lg p-3.5">
        <div className="min-w-[260px] flex-1">
          <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
            Tática no quadro
          </label>
          <select
            value={activeTactic.id}
            onChange={(e) => onSelectTactic(Number(e.target.value))}
            className="w-full rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
          >
            {safeTactics.map((t) => (
              <option key={t.id} value={t.id}>
                [{t.side}] {t.map} · {t.category} — {t.title}
                {t.boardJson ? " ★" : ""}
              </option>
            ))}
          </select>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => handleAddUtility("smoke")}
            className="rounded border border-stone-500/60 bg-stone-700/40 px-2.5 py-1.5 text-[11px] font-semibold text-stone-200 hover:bg-stone-700/70"
          >
            + Smoke
          </button>
          <button
            type="button"
            onClick={() => handleAddUtility("flash")}
            className="rounded border border-amber-200/60 bg-amber-100/15 px-2.5 py-1.5 text-[11px] font-semibold text-amber-200 hover:bg-amber-100/25"
          >
            + Flash
          </button>
          <button
            type="button"
            onClick={() => handleAddUtility("molotov")}
            className="inline-flex items-center gap-1 rounded border border-orange-400/60 bg-orange-500/15 px-2.5 py-1.5 text-[11px] font-semibold text-orange-200 hover:bg-orange-500/25"
          >
            <Flame className="h-3 w-3" />
            Molotov
          </button>
          <button
            type="button"
            disabled={saving}
            onClick={() => void handleSave()}
            className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97] disabled:opacity-60"
          >
            {saving ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Save className="h-3.5 w-3.5" />
            )}
            {dirty ? "Salvar quadro *" : "Salvar quadro"}
          </button>
        </div>
      </div>

      {saveNotice && (
        <div
          className={`rounded-md border px-3 py-2 text-xs ${
            saveNotice.tone === "ok"
              ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
              : "border-red-500/40 bg-red-500/10 text-red-300"
          }`}
        >
          {saveNotice.text}
        </div>
      )}

      {/* Área principal: Radar 2D + Editor de passos */}
      <div className="grid gap-4 lg:grid-cols-[1fr_300px]">
        <section className="hud-panel space-y-3 rounded-lg p-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <span
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-semibold uppercase ${
                  side === "CT"
                    ? "border-[#5ea8e6]/45 bg-[#5ea8e6]/15 text-[#7cc0f5]"
                    : "border-[#e5a93c]/45 bg-[#e5a93c]/15 text-[#f2c46d]"
                }`}
              >
                {side === "CT" ? (
                  <CtShieldIcon className="h-3 w-3" />
                ) : (
                  <TrStarIcon className="h-3 w-3" />
                )}
                {side}
              </span>
              <span className="font-semibold text-stone-100">{mapName}</span>
              <span className="text-stone-500">·</span>
              <span className="text-stone-300">
                Passo {stepIndex + 1}/{board.steps.length}: <strong>{currentStep.name}</strong>
              </span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <button
                type="button"
                onClick={() => setUtilitiesOnTop((v) => !v)}
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                  utilitiesOnTop
                    ? "border-[#e5a93c]/55 bg-[#e5a93c]/15 text-[#f2c46d]"
                    : "border-stone-700 bg-[#121110] text-stone-400 hover:text-stone-200"
                }`}
                title="Trazer todas as utilitárias para a camada da frente"
              >
                <Layers className="h-3 w-3" />
                {utilitiesOnTop ? "Utilitárias à frente" : "Focar utilitárias"}
              </button>
              <button
                type="button"
                onClick={() => setShowCallouts((v) => !v)}
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[11px] font-semibold transition-colors ${
                  showCallouts
                    ? "border-[#c8a97e]/50 bg-[#c8a97e]/15 text-[#e6cfab]"
                    : "border-stone-700 bg-[#121110] text-stone-400 hover:text-stone-200"
                }`}
                title="Mostrar ou ocultar callouts e zonas de referência"
              >
                {showCallouts ? <Eye className="h-3 w-3" /> : <EyeOff className="h-3 w-3" />}
                Callouts
              </button>
            </div>
          </div>

          {/* Moldura escura com proporção exata da imagem do radar (sem cortes via object-contain) */}
          <div className="flex items-center justify-center rounded-lg border border-stone-800/90 bg-[#100f0d] p-2.5 sm:p-3">
            <div
              ref={stageRef}
              onClick={() => setSelectedTokenKey(null)}
              style={{
                aspectRatio: `${radarCfg.width} / ${radarCfg.height}`,
                maxWidth: `${radarCfg.maxWidthPx}px`,
              }}
              className={`relative w-full select-none overflow-hidden rounded-md border ${
                radarImgFailed
                  ? "border-stone-700/90 bg-[#12110f]"
                  : "border-[#c8a97e]/30 bg-[#857e72]"
              }`}
            >
              {/* PNG real: mix-blend-multiply neutraliza o fundo branco sólido no tema escuro preservando bombsites/hachuras */}
              {!radarImgFailed && (
                <img
                  src={`/radars/${mapName.toLowerCase()}.png`}
                  alt={`Radar de ${mapName}`}
                  onError={() => setRadarImgFailed(true)}
                  className="pointer-events-none absolute inset-0 h-full w-full object-contain mix-blend-multiply brightness-[1.18] contrast-[1.08] saturate-[1.35]"
                />
              )}

              {/* Fallback SVG esquemático apenas quando o PNG não existir */}
              {radarImgFailed && (
                <svg
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                  className="pointer-events-none absolute inset-0 h-full w-full"
                  aria-hidden="true"
                >
                  <defs>
                    <pattern id="tactical-grid" width="10" height="10" patternUnits="userSpaceOnUse">
                      <path
                        d="M 10 0 L 0 0 0 10"
                        fill="none"
                        stroke="#2a2621"
                        strokeWidth="0.3"
                      />
                    </pattern>
                  </defs>
                  <rect width="100" height="100" fill="#12110f" />
                  <rect width="100" height="100" fill="url(#tactical-grid)" />
                  {fallbackPaths.map((d, idx) => (
                    <path
                      key={idx}
                      d={d}
                      fill={idx < 2 ? "rgba(200,169,126,0.1)" : "rgba(200,169,126,0.03)"}
                      stroke="#6b5e4c"
                      strokeWidth="0.9"
                      strokeLinejoin="round"
                    />
                  ))}
                </svg>
              )}

              {/* Divisória sutil de andares no de_nuke */}
              {showCallouts && radarCfg.floorDividerY && radarCfg.floorLabels && (
                <>
                  <div
                    style={{ top: `${radarCfg.floorDividerY}%` }}
                    className="pointer-events-none absolute inset-x-2 border-t border-dashed border-stone-900/45"
                  />
                  <span className="pointer-events-none absolute left-2 top-1.5 rounded bg-black/70 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.08em] text-[#f2c46d]">
                    {radarCfg.floorLabels.top}
                  </span>
                  <span
                    style={{ top: `${radarCfg.floorDividerY + 1.5}%` }}
                    className="pointer-events-none absolute left-2 rounded bg-black/70 px-1.5 py-0.5 text-[9px] font-bold uppercase tracking-[0.08em] text-[#7cc0f5]"
                  >
                    {radarCfg.floorLabels.bottom}
                  </span>
                </>
              )}

              {/* Callouts opcionais (não bloqueiam o drag) */}
              {showCallouts &&
                radarCfg.callouts.map((c, idx) => (
                  <span
                    key={`${c.label}-${idx}`}
                    style={{ left: `${c.x}%`, top: `${c.y}%` }}
                    className={`pointer-events-none absolute -translate-x-1/2 -translate-y-1/2 rounded px-1 py-0.5 font-bold leading-none ${
                      c.kind === "site"
                        ? "bg-black/75 text-[11px] text-[#f2c46d] ring-1 ring-[#e5a93c]/45"
                        : c.kind === "spawn"
                          ? "bg-black/70 text-[9px] text-stone-100"
                          : "bg-black/55 text-[8px] tracking-[0.04em] text-stone-200"
                    }`}
                  >
                    {c.label}
                  </span>
                ))}

              {/* Trajetória diferenciada por jogador (1–5) vinda do passo anterior */}
              {prevStep && (
                <svg
                  viewBox="0 0 100 100"
                  preserveAspectRatio="none"
                  className="pointer-events-none absolute inset-0 z-10 h-full w-full"
                  aria-hidden="true"
                >
                  {currentStep.players.map((p) => {
                    const prev = prevStep.players.find((pp) => pp.id === p.id);
                    if (!prev || (Math.abs(prev.x - p.x) < 1 && Math.abs(prev.y - p.y) < 1)) {
                      return null;
                    }
                    const trail = getTrailStyle(p.id, side);
                    const isFocused = selectedTokenKey === `p-${p.id}`;
                    const lineOpacity = selectedTokenKey
                      ? isFocused
                        ? 0.95
                        : 0.25
                      : trail.opacity;
                    return (
                      <g key={`path-${p.id}`} opacity={lineOpacity}>
                        <circle
                          cx={prev.x}
                          cy={prev.y}
                          r={isFocused ? 0.9 : 0.65}
                          fill={trail.color}
                        />
                        <line
                          x1={prev.x}
                          y1={prev.y}
                          x2={p.x}
                          y2={p.y}
                          stroke={trail.color}
                          strokeWidth={isFocused ? trail.width + 0.28 : trail.width}
                          strokeDasharray={trail.dash}
                          strokeLinecap="round"
                        />
                      </g>
                    );
                  })}
                </svg>
              )}

              {/* Utilitárias: Smoke translúcida sob jogadores por padrão; Flash/Molotov acima dos tokens 1–5 */}
              {currentStep.utilities.map((u) => {
                const tokenKey = `u-${u.id}`;
                const isDragging = draggingKey === tokenKey;
                const isSelected = selectedTokenKey === tokenKey;
                const zIndex =
                  isDragging || isSelected
                    ? 40
                    : utilitiesOnTop
                      ? 35
                      : u.kind === "smoke"
                        ? 15
                        : 30;
                const isSmoke = u.kind === "smoke";
                return (
                  <div
                    key={u.id}
                    style={{
                      left: `${u.x}%`,
                      top: `${u.y}%`,
                      zIndex,
                      transition: isDragging
                        ? "none"
                        : "left 850ms cubic-bezier(0.22, 1, 0.36, 1), top 850ms cubic-bezier(0.22, 1, 0.36, 1)",
                    }}
                    className="group absolute -translate-x-1/2 -translate-y-1/2"
                  >
                    <button
                      type="button"
                      onPointerDown={(e) => startDrag(tokenKey, e)}
                      onPointerMove={(e) => moveUtility(u.id, e)}
                      onPointerUp={endDrag}
                      onPointerCancel={endDrag}
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedTokenKey(tokenKey);
                      }}
                      className={`flex cursor-grab items-center justify-center rounded-full transition-transform active:cursor-grabbing ${
                        isSmoke
                          ? `${smokeCloudSize} border border-dashed border-stone-200/75 bg-stone-200/25 shadow-sm backdrop-blur-[1px]`
                          : `${utilIconSize} border shadow-md ${
                              u.kind === "flash"
                                ? "border-amber-200/90 bg-stone-950/70"
                                : "border-orange-400/85 bg-stone-950/70"
                            }`
                      } ${isSelected ? "ring-2 ring-[#f2c46d]/80" : ""}`}
                      title={`Arraste (${u.kind})`}
                    >
                      {!isSmoke && (
                        <UtilityIcon
                          kind={u.kind}
                          className={radarCfg.compactTokens ? "h-3.5 w-3.5" : "h-4 w-4"}
                        />
                      )}
                    </button>
                    <button
                      type="button"
                      onClick={() => handleRemoveUtility(u.id)}
                      aria-label={`Remover ${u.kind}`}
                      className={`absolute -right-1.5 -top-1.5 h-4 w-4 items-center justify-center rounded-full bg-red-600 text-white shadow ${
                        isSelected ? "flex" : "hidden group-hover:flex"
                      }`}
                    >
                      <X className="h-2.5 w-2.5" />
                    </button>
                  </div>
                );
              })}

              {/* Jogadores 1–5 (tokens compactos com rótulo não intrusivo só em hover/seleção) */}
              {currentStep.players.map((p) => {
                const tokenKey = `p-${p.id}`;
                const isDragging = draggingKey === tokenKey;
                const isSelected = selectedTokenKey === tokenKey;
                const hideLabel = draggingKey !== null || playing;
                const tokenColor =
                  side === "CT"
                    ? "border-[#9ad0fa] bg-[#173f63] text-white"
                    : "border-[#f6d38b] bg-[#8f5e14] text-white";
                return (
                  <button
                    key={p.id}
                    type="button"
                    onPointerDown={(e) => startDrag(tokenKey, e)}
                    onPointerMove={(e) => movePlayer(p.id, e)}
                    onPointerUp={endDrag}
                    onPointerCancel={endDrag}
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedTokenKey(tokenKey);
                    }}
                    style={{
                      left: `${p.x}%`,
                      top: `${p.y}%`,
                      zIndex: isDragging ? 50 : isSelected ? 30 : 20,
                      transition: isDragging
                        ? "none"
                        : "left 850ms cubic-bezier(0.22, 1, 0.36, 1), top 850ms cubic-bezier(0.22, 1, 0.36, 1)",
                    }}
                    title={`${p.id}. ${p.role || `P${p.id}`}`}
                    className="group absolute flex -translate-x-1/2 -translate-y-1/2 cursor-grab items-center justify-center active:cursor-grabbing"
                  >
                    <span
                      className={`flex items-center justify-center rounded-full border-[1.5px] font-bold shadow-md ${playerTokenSize} ${tokenColor} ${
                        isSelected ? "ring-2 ring-[#f2c46d]/85" : ""
                      }`}
                    >
                      {p.id}
                    </span>
                    <span
                      className={`pointer-events-none absolute left-1/2 top-full mt-0.5 max-w-[78px] -translate-x-1/2 truncate rounded bg-black/85 px-1.5 py-0.5 text-[9px] font-semibold leading-none text-stone-100 shadow transition-opacity ${
                        hideLabel
                          ? "opacity-0"
                          : isSelected
                            ? "opacity-100"
                            : "opacity-0 group-hover:opacity-100 group-focus-visible:opacity-100"
                      }`}
                    >
                      {p.role || `P${p.id}`}
                    </span>
                  </button>
                );
              })}
            </div>
          </div>

          <p className="text-center text-[11px] text-stone-500">
            Arraste os tokens 1–5 e utilitárias sobre o radar ({radarCfg.width}×{radarCfg.height}px
            {radarImgFailed ? " · modo esquemático offline" : ""}).
          </p>

          {/* Controles de reprodução */}
          <div className="flex flex-wrap items-center justify-center gap-2 border-t border-stone-800/80 pt-2.5">
            <button
              type="button"
              onClick={() => {
                setPlaying(false);
                setStepIndex(0);
              }}
              className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs font-semibold text-stone-300 hover:border-[#c8a97e]"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              Reset
            </button>
            <button
              type="button"
              disabled={stepIndex <= 0}
              onClick={() => {
                setPlaying(false);
                setStepIndex((i) => Math.max(0, i - 1));
              }}
              className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs font-semibold text-stone-200 hover:border-[#c8a97e] disabled:opacity-45"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Anterior
            </button>
            <button
              type="button"
              disabled={board.steps.length <= 1}
              onClick={handleTogglePlay}
              className="inline-flex items-center gap-1.5 rounded-md bg-[#e5a93c] px-4 py-1.5 text-xs font-bold text-stone-950 transition-colors hover:bg-[#f2c46d] disabled:opacity-45"
            >
              {playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              {playing ? "Pausar" : "Play"}
            </button>
            <button
              type="button"
              disabled={stepIndex >= board.steps.length - 1}
              onClick={() => {
                setPlaying(false);
                setStepIndex((i) => Math.min(board.steps.length - 1, i + 1));
              }}
              className="inline-flex items-center gap-1 rounded border border-stone-700 bg-[#121110] px-2.5 py-1.5 text-xs font-semibold text-stone-200 hover:border-[#c8a97e] disabled:opacity-45"
            >
              Próximo
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </section>

        {/* Painel lateral: Keyframes e funções 1–5 */}
        <aside className="space-y-3">
          <div className="hud-panel space-y-2.5 rounded-lg p-3.5">
            <div className="flex items-center justify-between">
              <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                Passos (Keyframes)
              </h3>
              <button
                type="button"
                onClick={handleAddStep}
                className="inline-flex items-center gap-1 rounded border border-[#c8a97e]/45 bg-[#c8a97e]/12 px-2 py-0.5 text-[10px] font-semibold text-[#e6cfab] hover:bg-[#c8a97e]/20"
              >
                <Plus className="h-3 w-3" />
                Passo
              </button>
            </div>

            <div className="space-y-1">
              {board.steps.map((s, idx) => {
                const active = idx === stepIndex;
                return (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setPlaying(false);
                      setStepIndex(idx);
                    }}
                    className={`flex w-full items-center justify-between rounded border px-2.5 py-1.5 text-left text-xs transition-colors ${
                      active
                        ? "border-[#e5a93c]/60 bg-[#e5a93c]/15 font-semibold text-[#f2c46d]"
                        : "border-stone-800 bg-[#121110]/70 text-stone-300 hover:border-stone-600"
                    }`}
                  >
                    <span className="truncate">
                      {idx + 1}. {s.name}
                    </span>
                    <span className="tabular-nums text-[10px] text-stone-500">
                      {s.utilities.length} util
                    </span>
                  </button>
                );
              })}
            </div>

            <div className="flex gap-1.5 pt-1">
              <button
                type="button"
                onClick={handleDuplicateStep}
                className="inline-flex flex-1 items-center justify-center gap-1 rounded border border-stone-700 bg-[#121110] px-2 py-1 text-[11px] font-semibold text-stone-300 hover:border-[#c8a97e]"
              >
                <Copy className="h-3 w-3" />
                Duplicar
              </button>
              <button
                type="button"
                disabled={board.steps.length <= 1}
                onClick={handleRemoveStep}
                className="inline-flex flex-1 items-center justify-center gap-1 rounded border border-stone-700 bg-[#121110] px-2 py-1 text-[11px] font-semibold text-stone-400 hover:border-red-500/50 hover:text-red-300 disabled:opacity-45"
              >
                <Trash2 className="h-3 w-3" />
                Remover
              </button>
            </div>

            <div className="space-y-2 border-t border-stone-800/80 pt-2.5">
              <div>
                <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                  Nome do passo
                </label>
                <input
                  type="text"
                  value={currentStep.name}
                  onChange={(e) =>
                    updateCurrentStep((s) => ({ ...s, name: e.target.value }))
                  }
                  className="w-full rounded border border-stone-700 bg-[#121110] px-2 py-1 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                />
              </div>
              <div>
                <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                  Nota rápida
                </label>
                <textarea
                  rows={2}
                  value={currentStep.note ?? ""}
                  onChange={(e) =>
                    updateCurrentStep((s) => ({ ...s, note: e.target.value }))
                  }
                  placeholder="Tempo, call ou gatilho..."
                  className="w-full rounded border border-stone-700 bg-[#121110] px-2 py-1 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div className="hud-panel space-y-2 rounded-lg p-3.5">
            <h3 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
              Funções dos jogadores (1–5)
            </h3>
            <div className="space-y-1.5">
              {currentStep.players.map((p) => (
                <div key={p.id} className="flex items-center gap-2">
                  <span
                    className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-[11px] font-bold ${
                      side === "CT"
                        ? "bg-[#173f63] text-[#9ad0fa]"
                        : "bg-[#8f5e14] text-[#f6d38b]"
                    }`}
                  >
                    {p.id}
                  </span>
                  <input
                    type="text"
                    value={p.role}
                    onChange={(e) => handleUpdateRole(p.id, e.target.value)}
                    className="w-full rounded border border-stone-800 bg-[#121110] px-2 py-1 text-xs text-stone-100 focus:border-[#c8a97e] focus:outline-none"
                    placeholder={`Função P${p.id}`}
                  />
                </div>
              ))}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
}
