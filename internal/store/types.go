package store

import (
	"database/sql"
	"fmt"
	"path/filepath"
	"strings"

	"cs2evolution/internal/parser"
)

type DatabaseStatus struct {
	Path         string `json:"path"`
	DataDir      string `json:"dataDir,omitempty"`
	Exists       bool   `json:"exists"`
	MatchesCount int    `json:"matchesCount"`
	PlayersCount int    `json:"playersCount"`
	Error        string `json:"error,omitempty"`
}

// ClearHistoryResult resume o resultado da limpeza do histórico de partidas.
type ClearHistoryResult struct {
	DeletedMatches  int    `json:"deletedMatches"`
	DeletedJSONs    int    `json:"deletedJsons"`
	KeptPreferences bool   `json:"keptPreferences"`
	Message         string `json:"message"`
}

// PlayerIdentity representa um perfil disponível para o seletor obrigatório "Quem sou eu".
type PlayerIdentity struct {
	SteamID      string   `json:"steamId"`
	DisplayName  string   `json:"displayName"`
	MatchesCount int      `json:"matchesCount"`
	Maps         []string `json:"maps"`
}

// CoachKpi representa um indicador individual em linguagem simples.
type CoachKpi struct {
	Label string `json:"label"`
	Value string `json:"value"`
	Hint  string `json:"hint"`
	Tone  string `json:"tone"` // priority | attention | ok | neutral
	Badge string `json:"badge"`
}

// CoachCallout apresenta 1 causa, impacto no round e 1 ação prática (sem ruído técnico).
type CoachCallout struct {
	Title          string   `json:"title"`
	Tone           string   `json:"tone"`
	Badge          string   `json:"badge"`
	Cause          string   `json:"cause"`
	Impact         string   `json:"impact"`
	NextAction     string   `json:"nextAction"`
	EvidenceMoments []string `json:"evidenceMoments,omitempty"`
	RuleID         string   `json:"ruleId,omitempty"`
	TargetDemoSHA  string   `json:"targetDemoSha,omitempty"`
	TargetSteamID  string   `json:"targetSteamId,omitempty"`
	TargetRuleset  string   `json:"targetRuleset,omitempty"`
}

// CoachBarItem alimenta barras horizontais limpas na interface.
type CoachBarItem struct {
	Label   string  `json:"label"`
	Ratio   float64 `json:"ratio"`
	Display string  `json:"display"`
	Tone    string  `json:"tone"`
}

// CoachMatchCard representa uma partida resumida na lista clicável.
type CoachMatchCard struct {
	DemoSHA256      string   `json:"demoSha256"`
	FocusSteamID    string   `json:"focusSteamId"`
	RulesetVersion  string   `json:"rulesetVersion"`
	MapName         string   `json:"mapName"`
	PlayerLabel     string   `json:"playerLabel"`
	ScoreLabel      string   `json:"scoreLabel"`
	KDALabel        string   `json:"kdaLabel"`
	KDValue         string   `json:"kdValue"`
	RoundsLabel     string   `json:"roundsLabel"`
	FocusTags       []string `json:"focusTags"`
	HasFullAnalysis bool     `json:"hasFullAnalysis"`
}

// RecommendationItem espelha uma recomendação curada de vídeo/drill/guia.
type RecommendationItem struct {
	RuleShort      string `json:"ruleShort"`
	Title          string `json:"title"`
	Source         string `json:"source"`
	URL            string `json:"url,omitempty"`
	PracticalFocus string `json:"practicalFocus"`
	WhenToApply    string `json:"whenToApply"`
}

// TeamContext mantém Win Rate como informação secundária de equipe.
type TeamContext struct {
	Score   string `json:"score"`
	Matches string `json:"matches"`
	KDA     string `json:"kda"`
	Note    string `json:"note"`
}

// TechnicalAudit fica oculto em drawer/accordion (IC95%, auditoria L5, ticks brutos, SHA e JSON bruto).
type TechnicalAudit struct {
	FocusSteamID   string   `json:"focusSteamId"`
	DemoSHA256     string   `json:"demoSha256,omitempty"`
	RulesetVersion string   `json:"rulesetVersion,omitempty"`
	PayloadKind    string   `json:"payloadKind,omitempty"`
	RawMoments     []string `json:"rawMoments,omitempty"`
	RawJSON        string   `json:"rawJson,omitempty"`
}

// HudSummary reúne KPIs escaneáveis para o HUD tático (sem texto longo).
type HudSummary struct {
	DominantSide     string  `json:"dominantSide"`     // "CT" | "TR" | "Equilibrado" | "—"
	DominantSideHint string  `json:"dominantSideHint"` // ex.: "CT 58% vs TR 42%"
	CTWinRate        float64 `json:"ctWinRate"`
	TWinRate         float64 `json:"tWinRate"`
	CTRoundsLabel    string  `json:"ctRoundsLabel"` // ex.: "14/24"
	TRoundsLabel     string  `json:"tRoundsLabel"`  // ex.: "10/24"
	KDValue          string  `json:"kdValue"`       // ex.: "1.18"
	KDALabel         string  `json:"kdaLabel"`      // ex.: "38/32/11"
	ADRValue         string  `json:"adrValue"`      // ex.: "82" ou "—"
	ADRHint          string  `json:"adrHint"`
	OpeningDiff      string  `json:"openingDiff"` // ex.: "+3"
	OpeningHint      string  `json:"openingHint"` // ex.: "7V / 4D · 1 alerta de troca"
	EconomyRate      string  `json:"economyRate"` // ex.: "88%" ou "—"
	EconomyHint      string  `json:"economyHint"` // ex.: "16/18 rounds alinhados"
	KitCTRate        string  `json:"kitCtRate"`   // ex.: "75%" ou "—"
	KitCTHint        string  `json:"kitCtHint"`
	KitCTTone        string  `json:"kitCtTone"` // "ok" | "attention" | "neutral"
}

// CombatMoment resume uma situação recorrente + frequência por round, sem expor tick/frame cru.
type CombatMoment struct {
	MapName        string  `json:"mapName"`
	Situation      string  `json:"situation"`
	FrequencyLabel string  `json:"frequencyLabel"`
	Occurrences    int     `json:"occurrences"`
	PerRoundRate   float64 `json:"perRoundRate"`
	RoundsSummary  string  `json:"roundsSummary"`
	RuleTitle      string  `json:"ruleTitle"`
	RuleID         string  `json:"ruleId,omitempty"`
	Category       string  `json:"category,omitempty"`
	Cause          string  `json:"cause"`
	NextAction     string  `json:"nextAction"`
	Tone           string  `json:"tone"`
	DemoSHA256     string  `json:"demoSha256"`
	SteamID        string  `json:"steamId"`
	Ruleset        string  `json:"ruleset"`
}

// CombatSummary concentra os indicadores de Combate & Mira para o recorte ativo.
type CombatSummary struct {
	SideLabel    string         `json:"sideLabel"`
	KDValue      string         `json:"kdValue"`
	KDALabel     string         `json:"kdaLabel"`
	ADRValue     string         `json:"adrValue"`
	ADRTaken     string         `json:"adrTaken"`
	ADRHint      string         `json:"adrHint"`
	HSValue      string         `json:"hsValue"`
	HSHint       string         `json:"hsHint"`
	OpeningLabel string         `json:"openingLabel"`
	OpeningTone  string         `json:"openingTone"`
	TradeLabel   string         `json:"tradeLabel"`
	TradeTone    string         `json:"tradeTone"`
	Moments      []CombatMoment `json:"moments"`
}


type PlayerRolePrefs struct {
	SteamID string `json:"steamId"`
	IsIGL   bool   `json:"isIgl"`
}


type CoachOverview struct {
	Players              []PlayerIdentity `json:"players"`
	AvailableMaps        []string         `json:"availableMaps"`
	SelectedSteamID      string           `json:"selectedSteamId"`
	SelectedPlayerLabel  string           `json:"selectedPlayerLabel"`
	SelectedMap          string           `json:"selectedMap"`
	SelectedSide         string           `json:"selectedSide"`
	NeedsPlayerSelection bool             `json:"needsPlayerSelection"`
	HasMatches           bool             `json:"hasMatches"`
	RoleProfile          *RoleAffinity    `json:"roleProfile,omitempty"`
	IsIGL                bool             `json:"isIgl"`
	Headline             *CoachCallout    `json:"headline,omitempty"`
	HudSummary           *HudSummary        `json:"hudSummary,omitempty"`
	CombatSummary        *CombatSummary     `json:"combatSummary,omitempty"`
	HitgroupStats        *HitGroupStats     `json:"hitgroupStats,omitempty"`
	FlashSummary         *FlashSummary      `json:"flashSummary,omitempty"`
	RoundPhases          *RoundPhaseSummary     `json:"roundPhases,omitempty"`
	WeaponStats          *WeaponUsageReport     `json:"weaponStats,omitempty"`
	EconomyUtility       *EconomyUtilitySummary `json:"economyUtility,omitempty"`
	PositiveSignals      []MetricSignal         `json:"positiveSignals"`
	PrimaryKpis          []CoachKpi             `json:"primaryKpis"`
	TeamContext          *TeamContext     `json:"teamContext,omitempty"`
	TrainingPlan         []CoachCallout   `json:"trainingPlan"`
	TrainingVideos       []TrainingVideo  `json:"trainingVideos"`
	CombatHighlights     []CoachCallout   `json:"combatHighlights"`
	CombatBars           []CoachBarItem   `json:"combatBars"`
	EconomyHighlights    []CoachCallout   `json:"economyHighlights"`
	EconomyBars          []CoachBarItem         `json:"economyBars"`
	UtilityBars          []CoachBarItem         `json:"utilityBars"`
	Matches              []CoachMatchCard       `json:"matches"`
	TechnicalAudit       TechnicalAudit         `json:"technicalAudit"`
}

// CoachMatchDetail entrega a visão detalhada de 1 partida com auditoria técnica isolada.
type CoachMatchDetail struct {
	MapName         string               `json:"mapName"`
	PlayerLabel     string               `json:"playerLabel"`
	SelectedSide    string               `json:"selectedSide"`
	ScoreContext    string               `json:"scoreContext"`
	KDALabel        string               `json:"kdaLabel"`
	Headline        string               `json:"headline"`
	FocusItems      []CoachCallout       `json:"focusItems"`
	Recommendations []RecommendationItem `json:"recommendations"`
	SideBars        []CoachBarItem       `json:"sideBars"`
	CombatNotes     []string             `json:"combatNotes"`
	EconomyNotes    []string             `json:"economyNotes"`
	MapNotes        []string             `json:"mapNotes"`
	TechnicalAudit  TechnicalAudit       `json:"technicalAudit"`
}

// Estruturas internas para ler DiagnosticReport / DiagnoseBundle (1.0.0) armazenados no SQLite.
type rawRow struct {
	DemoSHA256          string
	FocusSteamID        string
	RulesetVersion      string
	PlayerName          sql.NullString
	Map                 string
	Source              string
	RoundsTotal         int
	RoundsValid         int
	RoundsWon           int
	RoundsLost          int
	Kills               int
	Deaths              int
	Assists             int
	TriggeredRulesJSON  string
	HasAuxiliarySignals int
	PayloadKind         string
	PayloadJSON         string
}

type rawEvidence struct {
	Round   int    `json:"round"`
	Tick    int    `json:"tick"`
	Context string `json:"context"`
}

type rawRate struct {
	Hits     int     `json:"hits"`
	Eligible int     `json:"eligible"`
	RawRate  float64 `json:"raw_rate"`
}

type rawSide struct {
	RoundsPlayed int `json:"rounds_played"`
	RoundsWon    int `json:"rounds_won"`
	Kills        int `json:"kills"`
	Deaths       int `json:"deaths"`
	Assists      int `json:"assists"`
	OpeningKills int `json:"opening_kills"`
	OpeningDeath int `json:"opening_deaths"`
}

type rawPriority struct {
	Rank             int           `json:"rank"`
	RuleID           string        `json:"rule_id"`
	Title            string        `json:"title"`
	Severity         string        `json:"severity"`
	RecommendedFocus string        `json:"recommended_focus"`
	EvidenceSample   []rawEvidence `json:"evidence_sample"`
}

type rawDiagnostic struct {
	Meta struct {
		DemoSHA256     string `json:"demo_sha256"`
		Map            string `json:"map"`
		Source         string `json:"source"`
		FocusSteamID   string `json:"focus_steamid"`
		RulesetVersion string `json:"ruleset_version"`
	} `json:"meta"`
	Aggregations struct {
		RoundsTotal int                `json:"rounds_total"`
		RoundsValid int                `json:"rounds_valid"`
		BySide      map[string]rawSide `json:"by_side"`
	} `json:"aggregations"`
	Priorities []rawPriority `json:"priorities"`
	StatusNote string        `json:"status_note"`
}

type rawRecGroup struct {
	RuleID string `json:"rule_id"`
	Items  []struct {
		Title          string `json:"title"`
		Source         string `json:"source"`
		URL            string `json:"url"`
		TimestampedURL string `json:"timestamped_url"`
		PracticalFocus string `json:"practical_focus"`
		WhenToApply    string `json:"when_to_apply"`
	} `json:"items"`
}

type rawBundle struct {
	Diagnostic      rawDiagnostic `json:"diagnostic"`
	Recommendations *struct {
		Groups []rawRecGroup `json:"groups"`
	} `json:"recommendations"`
	DemoSignals *struct {
		UtilityLost struct {
			Status        string  `json:"status"`
			Eligible      int     `json:"eligible_deaths"`
			WithUtility   int     `json:"deaths_with_utility"`
			TotalLost     int     `json:"total_utilities_lost"`
			Rate          float64 `json:"death_with_utility_rate"`
			ByType        struct {
				Flash   int `json:"flash"`
				Smoke   int `json:"smoke"`
				Molotov int `json:"molotov"`
				HE      int `json:"he"`
			} `json:"by_type"`
		} `json:"utility_lost_on_death"`
		ReloadDeaths struct {
			Status string `json:"status"`
			Deaths int    `json:"deaths_during_reload"`
			Total  int    `json:"eligible_reloads"`
		} `json:"deaths_during_reload"`
		FlashImpact *parser.SideFlashMetrics `json:"flash_impact"`
	} `json:"demo_signals"`
	CombatSignals *struct {
		Adr struct {
			Adr     float64 `json:"adr"`
			Taken   float64 `json:"adr_taken"`
			Diff    float64 `json:"damage_diff_per_round"`
			Status  string  `json:"status"`
		} `json:"adr_summary"`
		Hitgroup struct {
			Status   string  `json:"status"`
			HeadRate float64 `json:"head_hit_rate"`
			LegsRate float64 `json:"legs_hit_rate"`
		} `json:"hitgroup_distribution"`
		BodyHitGroups *parser.SideBodyHitGroups `json:"body_hitgroups"`
		RoundPhases   *parser.SideRoundPhases   `json:"round_phases"`
		WeaponStats   *parser.SideWeaponStats   `json:"weapon_stats"`
		TradeSummary  *struct {
			UntradedDeaths int `json:"untraded_deaths"`
			Deaths         int `json:"deaths"`
		} `json:"trade_summary"`
	} `json:"combat_signals"`
	EconomySignals *struct {
		Individual struct {
			Status     string  `json:"status"`
			Misaligned int     `json:"misaligned_rounds"`
			Eligible   int     `json:"eligible_rounds"`
			Rate       float64 `json:"misaligned_rate"`
		} `json:"individual_economy"`
		Kit struct {
			Status      string  `json:"status"`
			KitRounds   int     `json:"focus_kit_rounds"`
			Eligible    int     `json:"ct_kit_eligible_rounds"`
			Rate        float64 `json:"focus_kit_rate"`
			ZeroTeamKit int     `json:"zero_team_kit_buy_rounds"`
		} `json:"defuse_kit_discipline"`
		BuyTiers *parser.SideBuyTierStats `json:"buy_tiers"`
	} `json:"economy_signals"`
	Insights *struct {
		ZoneHotspots []struct {
			Kind          string `json:"kind"`
			Name          string `json:"name"`
			Deaths        int    `json:"deaths"`
			UntradedDeath int    `json:"untraded_deaths"`
			SitePlants    int    `json:"site_plants"`
		} `json:"zone_hotspots"`
	} `json:"insights"`
}

type ruleCopy struct {
	title  string
	short  string
	cause  string
	impact string
	action string
}

var ruleCopyMap = map[string]ruleCopy{
	"RULE-MOV-001": {
		title:  "Disparando antes de parar completamente",
		short:  "Parada antes do tiro",
		cause:  "O tiro sai enquanto o boneco ainda desliza.",
		impact: "A bala desvia mesmo com a mira na cabeça.",
		action: "Dê um toque na tecla oposta para travar os pés antes do primeiro tiro.",
	},
	"RULE-TRD-001": {
		title:  "Mortes isoladas, sem troca",
		short:  "Jogo em dupla e trocas",
		cause:  "Avanços longe da cobertura de um companheiro.",
		impact: "O time perde um jogador sem conseguir vingar o duelo.",
		action: "Antes de abrir o ângulo, confirme no radar se há um aliado a 1–2s.",
	},
	"RULE-OPN-001": {
		title:  "Aberturas custando o início do round",
		short:  "Duelos de abertura",
		cause:  "Primeiro duelo disputado no seco, sem informação ou utilitária.",
		impact: "Coloca o time em desvantagem numérica cedo.",
		action: "Peça flash ou espere um sinal antes de disputar a primeira troca.",
	},
	"RULE-UTL-001": {
		title:  "Flashes atrapalhando aliados",
		short:  "Flash em equipe",
		cause:  "Lançamento sem aviso ou à frente dos companheiros.",
		impact: "Quebra a entrada do time e expõe aliados cegos.",
		action: "Avise antes de lançar e use flashes curtas atrás da linha de avanço.",
	},
	"RULE-ECO-001": {
		title:  "Compras fora do ritmo da equipe",
		short:  "Disciplina econômica",
		cause:  "Gasto individual quando o time está segurando dinheiro.",
		impact: "Atrasa a compra completa nos rounds seguintes.",
		action: "Confirme nos primeiros segundos se o round é save ou compra cheia.",
	},
}

func absOrRaw(p string) string {
	abs, err := filepath.Abs(p)
	if err != nil {
		return p
	}
	return abs
}

type PreferredPlayer struct {
	SteamID string `json:"steamId"`
	Name    string `json:"name,omitempty"`
	IsIGL   bool   `json:"isIgl"`
}

func pct(v float64) string {
	return fmt.Sprintf("%.0f%%", v*100)
}

func normalizeSideFilter(side string) string {
	switch strings.ToLower(strings.TrimSpace(side)) {
	case "ct":
		return "ct"
	case "tr", "t":
		return "tr"
	default:
		return "all"
	}
}

func sideFilterLabel(side string) string {
	switch side {
	case "ct":
		return "CT"
	case "tr":
		return "TR"
	default:
		return "Geral"
	}
}

func clamp01(v float64) float64 {
	if v < 0 {
		return 0
	}
	if v > 1 {
		return 1
	}
	return v
}

func firstNonEmpty(a, b string) string {
	if strings.TrimSpace(a) != "" {
		return strings.TrimSpace(a)
	}
	return strings.TrimSpace(b)
}
