import type {
  BatchIngestResult,
  ClearHistoryResult,
  CoachMatchDetail,
  CoachOverview,
  DatabaseStatus,
  DemoFileEntry,
  DemoInspection,
  IngestResult,
  PlayerRolePrefs,
  PreferredPlayer,
  RadarValidationOverlay,
  SideFilter,
  Tactic,
  TacticInput,
} from "../types/coach";

interface WailsAppBindings {
  GetDatabaseStatus: () => Promise<DatabaseStatus>;
  SetDatabasePath: (path: string) => Promise<DatabaseStatus>;
  GetPreferredPlayer: () => Promise<PreferredPlayer>;
  SetPreferredPlayer: (steamID: string, displayName: string) => Promise<void>;
  GetPlayerRolePrefs: (steamID: string) => Promise<PlayerRolePrefs>;
  SetIsIGL: (steamID: string, isIGL: boolean) => Promise<void>;
  ListTactics: (
    mapFilter: string,
    sideFilter: string,
    categoryFilter: string
  ) => Promise<Tactic[]>;
  SaveTactic: (input: TacticInput) => Promise<Tactic>;
  DeleteTactic: (id: number) => Promise<void>;
  GetMapRadarPoints: (mapName: string) => Promise<RadarValidationOverlay>;
  GetMapMovementPoints: (
    mapName: string,
    demoSHA256: string
  ) => Promise<RadarValidationOverlay>;
  GetCoachOverview: (
    selectedSteamID: string,
    mapName: string,
    sideFilter: SideFilter
  ) => Promise<CoachOverview>;
  GetMatchDetail: (
    demoSHA256: string,
    focusSteamID: string,
    rulesetVersion: string,
    sideFilter: SideFilter
  ) => Promise<CoachMatchDetail>;
  OpenExternalURL: (url: string) => Promise<void>;
  OpenDataDir: () => Promise<void>;
  InspectDemoPath: (path: string) => Promise<DemoInspection>;
  ImportDemoFile: (path: string) => Promise<IngestResult>;
  ImportDemoDirectory: (dirPath: string) => Promise<BatchIngestResult>;
  ClearMatchHistory: (keepPreferences: boolean) => Promise<ClearHistoryResult>;
  SelectDemoFile: () => Promise<string>;
  SelectDemoDirectory: () => Promise<string>;
  ScanDemosInDirectory: (dirPath: string) => Promise<DemoFileEntry[]>;
}

declare global {
  interface Window {
    go?: {
      main?: {
        App?: WailsAppBindings;
      };
    };
  }
}

function getWailsApp(): WailsAppBindings | null {
  return window.go?.main?.App ?? null;
}

const emptyOverview: CoachOverview = {
  players: [],
  availableMaps: [],
  selectedSteamId: "",
  selectedPlayerLabel: "",
  selectedMap: "",
  selectedSide: "all",
  needsPlayerSelection: false,
  hasMatches: false,
  primaryKpis: [],
  trainingPlan: [],
  trainingVideos: [],
  combatHighlights: [],
  combatBars: [],
  economyHighlights: [],
  economyBars: [],
  utilityBars: [],
  mapTeamNotes: [],
  mapSideBars: [],
  mapComparisons: [],
  matches: [],
  tickExplanation: "",
  technicalAudit: { focusSteamId: "" },
};

export function formatBridgeError(err: unknown): string {
  if (typeof err === "string" && err.trim()) return err.trim();
  if (err instanceof Error && err.message.trim()) return err.message.trim();
  if (err && typeof err === "object" && "message" in err) {
    const msg = (err as { message?: unknown }).message;
    if (typeof msg === "string" && msg.trim()) return msg.trim();
  }
  return "Falha inesperada ao acessar os dados locais do app.";
}

export async function fetchDatabaseStatus(): Promise<DatabaseStatus> {
  const app = getWailsApp();
  if (app) {
    try {
      return await app.GetDatabaseStatus();
    } catch (err) {
      return {
        path: "",
        exists: false,
        matchesCount: 0,
        playersCount: 0,
        error: formatBridgeError(err),
      };
    }
  }
  return {
    path: "",
    dataDir: "%APPDATA%\\CS2Evolution",
    exists: false,
    matchesCount: 0,
    playersCount: 0,
    error: "Executando fora do app desktop (preview de UI).",
  };
}

export async function fetchCoachOverview(
  selectedSteamId: string,
  mapName: string,
  sideFilter: SideFilter = "all"
): Promise<CoachOverview> {
  const app = getWailsApp();
  if (app) return app.GetCoachOverview(selectedSteamId, mapName, sideFilter);
  return { ...emptyOverview, selectedSide: sideFilter };
}

export async function fetchMatchDetail(
  demoSha256: string,
  focusSteamId: string,
  rulesetVersion: string,
  sideFilter: SideFilter = "all"
): Promise<CoachMatchDetail | null> {
  const app = getWailsApp();
  if (app) {
    return app.GetMatchDetail(demoSha256, focusSteamId, rulesetVersion, sideFilter);
  }
  return null;
}

export async function openExternalUrl(url: string): Promise<void> {
  const trimmed = url.trim();
  if (!trimmed.startsWith("https://") && !trimmed.startsWith("http://")) {
    return;
  }
  const app = getWailsApp();
  if (app?.OpenExternalURL) {
    await app.OpenExternalURL(trimmed);
    return;
  }
  window.open(trimmed, "_blank", "noopener,noreferrer");
}

export async function openDataDir(): Promise<void> {
  const app = getWailsApp();
  if (!app?.OpenDataDir) {
    throw new Error("Abrir pasta de dados disponível apenas dentro do app desktop (Wails).");
  }
  await app.OpenDataDir();
}

export async function selectDemoFile(): Promise<string> {
  const app = getWailsApp();
  if (!app?.SelectDemoFile) {
    throw new Error("Seletor nativo disponível apenas dentro do app desktop (Wails).");
  }
  return app.SelectDemoFile();
}

export async function selectDemoDirectory(): Promise<string> {
  const app = getWailsApp();
  if (!app?.SelectDemoDirectory) {
    throw new Error("Seletor de pasta disponível apenas dentro do app desktop (Wails).");
  }
  return app.SelectDemoDirectory();
}

export async function scanDemosInDirectory(dirPath: string): Promise<DemoFileEntry[]> {
  const app = getWailsApp();
  if (!app?.ScanDemosInDirectory) {
    throw new Error("Varredura local de demos disponível apenas dentro do app desktop (Wails).");
  }
  return app.ScanDemosInDirectory(dirPath);
}

export async function inspectDemoPath(path: string): Promise<DemoInspection> {
  const app = getWailsApp();
  if (!app?.InspectDemoPath) {
    throw new Error("Inspeção de demo disponível apenas dentro do app desktop (Wails).");
  }
  return app.InspectDemoPath(path);
}

export async function importDemoFile(path: string): Promise<IngestResult> {
  const app = getWailsApp();
  if (!app?.ImportDemoFile) {
    throw new Error("Importação nativa disponível apenas dentro do app desktop (Wails).");
  }
  return app.ImportDemoFile(path);
}

export async function importDemoDirectory(dirPath: string): Promise<BatchIngestResult> {
  const app = getWailsApp();
  if (!app?.ImportDemoDirectory) {
    throw new Error("Importação de pasta disponível apenas dentro do app desktop (Wails).");
  }
  return app.ImportDemoDirectory(dirPath);
}

export async function clearMatchHistory(
  keepPreferences = true
): Promise<ClearHistoryResult> {
  const app = getWailsApp();
  if (!app?.ClearMatchHistory) {
    throw new Error("Limpeza de histórico disponível apenas dentro do app desktop (Wails).");
  }
  return app.ClearMatchHistory(keepPreferences);
}

export async function getPreferredPlayer(): Promise<PreferredPlayer> {
  const app = getWailsApp();
  if (!app?.GetPreferredPlayer) {
    return { steamId: "" };
  }
  try {
    const res = await app.GetPreferredPlayer();
    return res ?? { steamId: "" };
  } catch {
    return { steamId: "" };
  }
}

export async function setPreferredPlayer(
  steamId: string,
  displayName: string
): Promise<void> {
  const app = getWailsApp();
  if (!app?.SetPreferredPlayer) return;
  try {
    await app.SetPreferredPlayer(steamId, displayName);
  } catch {
    // Silencia falha de persistência de preferência para não interromper a UI.
  }
}

export async function getPlayerRolePrefs(
  steamId: string
): Promise<PlayerRolePrefs> {
  const app = getWailsApp();
  if (!app?.GetPlayerRolePrefs) {
    return { steamId, isIgl: false };
  }
  try {
    const res = await app.GetPlayerRolePrefs(steamId);
    return {
      steamId: res?.steamId ?? steamId,
      isIgl: Boolean(res?.isIgl),
    };
  } catch {
    return { steamId, isIgl: false };
  }
}

export async function setIsIGL(steamId: string, isIgl: boolean): Promise<void> {
  const app = getWailsApp();
  if (!app?.SetIsIGL) return;
  await app.SetIsIGL(steamId, isIgl);
}

export async function listTactics(
  mapFilter = "",
  sideFilter = "",
  categoryFilter = ""
): Promise<Tactic[]> {
  const app = getWailsApp();
  if (!app?.ListTactics) {
    return [];
  }
  const res = await app.ListTactics(mapFilter, sideFilter, categoryFilter);
  return Array.isArray(res) ? res : [];
}

export async function saveTactic(input: TacticInput): Promise<Tactic> {
  const app = getWailsApp();
  if (!app?.SaveTactic) {
    throw new Error("Salvar tática está disponível apenas dentro do app desktop (Wails).");
  }
  return app.SaveTactic(input);
}

export async function deleteTactic(id: number): Promise<void> {
  const app = getWailsApp();
  if (!app?.DeleteTactic) {
    throw new Error("Excluir tática está disponível apenas dentro do app desktop (Wails).");
  }
  await app.DeleteTactic(id);
}

export async function getMapRadarPoints(
  mapName: string
): Promise<RadarValidationOverlay> {
  return getMapMovementPoints(mapName, "");
}

export async function getMapMovementPoints(
  mapName: string,
  demoSha256 = ""
): Promise<RadarValidationOverlay> {
  const app = getWailsApp();
  if (app?.GetMapMovementPoints) {
    const res = await app.GetMapMovementPoints(mapName, demoSha256);
    return {
      mapName: res?.mapName ?? mapName,
      demoSha256: res?.demoSha256,
      sourceFile: res?.sourceFile,
      totalFound: res?.totalFound ?? 0,
      legacyDemosWithoutSteamId: res?.legacyDemosWithoutSteamId ?? 0,
      points: Array.isArray(res?.points) ? res.points : [],
      availableDemos: Array.isArray(res?.availableDemos) ? res.availableDemos : [],
      note: res?.note,
    };
  }
  if (!app?.GetMapRadarPoints) {
    return {
      mapName,
      totalFound: 0,
      legacyDemosWithoutSteamId: 0,
      points: [],
      availableDemos: [],
      note: "Leitura de pontos reais disponível apenas dentro do app desktop (Wails).",
    };
  }
  const res = await app.GetMapRadarPoints(mapName);
  return {
    mapName: res?.mapName ?? mapName,
    demoSha256: res?.demoSha256,
    sourceFile: res?.sourceFile,
    totalFound: res?.totalFound ?? 0,
    legacyDemosWithoutSteamId: res?.legacyDemosWithoutSteamId ?? 0,
    points: Array.isArray(res?.points) ? res.points : [],
    availableDemos: Array.isArray(res?.availableDemos) ? res.availableDemos : [],
    note: res?.note,
  };
}
