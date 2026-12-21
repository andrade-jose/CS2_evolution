import { ChevronRight, Compass, Crown, Target, Users } from "lucide-react";
import type { PlayerRole, RoleAffinity, SideFilter } from "../types/coach";

interface RoleProfileCardProps {
  profile: RoleAffinity;
  side: SideFilter;
  matchesCount?: number;
  isIgl: boolean;
  onToggleIgl: (next: boolean) => void;
  onOpenTraining: () => void;
}

const ROLE_ICON: Record<PlayerRole, typeof Target> = {
  AWPer: Target,
  Rifler: Compass,
  Suporte: Users,
};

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

function clampPct(value: number): number {
  if (!Number.isFinite(value)) return 0;
  return Math.max(0, Math.min(100, Math.round(value)));
}

export function RoleProfileCard({
  profile,
  side,
  matchesCount = 0,
  isIgl,
  onToggleIgl,
  onOpenTraining,
}: RoleProfileCardProps) {
  const closest: PlayerRole = profile.closestRole ?? "Rifler";
  const ClosestIcon = ROLE_ICON[closest] ?? Compass;

  const bars: { role: PlayerRole; pct: number }[] = [
    { role: "AWPer", pct: clampPct(profile.awperPct) },
    { role: "Rifler", pct: clampPct(profile.riflerPct) },
    { role: "Suporte", pct: clampPct(profile.supportPct) },
  ];

  return (
    <section className="hud-panel rounded-lg p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="space-y-1">
          <div className="flex flex-wrap items-center gap-2">
            <span className="text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-400">
              Estimativa heurística de estilo
            </span>
            <span className="rounded border border-stone-700/80 bg-[#121110] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.06em] text-stone-300">
              {sideLabel(side)}
            </span>
            {isIgl && (
              <span className="inline-flex items-center gap-1 rounded border border-[#c8a97e]/45 bg-[#c8a97e]/15 px-2 py-0.5 text-[10px] font-semibold text-[#e6cfab]">
                <Crown className="h-3 w-3" />
                IGL / Capitão
              </span>
            )}
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <ClosestIcon className="h-4 w-4 text-[#e5a93c]" />
            <h2 className="text-lg font-bold tracking-tight text-stone-100">
              {closest}
            </h2>
            {!profile.hasData ? (
              <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 text-[10px] font-medium text-stone-400">
                Base inicial
              </span>
            ) : matchesCount > 0 && matchesCount < 3 ? (
              <span className="rounded border border-[#e5a93c]/40 bg-[#e5a93c]/12 px-2 py-0.5 text-[10px] font-medium text-[#f2c46d]">
                Amostra curta ({matchesCount} jogo{matchesCount === 1 ? "" : "s"}) — estimativa preliminar
              </span>
            ) : null}
          </div>
        </div>

        <button
          type="button"
          onClick={onOpenTraining}
          className="inline-flex items-center gap-1 rounded-md border border-[#c8a97e]/40 bg-[#121110] px-3 py-1.5 text-[11px] font-semibold text-[#e6cfab] transition-colors hover:border-[#c8a97e] hover:bg-[#c8a97e]/12"
        >
          Ir para trilha de treino
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>

      <div className="mt-3 grid gap-2.5 sm:grid-cols-3">
        {bars.map(({ role, pct }) => {
          const isClosest = role === closest;
          return (
            <div
              key={role}
              className={`rounded-md border px-3 py-2 ${
                isClosest
                  ? "border-[#e5a93c]/40 bg-[#e5a93c]/8"
                  : "border-stone-800/90 bg-[#121110]/70"
              }`}
            >
              <div className="mb-1 flex items-center justify-between text-[11px]">
                <span
                  className={
                    isClosest
                      ? "font-semibold text-[#f2c46d]"
                      : "font-medium text-stone-300"
                  }
                >
                  {role}
                </span>
                <span className="tabular-nums font-semibold text-stone-100">
                  {pct}%
                </span>
              </div>
              <div className="h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
                <div
                  className={`h-full transition-all duration-300 ${
                    isClosest ? "bg-[#e5a93c]" : "bg-[#c8a97e]/45"
                  }`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        })}
      </div>

      <p className="mt-3 text-xs leading-relaxed text-stone-300">
        {profile.summary}
      </p>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-stone-800/80 pt-3">
        <div className="flex items-start gap-2.5">
          <button
            type="button"
            role="switch"
            aria-checked={isIgl}
            onClick={() => onToggleIgl(!isIgl)}
            className={`relative mt-0.5 inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full border transition-colors ${
              isIgl
                ? "border-[#e5a93c]/70 bg-[#e5a93c]/30"
                : "border-stone-700 bg-stone-800/90"
            }`}
          >
            <span
              className={`inline-block h-3.5 w-3.5 transform rounded-full transition-transform ${
                isIgl
                  ? "translate-x-[18px] bg-[#f2c46d]"
                  : "translate-x-[2px] bg-stone-400"
              }`}
            />
          </button>
          <div>
            <button
              type="button"
              onClick={() => onToggleIgl(!isIgl)}
              className="text-left text-xs font-semibold text-stone-200 hover:text-[#f2c46d]"
            >
              Costumo chamar as calls (IGL / Capitão)
            </button>
            <p className="text-[11px] text-stone-500">
              Complementar e opcional: marcar IGL não exclui AWPer, Rifler nem Suporte.
            </p>
          </div>
        </div>
      </div>
    </section>
  );
}
