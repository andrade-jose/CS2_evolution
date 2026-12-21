import {
  AlertTriangle,
  Database,
  FilePlus2,
  FolderOpen,
  FolderPlus,
  Loader2,
  RefreshCw,
  UserCheck,
} from "lucide-react";
import { useEffect, useState } from "react";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { MovementHeatmapView } from "./components/MovementHeatmapView";
import { Sidebar } from "./components/Sidebar";
import { TacticalRadarIcon, CtShieldIcon, TrStarIcon } from "./components/TacticalIcons";
import { TacticsView } from "./components/TacticsView";
import { CombatSection } from "./components/views/CombatSection";
import { EconomySection } from "./components/views/EconomySection";
import { MatchDetailView } from "./components/views/MatchDetailView";
import { MatchesSection } from "./components/views/MatchesSection";
import { OverviewSection } from "./components/views/OverviewSection";
import { TrainingSection } from "./components/views/TrainingSection";
import { WhereToFindDemos } from "./components/views/shared";
import {
  clearMatchHistory,
  fetchCoachOverview,
  fetchDatabaseStatus,
  fetchMatchDetail,
  formatBridgeError,
  getPlayerRolePrefs,
  getPreferredPlayer,
  importDemoDirectory,
  importDemoFile,
  openDataDir,
  openExternalUrl,
  scanDemosInDirectory,
  selectDemoDirectory,
  selectDemoFile,
  setIsIGL,
  setPreferredPlayer,
} from "./lib/bridge";
import type {
  BatchIngestResult,
  CoachMatchDetail,
  CoachOverview,
  CoachSectionKey,
  DatabaseStatus,
  DemoFileEntry,
  SideFilter,
} from "./types/coach";

const SIDE_OPTIONS: { key: SideFilter; label: string }[] = [
  { key: "all", label: "Geral" },
  { key: "ct", label: "CT" },
  { key: "tr", label: "TR" },
];

export default function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [section, setSection] = useState<CoachSectionKey>("inicio");
  const [selectedSteamId, setSelectedSteamId] = useState("");
  const [prefsReady, setPrefsReady] = useState(false);
  const [selectedMap, setSelectedMap] = useState("");
  const [selectedSide, setSelectedSide] = useState<SideFilter>("all");
  const [isIgl, setIsIglState] = useState(false);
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

  // Importação nativa e varredura local
  const [demoBusy, setDemoBusy] = useState(false);
  const [importProgress, setImportProgress] = useState<string | null>(null);
  const [importNotice, setImportNotice] = useState<{
    tone: "ok" | "attention" | "error";
    text: string;
  } | null>(null);
  const [scannedDir, setScannedDir] = useState("");
  const [scannedDemos, setScannedDemos] = useState<DemoFileEntry[]>([]);
  const [batchSummary, setBatchSummary] = useState<BatchIngestResult | null>(null);
  const [confirmClearHistory, setConfirmClearHistory] = useState(false);
  const [clearingHistory, setClearingHistory] = useState(false);

  // Comparação lado a lado entre múltiplas partidas
  const [compareKeys, setCompareKeys] = useState<string[]>([]);

  useEffect(() => {
    let active = true;
    getPreferredPlayer()
      .then((pref) => {
        if (!active) return;
        if (pref?.steamId) setSelectedSteamId(pref.steamId);
        if (typeof pref?.isIgl === "boolean") setIsIglState(pref.isIgl);
      })
      .catch((err) => {
        if (!active) return;
        setImportNotice({
          tone: "error",
          text: `Não foi possível restaurar o jogador salvo: ${formatBridgeError(err)}`,
        });
      })
      .finally(() => {
        if (active) setPrefsReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  // Atualiza status do banco apenas no boot, após importação/limpeza ou retry manual.
  useEffect(() => {
    if (!prefsReady) return;
    let active = true;
    fetchDatabaseStatus()
      .then((status) => {
        if (active) setDbStatus(status);
      })
      .catch(() => {
        // Erros de carregamento são exibidos pelo fetchCoachOverview.
      });
    return () => {
      active = false;
    };
  }, [prefsReady, reloadToken]);

  useEffect(() => {
    if (!prefsReady) return;
    let active = true;
    async function load() {
      setLoading(true);
      setErrorMessage(null);
      try {
        const data = await fetchCoachOverview(selectedSteamId, selectedMap, selectedSide);
        if (!active) return;
        setOverview(data);
        if (typeof data.isIgl === "boolean") setIsIglState(data.isIgl);
        if (selectedSteamId && data.needsPlayerSelection) {
          setSelectedSteamId("");
        } else if (!selectedSteamId && data.selectedSteamId) {
          setSelectedSteamId(data.selectedSteamId);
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
  }, [prefsReady, selectedSteamId, selectedMap, selectedSide, reloadToken]);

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

  function handleSelectPlayer(sid: string) {
    setDetail(null);
    setDetailRef(null);
    setSelectedMap("");
    setCompareKeys([]);
    setSelectedSteamId(sid);
    const match = (Array.isArray(overview?.players) ? overview.players : []).find(
      (p) => p.steamId === sid
    );
    void setPreferredPlayer(sid, match?.displayName ?? "").catch((err) => {
      setImportNotice({
        tone: "error",
        text: `Não foi possível salvar o jogador preferido: ${formatBridgeError(err)}`,
      });
    });
    void getPlayerRolePrefs(sid)
      .then((prefs) => {
        setIsIglState(Boolean(prefs.isIgl));
      })
      .catch((err) => {
        setImportNotice({
          tone: "error",
          text: `Não foi possível carregar preferência IGL: ${formatBridgeError(err)}`,
        });
      });
  }

  function handleToggleIsIgl(next: boolean) {
    const activeSid = overview?.selectedSteamId || selectedSteamId;
    setIsIglState(next);
    setOverview((prev) => (prev ? { ...prev, isIgl: next } : prev));
    void setIsIGL(activeSid, next).catch((err) => {
      setIsIglState(!next);
      setOverview((prev) => (prev ? { ...prev, isIgl: !next } : prev));
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    });
  }

  function handleBackToMatches() {
    setDetail(null);
    setDetailRef(null);
    setErrorMessage(null);
    setSection("partidas");
  }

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
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    }
  }

  async function handleOpenDataDir() {
    try {
      await openDataDir();
    } catch (err) {
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    }
  }

  async function handleImportSingleFile(explicitPath?: string) {
    setDemoBusy(true);
    setImportNotice(null);
    setImportProgress("Selecionando arquivo de demo…");
    try {
      const path = explicitPath ?? (await selectDemoFile());
      if (!path) {
        setImportProgress(null);
        return;
      }
      setImportProgress("Descompactando e analisando demo nativamente em Go…");
      const res = await importDemoFile(path);
      setImportNotice({ tone: res.skipped ? "attention" : "ok", text: res.note });
      setReloadToken((n) => n + 1);
    } catch (err) {
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    } finally {
      setImportProgress(null);
      setDemoBusy(false);
    }
  }

  async function runImportDirectory(dir: string) {
    setDemoBusy(true);
    setImportNotice(null);
    setBatchSummary(null);
    setConfirmClearHistory(false);
    setImportProgress("Buscando e importando demos (.dem, .bz2, .gz, .zip)…");
    try {
      setScannedDir(dir);
      const found = await scanDemosInDirectory(dir);
      setScannedDemos(found);
      if (found.length === 0) {
        setImportNotice({
          tone: "attention",
          text: `Nenhum arquivo .dem, .bz2, .gz ou .zip encontrado em '${dir}'.`,
        });
        return;
      }
      const batch = await importDemoDirectory(dir);
      setBatchSummary(batch);
      setImportNotice({
        tone: batch.failed > 0 ? "attention" : "ok",
        text: `Lote finalizado: ${batch.imported} importada(s), ${batch.skipped} duplicada(s)/ignorada(s), ${batch.failed} falha(s) de ${batch.processed}.`,
      });
      setReloadToken((n) => n + 1);
    } catch (err) {
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    } finally {
      setImportProgress(null);
      setDemoBusy(false);
    }
  }

  async function handleImportFolder() {
    setDemoBusy(true);
    setImportNotice(null);
    setImportProgress("Selecionando pasta com demos…");
    try {
      const dir = await selectDemoDirectory();
      if (!dir) {
        setImportProgress(null);
        setDemoBusy(false);
        return;
      }
      await runImportDirectory(dir);
    } catch (err) {
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
      setImportProgress(null);
      setDemoBusy(false);
    }
  }

  async function handleConfirmClearHistory() {
    setClearingHistory(true);
    setImportNotice(null);
    try {
      const res = await clearMatchHistory(true);
      setConfirmClearHistory(false);
      setDetail(null);
      setDetailRef(null);
      setCompareKeys([]);
      setSelectedMap("");
      setScannedDemos([]);
      setScannedDir("");
      setBatchSummary(null);
      setImportNotice({ tone: "ok", text: res.message });
      setReloadToken((n) => n + 1);
    } catch (err) {
      setImportNotice({ tone: "error", text: formatBridgeError(err) });
    } finally {
      setClearingHistory(false);
    }
  }

  function toggleCompare(key: string) {
    setCompareKeys((prev) => {
      if (prev.includes(key)) return prev.filter((k) => k !== key);
      if (prev.length >= 4) return [...prev.slice(1), key];
      return [...prev, key];
    });
  }

  const safePlayers = Array.isArray(overview?.players) ? overview.players : [];
  const safeMaps = Array.isArray(overview?.availableMaps) ? overview.availableMaps : [];
  const safeMatches = Array.isArray(overview?.matches) ? overview.matches : [];
  const activePlayerReady =
    Boolean(overview?.hasMatches) && !overview?.needsPlayerSelection;

  const shellClass =
    selectedSide === "ct"
      ? "hud-shell-ct"
      : selectedSide === "tr"
        ? "hud-shell-tr"
        : "";

  const noticeClass =
    importNotice?.tone === "ok"
      ? "border-emerald-500/40 bg-emerald-500/10 text-emerald-300"
      : importNotice?.tone === "error"
        ? "border-red-500/40 bg-red-500/10 text-red-300"
        : "border-[#e5a93c]/40 bg-[#e5a93c]/10 text-[#f2c46d]";

  return (
    <div className={`flex min-h-screen text-stone-100 ${shellClass}`}>
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={() => setCollapsed((v) => !v)}
        section={section}
        onSelectSection={handleSelectSection}
        players={safePlayers}
        selectedSteamId={overview?.selectedSteamId || selectedSteamId}
        onSelectPlayer={handleSelectPlayer}
        maps={safeMaps}
        selectedMap={selectedMap}
        onSelectMap={(mp) => {
          setDetail(null);
          setDetailRef(null);
          setSelectedMap(mp);
        }}
        onOpenDataDir={() => void handleOpenDataDir()}
      />

      <main className="min-w-0 flex-1 px-6 py-5 lg:px-8">
        <div className="mx-auto max-w-6xl space-y-5">
          <ErrorBoundary
            resetKey={`${section}-${detailRef?.sha ?? ""}-${selectedSteamId}-${selectedMap}-${selectedSide}`}
            onBackToMatches={handleBackToMatches}
          >
            {section === "taticas" ? (
              <TacticsView defaultMap={selectedMap} />
            ) : section === "movimentacao" ? (
              <MovementHeatmapView
                defaultMap={selectedMap}
                focusSteamId={overview?.selectedSteamId || selectedSteamId}
              />
            ) : (
              <>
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
                      {safeMatches.length} partida(s) no recorte
                    </div>
                  </header>
                )}

                {loading && !overview && (
                  <div className="hud-panel rounded-lg p-6 text-sm text-stone-400">
                    Inicializando histórico local…
                  </div>
                )}

                {!loading && errorMessage && (
                  <div className="hud-panel rounded-lg border-[#e5a93c]/45 p-8 text-center">
                    <AlertTriangle className="mx-auto mb-3 h-8 w-8 text-[#e5a93c]" />
                    <h2 className="text-lg font-bold text-stone-100">
                      Não foi possível inicializar o histórico local
                    </h2>
                    <p className="mx-auto mt-1 max-w-xl text-xs text-stone-300">{errorMessage}</p>
                    {dbStatus?.dataDir && (
                      <div className="mx-auto mt-3 max-w-xl rounded-md border border-stone-800 bg-[#121110] px-3 py-2 font-mono text-[11px] text-stone-300">
                        {dbStatus.dataDir}
                      </div>
                    )}
                    <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
                      <button
                        type="button"
                        onClick={() => setReloadToken((n) => n + 1)}
                        className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3.5 py-1.5 text-xs font-semibold text-stone-950 hover:bg-[#d9be97]"
                      >
                        <RefreshCw className="h-3.5 w-3.5" />
                        Tentar novamente
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleOpenDataDir()}
                        className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3.5 py-1.5 text-xs font-semibold text-stone-200 hover:border-[#c8a97e]"
                      >
                        <FolderOpen className="h-3.5 w-3.5" />
                        Abrir pasta de dados
                      </button>
                    </div>
                  </div>
                )}

                {!loading && !errorMessage && overview && !overview.hasMatches && (
                  <div className="hud-panel space-y-5 rounded-lg border-dashed border-stone-700 p-8 text-center">
                    <div>
                      <Database className="mx-auto mb-3 h-8 w-8 text-[#c8a97e]" />
                      <h2 className="text-xl font-bold text-stone-100">
                        Seu histórico está pronto — importe sua primeira demo
                      </h2>
                      <p className="mx-auto mt-1 max-w-lg text-xs text-stone-400">
                        O processamento é feito 100% localmente em Go. Aceitamos{" "}
                        <code className="font-mono text-stone-200">.dem</code>,{" "}
                        <code className="font-mono text-stone-200">.dem.bz2</code> (Valve),{" "}
                        <code className="font-mono text-stone-200">.dem.gz</code> (FACEIT) e{" "}
                        <code className="font-mono text-stone-200">.zip</code>.
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center justify-center gap-2.5">
                      <button
                        type="button"
                        disabled={demoBusy}
                        onClick={() => void handleImportSingleFile()}
                        className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-4 py-2 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97] disabled:opacity-60"
                      >
                        {demoBusy ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <FilePlus2 className="h-4 w-4" />
                        )}
                        Importar para o histórico
                      </button>
                      <button
                        type="button"
                        disabled={demoBusy}
                        onClick={() => void handleImportFolder()}
                        className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-4 py-2 text-xs font-semibold text-stone-200 transition-colors hover:border-[#c8a97e] disabled:opacity-60"
                      >
                        <FolderPlus className="h-4 w-4" />
                        Importar pasta inteira
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleOpenDataDir()}
                        className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3.5 py-2 text-xs font-semibold text-stone-300 transition-colors hover:border-[#c8a97e]"
                      >
                        <FolderOpen className="h-4 w-4" />
                        Abrir pasta de dados
                      </button>
                    </div>

                    {importProgress && (
                      <div className="mx-auto inline-flex items-center gap-2 rounded-md border border-[#c8a97e]/35 bg-[#121110] px-3 py-1.5 text-xs text-[#e6cfab]">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        {importProgress}
                      </div>
                    )}

                    {importNotice && (
                      <div className={`mx-auto max-w-xl rounded-md border px-3 py-2 text-xs ${noticeClass}`}>
                        {importNotice.text}
                      </div>
                    )}

                    {batchSummary && (
                      <div className="mx-auto max-w-2xl rounded-md border border-stone-800 bg-[#121110]/90 p-3 text-left text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="tabular-nums flex flex-wrap items-center gap-3">
                            <span className="font-semibold text-emerald-400">
                              {batchSummary.imported} importado(s)
                            </span>
                            <span className="font-semibold text-[#f2c46d]">
                              {batchSummary.skipped} ignorado(s)/duplicado(s)
                            </span>
                            <span
                              className={`font-semibold ${
                                batchSummary.failed > 0 ? "text-red-400" : "text-stone-400"
                              }`}
                            >
                              {batchSummary.failed} falha(s)
                            </span>
                          </div>
                          <button
                            type="button"
                            onClick={() => setBatchSummary(null)}
                            className="text-[11px] font-semibold text-stone-400 hover:text-stone-200"
                          >
                            Fechar
                          </button>
                        </div>
                        {Array.isArray(batchSummary.results) &&
                          batchSummary.results.some((r) => Boolean(r.error)) && (
                            <ul className="mt-2 space-y-1 border-t border-stone-800 pt-2 text-[11px] text-red-300">
                              {batchSummary.results
                                .filter((r) => Boolean(r.error))
                                .map((r, idx) => (
                                  <li key={`${r.fileName}-${idx}`}>
                                    <strong className="text-red-200">{r.fileName}:</strong> {r.error}
                                  </li>
                                ))}
                            </ul>
                          )}
                      </div>
                    )}

                    <div className="mx-auto max-w-2xl">
                      <WhereToFindDemos />
                    </div>

                    {dbStatus?.dataDir && (
                      <div className="text-[11px] text-stone-500">
                        Pasta oficial:{" "}
                        <code className="font-mono text-stone-400">{dbStatus.dataDir}</code>
                      </div>
                    )}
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
                      {safePlayers.map((p) => (
                        <button
                          key={p.steamId}
                          type="button"
                          onClick={() => handleSelectPlayer(p.steamId)}
                          className="hud-panel flex items-center justify-between rounded-lg p-4 text-left transition-colors hover:border-[#c8a97e]"
                        >
                          <div>
                            <div className="text-base font-bold text-stone-100">
                              {p.displayName}
                            </div>
                            <div className="text-xs text-stone-400">
                              {p.matchesCount} partida(s) ·{" "}
                              {(Array.isArray(p.maps) ? p.maps : []).join(", ")}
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
                  <MatchDetailView
                    detail={detail}
                    resetKey={`${detailRef?.sha ?? ""}-${selectedSide}`}
                    onBackToMatches={handleBackToMatches}
                    onOpenExternal={(url) => void handleOpenExternal(url)}
                  />
                )}

                {activePlayerReady && overview && !detail && (
                  <>
                    {section === "inicio" && (
                      <OverviewSection
                        overview={overview}
                        selectedSide={selectedSide}
                        selectedMap={selectedMap}
                        isIgl={isIgl}
                        onToggleIgl={handleToggleIsIgl}
                        onOpenTraining={() => handleSelectSection("treino")}
                        onOpenMatches={() => handleSelectSection("partidas")}
                        onOpenMatch={(sha, sid, ruleset) => void openMatch(sha, sid, ruleset)}
                      />
                    )}

                    {section === "treino" && (
                      <TrainingSection
                        overview={overview}
                        selectedSteamId={selectedSteamId}
                        selectedSide={selectedSide}
                        isIgl={isIgl}
                        onOpenMatch={(sha, sid, ruleset) => void openMatch(sha, sid, ruleset)}
                        onOpenExternal={(url) => void handleOpenExternal(url)}
                      />
                    )}

                    {section === "combate" && (
                      <CombatSection
                        overview={overview}
                        selectedSide={selectedSide}
                        selectedMap={selectedMap}
                        onOpenMatch={(sha, sid, ruleset) => void openMatch(sha, sid, ruleset)}
                      />
                    )}

                    {section === "economia" && (
                      <EconomySection
                        overview={overview}
                        selectedSide={selectedSide}
                        selectedMap={selectedMap}
                      />
                    )}

                    {section === "partidas" && (
                      <MatchesSection
                        overview={overview}
                        demoBusy={demoBusy}
                        clearingHistory={clearingHistory}
                        confirmClearHistory={confirmClearHistory}
                        importProgress={importProgress}
                        importNotice={importNotice}
                        noticeClass={noticeClass}
                        batchSummary={batchSummary}
                        scannedDir={scannedDir}
                        scannedDemos={scannedDemos}
                        compareKeys={compareKeys}
                        onImportSingleFile={(path) => void handleImportSingleFile(path)}
                        onImportFolder={() => void handleImportFolder()}
                        onRunImportDirectory={(dir) => void runImportDirectory(dir)}
                        onOpenDataDir={() => void handleOpenDataDir()}
                        onOpenExternal={(url) => void handleOpenExternal(url)}
                        onSetConfirmClearHistory={setConfirmClearHistory}
                        onConfirmClearHistory={() => void handleConfirmClearHistory()}
                        onDismissBatchSummary={() => setBatchSummary(null)}
                        onToggleCompare={toggleCompare}
                        onClearCompare={() => setCompareKeys([])}
                        onOpenMatch={(sha, sid, ruleset) => void openMatch(sha, sid, ruleset)}
                      />
                    )}
                  </>
                )}
              </>
            )}
          </ErrorBoundary>
        </div>
      </main>
    </div>
  );
}
