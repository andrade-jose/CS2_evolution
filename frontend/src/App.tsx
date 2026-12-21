import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronRight,
  ChevronUp,
  Compass,
  Crosshair,
  Crown,
  Database,
  ExternalLink,
  FilePlus2,
  Flame,
  FolderOpen,
  FolderPlus,
  Loader2,
  PlayCircle,
  RefreshCw,
  Swords,
  Target,
  Trash2,
  UserCheck,
  Users,
} from "lucide-react";
import { useEffect, useState } from "react";
import { BarGroupCard, CalloutCard, TechnicalAuditDrawer } from "./components/CoachCards";
import { ErrorBoundary } from "./components/ErrorBoundary";
import { HitGroupBodyCard } from "./components/HitGroupBodyCard";
import { MapSchematic } from "./components/MapSchematic";
import { RoleProfileCard } from "./components/RoleProfileCard";
import { RoundPhasesCard } from "./components/RoundPhasesCard";
import { Sidebar } from "./components/Sidebar";
import { TacticsView } from "./components/TacticsView";
import {
  CtShieldIcon,
  DefuseKitIcon,
  GrenadeSmokeIcon,
  RifleIcon,
  TacticalRadarIcon,
  TrStarIcon,
} from "./components/TacticalIcons";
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
  CoachTone,
  DatabaseStatus,
  DemoFileEntry,
  PlayerRole,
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

const ROLE_TRACKS: PlayerRole[] = ["AWPer", "Rifler", "Suporte"];

const ROLE_TRACK_META: Record<
  PlayerRole,
  {
    subtitle: string;
    drills: string[];
  }
> = {
  AWPer: {
    subtitle: "Posicionamento seguro, conversão de primeiro tiro e disciplina econômica.",
    drills: [
      "10 min de aquecimento focado em ângulos de abertura e reposicionamento imediato após o primeiro disparo.",
      "Defina sempre 1 rota de recuo antes de segurar um pixel — evite trocas prolongadas em curta distância.",
      "Combine com o time quando salvar a AWP e não force compras que atrasem o ciclo do rifle longo.",
    ],
  },
  Rifler: {
    subtitle: "Parada (counter-strafe), altura de mira e agressividade com troca garantida.",
    drills: [
      "10 min de DM ou bots priorizando counter-strafe seco + rajadas curtas na altura da cabeça.",
      "Antes de abrir qualquer ângulo disputado, confirme no radar se um aliado está perto para fazer a troca.",
      "Pratique limpar 1 ângulo por vez mantendo o crosshair colado na quina de saída.",
    ],
  },
  Suporte: {
    subtitle: "Utilitárias de impacto, troca rápida e disciplina de economia e kit CT.",
    drills: [
      "Separe 2 pop-flashes e 1 smoke padrão do mapa atual para usar antes de entrar em duelo decisivo.",
      "Jogue em dupla nos avanços e retakes: priorize cegar ou trocar o abate para o companheiro de ponta.",
      "De CT, valide se o bombsite já tem ao menos 1–2 kits de desarme antes de investir em granadas extras.",
    ],
  },
};

const ROLE_TRACK_ICON: Record<PlayerRole, typeof Target> = {
  AWPer: Target,
  Rifler: Compass,
  Suporte: Users,
};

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

function WhereToFindDemos() {
  const [open, setOpen] = useState(false);
  return (
    <div className="rounded-lg border border-stone-800/90 bg-[#151412]/90 text-left">
      <button
        type="button"
        onClick={() => setOpen((v) => !v)}
        className="flex w-full items-center justify-between px-3.5 py-2 text-xs font-semibold text-stone-300 transition-colors hover:text-[#e6cfab]"
      >
        <span>Onde encontrar suas demos?</span>
        {open ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
      </button>
      {open && (
        <div className="grid gap-2.5 border-t border-stone-800/90 p-3.5 text-[11px] text-stone-300 md:grid-cols-2">
          <div className="rounded-md border border-stone-800 bg-[#121110] p-2.5">
            <div className="mb-1 font-semibold text-[#e6cfab]">CS2 / Steam</div>
            <p className="text-stone-400">
              No jogo, baixe o replay em <strong className="text-stone-200">Assistir → Suas Partidas</strong>. Os arquivos ficam em:
            </p>
            <code className="mt-1 block break-all rounded bg-[#191715] px-2 py-1 font-mono text-[10px] text-stone-300">
              ...\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\
            </code>
          </div>
          <div className="rounded-md border border-stone-800 bg-[#121110] p-2.5">
            <div className="mb-1 font-semibold text-[#f2c46d]">FACEIT / Leetify</div>
            <p className="text-stone-400">
              Baixe o replay pelo site oficial no navegador. Ele geralmente cai em{" "}
              <strong className="text-stone-200">Downloads</strong> como arquivo compactado (
              <code className="font-mono text-stone-300">.dem.gz</code>,{" "}
              <code className="font-mono text-stone-300">.dem.bz2</code> ou{" "}
              <code className="font-mono text-stone-300">.zip</code>) — importe direto sem descompactar.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

function ScopeBadge({
  matchesCount,
  side,
  mapName,
}: {
  matchesCount: number;
  side: SideFilter;
  mapName: string;
}) {
  const sideLabel = side === "ct" ? "CT" : side === "tr" ? "TR" : "Geral";
  const mapLabel = mapName ? mapName : "Todos";
  return (
    <div className="tabular-nums inline-flex flex-wrap items-center gap-1.5 rounded-md border border-[#c8a97e]/30 bg-[#121110]/90 px-2.5 py-1 text-[11px] text-stone-300">
      <span className="font-semibold text-[#e6cfab]">Escopo:</span>
      <span>{matchesCount} partida(s)</span>
      <span className="text-stone-600">·</span>
      <span>
        Lado: <strong className="text-stone-100">{sideLabel}</strong>
      </span>
      <span className="text-stone-600">·</span>
      <span>
        Mapa: <strong className="text-stone-100">{mapLabel}</strong>
      </span>
    </div>
  );
}

export default function App() {
  const [collapsed, setCollapsed] = useState(false);
  const [section, setSection] = useState<CoachSectionKey>("inicio");
  const [selectedSteamId, setSelectedSteamId] = useState("");
  const [prefsReady, setPrefsReady] = useState(false);
  const [selectedMap, setSelectedMap] = useState("");
  const [selectedSide, setSelectedSide] = useState<SideFilter>("all");
  const [videoTheme, setVideoTheme] = useState("Todos");
  const [isIgl, setIsIglState] = useState(false);
  const [roleTrackOverride, setRoleTrackOverride] = useState<PlayerRole | null>(null);
  const [showAllRoleVideos, setShowAllRoleVideos] = useState(false);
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
        if (pref?.steamId) {
          setSelectedSteamId(pref.steamId);
        }
        if (typeof pref?.isIgl === "boolean") {
          setIsIglState(pref.isIgl);
        }
      })
      .finally(() => {
        if (active) setPrefsReady(true);
      });
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!prefsReady) return;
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
          if (typeof data.isIgl === "boolean") {
            setIsIglState(data.isIgl);
          }
          if (selectedSteamId && data.needsPlayerSelection) {
            setSelectedSteamId("");
          } else if (!selectedSteamId && data.selectedSteamId) {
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
  }, [prefsReady, selectedSteamId, selectedMap, selectedSide, reloadToken]);

  useEffect(() => {
    setRoleTrackOverride(null);
    setShowAllRoleVideos(false);
  }, [selectedSteamId, selectedSide]);

  function handleSelectPlayer(sid: string) {
    setDetail(null);
    setDetailRef(null);
    setSelectedMap("");
    setCompareKeys([]);
    setRoleTrackOverride(null);
    setShowAllRoleVideos(false);
    setSelectedSteamId(sid);
    const match = (Array.isArray(overview?.players) ? overview.players : []).find(
      (p) => p.steamId === sid
    );
    void setPreferredPlayer(sid, match?.displayName ?? "");
    void getPlayerRolePrefs(sid).then((prefs) => {
      setIsIglState(Boolean(prefs.isIgl));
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
      setImportNotice({
        tone: res.skipped ? "attention" : "ok",
        text: res.note,
      });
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
      setImportNotice({
        tone: "ok",
        text: res.message,
      });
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

  const hud = overview?.hudSummary;
  const combat = overview?.combatSummary;
  const safePlayers = Array.isArray(overview?.players) ? overview.players : [];
  const safeMaps = Array.isArray(overview?.availableMaps) ? overview.availableMaps : [];
  const safeMatches = Array.isArray(overview?.matches) ? overview.matches : [];
  const safeTrainingPlan = Array.isArray(overview?.trainingPlan) ? overview.trainingPlan : [];
  const safeTrainingVideos = Array.isArray(overview?.trainingVideos) ? overview.trainingVideos : [];
  const safeCombatHighlights = Array.isArray(overview?.combatHighlights) ? overview.combatHighlights : [];
  const safeCombatMoments = Array.isArray(combat?.moments) ? combat.moments : [];
  const safeEconomyHighlights = Array.isArray(overview?.economyHighlights) ? overview.economyHighlights : [];
  const safeMapComparisons = Array.isArray(overview?.mapComparisons) ? overview.mapComparisons : [];
  const safePrimaryKpis = Array.isArray(overview?.primaryKpis) ? overview.primaryKpis : [];

  const detailFocusItems = Array.isArray(detail?.focusItems) ? detail.focusItems : [];
  const detailRecommendations = Array.isArray(detail?.recommendations) ? detail.recommendations : [];
  const detailSummaryNotes = [
    ...(Array.isArray(detail?.combatNotes) ? detail.combatNotes : []),
    ...(Array.isArray(detail?.economyNotes) ? detail.economyNotes : []),
    ...(Array.isArray(detail?.mapNotes) ? detail.mapNotes : []),
  ];

  const activePlayerReady =
    Boolean(overview?.hasMatches) && !overview?.needsPlayerSelection;

  const ctRateNum = Number.isFinite(hud?.ctWinRate) ? hud!.ctWinRate : 0;
  const trRateNum = Number.isFinite(hud?.tWinRate) ? hud!.tWinRate : 0;
  const sideRatioCt =
    ctRateNum + trRateNum > 0 ? (ctRateNum / (ctRateNum + trRateNum)) * 100 : 50;

  const shellClass =
    selectedSide === "ct"
      ? "hud-shell-ct"
      : selectedSide === "tr"
        ? "hud-shell-tr"
        : "";

  const closestRole: PlayerRole = overview?.roleProfile?.closestRole ?? "Rifler";
  const activeRoleTrack: PlayerRole = roleTrackOverride ?? closestRole;
  const ActiveRoleIcon = ROLE_TRACK_ICON[activeRoleTrack];

  const filteredVideos = safeTrainingVideos.filter((v) => {
    const themeOk = videoTheme === "Todos" || v.theme === videoTheme;
    const roleOk =
      showAllRoleVideos ||
      !Array.isArray(v.roles) ||
      v.roles.length === 0 ||
      v.roles.includes(activeRoleTrack);
    return themeOk && roleOk;
  });

  const comparedMatches = safeMatches.filter((m) =>
    compareKeys.includes(matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion))
  );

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
              <p className="mx-auto mt-1 max-w-xl text-xs text-stone-300">
                {errorMessage}
              </p>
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
                  Pasta oficial: <code className="font-mono text-stone-400">{dbStatus.dataDir}</code>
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
                        {p.matchesCount} partida(s) · {(Array.isArray(p.maps) ? p.maps : []).join(", ")}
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
            <ErrorBoundary
              resetKey={`${detailRef?.sha ?? ""}-${selectedSide}`}
              onBackToMatches={handleBackToMatches}
            >
              <div className="space-y-4">
                <button
                  type="button"
                  onClick={handleBackToMatches}
                  className="inline-flex items-center gap-1.5 text-xs font-semibold text-[#e6cfab] hover:text-[#f5e4c8]"
                >
                  <ArrowLeft className="h-4 w-4" />
                  Voltar às partidas
                </button>
                <div>
                  <h1 className="text-2xl font-bold tracking-tight text-stone-100">
                    {detail.mapName || "Partida"} · {detail.playerLabel || "Jogador"}
                  </h1>
                  <p className="text-sm text-stone-300">{detail.headline || "Resumo da partida"}</p>
                  <p className="tabular-nums text-xs text-stone-400">
                    {detail.kdaLabel || "—"} · {detail.scoreContext || "—"}
                  </p>
                </div>
                {detailFocusItems.length > 0 ? (
                  <div className="space-y-3">
                    {detailFocusItems.map((item, idx) => (
                      <CalloutCard key={item?.ruleId ?? idx} callout={item} />
                    ))}
                  </div>
                ) : (
                  <div className="hud-panel rounded-lg p-4 text-xs text-stone-300">
                    Nenhum alerta prioritário acima do limite conservador nesta partida.
                  </div>
                )}

                {detailRecommendations.length > 0 && (
                  <section className="hud-panel rounded-lg p-4">
                    <h3 className="mb-3 text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                      Guias e vídeos desta partida
                    </h3>
                    <div className="grid gap-2.5 md:grid-cols-2">
                      {detailRecommendations.map((rec, idx) => (
                        <div
                          key={`${rec?.title ?? "rec"}-${idx}`}
                          className="rounded-md border border-stone-800 bg-[#121110]/80 p-3 text-xs"
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[10px] font-semibold uppercase tracking-[0.1em] text-[#e6cfab]">
                              {rec?.ruleShort || "Treino"}
                            </span>
                            <span className="text-[10px] text-stone-500">{rec?.source || ""}</span>
                          </div>
                          <div className="mt-1 font-semibold text-stone-100">{rec?.title || "Guia"}</div>
                          <p className="mt-1 text-stone-400">{rec?.practicalFocus || ""}</p>
                          {rec?.url && (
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
                    {detailSummaryNotes.length > 0 ? (
                      <ul className="space-y-1">
                        {detailSummaryNotes.map((line, i) => (
                          <li key={i}>• {line}</li>
                        ))}
                      </ul>
                    ) : (
                      <p className="text-stone-400">
                        Sem notas auxiliares registradas para esta partida.
                      </p>
                    )}
                  </div>
                </div>
                <TechnicalAuditDrawer audit={detail.technicalAudit} />
              </div>
            </ErrorBoundary>
          )}

          {activePlayerReady && overview && !detail && (
            <>
              {section === "inicio" && (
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
                    <CalloutCard callout={overview.headline} onOpenMatch={openMatch} />
                  )}

                  {overview.roleProfile && (
                    <RoleProfileCard
                      profile={overview.roleProfile}
                      side={selectedSide}
                      isIgl={isIgl}
                      onToggleIgl={handleToggleIsIgl}
                      onOpenTraining={() => handleSelectSection("treino")}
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
                            onClick={() => handleSelectSection("partidas")}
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

                  {safeTrainingPlan.length > 0 ? (
                    <div className="space-y-3">
                      {safeTrainingPlan.map((item, idx) => (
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

                  <section className="hud-panel space-y-3 rounded-lg p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <div className="text-[10px] font-semibold uppercase tracking-[0.14em] text-stone-400">
                          Trilha por perfil
                        </div>
                        <p className="text-xs text-stone-300">
                          Pré-selecionada conforme sua maior afinidade ({closestRole}). Você pode alternar manualmente.
                        </p>
                      </div>
                      <div
                        role="group"
                        aria-label="Selecionar trilha de treino por perfil"
                        className="inline-flex flex-wrap items-center gap-1 rounded-md border border-stone-700/80 bg-[#121110] p-1"
                      >
                        {ROLE_TRACKS.map((role) => {
                          const active = activeRoleTrack === role;
                          const isClosest = role === closestRole;
                          const Icon = ROLE_TRACK_ICON[role];
                          return (
                            <button
                              key={role}
                              type="button"
                              onClick={() => {
                                setRoleTrackOverride(role);
                                setShowAllRoleVideos(false);
                              }}
                              className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                                active
                                  ? "bg-[#e5a93c]/20 text-[#f2c46d] ring-1 ring-[#e5a93c]/45"
                                  : "text-stone-400 hover:text-stone-200"
                              }`}
                            >
                              <Icon className="h-3.5 w-3.5" />
                              {role}
                              {isClosest && (
                                <span className="rounded bg-[#c8a97e]/20 px-1.5 py-0.5 text-[9px] font-semibold uppercase tracking-[0.05em] text-[#e6cfab]">
                                  Seu perfil
                                </span>
                              )}
                            </button>
                          );
                        })}
                      </div>
                    </div>

                    <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                      <div className="flex items-center gap-2 text-sm font-bold text-stone-100">
                        <ActiveRoleIcon className="h-4 w-4 text-[#e5a93c]" />
                        <span>Trilha {activeRoleTrack}</span>
                      </div>
                      <p className="mt-0.5 text-xs text-stone-400">
                        {ROLE_TRACK_META[activeRoleTrack].subtitle}
                      </p>
                      <ul className="mt-2.5 space-y-1.5 text-xs text-stone-200">
                        {ROLE_TRACK_META[activeRoleTrack].drills.map((drill, idx) => (
                          <li key={idx} className="flex items-start gap-2">
                            <span className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-[#e5a93c]" />
                            <span>{drill}</span>
                          </li>
                        ))}
                      </ul>
                      {isIgl && (
                        <div className="mt-3 flex items-start gap-2 rounded border border-[#c8a97e]/35 bg-[#c8a97e]/10 px-2.5 py-2 text-[11px] text-[#e6cfab]">
                          <Crown className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                          <span>
                            <strong>Complemento IGL / Capitão:</strong> confirme economia e plano do próximo round nos primeiros 10s do freeze time sem abrir mão da sua trilha {activeRoleTrack}.
                          </span>
                        </div>
                      )}
                    </div>
                  </section>

                  <section className="space-y-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="inline-flex items-center gap-2 text-sm font-bold uppercase tracking-[0.08em] text-stone-200">
                        <PlayCircle className="h-4 w-4 text-[#e5a93c]" />
                        Vídeos curados no YouTube
                      </h2>
                      <div className="flex flex-wrap items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => setShowAllRoleVideos((v) => !v)}
                          className={`rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors ${
                            showAllRoleVideos
                              ? "border-[#e5a93c]/55 bg-[#e5a93c]/15 text-[#f2c46d]"
                              : "border-stone-700/80 bg-[#121110] text-stone-400 hover:text-stone-200"
                          }`}
                        >
                          {showAllRoleVideos ? "Todos os perfis" : `Filtrando: ${activeRoleTrack}`}
                        </button>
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

                    {filteredVideos.length === 0 ? (
                      <div className="hud-panel rounded-lg p-5 text-center text-xs text-stone-400">
                        Nenhum vídeo encontrado para a combinação{" "}
                        <strong className="text-stone-200">{activeRoleTrack}</strong> +{" "}
                        <strong className="text-stone-200">{videoTheme}</strong>.{" "}
                        <button
                          type="button"
                          onClick={() => {
                            setShowAllRoleVideos(true);
                            setVideoTheme("Todos");
                          }}
                          className="font-semibold text-[#f2c46d] hover:underline"
                        >
                          Mostrar todos os vídeos
                        </button>
                      </div>
                    ) : (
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
                    )}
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
                    <ScopeBadge
                      matchesCount={safeMatches.length}
                      side={selectedSide}
                      mapName={selectedMap}
                    />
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

                  <HitGroupBodyCard stats={overview.hitgroupStats} side={selectedSide} />

                  <RoundPhasesCard phases={overview.roundPhases} side={selectedSide} />

                  {safeCombatHighlights.length > 0 && (
                    <div className="space-y-3">
                      {safeCombatHighlights.map((c, idx) => (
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
                    {safeCombatMoments.length > 0 ? (
                      <div className="divide-y divide-stone-800/80">
                        {safeCombatMoments.map((ev, i) => (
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
                  <div className="flex flex-wrap items-start justify-between gap-3">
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
                    <ScopeBadge
                      matchesCount={safeMatches.length}
                      side={selectedSide}
                      mapName={selectedMap}
                    />
                  </div>
                  <div className="space-y-3">
                    {safeEconomyHighlights.map((c, i) => (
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

                  <section className="hud-panel space-y-3 rounded-lg p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-300">
                        Flash & Utilitárias ({selectedSide === "ct" ? "CT" : selectedSide === "tr" ? "TR" : "Geral"})
                      </h2>
                      <span className="text-[11px] text-stone-500">
                        Impacto real e sobras na morte
                      </span>
                    </div>
                    {!overview.flashSummary?.hasData ? (
                      <div className="rounded-md border border-dashed border-stone-700/80 bg-[#121110]/70 p-3.5 text-xs text-stone-400">
                        {overview.flashSummary?.summary ||
                          "Sem métricas de flash neste recorte. Reimporte a demo para contabilizar inimigos/aliados cegos."}
                      </div>
                    ) : (
                      <>
                        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
                          <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                            <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                              Inimigos cegos
                            </div>
                            <div className="tabular-nums mt-1 text-xl font-bold text-emerald-400">
                              {overview.flashSummary.enemiesFlashed}
                            </div>
                          </div>
                          <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                            <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                              Aliados cegos
                            </div>
                            <div
                              className={`tabular-nums mt-1 text-xl font-bold ${
                                overview.flashSummary.teamFlashed > overview.flashSummary.enemiesFlashed
                                  ? "text-[#f2c46d]"
                                  : "text-stone-100"
                              }`}
                            >
                              {overview.flashSummary.teamFlashed}
                            </div>
                          </div>
                          <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                            <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                              Assistências de flash
                            </div>
                            <div className="tabular-nums mt-1 text-xl font-bold text-stone-100">
                              {overview.flashSummary.flashAssists}
                            </div>
                          </div>
                          <div className="rounded-md border border-stone-800/90 bg-[#121110]/75 p-3">
                            <div className="text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-400">
                              Sobras na morte
                            </div>
                            <div className="tabular-nums mt-1 text-xl font-bold text-[#f2c46d]">
                              {overview.flashSummary.utilLostTotal}
                            </div>
                            <div className="tabular-nums text-[10px] text-stone-500">
                              em {overview.flashSummary.utilLostDeaths} morte(s)
                            </div>
                          </div>
                        </div>
                        <p className="text-xs text-stone-300">{overview.flashSummary.summary}</p>
                      </>
                    )}
                  </section>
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

                  <MapSchematic maps={safeMapComparisons} />

                  <div className="grid gap-3 md:grid-cols-2">
                    {safeMapComparisons.map((mp) => {
                      const topIssues = Array.isArray(mp.topIssues) ? mp.topIssues : [];
                      const hotZones = Array.isArray(mp.hotZones) ? mp.hotZones : [];
                      const mpCt = Number.isFinite(mp.ctWinRate) ? mp.ctWinRate : 0;
                      const mpTr = Number.isFinite(mp.tWinRate) ? mp.tWinRate : 0;
                      const mpCtPct = mpCt + mpTr > 0 ? (mpCt / (mpCt + mpTr)) * 100 : 50;
                      return (
                        <div key={mp.mapName} className="hud-panel space-y-3 rounded-lg p-4">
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
                            <div className="tabular-nums mb-1 flex justify-between text-[11px]">
                              <span className="text-[#7cc0f5]">CT {mp.ctLabel}</span>
                              <span className="text-[#f2c46d]">TR {mp.tLabel}</span>
                            </div>
                            <div className="flex h-2 w-full overflow-hidden rounded-sm bg-stone-800">
                              <div
                                className="h-full bg-[#5ea8e6]"
                                style={{ width: `${mpCtPct}%` }}
                              />
                              <div
                                className="h-full bg-[#e5a93c]"
                                style={{ width: `${100 - mpCtPct}%` }}
                              />
                            </div>
                          </div>

                          <div className="grid gap-2 text-[11px] sm:grid-cols-2">
                            <div className="rounded border border-stone-800/90 bg-[#121110]/80 p-2">
                              <div className="mb-1 text-[10px] font-semibold uppercase tracking-[0.1em] text-stone-500">
                                Falhas recorrentes
                              </div>
                              {topIssues.length > 0 ? (
                                <div className="flex flex-wrap gap-1">
                                  {topIssues.map((it) => (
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
                              {hotZones.length > 0 ? (
                                <div className="flex flex-wrap gap-1">
                                  {hotZones.map((z) => (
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
                      );
                    })}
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
                      Importe replays nativamente em Go (.dem, .bz2, .gz, .zip) e compare partidas lado a lado.
                    </p>
                  </div>

                  <section className="hud-panel space-y-3 rounded-lg p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div>
                        <h2 className="text-xs font-semibold uppercase tracking-[0.12em] text-stone-200">
                          Importação nativa para o histórico
                        </h2>
                        <p className="text-[11px] text-stone-400">
                          Descompactação e parsing 100% locais. JSONs salvos em{" "}
                          <code className="font-mono text-stone-300">parsed/</code> dentro da pasta oficial de dados.
                        </p>
                      </div>
                      <div className="flex flex-wrap gap-2">
                        <button
                          type="button"
                          disabled={demoBusy || clearingHistory}
                          onClick={() => void handleImportSingleFile()}
                          className="inline-flex items-center gap-1.5 rounded-md bg-[#c8a97e] px-3 py-1.5 text-xs font-semibold text-stone-950 transition-colors hover:bg-[#d9be97] disabled:opacity-60"
                        >
                          {demoBusy ? (
                            <Loader2 className="h-3.5 w-3.5 animate-spin" />
                          ) : (
                            <FilePlus2 className="h-3.5 w-3.5" />
                          )}
                          Importar para o histórico
                        </button>
                        <button
                          type="button"
                          disabled={demoBusy || clearingHistory}
                          onClick={() => void handleImportFolder()}
                          className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs font-semibold text-stone-200 transition-colors hover:border-[#c8a97e] disabled:opacity-60"
                        >
                          <FolderPlus className="h-3.5 w-3.5" />
                          Importar pasta inteira
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleOpenDataDir()}
                          className="inline-flex items-center gap-1.5 rounded-md border border-stone-700 bg-[#121110] px-3 py-1.5 text-xs font-semibold text-stone-300 transition-colors hover:border-[#c8a97e]"
                        >
                          <FolderOpen className="h-3.5 w-3.5" />
                          Abrir pasta de dados
                        </button>
                        {!confirmClearHistory ? (
                          <button
                            type="button"
                            disabled={demoBusy || clearingHistory}
                            onClick={() => setConfirmClearHistory(true)}
                            className="inline-flex items-center gap-1.5 rounded-md border border-red-500/35 bg-red-500/10 px-3 py-1.5 text-xs font-semibold text-red-300 transition-colors hover:border-red-400/60 hover:bg-red-500/15 disabled:opacity-60"
                          >
                            <Trash2 className="h-3.5 w-3.5" />
                            Limpar histórico
                          </button>
                        ) : (
                          <div className="inline-flex flex-wrap items-center gap-1.5 rounded-md border border-red-500/45 bg-red-500/12 px-2.5 py-1 text-[11px]">
                            <span className="font-semibold text-red-200">
                              Apagar partidas e JSONs?
                            </span>
                            <button
                              type="button"
                              disabled={clearingHistory}
                              onClick={() => void handleConfirmClearHistory()}
                              className="rounded bg-red-500 px-2 py-0.5 font-semibold text-white hover:bg-red-400 disabled:opacity-60"
                            >
                              {clearingHistory ? "Limpando…" : "Confirmar limpeza"}
                            </button>
                            <button
                              type="button"
                              disabled={clearingHistory}
                              onClick={() => setConfirmClearHistory(false)}
                              className="rounded border border-stone-700 bg-[#121110] px-2 py-0.5 font-semibold text-stone-300 hover:text-stone-100"
                            >
                              Cancelar
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                    {confirmClearHistory && (
                      <p className="text-[11px] text-stone-400">
                        Suas táticas do playbook (incluindo personalizadas) e preferências (<code className="font-mono text-stone-300">focus_steamid</code>, <code className="font-mono text-stone-300">IGL</code>) serão mantidas.
                      </p>
                    )}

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

                    {importProgress && (
                      <div className="inline-flex items-center gap-2 rounded-md border border-[#c8a97e]/35 bg-[#121110] px-3 py-1.5 text-xs text-[#e6cfab]">
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        {importProgress}
                      </div>
                    )}

                    {importNotice && (
                      <div className={`rounded-md border px-3 py-2 text-xs ${noticeClass}`}>
                        {importNotice.text}
                      </div>
                    )}

                    {batchSummary && (
                      <div className="rounded-md border border-stone-800 bg-[#121110]/90 p-3 text-xs">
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

                    <WhereToFindDemos />

                    {scannedDemos.length > 0 && (
                      <div className="space-y-1.5">
                        <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] text-stone-400">
                          <span>
                            {scannedDemos.length} arquivo(s) encontrados em{" "}
                            <span className="font-mono text-stone-300">{scannedDir}</span>
                          </span>
                          <button
                            type="button"
                            disabled={demoBusy || clearingHistory || !scannedDir}
                            onClick={() => void runImportDirectory(scannedDir)}
                            className="inline-flex items-center gap-1 rounded border border-[#c8a97e]/50 bg-[#c8a97e]/12 px-2.5 py-1 text-[11px] font-semibold text-[#e6cfab] transition-colors hover:bg-[#c8a97e]/20 disabled:opacity-60"
                          >
                            <FolderPlus className="h-3 w-3" />
                            Importar todos da pasta
                          </button>
                        </div>
                        <div className="max-h-44 divide-y divide-stone-800/80 overflow-y-auto rounded-md border border-stone-800 bg-[#121110]/85">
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
                                disabled={demoBusy}
                                onClick={() => void handleImportSingleFile(entry.path)}
                                className="rounded border border-stone-700 bg-[#191715] px-2.5 py-1 text-[11px] font-semibold text-[#e6cfab] hover:border-[#c8a97e] disabled:opacity-60"
                              >
                                Importar
                              </button>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </section>

                  {comparedMatches.length >= 2 && (
                    <section className="hud-panel space-y-3 rounded-lg p-4">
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
                          <tbody className="tabular-nums divide-y divide-stone-800/70">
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
                                  {Array.isArray(m.focusTags) && m.focusTags.length > 0 ? m.focusTags.join(", ") : "Estável"}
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
                    {safeMatches.map((m) => {
                      const key = matchKey(m.demoSha256, m.focusSteamId, m.rulesetVersion);
                      const isCompared = compareKeys.includes(key);
                      const tags = Array.isArray(m.focusTags) ? m.focusTags : [];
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
          </>
          )}
          </ErrorBoundary>
        </div>
      </main>
    </div>
  );
}
