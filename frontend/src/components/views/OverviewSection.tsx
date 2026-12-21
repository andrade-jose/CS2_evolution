import { ChevronRight, Flame, Swords } from "lucide-react";
import type { CoachOverview, SideFilter } from "../../types/coach";
import { CalloutCard, TechnicalAuditDrawer } from "../CoachCards";
import { RoleProfileCard } from "../RoleProfileCard";
import {
  CtShieldIcon,
  DefuseKitIcon,
  GrenadeSmokeIcon,
  RifleIcon,
  TacticalRadarIcon,
  TrStarIcon,
} from "../TacticalIcons";
import { ScopeBadge, matchKey, toneTextClass } from "./shared";

interface OverviewSectionProps {
  overview: CoachOverview;
  selectedSide: SideFilter;
  selectedMap: string;
  isIgl: boolean;
  onToggleIgl: (next: boolean) => void;
  onOpenTraining: () => void;
  onOpenMatches: () => void;
  onOpenMatch: (sha: string, sid: string, ruleset: string) => void;
}

export function OverviewSection({
  overview,
  selectedSide,
  selectedMap,
  isIgl,
  onToggleIgl,
  onOpenTraining,
  onOpenMatches,
  onOpenMatch,
}: OverviewSectionProps) {
  const hud = overview.hudSummary;
  const safeMatches = Array.isArray(overview.matches) ? overview.matches : [];
  const safePrimaryKpis = Array.isArray(overview.primaryKpis) ? overview.primaryKpis : [];

  const ctRateNum = Number.isFinite(hud?.ctWinRate) ? hud!.ctWinRate : 0;
  const trRateNum = Number.isFinite(hud?.tWinRate) ? hud!.tWinRate : 0;
  const sideRatioCt =
    ctRateNum + trRateNum > 0 ? (ctRateNum / (ctRateNum + trRateNum)) * 100 : 50;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-stone-100">
            Olá, {overview.selectedPlayerLabel}
          </h1>
          <p className="text-sm text-stone-400">
            Painel tático focado no seu impacto individual e nas situações que mais se repetem.
          </p>
        </div>
        <ScopeBadge
          matchesCount={safeMatches.length}
          side={selectedSide}
          mapName={selectedMap}
        />
      </div>

      {overview.headline && (
        <CalloutCard callout={overview.headline} onOpenMatch={onOpenMatch} />
      )}

      {overview.roleProfile && (
        <RoleProfileCard
          profile={overview.roleProfile}
          side={selectedSide}
          matchesCount={safeMatches.length}
          isIgl={isIgl}
          onToggleIgl={onToggleIgl}
          onOpenTraining={onOpenTraining}
        />
      )}

      {hud ? (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>Lado predominante</span>
              {hud.dominantSide === "TR" ? (
                <TrStarIcon className="h-4 w-4 text-[#e5a93c]" />
              ) : (
                <CtShieldIcon className="h-4 w-4 text-[#5ea8e6]" />
              )}
            </div>
            <div
              className={`mt-1 text-2xl font-bold tracking-tight ${
                hud.dominantSide === "CT"
                  ? "text-[#7cc0f5]"
                  : hud.dominantSide === "TR"
                    ? "text-[#f2c46d]"
                    : "text-stone-100"
              }`}
            >
              {hud.dominantSide}
            </div>
            <div className="mt-2 flex h-1.5 w-full overflow-hidden rounded-sm bg-stone-800">
              <div className="h-full bg-[#5ea8e6]" style={{ width: `${sideRatioCt}%` }} />
              <div className="h-full bg-[#e5a93c]" style={{ width: `${100 - sideRatioCt}%` }} />
            </div>
            <div className="tabular-nums mt-1.5 text-[11px] text-stone-400">
              {hud.dominantSideHint}
            </div>
          </div>

          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>K/D & K/D/A</span>
              <RifleIcon className="h-4 w-8 text-[#c8a97e]" />
            </div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
              {hud.kdValue}
            </div>
            <div className="tabular-nums mt-1 text-xs text-stone-400">{hud.kdaLabel}</div>
          </div>

          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>ADR (Dano/round)</span>
              <Flame className="h-4 w-4 text-[#e5a93c]" />
            </div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
              {hud.adrValue}
            </div>
            <div className="mt-1 text-xs text-stone-400">{hud.adrHint}</div>
          </div>

          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>Aberturas & Trocas</span>
              <Swords className="h-4 w-4 text-[#c8a97e]" />
            </div>
            <div
              className={`tabular-nums mt-1 text-2xl font-bold ${
                hud.openingDiff.startsWith("-") ? "text-[#f2c46d]" : "text-emerald-400"
              }`}
            >
              {hud.openingDiff}
            </div>
            <div className="mt-1 text-xs text-stone-400">{hud.openingHint}</div>
          </div>

          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>Economia média</span>
              <GrenadeSmokeIcon className="h-4 w-4 text-[#e5a93c]" />
            </div>
            <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
              {hud.economyRate}
            </div>
            <div className="mt-1 text-xs text-stone-400">{hud.economyHint}</div>
          </div>

          <div className="hud-panel rounded-lg p-4">
            <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-stone-400">
              <span>Disciplina Kit CT</span>
              <DefuseKitIcon className="h-4 w-4 text-[#5ea8e6]" />
            </div>
            <div className={`tabular-nums mt-1 text-2xl font-bold ${toneTextClass(hud.kitCtTone)}`}>
              {hud.kitCtRate}
            </div>
            <div className="mt-1 text-xs text-stone-400">{hud.kitCtHint}</div>
          </div>
        </div>
      ) : (
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {safePrimaryKpis.map((kpi) => (
            <div key={kpi.label} className="hud-panel rounded-lg p-4">
              <div className="flex items-center justify-between gap-2 text-[11px] text-stone-400">
                <span>{kpi.label}</span>
                <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 text-[10px]">
                  {kpi.badge}
                </span>
              </div>
              <div className="tabular-nums my-1 text-3xl font-bold text-stone-100">
                {kpi.value}
              </div>
              <div className="text-xs text-stone-400">{kpi.hint}</div>
            </div>
          ))}
        </div>
      )}

      {safeMatches.length > 0 && (
        <section className="hud-panel rounded-lg p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
              Partidas recentes · clique para ver situações e frequência
            </h2>
            {safeMatches.length > 6 && (
              <button
                type="button"
                onClick={onOpenMatches}
                className="text-[11px] font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
              >
                Ver todas ({safeMatches.length})
              </button>
            )}
          </div>
          <div className="divide-y divide-stone-800/80">
            {safeMatches.slice(0, 6).map((m) => {
              const tags = Array.isArray(m.focusTags) ? m.focusTags : [];
              return (
                <button
                  key={matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                  type="button"
                  onClick={() => onOpenMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                  className="flex w-full flex-wrap items-center justify-between gap-3 py-2.5 text-left transition-colors hover:bg-stone-800/35"
                >
                  <div className="flex min-w-0 items-center gap-3">
                    <TacticalRadarIcon className="h-4 w-4 shrink-0 text-[#c8a97e]" />
                    <div>
                      <div className="text-sm font-semibold text-stone-100">
                        {m.mapName}{" "}
                        <span className="tabular-nums ml-1 text-xs font-normal text-stone-400">
                          {m.scoreLabel}
                        </span>
                      </div>
                      <div className="tabular-nums text-[11px] text-stone-400">
                        K/D {m.kdValue} ({m.kdaLabel}) · {m.roundsLabel}
                      </div>
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    <div className="flex flex-wrap gap-1">
                      {tags.length > 0 ? (
                        tags.map((ft) => (
                          <span
                            key={ft}
                            className="rounded border border-[#e5a93c]/35 bg-[#e5a93c]/12 px-2 py-0.5 text-[10px] font-medium text-[#f2c46d]"
                          >
                            {ft}
                          </span>
                        ))
                      ) : (
                        <span className="rounded border border-emerald-500/30 bg-emerald-500/12 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                          Estável
                        </span>
                      )}
                    </div>
                    <ChevronRight className="h-4 w-4 text-stone-500" />
                  </div>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {overview.teamContext && (
        <div className="hud-panel rounded-lg p-3.5 text-xs text-stone-300">
          <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-500">
            Contexto de equipe (secundário)
          </div>
          <div className="tabular-nums flex flex-wrap gap-5">
            <span>{overview.teamContext.score}</span>
            <span>{overview.teamContext.kda}</span>
            <span>{overview.teamContext.matches}</span>
          </div>
          <p className="mt-1 text-stone-500">{overview.teamContext.note}</p>
        </div>
      )}

      <TechnicalAuditDrawer audit={overview.technicalAudit} />
    </div>
  );
}
