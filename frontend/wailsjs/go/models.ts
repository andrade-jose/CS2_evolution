export namespace parser {
	
	export class DemoFileEntry {
	    path: string;
	    fileName: string;
	    dir: string;
	    sizeBytes: number;
	    sizeMb: string;
	    modTime: string;
	
	    static createFrom(source: any = {}) {
	        return new DemoFileEntry(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.path = source["path"];
	        this.fileName = source["fileName"];
	        this.dir = source["dir"];
	        this.sizeBytes = source["sizeBytes"];
	        this.sizeMb = source["sizeMb"];
	        this.modTime = source["modTime"];
	    }
	}

}

export namespace store {
	
	export class IngestResult {
	    demoSha256: string;
	    fileName: string;
	    mapName: string;
	    playersIndexed: number;
	    skipped: boolean;
	    jsonPath: string;
	    note: string;
	    error?: string;
	
	    static createFrom(source: any = {}) {
	        return new IngestResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.demoSha256 = source["demoSha256"];
	        this.fileName = source["fileName"];
	        this.mapName = source["mapName"];
	        this.playersIndexed = source["playersIndexed"];
	        this.skipped = source["skipped"];
	        this.jsonPath = source["jsonPath"];
	        this.note = source["note"];
	        this.error = source["error"];
	    }
	}
	export class BatchIngestResult {
	    processed: number;
	    imported: number;
	    skipped: number;
	    failed: number;
	    results: IngestResult[];
	    errors?: string[];
	
	    static createFrom(source: any = {}) {
	        return new BatchIngestResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.processed = source["processed"];
	        this.imported = source["imported"];
	        this.skipped = source["skipped"];
	        this.failed = source["failed"];
	        this.results = this.convertValues(source["results"], IngestResult);
	        this.errors = source["errors"];
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class BestMapWeapon {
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
	
	    static createFrom(source: any = {}) {
	        return new BestMapWeapon(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mapName = source["mapName"];
	        this.matchesCount = source["matchesCount"];
	        this.weaponName = source["weaponName"];
	        this.category = source["category"];
	        this.kills = source["kills"];
	        this.deaths = source["deaths"];
	        this.kd = source["kd"];
	        this.headshotPct = source["headshotPct"];
	        this.damage = source["damage"];
	        this.lowSample = source["lowSample"];
	        this.note = source["note"];
	    }
	}
	export class BuyTierRow {
	    key: string;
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
	
	    static createFrom(source: any = {}) {
	        return new BuyTierRow(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.key = source["key"];
	        this.label = source["label"];
	        this.roundsPlayed = source["roundsPlayed"];
	        this.roundsWon = source["roundsWon"];
	        this.winRate = source["winRate"];
	        this.kills = source["kills"];
	        this.deaths = source["deaths"];
	        this.kd = source["kd"];
	        this.damage = source["damage"];
	        this.adr = source["adr"];
	        this.lowSample = source["lowSample"];
	    }
	}
	export class ClearHistoryResult {
	    deletedMatches: number;
	    deletedJsons: number;
	    keptPreferences: boolean;
	    message: string;
	
	    static createFrom(source: any = {}) {
	        return new ClearHistoryResult(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.deletedMatches = source["deletedMatches"];
	        this.deletedJsons = source["deletedJsons"];
	        this.keptPreferences = source["keptPreferences"];
	        this.message = source["message"];
	    }
	}
	export class CoachBarItem {
	    label: string;
	    ratio: number;
	    display: string;
	    tone: string;
	
	    static createFrom(source: any = {}) {
	        return new CoachBarItem(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.label = source["label"];
	        this.ratio = source["ratio"];
	        this.display = source["display"];
	        this.tone = source["tone"];
	    }
	}
	export class CoachCallout {
	    title: string;
	    tone: string;
	    badge: string;
	    cause: string;
	    impact: string;
	    nextAction: string;
	    evidenceMoments?: string[];
	    ruleId?: string;
	    targetDemoSha?: string;
	    targetSteamId?: string;
	    targetRuleset?: string;
	
	    static createFrom(source: any = {}) {
	        return new CoachCallout(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.title = source["title"];
	        this.tone = source["tone"];
	        this.badge = source["badge"];
	        this.cause = source["cause"];
	        this.impact = source["impact"];
	        this.nextAction = source["nextAction"];
	        this.evidenceMoments = source["evidenceMoments"];
	        this.ruleId = source["ruleId"];
	        this.targetDemoSha = source["targetDemoSha"];
	        this.targetSteamId = source["targetSteamId"];
	        this.targetRuleset = source["targetRuleset"];
	    }
	}
	export class CoachKpi {
	    label: string;
	    value: string;
	    hint: string;
	    tone: string;
	    badge: string;
	
	    static createFrom(source: any = {}) {
	        return new CoachKpi(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.label = source["label"];
	        this.value = source["value"];
	        this.hint = source["hint"];
	        this.tone = source["tone"];
	        this.badge = source["badge"];
	    }
	}
	export class CoachMatchCard {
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
	
	    static createFrom(source: any = {}) {
	        return new CoachMatchCard(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.demoSha256 = source["demoSha256"];
	        this.focusSteamId = source["focusSteamId"];
	        this.rulesetVersion = source["rulesetVersion"];
	        this.mapName = source["mapName"];
	        this.playerLabel = source["playerLabel"];
	        this.scoreLabel = source["scoreLabel"];
	        this.kdaLabel = source["kdaLabel"];
	        this.kdValue = source["kdValue"];
	        this.roundsLabel = source["roundsLabel"];
	        this.focusTags = source["focusTags"];
	        this.hasFullAnalysis = source["hasFullAnalysis"];
	    }
	}
	export class TechnicalAudit {
	    focusSteamId: string;
	    demoSha256?: string;
	    rulesetVersion?: string;
	    payloadKind?: string;
	    rawMoments?: string[];
	    rawJson?: string;
	
	    static createFrom(source: any = {}) {
	        return new TechnicalAudit(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.focusSteamId = source["focusSteamId"];
	        this.demoSha256 = source["demoSha256"];
	        this.rulesetVersion = source["rulesetVersion"];
	        this.payloadKind = source["payloadKind"];
	        this.rawMoments = source["rawMoments"];
	        this.rawJson = source["rawJson"];
	    }
	}
	export class RecommendationItem {
	    ruleShort: string;
	    title: string;
	    source: string;
	    url?: string;
	    practicalFocus: string;
	    whenToApply: string;
	
	    static createFrom(source: any = {}) {
	        return new RecommendationItem(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.ruleShort = source["ruleShort"];
	        this.title = source["title"];
	        this.source = source["source"];
	        this.url = source["url"];
	        this.practicalFocus = source["practicalFocus"];
	        this.whenToApply = source["whenToApply"];
	    }
	}
	export class CoachMatchDetail {
	    mapName: string;
	    playerLabel: string;
	    selectedSide: string;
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
	
	    static createFrom(source: any = {}) {
	        return new CoachMatchDetail(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mapName = source["mapName"];
	        this.playerLabel = source["playerLabel"];
	        this.selectedSide = source["selectedSide"];
	        this.scoreContext = source["scoreContext"];
	        this.kdaLabel = source["kdaLabel"];
	        this.headline = source["headline"];
	        this.focusItems = this.convertValues(source["focusItems"], CoachCallout);
	        this.recommendations = this.convertValues(source["recommendations"], RecommendationItem);
	        this.sideBars = this.convertValues(source["sideBars"], CoachBarItem);
	        this.combatNotes = source["combatNotes"];
	        this.economyNotes = source["economyNotes"];
	        this.mapNotes = source["mapNotes"];
	        this.technicalAudit = this.convertValues(source["technicalAudit"], TechnicalAudit);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class TrainingVideo {
	    id: string;
	    theme: string;
	    title: string;
	    channel: string;
	    url: string;
	    timestampLabel: string;
	    practicalFocus: string;
	    whenToApply: string;
	    ruleId: string;
	    roles: string[];
	    matched: boolean;
	
	    static createFrom(source: any = {}) {
	        return new TrainingVideo(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.id = source["id"];
	        this.theme = source["theme"];
	        this.title = source["title"];
	        this.channel = source["channel"];
	        this.url = source["url"];
	        this.timestampLabel = source["timestampLabel"];
	        this.practicalFocus = source["practicalFocus"];
	        this.whenToApply = source["whenToApply"];
	        this.ruleId = source["ruleId"];
	        this.roles = source["roles"];
	        this.matched = source["matched"];
	    }
	}
	export class TeamContext {
	    score: string;
	    matches: string;
	    kda: string;
	    note: string;
	
	    static createFrom(source: any = {}) {
	        return new TeamContext(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.score = source["score"];
	        this.matches = source["matches"];
	        this.kda = source["kda"];
	        this.note = source["note"];
	    }
	}
	export class MetricSignal {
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
	
	    static createFrom(source: any = {}) {
	        return new MetricSignal(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.id = source["id"];
	        this.category = source["category"];
	        this.title = source["title"];
	        this.metric = source["metric"];
	        this.value = source["value"];
	        this.rawValue = source["rawValue"];
	        this.sample = source["sample"];
	        this.minSample = source["minSample"];
	        this.lowSample = source["lowSample"];
	        this.detail = source["detail"];
	    }
	}
	export class EconomyUtilitySummary {
	    side: string;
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
	
	    static createFrom(source: any = {}) {
	        return new EconomyUtilitySummary(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.side = source["side"];
	        this.hasUtilityData = source["hasUtilityData"];
	        this.utilLostDeaths = source["utilLostDeaths"];
	        this.utilEligibleDeaths = source["utilEligibleDeaths"];
	        this.utilLostDeathRate = source["utilLostDeathRate"];
	        this.utilTotalLost = source["utilTotalLost"];
	        this.hasFlashData = source["hasFlashData"];
	        this.flashAssists = source["flashAssists"];
	        this.flashAssistsPerRound = source["flashAssistsPerRound"];
	        this.enemiesFlashed = source["enemiesFlashed"];
	        this.teamFlashed = source["teamFlashed"];
	        this.hasKitData = source["hasKitData"];
	        this.ctKitRounds = source["ctKitRounds"];
	        this.ctBuyRounds = source["ctBuyRounds"];
	        this.ctKitRate = source["ctKitRate"];
	        this.zeroTeamKitRounds = source["zeroTeamKitRounds"];
	        this.hasBuyTierData = source["hasBuyTierData"];
	        this.buyTiers = this.convertValues(source["buyTiers"], BuyTierRow);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class WeaponDetailRow {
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
	
	    static createFrom(source: any = {}) {
	        return new WeaponDetailRow(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.name = source["name"];
	        this.category = source["category"];
	        this.kills = source["kills"];
	        this.deaths = source["deaths"];
	        this.kd = source["kd"];
	        this.headshots = source["headshots"];
	        this.headshotPct = source["headshotPct"];
	        this.damage = source["damage"];
	        this.hits = source["hits"];
	        this.shots = source["shots"];
	        this.accuracyPct = source["accuracyPct"];
	        this.openingKills = source["openingKills"];
	        this.openingDeaths = source["openingDeaths"];
	        this.openingDiff = source["openingDiff"];
	        this.roundsUsed = source["roundsUsed"];
	    }
	}
	export class WeaponClassRow {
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
	
	    static createFrom(source: any = {}) {
	        return new WeaponClassRow(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.key = source["key"];
	        this.label = source["label"];
	        this.kills = source["kills"];
	        this.deaths = source["deaths"];
	        this.kd = source["kd"];
	        this.headshots = source["headshots"];
	        this.headshotPct = source["headshotPct"];
	        this.damage = source["damage"];
	        this.damageSharePct = source["damageSharePct"];
	        this.hits = source["hits"];
	        this.shots = source["shots"];
	        this.accuracyPct = source["accuracyPct"];
	        this.openingKills = source["openingKills"];
	        this.openingDeaths = source["openingDeaths"];
	        this.openingDiff = source["openingDiff"];
	        this.roundsUsed = source["roundsUsed"];
	        this.weapons = this.convertValues(source["weapons"], WeaponDetailRow);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class WeaponUsageReport {
	    side: string;
	    hasData: boolean;
	    totalKills: number;
	    totalDamage: number;
	    topCategory: string;
	    insight: string;
	    insightTone: string;
	    categories: WeaponClassRow[];
	    bestByMap: BestMapWeapon[];
	
	    static createFrom(source: any = {}) {
	        return new WeaponUsageReport(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.side = source["side"];
	        this.hasData = source["hasData"];
	        this.totalKills = source["totalKills"];
	        this.totalDamage = source["totalDamage"];
	        this.topCategory = source["topCategory"];
	        this.insight = source["insight"];
	        this.insightTone = source["insightTone"];
	        this.categories = this.convertValues(source["categories"], WeaponClassRow);
	        this.bestByMap = this.convertValues(source["bestByMap"], BestMapWeapon);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class RoundPhaseBucket {
	    key: string;
	    label: string;
	    timeSpan: string;
	    kills: number;
	    deaths: number;
	    diff: number;
	    tone: string;
	
	    static createFrom(source: any = {}) {
	        return new RoundPhaseBucket(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.key = source["key"];
	        this.label = source["label"];
	        this.timeSpan = source["timeSpan"];
	        this.kills = source["kills"];
	        this.deaths = source["deaths"];
	        this.diff = source["diff"];
	        this.tone = source["tone"];
	    }
	}
	export class RoundPhaseSummary {
	    side: string;
	    hasData: boolean;
	    summary: string;
	    phases: RoundPhaseBucket[];
	
	    static createFrom(source: any = {}) {
	        return new RoundPhaseSummary(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.side = source["side"];
	        this.hasData = source["hasData"];
	        this.summary = source["summary"];
	        this.phases = this.convertValues(source["phases"], RoundPhaseBucket);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class FlashSummary {
	    side: string;
	    enemiesFlashed: number;
	    teamFlashed: number;
	    flashAssists: number;
	    flashAssistsPerRound: number;
	    utilLostDeaths: number;
	    utilLostTotal: number;
	    utilLostDeathRate: number;
	    hasData: boolean;
	    summary: string;
	    tone: string;
	
	    static createFrom(source: any = {}) {
	        return new FlashSummary(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.side = source["side"];
	        this.enemiesFlashed = source["enemiesFlashed"];
	        this.teamFlashed = source["teamFlashed"];
	        this.flashAssists = source["flashAssists"];
	        this.flashAssistsPerRound = source["flashAssistsPerRound"];
	        this.utilLostDeaths = source["utilLostDeaths"];
	        this.utilLostTotal = source["utilLostTotal"];
	        this.utilLostDeathRate = source["utilLostDeathRate"];
	        this.hasData = source["hasData"];
	        this.summary = source["summary"];
	        this.tone = source["tone"];
	    }
	}
	export class HitGroupRegionStat {
	    key: string;
	    label: string;
	    hits: number;
	    damage: number;
	    hitPct: number;
	    damagePct: number;
	
	    static createFrom(source: any = {}) {
	        return new HitGroupRegionStat(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.key = source["key"];
	        this.label = source["label"];
	        this.hits = source["hits"];
	        this.damage = source["damage"];
	        this.hitPct = source["hitPct"];
	        this.damagePct = source["damagePct"];
	    }
	}
	export class HitGroupStats {
	    side: string;
	    totalHits: number;
	    totalDamage: number;
	    hasData: boolean;
	    insight: string;
	    insightTone: string;
	    regions: HitGroupRegionStat[];
	
	    static createFrom(source: any = {}) {
	        return new HitGroupStats(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.side = source["side"];
	        this.totalHits = source["totalHits"];
	        this.totalDamage = source["totalDamage"];
	        this.hasData = source["hasData"];
	        this.insight = source["insight"];
	        this.insightTone = source["insightTone"];
	        this.regions = this.convertValues(source["regions"], HitGroupRegionStat);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class CombatMoment {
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
	    tone: string;
	    demoSha256: string;
	    steamId: string;
	    ruleset: string;
	
	    static createFrom(source: any = {}) {
	        return new CombatMoment(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mapName = source["mapName"];
	        this.situation = source["situation"];
	        this.frequencyLabel = source["frequencyLabel"];
	        this.occurrences = source["occurrences"];
	        this.perRoundRate = source["perRoundRate"];
	        this.roundsSummary = source["roundsSummary"];
	        this.ruleTitle = source["ruleTitle"];
	        this.ruleId = source["ruleId"];
	        this.category = source["category"];
	        this.cause = source["cause"];
	        this.nextAction = source["nextAction"];
	        this.tone = source["tone"];
	        this.demoSha256 = source["demoSha256"];
	        this.steamId = source["steamId"];
	        this.ruleset = source["ruleset"];
	    }
	}
	export class CombatSummary {
	    sideLabel: string;
	    kdValue: string;
	    kdaLabel: string;
	    adrValue: string;
	    adrTaken: string;
	    adrHint: string;
	    hsValue: string;
	    hsHint: string;
	    openingLabel: string;
	    openingTone: string;
	    tradeLabel: string;
	    tradeTone: string;
	    moments: CombatMoment[];
	
	    static createFrom(source: any = {}) {
	        return new CombatSummary(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.sideLabel = source["sideLabel"];
	        this.kdValue = source["kdValue"];
	        this.kdaLabel = source["kdaLabel"];
	        this.adrValue = source["adrValue"];
	        this.adrTaken = source["adrTaken"];
	        this.adrHint = source["adrHint"];
	        this.hsValue = source["hsValue"];
	        this.hsHint = source["hsHint"];
	        this.openingLabel = source["openingLabel"];
	        this.openingTone = source["openingTone"];
	        this.tradeLabel = source["tradeLabel"];
	        this.tradeTone = source["tradeTone"];
	        this.moments = this.convertValues(source["moments"], CombatMoment);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	export class HudSummary {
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
	    kitCtTone: string;
	
	    static createFrom(source: any = {}) {
	        return new HudSummary(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.dominantSide = source["dominantSide"];
	        this.dominantSideHint = source["dominantSideHint"];
	        this.ctWinRate = source["ctWinRate"];
	        this.tWinRate = source["tWinRate"];
	        this.ctRoundsLabel = source["ctRoundsLabel"];
	        this.tRoundsLabel = source["tRoundsLabel"];
	        this.kdValue = source["kdValue"];
	        this.kdaLabel = source["kdaLabel"];
	        this.adrValue = source["adrValue"];
	        this.adrHint = source["adrHint"];
	        this.openingDiff = source["openingDiff"];
	        this.openingHint = source["openingHint"];
	        this.economyRate = source["economyRate"];
	        this.economyHint = source["economyHint"];
	        this.kitCtRate = source["kitCtRate"];
	        this.kitCtHint = source["kitCtHint"];
	        this.kitCtTone = source["kitCtTone"];
	    }
	}
	export class RoleAffinity {
	    closestRole: string;
	    awperPct: number;
	    riflerPct: number;
	    supportPct: number;
	    summary: string;
	    side: string;
	    hasData: boolean;
	
	    static createFrom(source: any = {}) {
	        return new RoleAffinity(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.closestRole = source["closestRole"];
	        this.awperPct = source["awperPct"];
	        this.riflerPct = source["riflerPct"];
	        this.supportPct = source["supportPct"];
	        this.summary = source["summary"];
	        this.side = source["side"];
	        this.hasData = source["hasData"];
	    }
	}
	export class PlayerIdentity {
	    steamId: string;
	    displayName: string;
	    matchesCount: number;
	    maps: string[];
	
	    static createFrom(source: any = {}) {
	        return new PlayerIdentity(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.steamId = source["steamId"];
	        this.displayName = source["displayName"];
	        this.matchesCount = source["matchesCount"];
	        this.maps = source["maps"];
	    }
	}
	export class CoachOverview {
	    players: PlayerIdentity[];
	    availableMaps: string[];
	    selectedSteamId: string;
	    selectedPlayerLabel: string;
	    selectedMap: string;
	    selectedSide: string;
	    needsPlayerSelection: boolean;
	    hasMatches: boolean;
	    roleProfile?: RoleAffinity;
	    isIgl: boolean;
	    headline?: CoachCallout;
	    hudSummary?: HudSummary;
	    combatSummary?: CombatSummary;
	    hitgroupStats?: HitGroupStats;
	    flashSummary?: FlashSummary;
	    roundPhases?: RoundPhaseSummary;
	    weaponStats?: WeaponUsageReport;
	    economyUtility?: EconomyUtilitySummary;
	    positiveSignals: MetricSignal[];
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
	
	    static createFrom(source: any = {}) {
	        return new CoachOverview(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.players = this.convertValues(source["players"], PlayerIdentity);
	        this.availableMaps = source["availableMaps"];
	        this.selectedSteamId = source["selectedSteamId"];
	        this.selectedPlayerLabel = source["selectedPlayerLabel"];
	        this.selectedMap = source["selectedMap"];
	        this.selectedSide = source["selectedSide"];
	        this.needsPlayerSelection = source["needsPlayerSelection"];
	        this.hasMatches = source["hasMatches"];
	        this.roleProfile = this.convertValues(source["roleProfile"], RoleAffinity);
	        this.isIgl = source["isIgl"];
	        this.headline = this.convertValues(source["headline"], CoachCallout);
	        this.hudSummary = this.convertValues(source["hudSummary"], HudSummary);
	        this.combatSummary = this.convertValues(source["combatSummary"], CombatSummary);
	        this.hitgroupStats = this.convertValues(source["hitgroupStats"], HitGroupStats);
	        this.flashSummary = this.convertValues(source["flashSummary"], FlashSummary);
	        this.roundPhases = this.convertValues(source["roundPhases"], RoundPhaseSummary);
	        this.weaponStats = this.convertValues(source["weaponStats"], WeaponUsageReport);
	        this.economyUtility = this.convertValues(source["economyUtility"], EconomyUtilitySummary);
	        this.positiveSignals = this.convertValues(source["positiveSignals"], MetricSignal);
	        this.primaryKpis = this.convertValues(source["primaryKpis"], CoachKpi);
	        this.teamContext = this.convertValues(source["teamContext"], TeamContext);
	        this.trainingPlan = this.convertValues(source["trainingPlan"], CoachCallout);
	        this.trainingVideos = this.convertValues(source["trainingVideos"], TrainingVideo);
	        this.combatHighlights = this.convertValues(source["combatHighlights"], CoachCallout);
	        this.combatBars = this.convertValues(source["combatBars"], CoachBarItem);
	        this.economyHighlights = this.convertValues(source["economyHighlights"], CoachCallout);
	        this.economyBars = this.convertValues(source["economyBars"], CoachBarItem);
	        this.utilityBars = this.convertValues(source["utilityBars"], CoachBarItem);
	        this.matches = this.convertValues(source["matches"], CoachMatchCard);
	        this.technicalAudit = this.convertValues(source["technicalAudit"], TechnicalAudit);
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	
	
	export class DatabaseStatus {
	    path: string;
	    dataDir?: string;
	    exists: boolean;
	    matchesCount: number;
	    playersCount: number;
	    error?: string;
	
	    static createFrom(source: any = {}) {
	        return new DatabaseStatus(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.path = source["path"];
	        this.dataDir = source["dataDir"];
	        this.exists = source["exists"];
	        this.matchesCount = source["matchesCount"];
	        this.playersCount = source["playersCount"];
	        this.error = source["error"];
	    }
	}
	
	
	
	
	
	
	
	
	export class PlayerRolePrefs {
	    steamId: string;
	    isIgl: boolean;
	
	    static createFrom(source: any = {}) {
	        return new PlayerRolePrefs(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.steamId = source["steamId"];
	        this.isIgl = source["isIgl"];
	    }
	}
	export class PreferredPlayer {
	    steamId: string;
	    name?: string;
	    isIgl: boolean;
	
	    static createFrom(source: any = {}) {
	        return new PreferredPlayer(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.steamId = source["steamId"];
	        this.name = source["name"];
	        this.isIgl = source["isIgl"];
	    }
	}
	export class RadarDemoOption {
	    demoSha256: string;
	    sourceFile: string;
	    pointsCount: number;
	    hasSteamId: boolean;
	
	    static createFrom(source: any = {}) {
	        return new RadarDemoOption(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.demoSha256 = source["demoSha256"];
	        this.sourceFile = source["sourceFile"];
	        this.pointsCount = source["pointsCount"];
	        this.hasSteamId = source["hasSteamId"];
	    }
	}
	export class RadarPoint {
	    u: number;
	    v: number;
	    floor: string;
	    type: string;
	    side?: string;
	    steamId?: string;
	    label?: string;
	    round?: number;
	
	    static createFrom(source: any = {}) {
	        return new RadarPoint(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.u = source["u"];
	        this.v = source["v"];
	        this.floor = source["floor"];
	        this.type = source["type"];
	        this.side = source["side"];
	        this.steamId = source["steamId"];
	        this.label = source["label"];
	        this.round = source["round"];
	    }
	}
	export class RadarValidationOverlay {
	    mapName: string;
	    demoSha256?: string;
	    sourceFile?: string;
	    totalFound: number;
	    legacyDemosWithoutSteamId: number;
	    points: RadarPoint[];
	    availableDemos: RadarDemoOption[];
	    note?: string;
	
	    static createFrom(source: any = {}) {
	        return new RadarValidationOverlay(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mapName = source["mapName"];
	        this.demoSha256 = source["demoSha256"];
	        this.sourceFile = source["sourceFile"];
	        this.totalFound = source["totalFound"];
	        this.legacyDemosWithoutSteamId = source["legacyDemosWithoutSteamId"];
	        this.points = this.convertValues(source["points"], RadarPoint);
	        this.availableDemos = this.convertValues(source["availableDemos"], RadarDemoOption);
	        this.note = source["note"];
	    }
	
		convertValues(a: any, classs: any, asMap: boolean = false): any {
		    if (!a) {
		        return a;
		    }
		    if (a.slice && a.map) {
		        return (a as any[]).map(elem => this.convertValues(elem, classs));
		    } else if ("object" === typeof a) {
		        if (asMap) {
		            for (const key of Object.keys(a)) {
		                a[key] = new classs(a[key]);
		            }
		            return a;
		        }
		        return new classs(a);
		    }
		    return a;
		}
	}
	
	
	
	
	export class Tactic {
	    id: number;
	    map: string;
	    side: string;
	    category: string;
	    title: string;
	    summary: string;
	    positions: string;
	    spawnNotes: string;
	    utilityNotes: string;
	    boardJson: string;
	    isCustom: boolean;
	    createdAt: string;
	    updatedAt: string;
	
	    static createFrom(source: any = {}) {
	        return new Tactic(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.id = source["id"];
	        this.map = source["map"];
	        this.side = source["side"];
	        this.category = source["category"];
	        this.title = source["title"];
	        this.summary = source["summary"];
	        this.positions = source["positions"];
	        this.spawnNotes = source["spawnNotes"];
	        this.utilityNotes = source["utilityNotes"];
	        this.boardJson = source["boardJson"];
	        this.isCustom = source["isCustom"];
	        this.createdAt = source["createdAt"];
	        this.updatedAt = source["updatedAt"];
	    }
	}
	export class TacticInput {
	    id: number;
	    map: string;
	    side: string;
	    category: string;
	    title: string;
	    summary: string;
	    positions: string;
	    spawnNotes: string;
	    utilityNotes: string;
	    boardJson: string;
	
	    static createFrom(source: any = {}) {
	        return new TacticInput(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.id = source["id"];
	        this.map = source["map"];
	        this.side = source["side"];
	        this.category = source["category"];
	        this.title = source["title"];
	        this.summary = source["summary"];
	        this.positions = source["positions"];
	        this.spawnNotes = source["spawnNotes"];
	        this.utilityNotes = source["utilityNotes"];
	        this.boardJson = source["boardJson"];
	    }
	}
	
	
	
	
	

}

