import {
  AlertTriangle,
  ArrowLeft,
  ChevronRight,
  Crosshair,
  Database,
  Flame,
  PiggyBank,
  RefreshCw,
  Swords,
  UserCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { BarGroupCard, CalloutCard, TechnicalAuditDrawer } from "./components/CoachCards";
import { Sidebar } from "./components/Sidebar";
import {
  CrosshairTickIcon,
  CtShieldIcon,
  DefuseKitIcon,
  TacticalRadarIcon,
  TrStarIcon,
} from "./components/TacticalIcons";
import {
  fetchCoachOverview,
  fetchDatabaseStatus,
  fetchMatchDetail,
  formatBridgeError,
} from "./lib/bridge";
import type {
  CoachMatchDetail,
  CoachOverview,
  CoachSectionKey,
  CoachTone,
  DatabaseStatus,
} from "./types/coach";

function toneTextClass(tone: CoachTone): string {
  switch (tone) {
    case "priority":
      return "text-red-400";
    case "attention":
      return "text-[#f2c46d]";
    case "ok":
      return "text-emerald-400";
    default:
      return "text-slate-100";
  }
}

export default function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [section, setSection] = useState<CoachSectionKey>("inicio");
  const [selectedSteamId, setSelectedSteamId] = useState("");
  const [selectedMap, setSelectedMap] = useState("");
  const [dbStatus, setDbStatus] = useState<DatabaseStatus | null>(null);
  const [overview, setOverview] = useState<CoachOverview | null>(null);
  const [detail, setDetail] = useState<CoachMatchDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setErrorMessage(null);
      try {
        const [statusRes, overviewRes] = await Promise.allSettled([
          fetchDatabaseStatus(),
          fetchCoachOverview(selectedSteamId, selectedMap),
        ]);
        if (!active) return;

        if (statusRes.status === "fulfilled") {
          setDbStatus(statusRes.value);
        }
        if (overviewRes.status === "fulfilled") {
          const data = overviewRes.value;
          setOverview(data);
          if (!selectedSteamId && data.selectedSteamId) {
            setSelectedSteamId(data.selectedSteamId);
          }
        } else {
          setOverview(null);
          setErrorMessage(formatBridgeError(overviewRes.reason));
          return;
        }
        if (statusRes.status === "rejected") {
          setErrorMessage(formatBridgeError(statusRes.reason));
        }
      } catch (err) {
        if (!active) return;
        setOverview(null);
        setErrorMessage(formatBridgeError(err));
      } finally {
        if (active) setLoading(false);
      }
    }
    void load();
    return () => {
      active = false;
    };
  }, [selectedSteamId, selectedMap, reloadToken]);

  async function openMatch(sha: string, sid: string, ruleset: string) {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await fetchMatchDetail(sha, sid, ruleset);
      setDetail(data);
      setSection("partidas");
    } catch (err) {
      setErrorMessage(formatBridgeError(err));
    } finally {
      setLoading(false);
    }
  }

  function handleSelectSection(next: CoachSectionKey) {
    setDetail(null);
    setSection(next);
  }

  const hud = overview?.hudSummary;
  const activePlayerReady =
    Boolean(overview?.hasMatches) && !overview?.needsPlayerSelection;

  const sideRatioCt = hud
    ? hud.ctWinRate + hud.tWinRate > 0
      ? (hud.ctWinRate / (hud.ctWinRate + hud.tWinRate)) * 100
      : 50
    : 50;

  return (
    <div className="flex min-h-screen text-slate-100">
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((v) => !v)}
        section={section}
        onSelectSection={handleSelectSection}
        players={overview?.players ?? []}
        selectedSteamId={overview?.selectedSteamId || selectedSteamId}
        onSelectPlayer={(sid) => {
          setDetail(null);
          setSelectedMap("");
          setSelectedSteamId(sid);
        }}
        maps={overview?.availableMaps ?? []}
        selectedMap={selectedMap}
        onSelectMap={(mp) => {
          setDetail(null);
          setSelectedMap(mp);
        }}
      />

      <main className="min-w-0 flex-1 px-6 py-5 lg:px-8">
        <div className="mx-auto max-w-6xl space-y-5">
          {activePlayerReady && overview && (
            <header className="hud-panel flex flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-2.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-1.5 rounded border border-slate-700/80 bg-[#0d1117] px-2.5 py-1 text-xs font-semibold text-slate-100">
                  <UserCheck className="h-3.5 w-3.5 text-[#5ea8e6]" />
                  {overview.selectedPlayerLabel}
                </span>
                <span className="inline-flex items-center gap-1.5 rounded border border-slate-700/80 bg-[#0d1117] px-2.5 py-1 text-xs text-slate-300">
                  <TacticalRadarIcon className="h-3.5 w-3.5 text-[#5ea8e6]" />
                  {selectedMap || "Todos os mapas"}
                </span>
                {hud && hud.dominantSide !== "—" && (
                  <span
                    className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.06em] ${
                      hud.dominantSide === "CT"
                        ? "border-[#5ea8e6]/45 bg-[#5ea8e6]/12 text-[#7cc0f5]"
                        : hud.dominantSide === "TR"
                          ? "border-[#e5a93c]/45 bg-[#e5a93c]/12 text-[#f2c46d]"
                          : "border-slate-700 bg-slate-800/70 text-slate-200"
                    }`}
                  >
                    {hud.dominantSide === "TR" ? (
                      <TrStarIcon className="h-3.5 w-3.5" />
                    ) : (
                      <CtShieldIcon className="h-3.5 w-3.5" />
                    )}
                    Lado {hud.dominantSide}
                  </span>
                )}
              </div>
              <div className="tabular-nums text-[11px] font-semibold uppercase tracking-[0.1em] text-slate-400">
                {overview.matches.length} partida(s) no recorte
              </div>
            </header>
          )}

          {loading && !overview && (
            <div className="hud-panel rounded-lg p-6 text-sm text-slate-400">
              Carregando histórico local…
            </div>
          )}

          {!loading && errorMessage && (
            <div className="hud-panel rounded-lg border-[#e5a93c]/45 p-8 text-center">
              <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-[#e5a93c]" />
              <h2 className="text-lg font-bold text-slate-100">
                Não foi possível abrir o histórico local
              </h2>
              <p className="mx-auto mt-1 max-w-xl text-xs text-slate-300">
                {errorMessage}
              </p>
              {(dbStatus?.triedPaths?.length || dbStatus?.path) && (
                <div className="mx-auto mt-4 max-w-xl rounded-md border border-slate-800 bg-[#0d1117] p-3 text-left text-[11px] text-slate-400">
                  <div className="mb-1 font-semibold text-slate-300">
                    Caminho(s) procurado(s):
                  </div>
                  <ul className="space-y-0.5 font-mono text-slate-300">
                    {(dbStatus.triedPaths && dbStatus.triedPaths.length > 0
                      ? dbStatus.triedPaths
                      : [dbStatus.path]
                    ).map((p) => (
                      <li key={p} className="break-all">
                        {p}
                      </li>
                    ))}
                  </ul>
                </div>
              )}
              <p className="mx-auto mt-4 max-w-xl text-xs text-slate-400">
                Gere o banco com a CLI da v1 (tag <code className="font-mono text-slate-300">v1.0.0-python</code>) ou defina{" "}
                <code className="rounded bg-[#0d1117] px-1 py-0.5 font-mono text-[#7cc0f5]">
                  CS2_AGENT_DB
                </code>{" "}
                apontando para seu <code className="font-mono text-slate-300">history.db</code>.
              </p>
              <div className="mt-4 flex flex-col items-center gap-3">
                <code className="inline-block rounded-md border border-slate-700 bg-[#0d1117] px-3 py-1.5 font-mono text-xs text-[#7cc0f5]">
                  cs2-agent db ingest &lt;arquivo.dem ou pasta&gt;
                </code>
                <button
                  type="button"
                  onClick={() => setReloadToken((n) => n + 1)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#5ea8e6] px-3.5 py-1.5 text-xs font-semibold text-slate-950 transition-colors hover:bg-[#7cc0f5]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Tentar novamente
                </button>
              </div>
            </div>
          )}

          {!loading && !errorMessage && overview && !overview.hasMatches && (
            <div className="hud-panel rounded-lg border-dashed border-slate-700 p-8 text-center">
              <Database className="mx-auto mb-3 h-8 w-8 text-[#5ea8e6]" />
              <h2 className="text-lg font-bold text-slate-100">
                Nenhuma partida encontrada no histórico local
              </h2>
              <p className="mx-auto mt-1 max-w-md text-xs text-slate-400">
                {dbStatus?.error ||
                  "Adicione replays pela v1 Python (tag v1.0.0-python) ou pelo parser Go da v2 para começar."}
              </p>
              <div className="mt-4 flex flex-col items-center gap-3">
                <code className="inline-block rounded-md border border-slate-700 bg-[#0d1117] px-3 py-1.5 font-mono text-xs text-[#7cc0f5]">
                  cs2-agent db ingest &lt;arquivo.dem ou pasta&gt;
                </code>
                <button
                  type="button"
                  onClick={() => setReloadToken((n) => n + 1)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-slate-700 bg-[#0d1117] px-3.5 py-1.5 text-xs font-semibold text-slate-200 hover:border-[#5ea8e6]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Tentar novamente
                </button>
              </div>
            </div>
          )}

          {overview && overview.needsPlayerSelection && (
            <div className="space-y-4">
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                  Antes de começar: quem é você?
                </h1>
                <p className="text-sm text-slate-400">
                  Encontramos mais de um jogador no banco local. Selecione seu perfil
                  para evitar mistura silenciosa de estatísticas.
                </p>
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                {overview.players.map((p) => (
                  <button
                    key={p.steamId}
                    type="button"
                    onClick={() => setSelectedSteamId(p.steamId)}
                    className="hud-panel flex items-center justify-between rounded-lg p-4 text-left transition-colors hover:border-[#5ea8e6]"
                  >
                    <div>
                      <div className="text-base font-bold text-slate-100">
                        {p.displayName}
                      </div>
                      <div className="text-xs text-slate-400">
                        {p.matchesCount} partida(s) · {p.maps.join(", ")}
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-md bg-[#5ea8e6] px-3 py-1.5 text-xs font-semibold text-slate-950">
                      <UserCheck className="h-3.5 w-3.5" />
                      Sou eu
                    </span>
                  </button>
                ))}
              </div>
            </div>
          )}

          {activePlayerReady && overview && detail && (
            <div className="space-y-4">
              <button
                type="button"
                onClick={() => setDetail(null)}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#7cc0f5] hover:text-[#a8d6fa]"
              >
                <ArrowLeft className="h-4 w-4" />
                Voltar às partidas
              </button>
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                  {detail.mapName} · {detail.playerLabel}
                </h1>
                <p className="text-sm text-slate-300">{detail.headline}</p>
                <p className="tabular-nums text-xs text-slate-400">
                  {detail.kdaLabel} · {detail.scoreContext}
                </p>
              </div>
              <div className="flex items-center gap-2 rounded-md border border-[#5ea8e6]/30 bg-[#5ea8e6]/10 px-3 py-2 text-xs text-[#b8ddf8]">
                <CrosshairTickIcon className="h-4 w-4 shrink-0 text-[#e5a93c]" />
                <span>{detail.tickExplanation}</span>
              </div>
              <div className="space-y-3">
                {detail.focusItems.map((item, idx) => (
                  <CalloutCard key={item.ruleId ?? idx} callout={item} />
                ))}
              </div>
              <div className="grid gap-3 md:grid-cols-2">
                <BarGroupCard title="Equilíbrio CT vs TR" items={detail.sideBars} />
                <div className="hud-panel rounded-lg p-4 text-xs text-slate-300">
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
                    Resumo da partida
                  </h3>
                  <ul className="space-y-1">
                    {[...detail.combatNotes, ...detail.economyNotes, ...detail.mapNotes].map(
                      (line, i) => (
                        <li key={i}>• {line}</li>
                      )
                    )}
                  </ul>
                </div>
              </div>
              <TechnicalAuditDrawer audit={detail.technicalAudit} />
            </div>
          )}

          {activePlayerReady && overview && !detail && (
            <>
              {section === "inicio" && (
                <div className="space-y-5">
                  <div>
                    <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                      Olá, {overview.selectedPlayerLabel}
                    </h1>
                    <p className="text-sm text-slate-400">
                      Painel tático focado no seu impacto individual e no próximo passo prático.
                    </p>
                  </div>

                  {overview.headline && (
                    <CalloutCard callout={overview.headline} onOpenMatch={openMatch} />
                  )}

                  {hud ? (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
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
                                : "text-slate-100"
                          }`}
                        >
                          {hud.dominantSide}
                        </div>
                        <div className="mt-2 flex h-1.5 w-full overflow-hidden rounded-sm bg-slate-800">
                          <div
                            className="h-full bg-[#5ea8e6]"
                            style={{ width: `${sideRatioCt}%` }}
                          />
                          <div
                            className="h-full bg-[#e5a93c]"
                            style={{ width: `${100 - sideRatioCt}%` }}
                          />
                        </div>
                        <div className="tabular-nums mt-1.5 text-[11px] text-slate-400">
                          {hud.dominantSideHint}
                        </div>
                      </div>

                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                          <span>K/D & K/D/A</span>
                          <Crosshair className="h-4 w-4 text-[#5ea8e6]" />
                        </div>
                        <div className="tabular-nums mt-1 text-2xl font-bold text-slate-100">
                          {hud.kdValue}
                        </div>
                        <div className="tabular-nums mt-1 text-xs text-slate-400">
                          {hud.kdaLabel}
                        </div>
                      </div>

                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                          <span>ADR (Dano/round)</span>
                          <Flame className="h-4 w-4 text-[#e5a93c]" />
                        </div>
                        <div className="tabular-nums mt-1 text-2xl font-bold text-slate-100">
                          {hud.adrValue}
                        </div>
                        <div className="mt-1 text-xs text-slate-400">{hud.adrHint}</div>
                      </div>

                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                          <span>Aberturas & Trocas</span>
                          <Swords className="h-4 w-4 text-[#5ea8e6]" />
                        </div>
                        <div
                          className={`tabular-nums mt-1 text-2xl font-bold ${
                            hud.openingDiff.startsWith("-")
                              ? "text-[#f2c46d]"
                              : "text-emerald-400"
                          }`}
                        >
                          {hud.openingDiff}
                        </div>
                        <div className="mt-1 text-xs text-slate-400">{hud.openingHint}</div>
                      </div>

                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                          <span>Economia média</span>
                          <PiggyBank className="h-4 w-4 text-[#e5a93c]" />
                        </div>
                        <div className="tabular-nums mt-1 text-2xl font-bold text-slate-100">
                          {hud.economyRate}
                        </div>
                        <div className="mt-1 text-xs text-slate-400">{hud.economyHint}</div>
                      </div>

                      <div className="hud-panel rounded-lg p-4">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.12em] text-slate-400">
                          <span>Disciplina Kit CT</span>
                          <DefuseKitIcon className="h-4 w-4 text-[#5ea8e6]" />
                        </div>
                        <div
                          className={`tabular-nums mt-1 text-2xl font-bold ${toneTextClass(
                            hud.kitCtTone
                          )}`}
                        >
                          {hud.kitCtRate}
                        </div>
                        <div className="mt-1 text-xs text-slate-400">{hud.kitCtHint}</div>
                      </div>
                    </div>
                  ) : (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {overview.primaryKpis.map((kpi) => (
                        <div key={kpi.label} className="hud-panel rounded-lg p-4">
                          <div className="flex items-center justify-between gap-2 text-[11px] text-slate-400">
                            <span>{kpi.label}</span>
                            <span className="rounded border border-slate-700 bg-[#0d1117] px-2 py-0.5 text-[10px]">
                              {kpi.badge}
                            </span>
                          </div>
                          <div className="tabular-nums my-1 text-3xl font-bold text-slate-100">
                            {kpi.value}
                          </div>
                          <div className="text-xs text-slate-400">{kpi.hint}</div>
                        </div>
                      ))}
                    </div>
                  )}

                  {overview.matches.length > 0 && (
                    <section className="hud-panel rounded-lg p-4">
                      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-slate-300">
                          Partidas recentes · clique para inspecionar Round X · frame Y
                        </h2>
                        {overview.matches.length > 6 && (
                          <button
                            type="button"
                            onClick={() => handleSelectSection("partidas")}
                            className="text-[11px] font-semibold text-[#7cc0f5] hover:text-[#a8d6fa]"
                          >
                            Ver todas ({overview.matches.length})
                          </button>
                        )}
                      </div>
                      <div className="divide-y divide-slate-800/80">
                        {overview.matches.slice(0, 6).map((m) => (
                          <button
                            key={`${m.demoSha256}-${m.rulesetVersion}`}
                            type="button"
                            onClick={() =>
                              openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                            }
                            className="flex w-full flex-wrap items-center justify-between gap-3 py-2.5 text-left transition-colors hover:bg-slate-800/35"
                          >
                            <div className="flex min-w-0 items-center gap-3">
                              <TacticalRadarIcon className="h-4 w-4 shrink-0 text-[#5ea8e6]" />
                              <div>
                                <div className="text-sm font-semibold text-slate-100">
                                  {m.mapName}{" "}
                                  <span className="tabular-nums ml-1 text-xs font-normal text-slate-400">
                                    {m.scoreLabel}
                                  </span>
                                </div>
                                <div className="tabular-nums text-[11px] text-slate-400">
                                  K/D {m.kdValue} ({m.kdaLabel}) · {m.roundsLabel}
                                </div>
                              </div>
                            </div>
                            <div className="flex items-center gap-2">
                              <div className="flex flex-wrap gap-1">
                                {m.focusTags.length > 0 ? (
                                  m.focusTags.map((ft) => (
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
                              <ChevronRight className="h-4 w-4 text-slate-500" />
                            </div>
                          </button>
                        ))}
                      </div>
                    </section>
                  )}

                  {overview.teamContext && (
                    <div className="hud-panel rounded-lg p-3.5 text-xs text-slate-300">
                      <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.14em] text-slate-500">
                        Contexto de equipe (secundário)
                      </div>
                      <div className="tabular-nums flex flex-wrap gap-5">
                        <span>{overview.teamContext.score}</span>
                        <span>{overview.teamContext.kda}</span>
                        <span>{overview.teamContext.matches}</span>
                      </div>
                      <p className="mt-1 text-slate-500">{overview.teamContext.note}</p>
                    </div>
                  )}

                  <TechnicalAuditDrawer audit={overview.technicalAudit} />
                </div>
              )}

              {section === "treino" && (
                <div className="space-y-4">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                    Plano de Treino
                  </h1>
                  {overview.trainingPlan.length > 0 ? (
                    overview.trainingPlan.map((item, idx) => (
                      <CalloutCard
                        key={item.ruleId ?? idx}
                        callout={item}
                        onOpenMatch={openMatch}
                      />
                    ))
                  ) : (
                    overview.headline && <CalloutCard callout={overview.headline} />
                  )}
                </div>
              )}

              {section === "combate" && (
                <div className="space-y-4">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                    Combate & Mira
                  </h1>
                  <BarGroupCard title="Dano causado vs sofrido" items={overview.combatBars} />
                </div>
              )}

              {section === "economia" && (
                <div className="space-y-4">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                    Economia & Granadas
                  </h1>
                  <p className="text-sm text-slate-400">
                    Kit CT unificado com compras de equipe e aproveitamento de utilitárias.
                  </p>
                  <div className="space-y-3">
                    {overview.economyHighlights.map((c, i) => (
                      <CalloutCard key={i} callout={c} />
                    ))}
                  </div>
                  <div className="grid gap-3 md:grid-cols-2">
                    <BarGroupCard
                      title="Kit CT e alinhamento de compras"
                      items={overview.economyBars}
                    />
                    <BarGroupCard
                      title="Granadas guardadas ao cair"
                      items={overview.utilityBars}
                    />
                  </div>
                </div>
              )}

              {section === "mapa" && (
                <div className="space-y-4">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                    Leitura de Mapa / Rotação
                  </h1>
                  <BarGroupCard
                    title="Defesa (CT) vs Ataque (TR)"
                    items={overview.mapSideBars}
                  />
                </div>
              )}

              {section === "partidas" && (
                <div className="space-y-4">
                  <h1 className="text-2xl font-bold tracking-tight text-slate-100">
                    Partidas
                  </h1>
                  <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                    {overview.matches.map((m) => (
                      <button
                        key={`${m.demoSha256}-${m.rulesetVersion}`}
                        type="button"
                        onClick={() =>
                          openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                        }
                        className="hud-panel rounded-lg p-4 text-left transition-colors hover:border-[#5ea8e6]"
                      >
                        <div className="flex items-center justify-between">
                          <span className="text-base font-bold text-slate-100">
                            {m.mapName}
                          </span>
                          <span className="tabular-nums text-xs font-semibold text-slate-300">
                            {m.scoreLabel}
                          </span>
                        </div>
                        <div className="tabular-nums mt-1 text-xs text-slate-400">
                          {m.roundsLabel} · K/D {m.kdValue} ({m.kdaLabel})
                        </div>
                        <div className="mt-2 flex flex-wrap gap-1">
                          {m.focusTags.length > 0 ? (
                            m.focusTags.map((ft) => (
                              <span
                                key={ft}
                                className="rounded border border-[#e5a93c]/35 bg-[#e5a93c]/12 px-2 py-0.5 text-[10px] font-medium text-[#f2c46d]"
                              >
                                {ft}
                              </span>
                            ))
                          ) : (
                            <span className="rounded border border-emerald-500/30 bg-emerald-500/12 px-2 py-0.5 text-[10px] font-medium text-emerald-300">
                              Sem alertas fortes
                            </span>
                          )}
                        </div>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}
