import { ChevronRight, Crosshair, Flame, Swords } from "lucide-react";
import { useState } from "react";
import type { CoachOverview, SideFilter } from "../../types/coach";
import { BarGroupCard, CalloutCard, TechnicalAuditDrawer } from "../CoachCards";
import { HitGroupBodyCard } from "../HitGroupBodyCard";
import { PositiveSignalsCard } from "../PositiveSignalsCard";
import { RoundPhasesCard } from "../RoundPhasesCard";
import { CtShieldIcon, RifleIcon } from "../TacticalIcons";
import { WeaponUsageCard } from "../WeaponUsageCard";
import { ScopeBadge, toneTextClass } from "./shared";

interface CombatSectionProps {
  overview: CoachOverview;
  selectedSide: SideFilter;
  selectedMap: string;
  onOpenMatch: (sha: string, sid: string, ruleset: string) => void;
}

export function CombatSection({
  overview,
  selectedSide,
  selectedMap,
  onOpenMatch,
}: CombatSectionProps) {
  const [combatSubTab, setCombatSubTab] = useState<"visao" | "armas" | "posicionamento">("visao");

  const combat = overview.combatSummary;
  const safeMatches = Array.isArray(overview.matches) ? overview.matches : [];
  const safeCombatHighlights = Array.isArray(overview.combatHighlights)
    ? overview.combatHighlights
    : [];
  const safeCombatMoments = Array.isArray(combat?.moments) ? combat.moments : [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2.5">
          <RifleIcon className="h-6 w-12 text-[#c8a97e]" />
          <div>
            <h1 className="text-2xl font-bold tracking-tight text-stone-100">
              Combate & Mira
            </h1>
            <p className="text-xs text-stone-400">
              Dano, precisão, aberturas e situações recorrentes por round ({combat?.sideLabel ?? "Geral"}).
            </p>
          </div>
        </div>
        <ScopeBadge
          matchesCount={safeMatches.length}
          side={selectedSide}
          mapName={selectedMap}
        />
      </div>

      <div
        role="tablist"
        aria-label="Sub-visões de Combate & Mira"
        className="inline-flex flex-wrap items-center gap-1 rounded-md border border-stone-800/90 bg-[#121110] p-1"
      >
        {(
          [
            { key: "visao", label: "Visão & Mira" },
            { key: "armas", label: "Armas & Dano" },
            { key: "posicionamento", label: "Posicionamento de Mira" },
          ] as const
        ).map((tab) => {
          const active = combatSubTab === tab.key;
          return (
            <button
              key={tab.key}
              type="button"
              role="tab"
              aria-selected={active}
              onClick={() => setCombatSubTab(tab.key)}
              className={`rounded px-3 py-1.5 text-xs font-semibold transition-colors ${
                active
                  ? "bg-[#c8a97e]/20 text-[#e6cfab] ring-1 ring-[#c8a97e]/45"
                  : "text-stone-400 hover:text-stone-200"
              }`}
            >
              {tab.label}
            </button>
          );
        })}
      </div>

      {combatSubTab === "visao" && (
        <div className="space-y-5">
          {combat && (
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
              <div className="hud-panel rounded-lg p-3.5">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  <span>K/D & K/D/A</span>
                  <RifleIcon className="h-3.5 w-7 text-[#c8a97e]" />
                </div>
                <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
                  {combat.kdValue}
                </div>
                <div className="tabular-nums mt-0.5 text-[11px] text-stone-400">
                  {combat.kdaLabel}
                </div>
              </div>

              <div className="hud-panel rounded-lg p-3.5">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  <span>ADR</span>
                  <Flame className="h-3.5 w-3.5 text-[#e5a93c]" />
                </div>
                <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
                  {combat.adrValue}
                </div>
                <div className="mt-0.5 text-[11px] text-stone-400">
                  Sofrido: {combat.adrTaken} · {combat.adrHint}
                </div>
              </div>

              <div className="hud-panel rounded-lg p-3.5">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  <span>HS% / Precisão</span>
                  <Crosshair className="h-3.5 w-3.5 text-[#c8a97e]" />
                </div>
                <div className="tabular-nums mt-1 text-2xl font-bold text-stone-100">
                  {combat.hsValue}
                </div>
                <div className="mt-0.5 text-[11px] text-stone-400">{combat.hsHint}</div>
              </div>

              <div className="hud-panel rounded-lg p-3.5">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  <span>Aberturas (FK/FD)</span>
                  <Swords className="h-3.5 w-3.5 text-[#c8a97e]" />
                </div>
                <div
                  className={`tabular-nums mt-1 text-lg font-bold ${toneTextClass(
                    combat.openingTone
                  )}`}
                >
                  {combat.openingLabel}
                </div>
                <div className="mt-0.5 text-[11px] text-stone-400">Primeiros duelos</div>
              </div>

              <div className="hud-panel rounded-lg p-3.5">
                <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                  <span>Trocas</span>
                  <CtShieldIcon className="h-3.5 w-3.5 text-[#5ea8e6]" />
                </div>
                <div className={`mt-1 text-base font-bold ${toneTextClass(combat.tradeTone)}`}>
                  {combat.tradeLabel}
                </div>
                <div className="mt-0.5 text-[11px] text-stone-400">Mortes isoladas</div>
              </div>
            </div>
          )}

          <PositiveSignalsCard signals={overview.positiveSignals} side={selectedSide} />

          <BarGroupCard title="Dano e precisão" items={overview.combatBars} />

          <RoundPhasesCard phases={overview.roundPhases} side={selectedSide} />

          {safeCombatHighlights.length > 0 && (
            <div className="space-y-3">
              {safeCombatHighlights.map((c, idx) => (
                <CalloutCard key={c.ruleId ?? idx} callout={c} onOpenMatch={onOpenMatch} />
              ))}
            </div>
          )}

          <section className="hud-panel rounded-lg p-4">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                Situações recorrentes e frequência
              </h2>
              <span className="text-[11px] text-stone-500">
                Referências técnicas ficam recolhidas na auditoria
              </span>
            </div>
            {safeCombatMoments.length > 0 ? (
              <div className="divide-y divide-stone-800/80">
                {safeCombatMoments.map((ev, i) => (
                  <button
                    key={`${ev.demoSha256}-${ev.situation}-${i}`}
                    type="button"
                    onClick={() => onOpenMatch(ev.demoSha256, ev.steamId, ev.ruleset)}
                    className="flex w-full flex-col gap-1.5 py-3 text-left transition-colors hover:bg-stone-800/35 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded border border-[#c8a97e]/40 bg-[#c8a97e]/12 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#e6cfab]">
                          {ev.mapName}
                        </span>
                        {ev.category && (
                          <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 text-[10px] font-medium uppercase text-stone-300">
                            {ev.category}
                          </span>
                        )}
                        <span className="tabular-nums rounded border border-[#e5a93c]/40 bg-[#e5a93c]/12 px-2 py-0.5 text-[11px] font-semibold text-[#f2c46d]">
                          {ev.frequencyLabel}
                        </span>
                        <span className="text-xs font-semibold text-stone-100">
                          {ev.situation}
                        </span>
                      </div>
                      <div className="text-[11px] text-stone-400">
                        <strong className="text-stone-300">Rounds:</strong> {ev.roundsSummary} ·{" "}
                        <strong className="text-stone-300">Causa:</strong> {ev.cause}
                      </div>
                      <div className="text-xs text-[#e6cfab]">
                        <strong className="text-[#c8a97e]">Ação:</strong> {ev.nextAction}
                      </div>
                    </div>
                    <ChevronRight className="h-4 w-4 shrink-0 text-stone-500" />
                  </button>
                ))}
              </div>
            ) : (
              <p className="text-xs text-stone-400">
                Nenhuma situação crítica recorrente registrada neste recorte.
              </p>
            )}
          </section>
        </div>
      )}

      {combatSubTab === "armas" && (
        <WeaponUsageCard
          stats={overview.weaponStats}
          side={selectedSide}
          isAllMaps={!selectedMap}
        />
      )}

      {combatSubTab === "posicionamento" && (
        <HitGroupBodyCard stats={overview.hitgroupStats} side={selectedSide} />
      )}

      <TechnicalAuditDrawer audit={overview.technicalAudit} />
    </div>
  );
}
