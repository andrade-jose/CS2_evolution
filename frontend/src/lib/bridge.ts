import type {
  CoachMatchDetail,
  CoachOverview,
  DatabaseStatus,
  DemoInspection,
} from "../types/coach";

interface WailsAppBindings {
  GetDatabaseStatus: () => Promise<DatabaseStatus>;
  SetDatabasePath: (path: string) => Promise<DatabaseStatus>;
  GetCoachOverview: (selectedSteamID: string, mapName: string) => Promise<CoachOverview>;
  GetMatchDetail: (
    demoSHA256: string,
    focusSteamID: string,
    rulesetVersion: string
  ) => Promise<CoachMatchDetail>;
  InspectDemoPath: (path: string) => Promise<DemoInspection>;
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

export const isWailsRuntime = (): boolean => getWailsApp() !== null;

const emptyOverview: CoachOverview = {
  players: [],
  availableMaps: [],
  selectedSteamId: "",
  selectedPlayerLabel: "",
  selectedMap: "",
  needsPlayerSelection: false,
  hasMatches: false,
  primaryKpis: [],
  trainingPlan: [],
  combatHighlights: [],
  combatBars: [],
  economyHighlights: [],
  economyBars: [],
  utilityBars: [],
  mapTeamNotes: [],
  mapSideBars: [],
  matches: [],
  tickExplanation:
    "O número após 'frame' (tick) indica o instante exato dentro do round no replay do CS2 (64 frames ≈ 1 segundo).",
  technicalAudit: { focusSteamId: "" },
};

export function formatBridgeError(err: unknown): string {
  if (typeof err === "string" && err.trim()) return err.trim();
  if (err instanceof Error && err.message.trim()) return err.message.trim();
  if (err && typeof err === "object" && "message" in err) {
    const msg = (err as { message?: unknown }).message;
    if (typeof msg === "string" && msg.trim()) return msg.trim();
  }
  return "Falha inesperada ao ler o banco SQLite local.";
}

export async function fetchDatabaseStatus(): Promise<DatabaseStatus> {
  const app = getWailsApp();
  if (app) {
    try {
      return await app.GetDatabaseStatus();
    } catch (err) {
      return {
        path: ".cs2_agent/history.db",
        exists: false,
        matchesCount: 0,
        playersCount: 0,
        error: formatBridgeError(err),
      };
    }
  }
  return {
    path: ".cs2_agent/history.db",
    exists: false,
    matchesCount: 0,
    playersCount: 0,
    error: "Executando fora do Wails (preview de UI).",
  };
}

export async function fetchCoachOverview(
  selectedSteamId: string,
  mapName: string
): Promise<CoachOverview> {
  const app = getWailsApp();
  if (app) return app.GetCoachOverview(selectedSteamId, mapName);
  return emptyOverview;
}

export async function fetchMatchDetail(
  demoSha256: string,
  focusSteamId: string,
  rulesetVersion: string
): Promise<CoachMatchDetail | null> {
  const app = getWailsApp();
  if (app) return app.GetMatchDetail(demoSha256, focusSteamId, rulesetVersion);
  return null;
}
