import {
  ChevronLeft,
  ChevronRight,
  Crosshair,
  Gamepad2,
  Home,
  Map as MapIcon,
  PiggyBank,
  Target,
} from "lucide-react";
import type { CoachSectionKey, PlayerIdentity } from "../types/coach";
import { TacticalRadarIcon } from "./TacticalIcons";

interface SidebarProps {
  collapsed: boolean;
  onToggleCollapse: () => void;
  section: CoachSectionKey;
  onSelectSection: (section: CoachSectionKey) => void;
  players: PlayerIdentity[];
  selectedSteamId: string;
  onSelectPlayer: (steamId: string) => void;
  maps: string[];
  selectedMap: string;
  onSelectMap: (mapName: string) => void;
}

const NAV_ITEMS: { key: CoachSectionKey; label: string; icon: typeof Home }[] = [
  { key: "inicio", label: "Início do Coach", icon: Home },
  { key: "treino", label: "Plano de Treino", icon: Target },
  { key: "combate", label: "Combate & Mira", icon: Crosshair },
  { key: "economia", label: "Economia & Granadas", icon: PiggyBank },
  { key: "partidas", label: "Partidas", icon: Gamepad2 },
  { key: "mapa", label: "Leitura de Mapa", icon: MapIcon },
];

export function Sidebar({
  collapsed,
  onToggleCollapse,
  section,
  onSelectSection,
  players,
  selectedSteamId,
  onSelectPlayer,
  maps,
  selectedMap,
  onSelectMap,
}: SidebarProps) {
  return (
    <aside
      className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-slate-800/80 bg-[#0f141c]/95 backdrop-blur-md transition-all ${
        collapsed ? "w-16" : "w-64"
      }`}
    >
      <div className="flex items-center justify-between border-b border-slate-800/80 px-3 py-3.5">
        {!collapsed && (
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#5ea8e6]/35 bg-[#5ea8e6]/12 text-[#7cc0f5]">
              <TacticalRadarIcon className="h-4.5 w-4.5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wide text-slate-100">
                CS2 Evolution
              </div>
              <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#5ea8e6]/90">
                HUD Coach · v2
              </div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expandir menu lateral" : "Recolher menu lateral"}
          className="rounded-md border border-slate-800 bg-slate-900/80 p-1.5 text-slate-400 transition-colors hover:border-[#5ea8e6]/60 hover:text-[#7cc0f5]"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {!collapsed && players.length > 0 && (
        <div className="space-y-2.5 border-b border-slate-800/80 p-3">
          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
              Quem sou eu
            </label>
            <select
              value={selectedSteamId}
              onChange={(e) => onSelectPlayer(e.target.value)}
              className="w-full rounded-md border border-slate-700/80 bg-[#0d1117] px-2.5 py-1.5 text-xs text-slate-100 transition-colors focus:border-[#5ea8e6] focus:outline-none"
            >
              {players.length > 1 && <option value="">Escolha seu perfil…</option>}
              {players.map((p) => (
                <option key={p.steamId} value={p.steamId}>
                  {p.displayName} ({p.matchesCount})
                </option>
              ))}
            </select>
          </div>
          {selectedSteamId && maps.length > 0 && (
            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-400">
                Mapa
              </label>
              <select
                value={selectedMap}
                onChange={(e) => onSelectMap(e.target.value)}
                className="w-full rounded-md border border-slate-700/80 bg-[#0d1117] px-2.5 py-1.5 text-xs text-slate-100 transition-colors focus:border-[#5ea8e6] focus:outline-none"
              >
                <option value="">Todos os mapas</option>
                {maps.map((mp) => (
                  <option key={mp} value={mp}>
                    {mp}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      )}

      <nav className="flex-1 space-y-1 overflow-y-auto p-2">
        {NAV_ITEMS.map(({ key, label, icon: Icon }) => {
          const active = section === key;
          return (
            <button
              key={key}
              type="button"
              onClick={() => onSelectSection(key)}
              title={label}
              className={`flex w-full items-center gap-2.5 rounded-r-md border-l-2 px-2.5 py-2 text-left text-xs font-medium transition-colors ${
                active
                  ? "border-[#5ea8e6] bg-[#5ea8e6]/12 text-[#7cc0f5]"
                  : "border-transparent text-slate-400 hover:bg-slate-800/50 hover:text-slate-100"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </button>
          );
        })}
      </nav>

      {!collapsed && (
        <div className="border-t border-slate-800/80 px-3 py-2.5">
          <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-500">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            Offline · SQLite local
          </div>
        </div>
      )}
    </aside>
  );
}
