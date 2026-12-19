export type CoachSectionKey =
  | "inicio"
  | "treino"
  | "combate"
  | "economia"
  | "partidas"
  | "mapa";

export type CoachTone = "priority" | "attention" | "ok" | "neutral";

export interface DatabaseStatus {
  path: string;
  exists: boolean;
  matchesCount: number;
  playersCount: number;
  error?: string;
  triedPaths?: string[];
}

export interface PlayerIdentity {
  steamId: string;
  displayName: string;
  matchesCount: number;
  maps: string[];
}

export interface CoachKpi {
  label: string;
  value: string;
  hint: string;
  tone: CoachTone;
  badge: string;
}

export interface CoachCallout {
  title: string;
  tone: CoachTone;
  badge: string;
  cause: string;
  impact: string;
  nextAction: string;
  evidenceMoments?: string[];
  ruleId?: string;
  targetDemoSha?: string;
  targetSteamId?: string;
  targetRuleset?: string;
}

export interface CoachBarItem {
  label: string;
  ratio: number;
  display: string;
  tone: CoachTone;
}

export interface CoachMatchCard {
  demoSha256: string;
  focusSteamId: string;
  rulesetVersion: string;
  mapName: string;
  playerLabel: string;
  scoreLabel: string;
  kdaLabel: string;
  kdValue: string;
  roundsLabel: string;
  focusTags: string[];
  hasFullAnalysis: boolean;
}

export interface RecommendationItem {
  ruleShort: string;
  title: string;
  source: string;
  url?: string;
  practicalFocus: string;
  whenToApply: string;
}

export interface TeamContext {
  score: string;
  matches: string;
  kda: string;
  note: string;
}

export interface TechnicalAudit {
  focusSteamId: string;
  demoSha256?: string;
  rulesetVersion?: string;
  payloadKind?: string;
  rawJson?: string;
}

export interface HudSummary {
  dominantSide: string;
  dominantSideHint: string;
  ctWinRate: number;
  tWinRate: number;
  ctRoundsLabel: string;
  tRoundsLabel: string;
  kdValue: string;
  kdaLabel: string;
  adrValue: string;
  adrHint: string;
  openingDiff: string;
  openingHint: string;
  economyRate: string;
  economyHint: string;
  kitCtRate: string;
  kitCtHint: string;
  kitCtTone: CoachTone;
}

export interface CoachOverview {
  players: PlayerIdentity[];
  availableMaps: string[];
  selectedSteamId: string;
  selectedPlayerLabel: string;
  selectedMap: string;
  needsPlayerSelection: boolean;
  hasMatches: boolean;
  headline?: CoachCallout;
  hudSummary?: HudSummary;
  primaryKpis: CoachKpi[];
  teamContext?: TeamContext;
  trainingPlan: CoachCallout[];
  combatHighlights: CoachCallout[];
  combatBars: CoachBarItem[];
  economyHighlights: CoachCallout[];
  economyBars: CoachBarItem[];
  utilityBars: CoachBarItem[];
  mapTeamNotes: string[];
  mapSideBars: CoachBarItem[];
  matches: CoachMatchCard[];
  tickExplanation: string;
  technicalAudit: TechnicalAudit;
}

export interface CoachMatchDetail {
  mapName: string;
  playerLabel: string;
  scoreContext: string;
  kdaLabel: string;
  headline: string;
  focusItems: CoachCallout[];
  recommendations: RecommendationItem[];
  sideBars: CoachBarItem[];
  combatNotes: string[];
  economyNotes: string[];
  mapNotes: string[];
  tickExplanation: string;
  technicalAudit: TechnicalAudit;
}

export interface DemoInspection {
  path: string;
  fileName: string;
  sizeBytes: number;
  sha256: string;
  parserBackend: string;
  ready: boolean;
  note: string;
}
