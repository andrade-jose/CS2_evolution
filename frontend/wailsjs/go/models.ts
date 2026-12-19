export namespace parser {
	
	export class DemoInspection {
	    path: string;
	    fileName: string;
	    sizeBytes: number;
	    sha256: string;
	    parserBackend: string;
	    ready: boolean;
	    note: string;
	
	    static createFrom(source: any = {}) {
	        return new DemoInspection(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.path = source["path"];
	        this.fileName = source["fileName"];
	        this.sizeBytes = source["sizeBytes"];
	        this.sha256 = source["sha256"];
	        this.parserBackend = source["parserBackend"];
	        this.ready = source["ready"];
	        this.note = source["note"];
	    }
	}

}

export namespace store {
	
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
	
	    static createFrom(source: any = {}) {
	        return new CoachMatchDetail(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.mapName = source["mapName"];
	        this.playerLabel = source["playerLabel"];
	        this.scoreContext = source["scoreContext"];
	        this.kdaLabel = source["kdaLabel"];
	        this.headline = source["headline"];
	        this.focusItems = this.convertValues(source["focusItems"], CoachCallout);
	        this.recommendations = this.convertValues(source["recommendations"], RecommendationItem);
	        this.sideBars = this.convertValues(source["sideBars"], CoachBarItem);
	        this.combatNotes = source["combatNotes"];
	        this.economyNotes = source["economyNotes"];
	        this.mapNotes = source["mapNotes"];
	        this.tickExplanation = source["tickExplanation"];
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
	        this.needsPlayerSelection = source["needsPlayerSelection"];
	        this.hasMatches = source["hasMatches"];
	        this.headline = this.convertValues(source["headline"], CoachCallout);
	        this.hudSummary = this.convertValues(source["hudSummary"], HudSummary);
	        this.primaryKpis = this.convertValues(source["primaryKpis"], CoachKpi);
	        this.teamContext = this.convertValues(source["teamContext"], TeamContext);
	        this.trainingPlan = this.convertValues(source["trainingPlan"], CoachCallout);
	        this.combatHighlights = this.convertValues(source["combatHighlights"], CoachCallout);
	        this.combatBars = this.convertValues(source["combatBars"], CoachBarItem);
	        this.economyHighlights = this.convertValues(source["economyHighlights"], CoachCallout);
	        this.economyBars = this.convertValues(source["economyBars"], CoachBarItem);
	        this.utilityBars = this.convertValues(source["utilityBars"], CoachBarItem);
	        this.mapTeamNotes = source["mapTeamNotes"];
	        this.mapSideBars = this.convertValues(source["mapSideBars"], CoachBarItem);
	        this.matches = this.convertValues(source["matches"], CoachMatchCard);
	        this.tickExplanation = source["tickExplanation"];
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
	    exists: boolean;
	    matchesCount: number;
	    playersCount: number;
	    error?: string;
	    triedPaths?: string[];
	
	    static createFrom(source: any = {}) {
	        return new DatabaseStatus(source);
	    }
	
	    constructor(source: any = {}) {
	        if ('string' === typeof source) source = JSON.parse(source);
	        this.path = source["path"];
	        this.exists = source["exists"];
	        this.matchesCount = source["matchesCount"];
	        this.playersCount = source["playersCount"];
	        this.error = source["error"];
	        this.triedPaths = source["triedPaths"];
	    }
	}
	
	
	
	

}

