export type CoachSectionKey =
  | "inicio"
  | "treino"
  | "combate"
  | "economia"
  | "partidas"
  | "movimentacao"
  | "taticas";

export type TacticSide = "CT" | "TR";

export type TacticCategory =
  | "Default"
  | "Spawn"
  | "Execute"
  | "Rush"
  | "Retake"
  | "Eco/Force";

export type UtilityMarkerKind = "smoke" | "flash" | "molotov";

export interface BoardPlayerToken {
  id: number;
  role: string;
  x: number;
  y: number;
}

export interface BoardUtilityMarker {
  id: string;
  kind: UtilityMarkerKind;
  x: number;
  y: number;
}

export interface BoardKeyframe {
  id: string;
  name: string;
  note?: string;
  players: BoardPlayerToken[];
  utilities: BoardUtilityMarker[];
}

export interface TacticalBoardData {
  version: 1;
  side: TacticSide;
  steps: BoardKeyframe[];
}

export interface RadarPoint {
  u: number;
  v: number;
  floor: "default" | "upper" | "lower" | string;
  type: "spawn_ct" | "spawn_tr" | "death" | "plant" | string;
  side?: string;
  steamId?: string;
  label?: string;
  round?: number;
}

export interface RadarDemoOption {
  demoSha256: string;
  sourceFile: string;
  pointsCount: number;
  hasSteamId?: boolean;
}

export interface RadarValidationOverlay {
  mapName: string;
  demoSha256?: string;
  sourceFile?: string;
  totalFound: number;
  legacyDemosWithoutSteamId?: number;
  points: RadarPoint[];
  availableDemos?: RadarDemoOption[];
  note?: string;
}

export interface Tactic {
  id: number;
  map: string;
  side: TacticSide;
  category: TacticCategory;
  title: string;
  summary: string;
  positions: string;
  spawnNotes: string;
  utilityNotes: string;
  boardJson?: string;
  isCustom: boolean;
  createdAt: string;
  updatedAt: string;
}

export interface TacticInput {
  id: number;
  map: string;
  side: TacticSide;
  category: TacticCategory;
  title: string;
  summary: string;
  positions: string;
  spawnNotes: string;
  utilityNotes: string;
  boardJson?: string;
}

export type CoachTone = "priority" | "attention" | "ok" | "neutral";

export type SideFilter = "all" | "ct" | "tr";

export type PlayerRole = "AWPer" | "Rifler" | "Suporte";

export interface RoleAffinity {
  closestRole: PlayerRole;
  awperPct: number;
  riflerPct: number;
  supportPct: number;
  summary: string;
  side: SideFilter;
  hasData: boolean;
}

export interface PlayerRolePrefs {
  steamId: string;
  isIgl: boolean;
}

export interface DatabaseStatus {
  path: string;
  dataDir?: string;
  exists: boolean;
  matchesCount: number;
  playersCount: number;
  error?: string;
}

export interface IngestResult {
  demoSha256: string;
  fileName: string;
  mapName: string;
  playersIndexed: number;
  skipped: boolean;
  jsonPath: string;
  note: string;
  error?: string;
}

export interface BatchIngestResult {
  processed: number;
  imported: number;
  skipped: number;
  failed: number;
  results: IngestResult[];
  errors?: string[];
}

export interface ClearHistoryResult {
  deletedMatches: number;
  deletedJsons: number;
  keptPreferences: boolean;
  message: string;
}

export interface PlayerIdentity {
  steamId: string;
  displayName: string;
  matchesCount: number;
  maps: string[];
}

export interface PreferredPlayer {
  steamId: string;
  name?: string;
  isIgl?: boolean;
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
  rawMoments?: string[];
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

export interface CombatMoment {
  mapName: string;
  situation: string;
  frequencyLabel: string;
  occurrences: number;
  perRoundRate: number;
  roundsSummary: string;
  ruleTitle: string;
  ruleId?: string;
  category?: string;
  cause: string;
  nextAction: string;
  tone: CoachTone;
  demoSha256: string;
  steamId: string;
  ruleset: string;
}

export interface DemoFileEntry {
  path: string;
  fileName: string;
  dir: string;
  sizeBytes: number;
  sizeMb: string;
  modTime: string;
}

export interface CombatSummary {
  sideLabel: string;
  kdValue: string;
  kdaLabel: string;
  adrValue: string;
  adrTaken: string;
  adrHint: string;
  hsValue: string;
  hsHint: string;
  openingLabel: string;
  openingTone: CoachTone;
  tradeLabel: string;
  tradeTone: CoachTone;
  moments: CombatMoment[];
}

export interface TrainingVideo {
  id: string;
  theme: string;
  title: string;
  channel: string;
  url: string;
  timestampLabel: string;
  practicalFocus: string;
  whenToApply: string;
  ruleId: string;
  roles?: PlayerRole[];
  matched: boolean;
}

export interface HitGroupRegionStat {
  key: string;
  label: string;
  hits: number;
  damage: number;
  hitPct: number;
  damagePct: number;
}

export interface HitGroupStats {
  side: SideFilter;
  totalHits: number;
  totalDamage: number;
  hasData: boolean;
  insight: string;
  insightTone: CoachTone;
  regions: HitGroupRegionStat[];
}

export interface FlashSummary {
  side: SideFilter;
  enemiesFlashed: number;
  teamFlashed: number;
  flashAssists: number;
  flashAssistsPerRound?: number;
  utilLostDeaths: number;
  utilLostTotal: number;
  utilLostDeathRate?: number;
  hasData: boolean;
  summary: string;
  tone: CoachTone;
}

export interface MetricSignal {
  id: string;
  category: string;
  title: string;
  metric: string;
  value: string;
  rawValue: number;
  sample: number;
  minSample: number;
  lowSample: boolean;
  detail: string;
}

export interface BuyTierRow {
  key: "eco" | "force" | "full" | string;
  label: string;
  roundsPlayed: number;
  roundsWon: number;
  winRate: number;
  kills: number;
  deaths: number;
  kd: number;
  damage: number;
  adr: number;
  lowSample: boolean;
}

export interface EconomyUtilitySummary {
  side: SideFilter;
  hasUtilityData: boolean;
  utilLostDeaths: number;
  utilEligibleDeaths: number;
  utilLostDeathRate: number;
  utilTotalLost: number;
  hasFlashData: boolean;
  flashAssists: number;
  flashAssistsPerRound: number;
  enemiesFlashed: number;
  teamFlashed: number;
  hasKitData: boolean;
  ctKitRounds: number;
  ctBuyRounds: number;
  ctKitRate: number;
  zeroTeamKitRounds: number;
  hasBuyTierData: boolean;
  buyTiers: BuyTierRow[];
}

export interface RoundPhaseBucket {
  key: string;
  label: string;
  timeSpan: string;
  kills: number;
  deaths: number;
  diff: number;
  tone: CoachTone;
}

export interface RoundPhaseSummary {
  side: SideFilter;
  hasData: boolean;
  summary: string;
  phases: RoundPhaseBucket[];
}

export interface WeaponDetailRow {
  name: string;
  category: string;
  kills: number;
  deaths: number;
  kd: number;
  headshots: number;
  headshotPct: number;
  damage: number;
  hits: number;
  shots: number;
  accuracyPct: number;
  openingKills: number;
  openingDeaths: number;
  openingDiff: number;
  roundsUsed: number;
}

export interface BestMapWeapon {
  mapName: string;
  matchesCount: number;
  weaponName: string;
  category: string;
  kills: number;
  deaths: number;
  kd: number;
  headshotPct: number;
  damage: number;
  lowSample: boolean;
  note?: string;
}

export interface WeaponClassRow {
  key: string;
  label: string;
  kills: number;
  deaths: number;
  kd: number;
  headshots: number;
  headshotPct: number;
  damage: number;
  damageSharePct: number;
  hits: number;
  shots: number;
  accuracyPct: number;
  openingKills: number;
  openingDeaths: number;
  openingDiff: number;
  roundsUsed: number;
  weapons: WeaponDetailRow[];
}

export interface WeaponUsageReport {
  side: SideFilter;
  hasData: boolean;
  totalKills: number;
  totalDamage: number;
  topCategory: string;
  insight: string;
  insightTone: CoachTone;
  categories: WeaponClassRow[];
  bestByMap: BestMapWeapon[];
}

export interface CoachOverview {
  players: PlayerIdentity[];
  availableMaps: string[];
  selectedSteamId: string;
  selectedPlayerLabel: string;
  selectedMap: string;
  selectedSide: SideFilter;
  needsPlayerSelection: boolean;
  hasMatches: boolean;
  roleProfile?: RoleAffinity;
  isIgl?: boolean;
  headline?: CoachCallout;
  hudSummary?: HudSummary;
  combatSummary?: CombatSummary;
  hitgroupStats?: HitGroupStats;
  flashSummary?: FlashSummary;
  roundPhases?: RoundPhaseSummary;
  weaponStats?: WeaponUsageReport;
  economyUtility?: EconomyUtilitySummary;
  positiveSignals?: MetricSignal[];
  primaryKpis: CoachKpi[];
  teamContext?: TeamContext;
  trainingPlan: CoachCallout[];
  trainingVideos: TrainingVideo[];
  combatHighlights: CoachCallout[];
  combatBars: CoachBarItem[];
  economyHighlights: CoachCallout[];
  economyBars: CoachBarItem[];
  utilityBars: CoachBarItem[];
  matches: CoachMatchCard[];
  technicalAudit: TechnicalAudit;
}

export interface CoachMatchDetail {
  mapName: string;
  playerLabel: string;
  selectedSide?: SideFilter;
  scoreContext: string;
  kdaLabel: string;
  headline: string;
  focusItems: CoachCallout[];
  recommendations: RecommendationItem[];
  sideBars: CoachBarItem[];
  combatNotes: string[];
  economyNotes: string[];
  mapNotes: string[];
  technicalAudit: TechnicalAudit;
}
