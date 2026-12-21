import {
  BookOpen,
  ChevronLeft,
  ChevronRight,
  Crosshair,
  FolderOpen,
  Gamepad2,
  Home,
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
  onOpenDataDir?: () => void;
}

// DEC-040: aba legada de Movimentação / Leitura de Mapa removida da navegação principal.
// Reservado para futuro módulo de alertas de rotação e melhores posições.
const NAV_ITEMS: { key: CoachSectionKey; label: string; icon: typeof Home }[] = [
  { key: "inicio", label: "Início do Coach", icon: Home },
  { key: "treino", label: "Plano de Treino", icon: Target },
  { key: "combate", label: "Combate & Mira", icon: Crosshair },
  { key: "economia", label: "Economia & Granadas", icon: PiggyBank },
  { key: "partidas", label: "Partidas", icon: Gamepad2 },
  { key: "taticas", label: "Táticas", icon: BookOpen },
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
  onOpenDataDir,
}: SidebarProps) {
  return (
    <aside
      className={`sticky top-0 flex h-screen shrink-0 flex-col border-r border-stone-800/90 bg-[#151412]/95 backdrop-blur-md transition-all ${
        collapsed ? "w-16" : "w-64"
      }`}
    >
      <div className="flex items-center justify-between border-b border-stone-800/90 px-3 py-3.5">
        {!collapsed && (
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg border border-[#c8a97e]/40 bg-[#c8a97e]/12 text-[#e6cfab]">
              <TacticalRadarIcon className="h-4.5 w-4.5" />
            </div>
            <div>
              <div className="text-sm font-bold tracking-wide text-stone-100">
                CS2 Evolution
              </div>
              <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#c8a97e]">
                HUD Coach · v2
              </div>
            </div>
          </div>
        )}
        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label={collapsed ? "Expandir menu lateral" : "Recolher menu lateral"}
          className="rounded-md border border-stone-800 bg-[#1b1917] p-1.5 text-stone-400 transition-colors hover:border-[#c8a97e]/60 hover:text-[#e6cfab]"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
      </div>

      {!collapsed && players.length > 0 && (
        <div className="space-y-2.5 border-b border-stone-800/90 p-3">
          <div>
            <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-400">
              Quem sou eu
            </label>
            <select
              value={selectedSteamId}
              onChange={(e) => onSelectPlayer(e.target.value)}
              className="w-full rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 transition-colors focus:border-[#c8a97e] focus:outline-none"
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
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-400">
                Mapa
              </label>
              <select
                value={selectedMap}
                onChange={(e) => onSelectMap(e.target.value)}
                className="w-full rounded-md border border-stone-700/80 bg-[#121110] px-2.5 py-1.5 text-xs text-stone-100 transition-colors focus:border-[#c8a97e] focus:outline-none"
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
                  ? "border-[#c8a97e] bg-[#c8a97e]/12 text-[#e6cfab]"
                  : "border-transparent text-stone-400 hover:bg-stone-800/50 hover:text-stone-100"
              }`}
            >
              <Icon className="h-4 w-4 shrink-0" />
              {!collapsed && <span className="truncate">{label}</span>}
            </button>
          );
        })}
      </nav>

      {!collapsed && (
        <div className="space-y-2 border-t border-stone-800/90 px-3 py-2.5">
          {onOpenDataDir && (
            <button
              type="button"
              onClick={onOpenDataDir}
              className="flex w-full items-center justify-center gap-1.5 rounded-md border border-stone-800 bg-[#1b1917] px-2.5 py-1.5 text-[11px] font-medium text-stone-300 transition-colors hover:border-[#c8a97e]/60 hover:text-[#e6cfab]"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Abrir pasta de dados
            </button>
          )}
          <div className="flex items-center gap-2 text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-500">
            <span className="h-1.5 w-1.5 rounded-full bg-emerald-400/90" />
            Offline · Nativo Go
          </div>
        </div>
      )}
    </aside>
  );
}
