import {
  AlertTriangle,
  ArrowLeft,
  ChevronRight,
  Crosshair,
  Database,
  ExternalLink,
  FileSearch,
  Flame,
  FolderSearch,
  PlayCircle,
  RefreshCw,
  Swords,
  UserCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { BarGroupCard, CalloutCard, TechnicalAuditDrawer } from "./components/CoachCards";
import { MapSchematic } from "./components/MapSchematic";
import { Sidebar } from "./components/Sidebar";
import {
  CtShieldIcon,
  DefuseKitIcon,
  GrenadeSmokeIcon,
  RifleIcon,
  TacticalRadarIcon,
  TrStarIcon,
} from "./components/TacticalIcons";
import {
  fetchCoachOverview,
  fetchDatabaseStatus,
  fetchMatchDetail,
  formatBridgeError,
  inspectDemoPath,
  openExternalUrl,
  scanDemosInDirectory,
  selectDemoDirectory,
  selectDemoFile,
} from "./lib/bridge";
import type {
  CoachMatchDetail,
  CoachOverview,
  CoachSectionKey,
  CoachTone,
  DatabaseStatus,
  DemoFileEntry,
  DemoInspection,
  SideFilter,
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
      return "text-stone-100";
  }
}

function tonePillClass(tone: CoachTone): string {
  switch (tone) {
    case "priority":
      return "border-red-500/35 bg-red-500/15 text-red-300";
    case "attention":
      return "border-[#e5a93c]/40 bg-[#e5a93c]/15 text-[#f2c46d]";
    case "ok":
      return "border-emerald-500/35 bg-emerald-500/15 text-emerald-300";
    default:
      return "border-[#c8a97e]/35 bg-[#c8a97e]/12 text-[#e6cfab]";
  }
}

const SIDE_OPTIONS: { key: SideFilter; label: string }[] = [
  { key: "all", label: "Geral" },
  { key: "ct", label: "CT" },
  { key: "tr", label: "TR" },
];

const VIDEO_THEMES = [
  "Todos",
  "Mira & Movimentação",
  "Trocas & Abertura",
  "Utilitários & Economia",
];

const DEMO_SOURCES = [
  {
    label: "Steam Replays",
    url: "https://steamcommunity.com/my/gcpd/730?tab=matchhistorypremier",
  },
  { label: "FACEIT", url: "https://www.faceit.com/" },
  { label: "Leetify", url: "https://leetify.com/" },
];

function matchKey(sha: string, sid: string, ruleset: string): string {
  return `${sha}::${sid}::${ruleset}`;
}

export default function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [section, setSection] = useState<CoachSectionKey>("inicio");
  const [selectedSteamId, setSelectedSteamId] = useState("");
  const [selectedMap, setSelectedMap] = useState("");
  const [selectedSide, setSelectedSide] = useState<SideFilter>("all");
  const [videoTheme, setVideoTheme] = useState("Todos");
  const [dbStatus, setDbStatus] = useState<DatabaseStatus | null>(null);
  const [overview, setOverview] = useState<CoachOverview | null>(null);
  const [detail, setDetail] = useState<CoachMatchDetail | null>(null);
  const [detailRef, setDetailRef] = useState<{
    sha: string;
    sid: string;
    ruleset: string;
  } | null>(null);
  const [loading, setLoading] = useState(true);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [reloadToken, setReloadToken] = useState(0);

  // Busca / inspeção de demos locais
  const [demoNotice, setDemoNotice] = useState<string | null>(null);
  const [inspectedDemo, setInspectedDemo] = useState<DemoInspection | null>(null);
  const [scannedDir, setScannedDir] = useState<string>("");
  const [scannedDemos, setScannedDemos] = useState<DemoFileEntry[]>([]);
  const [demoBusy, setDemoBusy] = useState(false);

  // Comparação lado a lado entre múltiplas partidas
  const [compareKeys, setCompareKeys] = useState<string[]>([]);

  useEffect(() => {
    let active = true;
    async function load() {
      setLoading(true);
      setErrorMessage(null);
      try {
        const [statusRes, overviewRes] = await Promise.allSettled([
          fetchDatabaseStatus(),
          fetchCoachOverview(selectedSteamId, selectedMap, selectedSide),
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
  }, [selectedSteamId, selectedMap, selectedSide, reloadToken]);

  useEffect(() => {
    if (!detailRef) return;
    let active = true;
    fetchMatchDetail(detailRef.sha, detailRef.sid, detailRef.ruleset, selectedSide)
      .then((data) => {
        if (active && data) setDetail(data);
      })
      .catch((err) => {
        if (active) setErrorMessage(formatBridgeError(err));
      });
    return () => {
      active = false;
    };
  }, [selectedSide, detailRef]);

  async function openMatch(sha: string, sid: string, ruleset: string) {
    setLoading(true);
    setErrorMessage(null);
    try {
      const data = await fetchMatchDetail(sha, sid, ruleset, selectedSide);
      setDetailRef({ sha, sid, ruleset });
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
    setDetailRef(null);
    setSection(next);
  }

  async function handleOpenExternal(url: string) {
    try {
      await openExternalUrl(url);
    } catch (err) {
      setDemoNotice(formatBridgeError(err));
    }
  }

  async function handlePickDemoFile() {
    setDemoBusy(true);
    setDemoNotice(null);
    try {
      const path = await selectDemoFile();
      if (!path) return;
      const info = await inspectDemoPath(path);
      setInspectedDemo(info);
    } catch (err) {
      setDemoNotice(formatBridgeError(err));
    } finally {
      setDemoBusy(false);
    }
  }

  async function handlePickDemoFolder() {
    setDemoBusy(true);
    setDemoNotice(null);
    try {
      const dir = await selectDemoDirectory();
      if (!dir) return;
      setScannedDir(dir);
      const list = await scanDemosInDirectory(dir);
      setScannedDemos(list);
      if (list.length === 0) {
        setDemoNotice(`Nenhum arquivo .dem encontrado em '${dir}'.`);
      }
    } catch (err) {
      setDemoNotice(formatBridgeError(err));
    } finally {
      setDemoBusy(false);
    }
  }

  async function handleInspectEntry(path: string) {
    setDemoBusy(true);
    setDemoNotice(null);
    try {
      const info = await inspectDemoPath(path);
      setInspectedDemo(info);
    } catch (err) {
      setDemoNotice(formatBridgeError(err));
    } finally {
      setDemoBusy(false);
    }
  }

  function toggleCompare(key: string) {
    setCompareKeys((prev) => {
      if (prev.includes(key)) return prev.filter((k) => k !== key);
      if (prev.length >= 4) return [...prev.slice(1), key];
      return [...prev, key];
    });
  }

  const hud = overview?.hudSummary;
  const combat = overview?.combatSummary;
  const activePlayerReady =
    Boolean(overview?.hasMatches) && !overview?.needsPlayerSelection;

  const sideRatioCt = hud
    ? hud.ctWinRate + hud.tWinRate > 0
      ? (hud.ctWinRate / (hud.ctWinRate + hud.tWinRate)) * 100
      : 50
    : 50;

  const shellClass =
    selectedSide === "ct"
      ? "hud-shell-ct"
      : selectedSide === "tr"
        ? "hud-shell-tr"
        : "";

  const filteredVideos = (overview?.trainingVideos ?? []).filter(
    (v) => videoTheme === "Todos" || v.theme === videoTheme
  );

  const comparedMatches = (overview?.matches ?? []).filter((m) =>
    compareKeys.includes(matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion))
  );

  return (
    <div className={`flex min-h-screen text-stone-100 ${shellClass}`}>
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((v) => !v)}
        section={section}
        onSelectSection={handleSelectSection}
        players={overview?.players ?? []}
        selectedSteamId={overview?.selectedSteamId || selectedSteamId}
        onSelectPlayer={(sid) => {
          setDetail(null);
          setDetailRef(null);
          setSelectedMap("");
          setCompareKeys([]);
          setSelectedSteamId(sid);
        }}
        maps={overview?.availableMaps ?? []}
        selectedMap={selectedMap}
        onSelectMap={(mp) => {
          setDetail(null);
          setDetailRef(null);
          setSelectedMap(mp);
        }}
      />

      <main className="min-w-0 flex-1 px-6 py-5 lg:px-8">
        <div className="mx-auto max-w-6xl space-y-5">
          {activePlayerReady && overview && (
            <header className="hud-panel flex flex-wrap items-center justify-between gap-3 rounded-lg px-4 py-2.5">
              <div className="flex flex-wrap items-center gap-2.5">
                <span className="inline-flex items-center gap-1.5 rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-xs font-semibold text-stone-100">
                  <UserCheck className="h-3.5 w-3.5 text-[#c8a97e]" />
                  {overview.selectedPlayerLabel}
                </span>
                <span className="inline-flex items-center gap-1.5 rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-xs text-stone-300">
                  <TacticalRadarIcon className="h-3.5 w-3.5 text-[#c8a97e]" />
                  {selectedMap || "Todos os mapas"}
                </span>

                <div
                  role="group"
                  aria-label="Filtrar por lado"
                  className="inline-flex items-center rounded-md border border-stone-700/80 bg-[#121110] p-0.5"
                >
                  {SIDE_OPTIONS.map((opt) => {
                    const active = selectedSide === opt.key;
                    const activeClass =
                      opt.key === "ct"
                        ? "bg-[#5ea8e6]/20 text-[#7cc0f5] ring-1 ring-[#5ea8e6]/50"
                        : opt.key === "tr"
                          ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/50"
                          : "bg-stone-700/60 text-stone-100";
                    return (
                      <button
                        key={opt.key}
                        type="button"
                        onClick={() => setSelectedSide(opt.key)}
                        className={`inline-flex items-center gap-1 rounded px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.06em] transition-colors ${
                          active ? activeClass : "text-stone-400 hover:text-stone-200"
                        }`}
                      >
                        {opt.key === "ct" && <CtShieldIcon className="h-3.5 w-3.5" />}
                        {opt.key === "tr" && <TrStarIcon className="h-3.5 w-3.5" />}
                        {opt.label}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div className="tabular-nums text-[11px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                {overview.matches.length} partida(s) no recorte
              </div>
            </header>
          )}

          {loading && !overview && (
            <div className="hud-panel rounded-lg p-6 text-sm text-stone-400">
              Carregando histórico local…
            </div>
          )}

          {!loading && errorMessage && (
            <div className="hud-panel rounded-lg border-[#e5a93c]/45 p-8 text-center">
              <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-[#e5a93c]" />
              <h2 className="text-lg font-bold text-stone-100">
                Não foi possível abrir o histórico local
              </h2>
              <p className="mx-auto mt-1 max-w-xl text-xs text-stone-300">
                {errorMessage}
              </p>
              {(dbStatus?.triedPaths?.length || dbStatus?.path) && (
                <div className="mx-auto mt-4 max-w-xl rounded-md border border-stone-800 bg-[#121110] p-3 text-left text-[11px] text-stone-400">
                  <div className="mb-1 font-semibold text-stone-300">
                    Caminho(s) procurado(s):
                  </div>
                  <ul className="space-y-0.5 font-mono text-stone-300">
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
              <p className="mx-auto mt-4 max-w-xl text-xs text-stone-400">
                Gere o banco com a CLI da v1 (tag <code className="font-mono text-stone-300">v1.0.0-python</code>) ou defina{" "}
                <code className="rounded bg-[#121110] px-1 py-0.5 font-mono text-[#e6cfab]">
                  CS2_AGENT_DB
                </code>{" "}
                apontando para seu <code className="font-mono text-stone-300">history.db</code>.
              </p>
              <div className="mt-4 flex flex-col items-center gap-3">
                <code className="inline-block rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 font-mono text-xs text-[#e6cfab]">
                  cs2-agent db ingest &lt;arquivo.dem ou pasta&gt;
                </code>
                <button
                  type="button"
                  onClick={() => setReloadToken((n) => n + 1)}
                  className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97]"
                >
                  <RefreshCw className="h-3.5 w-3.5" />
                  Tentar novamente
                </button>
              </div>
            </div>
          )}

          {!loading && !errorMessage && overview && !overview.hasMatches && (
            <div className="hud-panel rounded-lg border-dashed border-stone-700 p-8 text-center">
              <Database className="mx-auto mb-3 h-8 w-8 text-[#c8a97e]" />
              <h2 className="text-lg font-bold text-stone-100">
                Nenhuma partida encontrada no histórico local
              </h2>
              <p className="mx-auto mt-1 max-w-md text-xs text-stone-400">
                {dbStatus?.error ||
                  "Adicione replays pela v1 Python (tag v1.0.0-python) ou busque demos locais na aba Partidas."}
              </p>
              <div className="mt-4 flex flex-col items-center gap-3">
                <code className="inline-block rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 font-mono text-xs text-[#e6cfab]">
                  cs2-agent db ingest &lt;arquivo.dem ou pasta&gt;
                </code>
                <button
                  type="button"
                  onClick={() => setReloadToken((n) => n + 1)}
                  className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3.5 py-1.5 text-xs font-semibold text-stone-200 hover:border-[#c8a97e]"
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
                <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                  Antes de começar: quem é você?
                </h1>
                <p className="text-sm text-stone-400">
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
                    className="hud-panel flex items-center justify-between rounded-lg p-4 text-left transition-colors hover:border-[#c8a97e]"
                  >
                    <div>
                      <div className="text-base font-bold text-stone-100">
                        {p.displayName}
                      </div>
                      <div className="text-xs text-stone-400">
                        {p.matchesCount} partida(s) · {p.maps.join(", ")}
                      </div>
                    </div>
                    <span className="inline-flex items-center gap-1 rounded-md bg-[#c8a97e] px-3 py-1.5 text-xs font-semibold text-stone-950">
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
                onClick={() => {
                  setDetail(null);
                  setDetailRef(null);
                }}
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
              >
                <ArrowLeft className="h-4 w-4" />
                Voltar às partidas
              </button>
              <div>
                <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                  {detail.mapName} · {detail.playerLabel}
                </h1>
                <p className="text-sm text-stone-300">{detail.headline}</p>
                <p className="tabular-nums text-xs text-stone-400">
                  {detail.kdaLabel} · {detail.scoreContext}
                </p>
              </div>
              <div className="space-y-3">
                {detail.focusItems.map((item, idx) => (
                  <CalloutCard key={item.ruleId ?? idx} callout={item} />
                ))}
              </div>

              {detail.recommendations.length > 0 && (
                <section className="hud-panel rounded-lg p-4">
                  <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                    Guias e vídeos desta partida
                  </h3>
                  <div className="grid gap-2.5 md:grid-cols-2">
                    {detail.recommendations.map((rec, idx) => (
                      <div
                        key={`${rec.title}-${idx}`}
                        className="rounded-md border border-stone-800 bg-[#121110]/80 p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-[#e6cfab]">
                            {rec.ruleShort}
                          </span>
                          <span className="text-[10px] text-stone-500">{rec.source}</span>
                        </div>
                        <div className="mt-1 font-semibold text-stone-100">{rec.title}</div>
                        <p className="mt-1 text-stone-400">{rec.practicalFocus}</p>
                        {rec.url && (
                          <button
                            type="button"
                            onClick={() => void handleOpenExternal(rec.url!)}
                            className="mt-2 inline-flex items-center gap-1 font-semibold text-[#f2c46d] hover:text-[#fbd893]"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                            Abrir vídeo/guia
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                </section>
              )}

              <div className="grid gap-3 md:grid-cols-2">
                <BarGroupCard title="Equilíbrio CT vs TR" items={detail.sideBars} />
                <div className="hud-panel rounded-lg p-4 text-xs text-stone-300">
                  <h3 className="mb-2 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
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
                    <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                      Olá, {overview.selectedPlayerLabel}
                    </h1>
                    <p className="text-sm text-stone-400">
                      Painel tático focado no seu impacto individual e nas situações que mais se repetem.
                    </p>
                  </div>

                  {overview.headline && (
                    <CalloutCard callout={overview.headline} onOpenMatch={openMatch} />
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
                          <div
                            className="h-full bg-[#5ea8e6]"
                            style={{ width: `${sideRatioCt}%` }}
                          />
                          <div
                            className="h-full bg-[#e5a93c]"
                            style={{ width: `${100 - sideRatioCt}%` }}
                          />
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
                        <div className="tabular-nums mt-1 text-xs text-stone-400">
                          {hud.kdaLabel}
                        </div>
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
                            hud.openingDiff.startsWith("-")
                              ? "text-[#f2c46d]"
                              : "text-emerald-400"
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
                        <div
                          className={`tabular-nums mt-1 text-2xl font-bold ${toneTextClass(
                            hud.kitCtTone
                          )}`}
                        >
                          {hud.kitCtRate}
                        </div>
                        <div className="mt-1 text-xs text-stone-400">{hud.kitCtHint}</div>
                      </div>
                    </div>
                  ) : (
                    <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                      {overview.primaryKpis.map((kpi) => (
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

                  {overview.matches.length > 0 && (
                    <section className="hud-panel rounded-lg p-4">
                      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                          Partidas recentes · clique para ver situações e frequência
                        </h2>
                        {overview.matches.length > 6 && (
                          <button
                            type="button"
                            onClick={() => handleSelectSection("partidas")}
                            className="text-[11px] font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
                          >
                            Ver todas ({overview.matches.length})
                          </button>
                        )}
                      </div>
                      <div className="divide-y divide-stone-800/80">
                        {overview.matches.slice(0, 6).map((m) => (
                          <button
                            key={matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion)}
                            type="button"
                            onClick={() =>
                              openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                            }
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
                              <ChevronRight className="h-4 w-4 text-stone-500" />
                            </div>
                          </button>
                        ))}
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
              )}

              {section === "treino" && (
                <div className="space-y-5">
                  <div>
                    <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                      Plano de Treino
                    </h1>
                    <p className="text-sm text-stone-400">
                      Prioridades práticas e vídeos curados do YouTube ligados ao seu desempenho.
                    </p>
                  </div>

                  {overview.trainingPlan.length > 0 ? (
                    <div className="space-y-3">
                      {overview.trainingPlan.map((item, idx) => (
                        <CalloutCard
                          key={item.ruleId ?? idx}
                          callout={item}
                          onOpenMatch={openMatch}
                        />
                      ))}
                    </div>
                  ) : (
                    overview.headline && <CalloutCard callout={overview.headline} />
                  )}

                  <section className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-[0.08em] text-stone-200">
                        <PlayCircle className="h-4 w-4 text-[#e5a93c]" />
                        Vídeos curados no YouTube
                      </h2>
                      <div className="flex flex-wrap gap-1.5">
                        {VIDEO_THEMES.map((theme) => {
                          const active = videoTheme === theme;
                          return (
                            <button
                              key={theme}
                              type="button"
                              onClick={() => setVideoTheme(theme)}
                              className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                                active
                                  ? "border-[#c8a97e]/65 bg-[#c8a97e]/15 text-[#e6cfab]"
                                  : "border-stone-700/80 bg-[#121110] text-stone-400 hover:text-stone-200"
                              }`}
                            >
                              {theme}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="grid gap-3 md:grid-cols-2">
                      {filteredVideos.map((v) => (
                        <div
                          key={v.id}
                          className={`hud-panel flex flex-col justify-between rounded-lg p-4 ${
                            v.matched ? "border-l-[3px] border-l-[#e5a93c]" : ""
                          }`}
                        >
                          <div>
                            <div className="flex flex-wrap items-center justify-between gap-2 text-[10px]">
                              <span className="font-semibold uppercase tracking-[0.1em] text-[#c8a97e]">
                                {v.theme}
                              </span>
                              <div className="flex items-center gap-1.5">
                                {v.matched && (
                                  <span className="rounded border border-[#e5a93c]/45 bg-[#e5a93c]/15 px-2 py-0.5 font-semibold text-[#f2c46d]">
                                    Recomendado
                                  </span>
                                )}
                                <span className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 font-mono text-stone-300">
                                  {v.timestampLabel}
                                </span>
                              </div>
                            </div>
                            <h3 className="mt-2 text-sm font-bold text-stone-100">
                              {v.title}
                            </h3>
                            <div className="mt-0.5 text-[11px] text-stone-400">
                              Canal: {v.channel}
                            </div>
                            <p className="mt-2 text-xs text-stone-300">
                              {v.practicalFocus}
                            </p>
                            <p className="mt-1 text-[11px] text-stone-400">
                              Quando aplicar: {v.whenToApply}
                            </p>
                          </div>
                          <button
                            type="button"
                            onClick={() => void handleOpenExternal(v.url)}
                            className="mt-3 inline-flex w-fit items-center gap-1.5 rounded-md border border-[#e5a93c]/45 bg-[#e5a93c]/12 px-3 py-1.5 text-xs font-semibold text-[#f2c46d] transition-colors hover:bg-[#e5a93c]/20"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                            Assistir no YouTube
                          </button>
                        </div>
                      ))}
                    </div>
                  </section>
                </div>
              )}

              {section === "combate" && (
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
                    <span className="rounded border border-stone-700/80 bg-[#121110] px-2.5 py-1 text-[11px] font-semibold uppercase tracking-[0.08em] text-stone-300">
                      Recorte: {combat?.sideLabel ?? "Geral"}
                    </span>
                  </div>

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
                        <div className="mt-0.5 text-[11px] text-stone-400">
                          {combat.hsHint}
                        </div>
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
                        <div className="mt-0.5 text-[11px] text-stone-400">
                          Primeiros duelos
                        </div>
                      </div>

                      <div className="hud-panel rounded-lg p-3.5">
                        <div className="flex items-center justify-between text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                          <span>Trocas</span>
                          <CtShieldIcon className="h-3.5 w-3.5 text-[#5ea8e6]" />
                        </div>
                        <div
                          className={`mt-1 text-base font-bold ${toneTextClass(
                            combat.tradeTone
                          )}`}
                        >
                          {combat.tradeLabel}
                        </div>
                        <div className="mt-0.5 text-[11px] text-stone-400">
                          Mortes isoladas
                        </div>
                      </div>
                    </div>
                  )}

                  <BarGroupCard title="Dano e precisão" items={overview.combatBars} />

                  {overview.combatHighlights.length > 0 && (
                    <div className="space-y-3">
                      {overview.combatHighlights.map((c, idx) => (
                        <CalloutCard
                          key={c.ruleId ?? idx}
                          callout={c}
                          onOpenMatch={openMatch}
                        />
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
                    {combat && combat.moments.length > 0 ? (
                      <div className="divide-y divide-stone-800/80">
                        {combat.moments.map((ev, i) => (
                          <button
                            key={`${ev.demoSha256}-${ev.situation}-${i}`}
                            type="button"
                            onClick={() =>
                              openMatch(ev.demoSha256, ev.steamId, ev.ruleset)
                            }
                            className="flex w-full flex-col gap-1.5 py-3 text-left transition-colors hover:bg-stone-800/35 sm:flex-row sm:items-center sm:justify-between"
                          >
                            <div className="space-y-1">
                              <div className="flex flex-wrap items-center gap-2">
                                <span className="rounded border border-[#c8a97e]/40 bg-[#c8a97e]/12 px-2 py-0.5 text-[10px] font-semibold uppercase text-[#e6cfab]">
                                  {ev.mapName}
                                </span>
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

                  <TechnicalAuditDrawer audit={overview.technicalAudit} />
                </div>
              )}

              {section === "economia" && (
                <div className="space-y-4">
                  <div className="flex items-center gap-2.5">
                    <GrenadeSmokeIcon className="h-6 w-6 text-[#e5a93c]" />
                    <div>
                      <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                        Economia & Granadas
                      </h1>
                      <p className="text-sm text-stone-400">
                        Kit CT unificado com compras de equipe e aproveitamento de utilitárias.
                      </p>
                    </div>
                  </div>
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
                <div className="space-y-5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2.5">
                      <TacticalRadarIcon className="h-6 w-6 text-[#c8a97e]" />
                      <div>
                        <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                          Leitura de Mapa Comparativa
                        </h1>
                        <p className="text-xs text-stone-400">
                          Aproveitamento entre partidas, tendências, zonas quentes e falhas recorrentes por mapa.
                        </p>
                      </div>
                    </div>
                    {selectedMap && (
                      <button
                        type="button"
                        onClick={() => setSelectedMap("")}
                        className="rounded-md border border-stone-700 bg-[#121110] px-2.5 py-1 text-[11px] font-semibold text-stone-300 hover:border-[#c8a97e]"
                      >
                        Mostrar todos os mapas
                      </button>
                    )}
                  </div>

                  <MapSchematic maps={overview.mapComparisons} />

                  <div className="grid gap-3 md:grid-cols-2">
                    {overview.mapComparisons.map((mp) => (
                      <div key={mp.mapName} className="hud-panel rounded-lg p-4 space-y-3">
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h3 className="text-base font-bold text-stone-100">
                              {mp.mapName}
                            </h3>
                            <p className="tabular-nums text-[11px] text-stone-400">
                              {mp.matchesCount} partida(s) · Win Rate {mp.winRateLabel} · K/D {mp.kdValue} · ADR {mp.adrValue}
                            </p>
                          </div>
                          <span
                            className={`rounded border px-2 py-0.5 text-[10px] font-semibold uppercase tracking-[0.08em] ${tonePillClass(
                              mp.trendTone
                            )}`}
                          >
                            {mp.trendLabel}
                          </span>
                        </div>

                        <div>
                          <div className="mb-1 flex justify-between text-[11px] tabular-nums">
                            <span className="text-[#7cc0f5]">CT {mp.ctLabel}</span>
                            <span className="text-[#f2c46d]">TR {mp.tLabel}</span>
                          </div>
                          <div className="flex h-2 w-full overflow-hidden rounded-sm bg-stone-800">
                            <div
                              className="h-full bg-[#5ea8e6]"
                              style={{
                                width: `${
                                  mp.ctWinRate + mp.tWinRate > 0
                                    ? (mp.ctWinRate / (mp.ctWinRate + mp.tWinRate)) * 100
                                    : 50
                                }%`,
                              }}
                            />
                            <div
                              className="h-full bg-[#e5a93c]"
                              style={{
                                width: `${
                                  mp.ctWinRate + mp.tWinRate > 0
                                    ? (mp.tWinRate / (mp.ctWinRate + mp.tWinRate)) * 100
                                    : 50
                                }%`,
                              }}
                            />
                          </div>
                        </div>

                        <div className="grid gap-2 text-[11px] sm:grid-cols-2">
                          <div className="rounded border border-stone-800/90 bg-[#121110]/80 p-2">
                            <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                              Falhas recorrentes
                            </div>
                            {mp.topIssues.length > 0 ? (
                              <div className="flex flex-wrap gap-1">
                                {mp.topIssues.map((it) => (
                                  <span
                                    key={it}
                                    className="rounded border border-[#e5a93c]/35 bg-[#e5a93c]/12 px-1.5 py-0.5 text-[10px] text-[#f2c46d]"
                                  >
                                    {it}
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <span className="text-stone-400">Sem alertas recorrentes</span>
                            )}
                          </div>
                          <div className="rounded border border-stone-800/90 bg-[#121110]/80 p-2">
                            <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                              Zonas quentes
                            </div>
                            {mp.hotZones.length > 0 ? (
                              <div className="flex flex-wrap gap-1">
                                {mp.hotZones.map((z) => (
                                  <span
                                    key={z}
                                    className="rounded border border-stone-700 bg-stone-800/70 px-1.5 py-0.5 text-[10px] text-stone-200"
                                  >
                                    {z}
                                  </span>
                                ))}
                              </div>
                            ) : (
                              <span className="text-stone-400">Sem mapa de calor salvo</span>
                            )}
                          </div>
                        </div>

                        <button
                          type="button"
                          onClick={() => setSelectedMap(mp.mapName)}
                          className="text-xs font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
                        >
                          Filtrar histórico em {mp.mapName}
                        </button>
                      </div>
                    ))}
                  </div>

                  <BarGroupCard
                    title="Equilíbrio agregado CT vs TR"
                    items={overview.mapSideBars}
                  />
                </div>
              )}

              {section === "partidas" && (
                <div className="space-y-5">
                  <div>
                    <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                      Partidas & Demos
                    </h1>
                    <p className="text-xs text-stone-400">
                      Compare múltiplas partidas lado a lado ou localize arquivos `.dem` no computador.
                    </p>
                  </div>

                  {/* Pesquisa / importação de demos locais + links oficiais externos */}
                  <section className="hud-panel rounded-lg p-4 space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-200">
                          Importar & Buscar demos (.dem)
                        </h2>
                        <p className="text-[11px] text-stone-400">
                          Selecione um arquivo ou varra uma pasta local. Para baixar novas demos, abra sua origem oficial no navegador (sem scraping autenticado de terceiros).
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={demoBusy}
                          onClick={() => void handlePickDemoFile()}
                          className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97] disabled:opacity-60"
                        >
                          <FileSearch className="h-3.5 w-3.5" />
                          Selecionar .dem
                        </button>
                        <button
                          type="button"
                          disabled={demoBusy}
                          onClick={() => void handlePickDemoFolder()}
                          className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs font-semibold text-stone-200 transition-colors hover:border-[#c8a97e] disabled:opacity-60"
                        >
                          <FolderSearch className="h-3.5 w-3.5" />
                          Varrer pasta local
                        </button>
                      </div>
                    </div>

                    <div className="flex flex-wrap items-center gap-2 border-t border-stone-800/80 pt-2.5 text-[11px]">
                      <span className="text-stone-500">Baixar demo (externo):</span>
                      {DEMO_SOURCES.map((src) => (
                        <button
                          key={src.label}
                          type="button"
                          onClick={() => void handleOpenExternal(src.url)}
                          className="inline-flex items-center gap-1 rounded border border-stone-700/80 bg-[#121110] px-2 py-0.5 font-medium text-stone-300 hover:border-[#c8a97e] hover:text-[#e6cfab]"
                        >
                          <ExternalLink className="h-3 w-3" />
                          {src.label}
                        </button>
                      ))}
                    </div>

                    {demoNotice && (
                      <div className="rounded-md border border-[#e5a93c]/40 bg-[#e5a93c]/10 px-3 py-2 text-xs text-[#f2c46d]">
                        {demoNotice}
                      </div>
                    )}

                    {inspectedDemo && (
                      <div className="rounded-md border border-[#c8a97e]/35 bg-[#121110]/90 p-3 text-xs space-y-1.5">
                        <div className="font-semibold text-stone-100">
                          Demo pronta: {inspectedDemo.fileName}
                        </div>
                        <div className="tabular-nums text-[11px] text-stone-400">
                          Tamanho: {(inspectedDemo.sizeBytes / (1024 * 1024)).toFixed(1)} MB · SHA-256:{" "}
                          <code className="font-mono text-stone-300">
                            {inspectedDemo.sha256.slice(0, 16)}…
                          </code>
                        </div>
                        <p className="text-[11px] text-stone-400">{inspectedDemo.note}</p>
                        <code className="block overflow-x-auto rounded border border-stone-800 bg-[#191715] px-2.5 py-1.5 font-mono text-[11px] text-[#e6cfab]">
                          cs2-agent db ingest &quot;{inspectedDemo.path}&quot;
                        </code>
                      </div>
                    )}

                    {scannedDemos.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="text-[11px] text-stone-400">
                          {scannedDemos.length} demo(s) encontrada(s) em{" "}
                          <span className="font-mono text-stone-300">{scannedDir}</span>
                        </div>
                        <div className="max-h-48 divide-y divide-stone-800/80 overflow-y-auto rounded-md border border-stone-800 bg-[#121110]/85">
                          {scannedDemos.map((entry) => (
                            <div
                              key={entry.path}
                              className="flex flex-wrap items-center justify-between gap-2 px-3 py-2 text-xs"
                            >
                              <div className="min-w-0">
                                <div className="truncate font-semibold text-stone-100">
                                  {entry.fileName}
                                </div>
                                <div className="tabular-nums truncate text-[10px] text-stone-500">
                                  {entry.sizeMb} · {entry.modTime} · {entry.dir}
                                </div>
                              </div>
                              <button
                                type="button"
                                onClick={() => void handleInspectEntry(entry.path)}
                                className="rounded border border-stone-700 bg-[#191715] px-2.5 py-1 text-[11px] font-semibold text-[#e6cfab] hover:border-[#c8a97e]"
                              >
                                Inspecionar
                              </button>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </section>

                  {/* Comparação multi-demo lado a lado */}
                  {comparedMatches.length >= 2 && (
                    <section className="hud-panel rounded-lg p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-[#e6cfab]">
                          Comparação lado a lado ({comparedMatches.length} partidas)
                        </h2>
                        <button
                          type="button"
                          onClick={() => setCompareKeys([])}
                          className="text-[11px] font-semibold text-stone-400 hover:text-stone-200"
                        >
                          Limpar seleção
                        </button>
                      </div>
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-stone-800 text-[10px] uppercase tracking-[0.1em] text-stone-500">
                            <tr>
                              <th className="py-2 pr-3">Mapa</th>
                              <th className="py-2 pr-3">Placar</th>
                              <th className="py-2 pr-3">K/D</th>
                              <th className="py-2 pr-3">K/D/A</th>
                              <th className="py-2 pr-3">Rounds</th>
                              <th className="py-2 pr-3">Alertas</th>
                              <th className="py-2 text-right">Ação</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-stone-800/70 tabular-nums">
                            {comparedMatches.map((m) => (
                              <tr key={matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion)}>
                                <td className="py-2 pr-3 font-semibold text-stone-100">
                                  {m.mapName}
                                </td>
                                <td className="py-2 pr-3 text-stone-300">{m.scoreLabel}</td>
                                <td className="py-2 pr-3 font-semibold text-[#e6cfab]">
                                  {m.kdValue}
                                </td>
                                <td className="py-2 pr-3 text-stone-300">{m.kdaLabel}</td>
                                <td className="py-2 pr-3 text-stone-400">{m.roundsLabel}</td>
                                <td className="py-2 pr-3">
                                  {m.focusTags.length > 0 ? m.focusTags.join(", ") : "Estável"}
                                </td>
                                <td className="py-2 text-right">
                                  <button
                                    type="button"
                                    onClick={() =>
                                      openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                                    }
                                    className="font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
                                  >
                                    Abrir
                                  </button>
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </section>
                  )}

                  <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-3">
                    {overview.matches.map((m) => {
                      const key = matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion);
                      const isCompared = compareKeys.includes(key);
                      return (
                        <div
                          key={key}
                          className={`hud-panel flex flex-col justify-between rounded-lg p-4 transition-colors ${
                            isCompared ? "border-[#c8a97e]" : "hover:border-[#c8a97e]/60"
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() =>
                              openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                            }
                            className="text-left"
                          >
                            <div className="flex items-center justify-between">
                              <span className="text-base font-bold text-stone-100">
                                {m.mapName}
                              </span>
                              <span className="tabular-nums text-xs font-semibold text-stone-300">
                                {m.scoreLabel}
                              </span>
                            </div>
                            <div className="tabular-nums mt-1 text-xs text-stone-400">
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

                          <div className="mt-3 flex items-center justify-between border-t border-stone-800/80 pt-2">
                            <button
                              type="button"
                              onClick={() => toggleCompare(key)}
                              className={`text-[11px] font-semibold transition-colors ${
                                isCompared
                                  ? "text-[#e6cfab]"
                                  : "text-stone-400 hover:text-stone-200"
                              }`}
                            >
                              {isCompared ? "✓ Selecionada p/ comparar" : "+ Comparar"}
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                openMatch(m.demoSha256, m.focusSteamId, m.rulesetVersion)
                              }
                              className="text-[11px] font-semibold text-stone-300 hover:text-[#e6cfab]"
                            >
                              Detalhes →
                            </button>
                          </div>
                        </div>
                      );
                    })}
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
