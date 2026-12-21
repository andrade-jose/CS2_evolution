package store

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"

	"cs2evolution/internal/parser"

	_ "modernc.org/sqlite"
)

// AppDataDirName define a pasta oficial de dados em os.UserConfigDir() (Windows: %APPDATA%\CS2Evolution\).
const (
	AppDataDirName   = "CS2Evolution"
	DBFileName       = "history.db"
	ParsedFolderName = "parsed"
)

// DatabaseStatus resume a situação atual do arquivo history.db e da pasta de dados.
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
	Cause          string  `json:"cause"`
	NextAction     string  `json:"nextAction"`
	Tone           string  `json:"tone"`
	DemoSHA256     string  `json:"demoSha256"`
	SteamID        string  `json:"steamId"`
	Ruleset        string  `json:"ruleset"`
}

// MapStatRow consolida estatísticas comparativas de um mapa entre múltiplas partidas.
type MapStatRow struct {
	MapName      string   `json:"mapName"`
	MatchesCount int      `json:"matchesCount"`
	WinRate      float64  `json:"winRate"`
	WinRateLabel string   `json:"winRateLabel"`
	CTWinRate    float64  `json:"ctWinRate"`
	TWinRate     float64  `json:"tWinRate"`
	CTLabel      string   `json:"ctLabel"`
	TLabel       string   `json:"tLabel"`
	KDValue      string   `json:"kdValue"`
	ADRValue     string   `json:"adrValue"`
	TrendLabel   string   `json:"trendLabel"`
	TrendTone    string   `json:"trendTone"`
	TopIssues    []string `json:"topIssues"`
	HotZones     []string `json:"hotZones"`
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

// RoleAffinity representa a proximidade normalizada (soma 100%) entre AWPer, Rifler e Suporte.
type RoleAffinity struct {
	ClosestRole string `json:"closestRole"` // "AWPer" | "Rifler" | "Suporte"
	AWPerPct    int    `json:"awperPct"`
	RiflerPct   int    `json:"riflerPct"`
	SupportPct  int    `json:"supportPct"`
	Summary     string `json:"summary"`
	Side        string `json:"side"` // "all" | "ct" | "tr"
	HasData     bool   `json:"hasData"`
}

// RoleAffinityInput reúne métricas já disponíveis no recorte (com fallback seguro 0).
type RoleAffinityInput struct {
	Side           string
	Rounds         int
	Kills          int
	Deaths         int
	Assists        int
	OpeningKills   int
	OpeningDeaths  int
	AvgADR         float64
	HasADR         bool
	HeadRate       float64
	HasHeadRate    bool
	KitRate        float64
	HasKitRate     bool
	EconAlignRate  float64
	HasEconRate    bool
	UtilUseRate    float64
	HasUtilRate    bool
	EnemiesFlashed int
	FlashAssists   int
	HasFlashStats  bool
}

// HitGroupRegionStat resume acertos, dano e percentuais em 1 região do corpo.
type HitGroupRegionStat struct {
	Key       string  `json:"key"`
	Label     string  `json:"label"`
	Hits      int     `json:"hits"`
	Damage    int     `json:"damage"`
	HitPct    float64 `json:"hitPct"`
	DamagePct float64 `json:"damagePct"`
}

// HitGroupStats consolida o mapa de dano por região do corpo no recorte ativo.
type HitGroupStats struct {
	Side        string               `json:"side"`
	TotalHits   int                  `json:"totalHits"`
	TotalDamage int                  `json:"totalDamage"`
	HasData     bool                 `json:"hasData"`
	Insight     string               `json:"insight"`
	InsightTone string               `json:"insightTone"` // "ok" | "attention" | "neutral"
	Regions     []HitGroupRegionStat `json:"regions"`
}

// FlashSummary consolida impacto de flashes e sobras de utilitárias na morte.
type FlashSummary struct {
	Side           string `json:"side"`
	EnemiesFlashed int    `json:"enemiesFlashed"`
	TeamFlashed    int    `json:"teamFlashed"`
	FlashAssists   int    `json:"flashAssists"`
	UtilLostDeaths int    `json:"utilLostDeaths"`
	UtilLostTotal  int    `json:"utilLostTotal"`
	HasData        bool   `json:"hasData"`
	Summary        string `json:"summary"`
	Tone           string `json:"tone"` // "ok" | "attention" | "neutral"
}

// RoundPhaseBucket resume kills e mortes de uma fase do round.
type RoundPhaseBucket struct {
	Key      string `json:"key"`
	Label    string `json:"label"`
	TimeSpan string `json:"timeSpan"`
	Kills    int    `json:"kills"`
	Deaths   int    `json:"deaths"`
	Diff     int    `json:"diff"`
	Tone     string `json:"tone"` // "ok" | "attention" | "neutral"
}

// RoundPhaseSummary consolida a distribuição de abates e mortes por fase do round.
type RoundPhaseSummary struct {
	Side    string             `json:"side"`
	HasData bool               `json:"hasData"`
	Summary string             `json:"summary"`
	Phases  []RoundPhaseBucket `json:"phases"`
}

// WeaponClassRow resume o desempenho de uma das 7 categorias de arma.
// WeaponDetailRow expõe métricas de uma arma específica dentro de uma categoria.
type WeaponDetailRow struct {
	Name          string  `json:"name"`
	Category      string  `json:"category"`
	Kills         int     `json:"kills"`
	Deaths        int     `json:"deaths"`
	KD            float64 `json:"kd"`
	Headshots     int     `json:"headshots"`
	HeadshotPct   float64 `json:"headshotPct"`
	Damage        int     `json:"damage"`
	Hits          int     `json:"hits"`
	Shots         int     `json:"shots"`
	AccuracyPct   float64 `json:"accuracyPct"`
	OpeningKills  int     `json:"openingKills"`
	OpeningDeaths int     `json:"openingDeaths"`
	OpeningDiff   int     `json:"openingDiff"`
	RoundsUsed    int     `json:"roundsUsed"`
}

// BestMapWeapon identifica a arma de melhor desempenho em um mapa no modo "Todos os mapas".
type BestMapWeapon struct {
	MapName      string  `json:"mapName"`
	MatchesCount int     `json:"matchesCount"`
	WeaponName   string  `json:"weaponName"`
	Category     string  `json:"category"`
	Kills        int     `json:"kills"`
	Deaths       int     `json:"deaths"`
	KD           float64 `json:"kd"`
	HeadshotPct  float64 `json:"headshotPct"`
	Damage       int     `json:"damage"`
	LowSample    bool    `json:"lowSample"`
	Note         string  `json:"note,omitempty"`
}

type WeaponClassRow struct {
	Key            string            `json:"key"`
	Label          string            `json:"label"`
	Kills          int               `json:"kills"`
	Deaths         int               `json:"deaths"`
	KD             float64           `json:"kd"`
	Headshots      int               `json:"headshots"`
	HeadshotPct    float64           `json:"headshotPct"`
	Damage         int               `json:"damage"`
	DamageSharePct float64           `json:"damageSharePct"`
	Hits           int               `json:"hits"`
	Shots          int               `json:"shots"`
	AccuracyPct    float64           `json:"accuracyPct"`
	OpeningKills   int               `json:"openingKills"`
	OpeningDeaths  int               `json:"openingDeaths"`
	OpeningDiff    int               `json:"openingDiff"`
	RoundsUsed     int               `json:"roundsUsed"`
	Weapons        []WeaponDetailRow `json:"weapons"`
}

// WeaponUsageReport consolida o uso e eficiência por tipo de arma no recorte ativo.
type WeaponUsageReport struct {
	Side        string           `json:"side"`
	HasData     bool             `json:"hasData"`
	TotalKills  int              `json:"totalKills"`
	TotalDamage int              `json:"totalDamage"`
	TopCategory string           `json:"topCategory"`
	Insight     string           `json:"insight"`
	InsightTone string           `json:"insightTone"` // "ok" | "attention" | "neutral"
	Categories  []WeaponClassRow `json:"categories"`
	BestByMap   []BestMapWeapon  `json:"bestByMap"`
}

// PlayerRolePrefs armazena preferências manuais complementares do jogador (ex.: IGL / Capitão).
type PlayerRolePrefs struct {
	SteamID string `json:"steamId"`
	IsIGL   bool   `json:"isIgl"`
}

// TrainingVideo representa um vídeo curado do YouTube vinculado a um tema de treino.
type TrainingVideo struct {
	ID             string   `json:"id"`
	Theme          string   `json:"theme"`
	Title          string   `json:"title"`
	Channel        string   `json:"channel"`
	URL            string   `json:"url"`
	TimestampLabel string   `json:"timestampLabel"`
	PracticalFocus string   `json:"practicalFocus"`
	WhenToApply    string   `json:"whenToApply"`
	RuleID         string   `json:"ruleId"`
	Roles          []string `json:"roles"`
	Matched        bool     `json:"matched"`
}

// CoachOverview agrega o estado da interface de treinador para um jogador/mapa.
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
	RoundPhases          *RoundPhaseSummary `json:"roundPhases,omitempty"`
	WeaponStats          *WeaponUsageReport `json:"weaponStats,omitempty"`
	PrimaryKpis          []CoachKpi       `json:"primaryKpis"`
	TeamContext          *TeamContext     `json:"teamContext,omitempty"`
	TrainingPlan         []CoachCallout   `json:"trainingPlan"`
	TrainingVideos       []TrainingVideo  `json:"trainingVideos"`
	CombatHighlights     []CoachCallout   `json:"combatHighlights"`
	CombatBars           []CoachBarItem   `json:"combatBars"`
	EconomyHighlights    []CoachCallout   `json:"economyHighlights"`
	EconomyBars          []CoachBarItem   `json:"economyBars"`
	UtilityBars          []CoachBarItem   `json:"utilityBars"`
	MapTeamNotes         []string         `json:"mapTeamNotes"`
	MapSideBars          []CoachBarItem   `json:"mapSideBars"`
	MapComparisons       []MapStatRow     `json:"mapComparisons"`
	Matches              []CoachMatchCard `json:"matches"`
	TickExplanation      string           `json:"tickExplanation"`
	TechnicalAudit       TechnicalAudit   `json:"technicalAudit"`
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
	TickExplanation string               `json:"tickExplanation"`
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

const tickExplanationText = "O número após 'frame' (tick) indica o instante exato dentro do round no replay do CS2 (64 frames ≈ 1 segundo)."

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

const matchesSchemaSQL = `
CREATE TABLE IF NOT EXISTS matches (
	id INTEGER PRIMARY KEY AUTOINCREMENT,
	demo_sha256 TEXT NOT NULL,
	focus_steamid TEXT NOT NULL,
	ruleset_version TEXT NOT NULL,
	player_name TEXT,
	map TEXT NOT NULL,
	source TEXT NOT NULL,
	rounds_total INTEGER NOT NULL,
	rounds_valid INTEGER NOT NULL,
	rounds_won INTEGER NOT NULL,
	rounds_lost INTEGER NOT NULL,
	kills INTEGER NOT NULL,
	deaths INTEGER NOT NULL,
	assists INTEGER NOT NULL,
	triggered_rules_json TEXT NOT NULL,
	has_auxiliary_signals INTEGER NOT NULL,
	payload_kind TEXT NOT NULL,
	payload_json TEXT NOT NULL,
	ingested_at TEXT NOT NULL,
	UNIQUE(demo_sha256, focus_steamid, ruleset_version)
);
CREATE TABLE IF NOT EXISTS app_settings (
	key TEXT PRIMARY KEY,
	value TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS tactics (
	id INTEGER PRIMARY KEY AUTOINCREMENT,
	map TEXT NOT NULL,
	side TEXT NOT NULL,
	category TEXT NOT NULL,
	title TEXT NOT NULL,
	summary TEXT NOT NULL,
	positions TEXT NOT NULL,
	spawn_notes TEXT NOT NULL DEFAULT '',
	utility_notes TEXT NOT NULL DEFAULT '',
	board_json TEXT NOT NULL DEFAULT '',
	is_custom INTEGER NOT NULL DEFAULT 0,
	created_at TEXT NOT NULL,
	updated_at TEXT NOT NULL
);
`

const (
	settingPreferredSteamID    = "preferred_focus_steamid"
	settingPreferredPlayerName = "preferred_player_name"
	settingIsIGL               = "is_igl"
)

// PreferredPlayer armazena a identidade padrão escolhida pelo usuário em app_settings.
type PreferredPlayer struct {
	SteamID string `json:"steamId"`
	Name    string `json:"name,omitempty"`
	IsIGL   bool   `json:"isIgl"`
}

func isIGLSettingKey(steamID string) string {
	sid := strings.TrimSpace(steamID)
	if sid == "" {
		return settingIsIGL
	}
	return settingIsIGL + ":" + sid
}

func readIsIGL(db *sql.DB, steamID string) bool {
	sid := strings.TrimSpace(steamID)
	if sid != "" {
		var val string
		if err := db.QueryRow("SELECT value FROM app_settings WHERE key = ?", isIGLSettingKey(sid)).Scan(&val); err == nil {
			return strings.EqualFold(strings.TrimSpace(val), "true")
		}
		var prefSID string
		_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredSteamID).Scan(&prefSID)
		if strings.TrimSpace(prefSID) != sid {
			return false
		}
	}
	var fallback string
	if err := db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingIsIGL).Scan(&fallback); err == nil {
		return strings.EqualFold(strings.TrimSpace(fallback), "true")
	}
	return false
}

// ClearMatchHistory apaga registros de partidas do SQLite e arquivos JSON em parsed/.
// Quando keepPreferences é true, preserva intactos tactics e app_settings.
func ClearMatchHistory(dbPath string, keepPreferences bool) (ClearHistoryResult, error) {
	db, dataDir, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return ClearHistoryResult{}, err
	}
	defer db.Close()

	dbInitMu.Lock()
	defer dbInitMu.Unlock()

	tx, err := db.Begin()
	if err != nil {
		return ClearHistoryResult{}, fmt.Errorf("erro ao iniciar limpeza do histórico: %w", err)
	}
	res, err := tx.Exec("DELETE FROM matches")
	if err != nil {
		_ = tx.Rollback()
		return ClearHistoryResult{}, fmt.Errorf("erro ao limpar partidas do SQLite: %w", err)
	}
	deletedMatches, _ := res.RowsAffected()

	if !keepPreferences {
		if _, err := tx.Exec("DELETE FROM app_settings WHERE key != ?", settingTacticsSeeded); err != nil {
			_ = tx.Rollback()
			return ClearHistoryResult{}, fmt.Errorf("erro ao limpar preferências do jogador: %w", err)
		}
		if _, err := tx.Exec("DELETE FROM tactics WHERE is_custom = 1"); err != nil {
			_ = tx.Rollback()
			return ClearHistoryResult{}, fmt.Errorf("erro ao limpar táticas customizadas: %w", err)
		}
	}

	if err := tx.Commit(); err != nil {
		return ClearHistoryResult{}, fmt.Errorf("erro ao confirmar limpeza do histórico: %w", err)
	}

	deletedJSONs := 0
	parsedDir := filepath.Join(dataDir, ParsedFolderName)
	entries, err := os.ReadDir(parsedDir)
	if err != nil && !os.IsNotExist(err) {
		return ClearHistoryResult{}, fmt.Errorf("erro ao ler pasta parsed/: %w", err)
	}
	for _, entry := range entries {
		if entry.IsDir() || !strings.HasSuffix(strings.ToLower(entry.Name()), ".json") {
			continue
		}
		if rmErr := os.Remove(filepath.Join(parsedDir, entry.Name())); rmErr != nil && !os.IsNotExist(rmErr) {
			return ClearHistoryResult{}, fmt.Errorf("erro ao remover JSON '%s': %w", entry.Name(), rmErr)
		}
		deletedJSONs++
	}

	msg := fmt.Sprintf("Histórico limpo: %d registro(s) de partida e %d JSON(s) removidos.", deletedMatches, deletedJSONs)
	if keepPreferences {
		msg += " Táticas e preferências preservadas."
	} else {
		msg += " Preferências e táticas personalizadas também foram removidas."
	}
	return ClearHistoryResult{
		DeletedMatches:  int(deletedMatches),
		DeletedJSONs:    deletedJSONs,
		KeptPreferences: keepPreferences,
		Message:         msg,
	}, nil
}

// GetPreferredPlayer lê o jogador preferido persistido na tabela app_settings.
func GetPreferredPlayer(dbPath string) (PreferredPlayer, error) {
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return PreferredPlayer{}, err
	}
	defer db.Close()

	var pref PreferredPlayer
	_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredSteamID).Scan(&pref.SteamID)
	_ = db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingPreferredPlayerName).Scan(&pref.Name)
	pref.SteamID = strings.TrimSpace(pref.SteamID)
	pref.Name = strings.TrimSpace(pref.Name)
	pref.IsIGL = readIsIGL(db, pref.SteamID)
	return pref, nil
}

// GetPlayerRolePrefs lê as preferências manuais de papel (ex.: IGL / Capitão) do jogador informado.
func GetPlayerRolePrefs(dbPath string, steamID string) (PlayerRolePrefs, error) {
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return PlayerRolePrefs{}, err
	}
	defer db.Close()

	sid := strings.TrimSpace(steamID)
	return PlayerRolePrefs{
		SteamID: sid,
		IsIGL:   readIsIGL(db, sid),
	}, nil
}

// SetIsIGL persiste a flag complementar is_igl ("true" | "false") na tabela app_settings.
func SetIsIGL(dbPath string, steamID string, isIGL bool) error {
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return err
	}
	defer db.Close()

	val := "false"
	if isIGL {
		val = "true"
	}
	if _, err := db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingIsIGL, val,
	); err != nil {
		return err
	}
	sid := strings.TrimSpace(steamID)
	if sid != "" {
		if _, err := db.Exec(`
			INSERT INTO app_settings (key, value) VALUES (?, ?)
			ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
			isIGLSettingKey(sid), val,
		); err != nil {
			return err
		}
	}
	return nil
}

// SetPreferredPlayer persiste (ou limpa, quando steamID é vazio) o jogador preferido em app_settings.
func SetPreferredPlayer(dbPath string, steamID string, displayName string) error {
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return err
	}
	defer db.Close()

	sid := strings.TrimSpace(steamID)
	if sid == "" {
		_, err = db.Exec("DELETE FROM app_settings WHERE key IN (?, ?)", settingPreferredSteamID, settingPreferredPlayerName)
		return err
	}
	if _, err := db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingPreferredSteamID, sid,
	); err != nil {
		return err
	}
	name := strings.TrimSpace(displayName)
	if name == "" {
		_, err = db.Exec("DELETE FROM app_settings WHERE key = ?", settingPreferredPlayerName)
		return err
	}
	_, err = db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, ?)
		ON CONFLICT(key) DO UPDATE SET value = excluded.value`,
		settingPreferredPlayerName, name,
	)
	return err
}

// DefaultDataDir retorna a pasta oficial de dados via os.UserConfigDir() (%APPDATA%\CS2Evolution\ no Windows).
func DefaultDataDir() (string, error) {
	cfgDir, err := os.UserConfigDir()
	if err != nil {
		return "", fmt.Errorf("não foi possível localizar a pasta de configuração do usuário: %w", err)
	}
	return filepath.Join(cfgDir, AppDataDirName), nil
}

// EnsureDataLayout garante que dataDir e dataDir/parsed existam e retorna (dataDir, parsedDir, dbPath).
func EnsureDataLayout(baseDir string) (string, string, string, error) {
	dir := strings.TrimSpace(baseDir)
	if dir == "" {
		var err error
		dir, err = DefaultDataDir()
		if err != nil {
			return "", "", "", err
		}
	}
	dir = absOrRaw(dir)
	parsedDir := filepath.Join(dir, ParsedFolderName)
	if err := os.MkdirAll(parsedDir, 0o755); err != nil {
		return "", "", "", fmt.Errorf("erro ao criar pasta de dados '%s': %w", parsedDir, err)
	}
	return dir, parsedDir, filepath.Join(dir, DBFileName), nil
}

var dbInitMu sync.Mutex

// OpenAndInitDB abre o SQLite oficial (ou caminho explícito em testes) criando pastas e tabelas automaticamente.
func OpenAndInitDB(dbPath string) (*sql.DB, string, string, error) {
	var dataDir, target string
	if trimmed := strings.TrimSpace(dbPath); trimmed != "" {
		target = absOrRaw(trimmed)
		dataDir = filepath.Dir(target)
		if err := os.MkdirAll(filepath.Join(dataDir, ParsedFolderName), 0o755); err != nil {
			return nil, dataDir, target, fmt.Errorf("erro ao criar pasta de dados '%s': %w", dataDir, err)
		}
	} else {
		var err error
		dataDir, _, target, err = EnsureDataLayout("")
		if err != nil {
			return nil, "", "", err
		}
	}

	db, err := sql.Open("sqlite", target)
	if err != nil {
		return nil, dataDir, target, fmt.Errorf("falha ao abrir SQLite '%s': %w", target, err)
	}
	db.SetMaxOpenConns(1)
	db.SetMaxIdleConns(1)

	if _, err := db.Exec("PRAGMA busy_timeout = 5000;"); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao configurar busy_timeout no SQLite '%s': %w", target, err)
	}

	dbInitMu.Lock()
	defer dbInitMu.Unlock()

	if _, err := db.Exec("PRAGMA journal_mode = WAL;"); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao configurar WAL no SQLite '%s': %w", target, err)
	}
	if _, err := db.Exec(matchesSchemaSQL); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao inicializar esquema SQLite '%s': %w", target, err)
	}
	if err := ensureTacticsBoardColumn(db); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao migrar coluna board_json no SQLite '%s': %w", target, err)
	}
	if err := ensureTacticsSeeded(db); err != nil {
		_ = db.Close()
		return nil, dataDir, target, fmt.Errorf("falha ao popular playbook de táticas '%s': %w", target, err)
	}
	return db, dataDir, target, nil
}

// GetDatabaseStatus inicializa (se necessário) e inspeciona o arquivo history.db oficial.
func GetDatabaseStatus(dbPath string) DatabaseStatus {
	db, dataDir, target, err := OpenAndInitDB(dbPath)
	if err != nil {
		return DatabaseStatus{
			Path:    target,
			DataDir: dataDir,
			Exists:  false,
			Error:   err.Error(),
		}
	}
	defer db.Close()

	var matchesCount int
	var playersCount int
	if err := db.QueryRow("SELECT COUNT(*) FROM matches").Scan(&matchesCount); err != nil {
		return DatabaseStatus{Path: target, DataDir: dataDir, Exists: true, Error: fmt.Sprintf("erro ao consultar matches: %v", err)}
	}
	_ = db.QueryRow("SELECT COUNT(DISTINCT focus_steamid) FROM matches").Scan(&playersCount)
	return DatabaseStatus{
		Path:         target,
		DataDir:      dataDir,
		Exists:       true,
		MatchesCount: matchesCount,
		PlayersCount: playersCount,
	}
}

func fetchRows(db *sql.DB, focusSteamID string, mapName string) ([]rawRow, error) {
	clauses := []string{}
	args := []any{}
	if s := strings.TrimSpace(focusSteamID); s != "" {
		clauses = append(clauses, "focus_steamid = ?")
		args = append(args, s)
	}
	if m := strings.TrimSpace(mapName); m != "" {
		clauses = append(clauses, "map = ?")
		args = append(args, m)
	}
	where := ""
	if len(clauses) > 0 {
		where = "WHERE " + strings.Join(clauses, " AND ") + " "
	}
	query := "SELECT demo_sha256, focus_steamid, ruleset_version, player_name, map, source, " +
		"rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, " +
		"triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json " +
		"FROM matches " + where +
		"ORDER BY map ASC, demo_sha256 ASC, focus_steamid ASC, ruleset_version ASC"

	rows, err := db.Query(query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	var out []rawRow
	for rows.Next() {
		var r rawRow
		if err := rows.Scan(
			&r.DemoSHA256, &r.FocusSteamID, &r.RulesetVersion, &r.PlayerName,
			&r.Map, &r.Source, &r.RoundsTotal, &r.RoundsValid, &r.RoundsWon,
			&r.RoundsLost, &r.Kills, &r.Deaths, &r.Assists,
			&r.TriggeredRulesJSON, &r.HasAuxiliarySignals, &r.PayloadKind, &r.PayloadJSON,
		); err != nil {
			return nil, err
		}
		out = append(out, r)
	}
	return out, rows.Err()
}

func buildPlayers(rows []rawRow) []PlayerIdentity {
	type acc struct {
		name  string
		count int
		maps  map[string]struct{}
	}
	grouped := map[string]*acc{}
	for _, r := range rows {
		a, ok := grouped[r.FocusSteamID]
		if !ok {
			a = &acc{maps: map[string]struct{}{}}
			grouped[r.FocusSteamID] = a
		}
		a.count++
		a.maps[r.Map] = struct{}{}
		if r.PlayerName.Valid && strings.TrimSpace(r.PlayerName.String) != "" && a.name == "" {
			a.name = strings.TrimSpace(r.PlayerName.String)
		}
	}
	sids := make([]string, 0, len(grouped))
	for sid := range grouped {
		sids = append(sids, sid)
	}
	sort.Strings(sids)

	players := make([]PlayerIdentity, 0, len(sids))
	for _, sid := range sids {
		a := grouped[sid]
		maps := make([]string, 0, len(a.maps))
		for m := range a.maps {
			maps = append(maps, m)
		}
		sort.Strings(maps)
		display := a.name
		if display == "" {
			suffix := sid
			if len(sid) > 6 {
				suffix = sid[len(sid)-6:]
			}
			display = "Jogador " + suffix
		}
		players = append(players, PlayerIdentity{
			SteamID:      sid,
			DisplayName:  display,
			MatchesCount: a.count,
			Maps:         maps,
		})
	}
	return players
}

func decodePayload(r rawRow) (rawDiagnostic, *rawBundle) {
	if r.PayloadKind == "diagnose_bundle" {
		var b rawBundle
		if err := json.Unmarshal([]byte(r.PayloadJSON), &b); err == nil {
			return b.Diagnostic, &b
		}
	}
	var d rawDiagnostic
	_ = json.Unmarshal([]byte(r.PayloadJSON), &d)
	return d, nil
}

func parseRules(raw string) []string {
	var list []string
	if err := json.Unmarshal([]byte(raw), &list); err != nil {
		return []string{}
	}
	return list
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

var curatedTrainingVideos = []TrainingVideo{
	{
		ID:             "vid-mov-taco-strafe",
		Theme:          "Mira & Movimentação",
		Title:          "Mecânica de Freio (Counter-Strafing), Controle de Spray e Previsão de Cenário",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=rwaukteFbFI&t=33s",
		TimestampLabel: "00:33–03:36",
		PracticalFocus: "Aplicar counter-strafe com tecla oposta, controlar o recuo inicial e antecipar ângulos com a mira.",
		WhenToApply:    "Quando o diagnóstico indicar tiros em movimento ou dificuldade de parada antes de disparar.",
		RuleID:         "RULE-MOV-001",
		Roles:          []string{"Rifler"},
	},
	{
		ID:             "vid-mov-voo-aiming",
		Theme:          "Mira & Movimentação",
		Title:          "Stop AIMING Like a Noob // CS2 Aiming Guide",
		Channel:        "voocsgo",
		URL:            "https://www.youtube.com/watch?v=DN3gxr5Tpus",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Combinar pre-stopping, visualização de ângulos e microajustes após o primeiro tiro.",
		WhenToApply:    "Quando abrir ângulos e trocar tiros priorizando posicionamento de mira e controle de passo.",
		RuleID:         "RULE-MOV-001",
		Roles:          []string{"Rifler", "AWPer"},
	},
	{
		ID:             "vid-trd-taco-mirage",
		Theme:          "Trocas & Abertura",
		Title:          "Taco analisa DEMO de inscrito na FACEIT sem dó (ep. 3)",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=iEeGLj2pVQ0",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Dosar agressividade e evitar entrar sozinho em áreas perigosas sem suporte ou sincronização.",
		WhenToApply:    "Quando morrer isolado (sem troca) no ataque ou em situações de retake.",
		RuleID:         "RULE-TRD-001",
		Roles:          []string{"Rifler", "Suporte"},
	},
	{
		ID:             "vid-trd-taco-cache",
		Theme:          "Trocas & Abertura",
		Title:          "Como DOMINAR a NOVA CACHE de CT igual um PRO PLAYER",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=43zidXO_8GE",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Coordenar posicionamento cruzado e utilitários CT para apoiar trocas e segurar o meio.",
		WhenToApply:    "Quando jogar de CT e precisar evitar mortes isoladas e sincronizar rotações.",
		RuleID:         "RULE-TRD-001",
		Roles:          []string{"AWPer", "Suporte"},
	},
	{
		ID:             "vid-opn-dnx-dust2",
		Theme:          "Trocas & Abertura",
		Title:          "Dicas práticas para não perder trocação no CS2",
		Channel:        "DNX - CSGO",
		URL:            "https://www.youtube.com/watch?v=Gc5uzOWfe2M&t=445s",
		TimestampLabel: "07:25–08:19",
		PracticalFocus: "Ler o radar para antecipar posições e usar strafe + utilitários para abrir duelos vantajosos.",
		WhenToApply:    "Quando disputar duelos de abertura (FK/FD) ou avanços de bombsite.",
		RuleID:         "RULE-OPN-001",
		Roles:          []string{"AWPer", "Rifler"},
	},
	{
		ID:             "vid-utl-devil-flash",
		Theme:          "Utilitários & Economia",
		Title:          "Maitriser les Flash sur CS2 #1 (Pop-flash e suporte)",
		Channel:        "DEVIL",
		URL:            "https://www.youtube.com/watch?v=6Bdo4Cg5tQM&t=170s",
		TimestampLabel: "02:50–11:15",
		PracticalFocus: "Executar pop-flashes rápidas, dosar força do arremesso e evitar cegar aliados.",
		WhenToApply:    "Quando utilitárias estiverem ficando sem uso ao cair ou cegando companheiros.",
		RuleID:         "RULE-UTL-001",
		Roles:          []string{"Suporte"},
	},
	{
		ID:             "vid-eco-taco-pistols",
		Theme:          "Utilitários & Economia",
		Title:          "Como vencer os rounds PISTOLS no CS2 (aula completa)",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=z2j0JESdxYE&t=15s",
		TimestampLabel: "00:15+",
		PracticalFocus: "Adaptar cadência de tiro, distância de combate e mira ao tipo de pistola e economia.",
		WhenToApply:    "Quando disputar rounds pistol ou eco exigindo disciplina e gestão de risco.",
		RuleID:         "RULE-ECO-001",
		Roles:          []string{"Rifler", "Suporte"},
	},
	{
		ID:             "vid-eco-dnx-solo",
		Theme:          "Utilitários & Economia",
		Title:          "Dicas para melhorar e gerir economia em solo queue no CS2",
		Channel:        "DNX - CSGO",
		URL:            "https://www.youtube.com/watch?v=fEdjAY5rUiY&t=466s",
		TimestampLabel: "07:46–14:33",
		PracticalFocus: "Evitar compras desesperadas, segurar economia com disciplina e buscar trocas em equipe.",
		WhenToApply:    "Quando houver compras desalinhadas com o time ou rounds econômicos difíceis.",
		RuleID:         "RULE-ECO-001",
		Roles:          []string{"AWPer", "Suporte"},
	},
}

// ComputeRoleAffinity calcula de forma determinística a proximidade normalizada (soma 100%)
// entre AWPer, Rifler e Suporte a partir das métricas já disponíveis no recorte.
func ComputeRoleAffinity(in RoleAffinityInput) RoleAffinity {
	side := normalizeSideFilter(in.Side)
	if in.Rounds <= 0 || (in.Kills == 0 && in.Deaths == 0 && in.Assists == 0) {
		return RoleAffinity{
			ClosestRole: "Rifler",
			AWPerPct:    33,
			RiflerPct:   34,
			SupportPct:  33,
			Summary:     "Ainda há poucos dados neste recorte para diferenciar seu estilo — importe mais demos para refinar o perfil.",
			Side:        side,
			HasData:     false,
		}
	}

	rounds := float64(in.Rounds)
	kpr := float64(in.Kills) / rounds
	dpr := float64(in.Deaths) / rounds
	apr := float64(in.Assists) / rounds
	kd := float64(in.Kills)
	if in.Deaths > 0 {
		kd = float64(in.Kills) / float64(in.Deaths)
	}
	assistToKill := float64(in.Assists)
	if in.Kills > 0 {
		assistToKill = float64(in.Assists) / float64(in.Kills)
	}
	openTotal := in.OpeningKills + in.OpeningDeaths
	openRate := float64(openTotal) / rounds
	openWR := 0.5
	if openTotal > 0 {
		openWR = float64(in.OpeningKills) / float64(openTotal)
	}

	// Base comum (10.0) evita extremos de 0% ou 100% em amostras curtas.
	awperScore := 10.0 +
		clamp01((0.75-dpr)/0.45)*28.0 +
		clamp01((kd-0.85)/1.15)*22.0 +
		clamp01((0.30-assistToKill)/0.30)*8.0
	if openTotal > 0 {
		awperScore += openWR * clamp01(float64(openTotal)/4.0) * 18.0
	}
	if in.HasHeadRate {
		awperScore += clamp01((0.45-in.HeadRate)/0.30) * 24.0
	}

	riflerScore := 10.0 +
		clamp01(kpr/1.0)*26.0 +
		clamp01(openRate/0.30)*18.0
	if in.HasADR {
		riflerScore += clamp01((in.AvgADR-55.0)/45.0) * 26.0
	} else {
		riflerScore += clamp01(kpr/0.95) * 16.0
	}
	if in.HasHeadRate {
		riflerScore += clamp01((in.HeadRate-0.28)/0.32) * 26.0
	}

	supportScore := 10.0 +
		clamp01(apr/0.35)*28.0 +
		clamp01(assistToKill/0.55)*22.0
	if in.HasUtilRate {
		supportScore += clamp01(in.UtilUseRate) * 22.0
	}
	if in.HasKitRate && side != "tr" {
		supportScore += clamp01(in.KitRate) * 20.0
	}
	if in.HasEconRate {
		supportScore += clamp01(in.EconAlignRate) * 14.0
	}
	if in.HasFlashStats && in.Rounds > 0 {
		supportScore += clamp01((float64(in.EnemiesFlashed)/rounds)/0.60)*16.0 +
			clamp01((float64(in.FlashAssists)/rounds)/0.15)*10.0
	}

	total := awperScore + riflerScore + supportScore
	if total <= 0 {
		return RoleAffinity{
			ClosestRole: "Rifler",
			AWPerPct:    33,
			RiflerPct:   34,
			SupportPct:  33,
			Summary:     "Ainda há poucos dados neste recorte para diferenciar seu estilo — importe mais demos para refinar o perfil.",
			Side:        side,
			HasData:     false,
		}
	}

	// Normalização por maior resto (largest remainder) com desempate determinístico: Rifler, AWPer, Suporte.
	type roleBucket struct {
		name  string
		order int
		raw   float64
		floor int
		rem   float64
	}
	buckets := []roleBucket{
		{name: "Rifler", order: 0, raw: (riflerScore / total) * 100.0},
		{name: "AWPer", order: 1, raw: (awperScore / total) * 100.0},
		{name: "Suporte", order: 2, raw: (supportScore / total) * 100.0},
	}
	sumFloor := 0
	for i := range buckets {
		f := int(math.Floor(buckets[i].raw))
		buckets[i].floor = f
		buckets[i].rem = buckets[i].raw - float64(f)
		sumFloor += f
	}
	remaining := 100 - sumFloor
	sort.SliceStable(buckets, func(i, j int) bool {
		if math.Abs(buckets[i].rem-buckets[j].rem) > 1e-9 {
			return buckets[i].rem > buckets[j].rem
		}
		return buckets[i].order < buckets[j].order
	})
	for i := 0; i < remaining && i < len(buckets); i++ {
		buckets[i].floor++
	}

	pctMap := map[string]int{}
	for _, b := range buckets {
		pctMap[b.name] = b.floor
	}
	awperPct := pctMap["AWPer"]
	riflerPct := pctMap["Rifler"]
	supportPct := pctMap["Suporte"]

	// closestRole sempre corresponde ao maior percentual inteiro (desempate determinístico: Rifler, AWPer, Suporte).
	closest := "Rifler"
	bestPct := riflerPct
	if awperPct > bestPct {
		closest = "AWPer"
		bestPct = awperPct
	}
	if supportPct > bestPct {
		closest = "Suporte"
	}

	scopeText := sideFilterLabel(side)
	var summary string
	switch closest {
	case "AWPer":
		parts := []string{fmt.Sprintf("K/D %.2f e %.2f mortes/round no recorte %s", kd, dpr, scopeText)}
		if openTotal > 0 {
			parts = append(parts, fmt.Sprintf("%s de conversão em aberturas (%dV/%dD)", pct(openWR), in.OpeningKills, in.OpeningDeaths))
		}
		if in.HasHeadRate {
			parts = append(parts, fmt.Sprintf("HS%% em %s (perfil mais seletivo no corpo)", pct(in.HeadRate)))
		}
		summary = "Sobrevivência e eficiência elevam sua afinidade com AWPer: " + strings.Join(parts, ", ") + "."
	case "Suporte":
		parts := []string{fmt.Sprintf("%.2f assistências/round no recorte %s", apr, scopeText)}
		if in.HasUtilRate {
			parts = append(parts, fmt.Sprintf("uso de granadas antes de cair em %s", pct(in.UtilUseRate)))
		}
		if in.HasKitRate && side != "tr" {
			parts = append(parts, fmt.Sprintf("kit CT em %s", pct(in.KitRate)))
		}
		if in.HasEconRate {
			parts = append(parts, fmt.Sprintf("economia alinhada em %s", pct(in.EconAlignRate)))
		}
		if in.HasFlashStats && (in.EnemiesFlashed > 0 || in.FlashAssists > 0) {
			parts = append(parts, fmt.Sprintf("%d inimigo(s) cegado(s) e %d assist. de flash", in.EnemiesFlashed, in.FlashAssists))
		}
		summary = "Seu jogo coletivo se destaca como Suporte: " + strings.Join(parts, ", ") + "."
	default:
		parts := []string{fmt.Sprintf("%.2f abates/round (K/D %.2f) no recorte %s", kpr, kd, scopeText)}
		if in.HasADR {
			parts = append(parts, fmt.Sprintf("ADR de %.0f", in.AvgADR))
		}
		if in.HasHeadRate {
			parts = append(parts, fmt.Sprintf("HS%% de %s", pct(in.HeadRate)))
		}
		if openTotal > 0 {
			parts = append(parts, fmt.Sprintf("presença em %d duelos iniciais", openTotal))
		}
		summary = "Volume de combate e iniciativa aproximam você de Rifler: " + strings.Join(parts, ", ") + "."
	}

	return RoleAffinity{
		ClosestRole: closest,
		AWPerPct:    awperPct,
		RiflerPct:   riflerPct,
		SupportPct:  supportPct,
		Summary:     summary,
		Side:        side,
		HasData:     true,
	}
}

func selectSideBodyHitGroups(s *parser.SideBodyHitGroups, side string) parser.BodyHitGroups {
	if s == nil {
		return parser.BodyHitGroups{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addBodyHitGroups(dst *parser.BodyHitGroups, src parser.BodyHitGroups) {
	dst.Head.Hits += src.Head.Hits
	dst.Head.Damage += src.Head.Damage
	dst.Chest.Hits += src.Chest.Hits
	dst.Chest.Damage += src.Chest.Damage
	dst.Stomach.Hits += src.Stomach.Hits
	dst.Stomach.Damage += src.Stomach.Damage
	dst.Arms.Hits += src.Arms.Hits
	dst.Arms.Damage += src.Arms.Damage
	dst.Legs.Hits += src.Legs.Hits
	dst.Legs.Damage += src.Legs.Damage
}

func selectSideFlashMetrics(s *parser.SideFlashMetrics, side string) parser.FlashMetrics {
	if s == nil {
		return parser.FlashMetrics{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func selectSideRoundPhases(s *parser.SideRoundPhases, side string) parser.PhaseKillsDeaths {
	if s == nil {
		return parser.PhaseKillsDeaths{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addRoundPhases(dst *parser.PhaseKillsDeaths, src parser.PhaseKillsDeaths) {
	dst.EarlyKills += src.EarlyKills
	dst.EarlyDeaths += src.EarlyDeaths
	dst.MidKills += src.MidKills
	dst.MidDeaths += src.MidDeaths
	dst.LateKills += src.LateKills
	dst.LateDeaths += src.LateDeaths
}

func buildHitGroupStats(side string, body parser.BodyHitGroups, hasField bool) HitGroupStats {
	rawRegions := []struct {
		key    string
		label  string
		bucket parser.HitGroupBucket
	}{
		{key: "head", label: "Cabeça", bucket: body.Head},
		{key: "chest", label: "Peito", bucket: body.Chest},
		{key: "stomach", label: "Estômago", bucket: body.Stomach},
		{key: "arms", label: "Braços", bucket: body.Arms},
		{key: "legs", label: "Pernas", bucket: body.Legs},
	}
	totalHits := 0
	totalDmg := 0
	for _, r := range rawRegions {
		totalHits += r.bucket.Hits
		totalDmg += r.bucket.Damage
	}

	regions := make([]HitGroupRegionStat, 0, len(rawRegions))
	for _, r := range rawRegions {
		hitPct := 0.0
		dmgPct := 0.0
		if totalHits > 0 {
			hitPct = (float64(r.bucket.Hits) / float64(totalHits)) * 100.0
		}
		if totalDmg > 0 {
			dmgPct = (float64(r.bucket.Damage) / float64(totalDmg)) * 100.0
		}
		regions = append(regions, HitGroupRegionStat{
			Key:       r.key,
			Label:     r.label,
			Hits:      r.bucket.Hits,
			Damage:    r.bucket.Damage,
			HitPct:    hitPct,
			DamagePct: dmgPct,
		})
	}

	if !hasField || totalHits == 0 {
		return HitGroupStats{
			Side:        side,
			TotalHits:   0,
			TotalDamage: 0,
			HasData:     false,
			Insight:     "Sem mapa de dano por região neste recorte. Reimporte a demo para coletar os 5 hitgroups.",
			InsightTone: "neutral",
			Regions:     regions,
		}
	}

	headPct := regions[0].HitPct
	stomachLegsPct := regions[2].HitPct + regions[4].HitPct
	insight := fmt.Sprintf("Distribuição equilibrada entre cabeça (%.1f%%) e tronco neste recorte (%s).", headPct, sideFilterLabel(side))
	tone := "neutral"
	switch {
	case totalHits >= 8 && stomachLegsPct >= 42.0:
		insight = fmt.Sprintf("Mira baixa: %.1f%% dos acertos caíram em estômago/pernas. Suba o crosshair pré-duelo para a linha do peito/cabeça.", stomachLegsPct)
		tone = "attention"
	case totalHits >= 8 && headPct >= 30.0:
		insight = fmt.Sprintf("Ótima altura de mira: %.1f%% dos acertos atingiram a cabeça no recorte %s.", headPct, sideFilterLabel(side))
		tone = "ok"
	case totalHits >= 8 && regions[4].HitPct >= 18.0:
		insight = fmt.Sprintf("%.1f%% dos acertos foram nas pernas. Ajuste o pré-aim acima da linha da cintura.", regions[4].HitPct)
		tone = "attention"
	}

	return HitGroupStats{
		Side:        side,
		TotalHits:   totalHits,
		TotalDamage: totalDmg,
		HasData:     true,
		Insight:     insight,
		InsightTone: tone,
		Regions:     regions,
	}
}

func buildFlashSummary(side string, f parser.FlashMetrics, hasField bool, utilLostDeaths int, utilLostTotal int) FlashSummary {
	if !hasField {
		return FlashSummary{
			Side:           side,
			UtilLostDeaths: utilLostDeaths,
			UtilLostTotal:  utilLostTotal,
			HasData:        false,
			Summary:        "Sem métricas de flash neste recorte. Reimporte a demo para contabilizar inimigos/aliados cegos e assistências.",
			Tone:           "neutral",
		}
	}

	tone := "neutral"
	var summary string
	switch {
	case f.TeamFlashed >= 4 && f.TeamFlashed > f.EnemiesFlashed:
		tone = "attention"
		summary = fmt.Sprintf("Mais aliados (%d) do que inimigos (%d) cegos. Avise antes de lançar e ajuste flashes mais altas/curtas.", f.TeamFlashed, f.EnemiesFlashed)
	case f.EnemiesFlashed >= 5 && f.TeamFlashed <= f.EnemiesFlashed/2:
		tone = "ok"
		summary = fmt.Sprintf("Bom impacto de flash: %d inimigo(s) cego(s) e %d assistência(s) com baixo fogo amigo (%d).", f.EnemiesFlashed, f.FlashAssists, f.TeamFlashed)
	default:
		summary = fmt.Sprintf("%d inimigo(s) cego(s), %d aliado(s) cego(s) e %d assistência(s) de flash no recorte %s.", f.EnemiesFlashed, f.TeamFlashed, f.FlashAssists, sideFilterLabel(side))
	}

	return FlashSummary{
		Side:           side,
		EnemiesFlashed: f.EnemiesFlashed,
		TeamFlashed:    f.TeamFlashed,
		FlashAssists:   f.FlashAssists,
		UtilLostDeaths: utilLostDeaths,
		UtilLostTotal:  utilLostTotal,
		HasData:        true,
		Summary:        summary,
		Tone:           tone,
	}
}

func buildRoundPhaseSummary(side string, p parser.PhaseKillsDeaths, hasField bool) RoundPhaseSummary {
	makeBucket := func(key, label, span string, kills, deaths int) RoundPhaseBucket {
		diff := kills - deaths
		tone := "neutral"
		if diff > 0 {
			tone = "ok"
		} else if diff < 0 {
			tone = "attention"
		}
		return RoundPhaseBucket{
			Key:      key,
			Label:    label,
			TimeSpan: span,
			Kills:    kills,
			Deaths:   deaths,
			Diff:     diff,
			Tone:     tone,
		}
	}

	phases := []RoundPhaseBucket{
		makeBucket("early", "Início", "1:55–1:35", p.EarlyKills, p.EarlyDeaths),
		makeBucket("mid", "Meio", "1:35–0:50", p.MidKills, p.MidDeaths),
		makeBucket("late", "Fim", "0:50–0:00", p.LateKills, p.LateDeaths),
	}

	totalEvents := p.EarlyKills + p.EarlyDeaths + p.MidKills + p.MidDeaths + p.LateKills + p.LateDeaths
	if !hasField || totalEvents == 0 {
		return RoundPhaseSummary{
			Side:    side,
			HasData: false,
			Summary: "Sem registros de fase do round neste recorte. Reimporte a demo para analisar início, meio e fim.",
			Phases:  phases,
		}
	}

	worst := phases[0]
	best := phases[0]
	for _, b := range phases[1:] {
		if b.Diff < worst.Diff {
			worst = b
		}
		if b.Diff > best.Diff {
			best = b
		}
	}
	summary := fmt.Sprintf("Saldo mais forte em %s (%+d) e mais pressionado em %s (%+d) no recorte %s.", best.Label, best.Diff, worst.Label, worst.Diff, sideFilterLabel(side))
	if worst.Diff == best.Diff {
		summary = fmt.Sprintf("Desempenho uniforme entre início, meio e fim no recorte %s.", sideFilterLabel(side))
	}

	return RoundPhaseSummary{
		Side:    side,
		HasData: true,
		Summary: summary,
		Phases:  phases,
	}
}

func selectSideWeaponStats(s *parser.SideWeaponStats, side string) parser.WeaponCategoryMap {
	if s == nil {
		return parser.WeaponCategoryMap{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addWeaponCategoryStat(dst *parser.WeaponCategoryStat, src parser.WeaponCategoryStat) {
	dst.Kills += src.Kills
	dst.Deaths += src.Deaths
	dst.Headshots += src.Headshots
	dst.Damage += src.Damage
	dst.Hits += src.Hits
	dst.Shots += src.Shots
	dst.OpeningKills += src.OpeningKills
	dst.OpeningDeaths += src.OpeningDeaths
	dst.RoundsUsed += src.RoundsUsed
}

func addWeaponCategoryMap(dst *parser.WeaponCategoryMap, src parser.WeaponCategoryMap) {
	addWeaponCategoryStat(&dst.Rifle, src.Rifle)
	addWeaponCategoryStat(&dst.Sniper, src.Sniper)
	addWeaponCategoryStat(&dst.SMG, src.SMG)
	addWeaponCategoryStat(&dst.Pistol, src.Pistol)
	addWeaponCategoryStat(&dst.Shotgun, src.Shotgun)
	addWeaponCategoryStat(&dst.Heavy, src.Heavy)
	addWeaponCategoryStat(&dst.UtilityOther, src.UtilityOther)
	if len(src.ByWeapon) > 0 {
		if dst.ByWeapon == nil {
			dst.ByWeapon = map[string]parser.WeaponDetailStat{}
		}
		for name, st := range src.ByWeapon {
			cur := dst.ByWeapon[name]
			if cur.Category == "" {
				cur.Category = st.Category
			}
			cur.Kills += st.Kills
			cur.Deaths += st.Deaths
			cur.Headshots += st.Headshots
			cur.Damage += st.Damage
			cur.Hits += st.Hits
			cur.Shots += st.Shots
			cur.OpeningKills += st.OpeningKills
			cur.OpeningDeaths += st.OpeningDeaths
			cur.RoundsUsed += st.RoundsUsed
			dst.ByWeapon[name] = cur
		}
	}
}

type mapWeaponInput struct {
	mapName      string
	matchesCount int
	weapons      parser.WeaponCategoryMap
	hasWeapons   bool
}

func weaponCategoryLabel(key string) string {
	switch key {
	case "rifle":
		return "Rifle"
	case "sniper":
		return "AWP / Sniper"
	case "smg":
		return "SMG"
	case "pistol":
		return "Pistol"
	case "shotgun":
		return "Shotgun"
	case "heavy":
		return "Heavy"
	default:
		return "Utility / Outros"
	}
}

func buildWeaponDetailRows(byWeapon map[string]parser.WeaponDetailStat, categoryKey string) []WeaponDetailRow {
	rows := []WeaponDetailRow{}
	for name, st := range byWeapon {
		if st.Category != categoryKey {
			continue
		}
		if st.Kills == 0 && st.Deaths == 0 && st.Damage == 0 && st.RoundsUsed == 0 && st.Shots == 0 {
			continue
		}
		kd := float64(st.Kills)
		if st.Deaths > 0 {
			kd = float64(st.Kills) / float64(st.Deaths)
		}
		hsPct := 0.0
		if st.Kills > 0 {
			hsPct = (float64(st.Headshots) / float64(st.Kills)) * 100.0
		}
		accPct := 0.0
		if st.Shots > 0 {
			accPct = (float64(st.Hits) / float64(st.Shots)) * 100.0
		}
		rows = append(rows, WeaponDetailRow{
			Name:          name,
			Category:      categoryKey,
			Kills:         st.Kills,
			Deaths:        st.Deaths,
			KD:            kd,
			Headshots:     st.Headshots,
			HeadshotPct:   hsPct,
			Damage:        st.Damage,
			Hits:          st.Hits,
			Shots:         st.Shots,
			AccuracyPct:   accPct,
			OpeningKills:  st.OpeningKills,
			OpeningDeaths: st.OpeningDeaths,
			OpeningDiff:   st.OpeningKills - st.OpeningDeaths,
			RoundsUsed:    st.RoundsUsed,
		})
	}
	sort.Slice(rows, func(i, j int) bool {
		if rows[i].Damage != rows[j].Damage {
			return rows[i].Damage > rows[j].Damage
		}
		if rows[i].Kills != rows[j].Kills {
			return rows[i].Kills > rows[j].Kills
		}
		if rows[i].RoundsUsed != rows[j].RoundsUsed {
			return rows[i].RoundsUsed > rows[j].RoundsUsed
		}
		return rows[i].Name < rows[j].Name
	})
	return rows
}

func buildBestWeaponsByMap(inputs []mapWeaponInput) []BestMapWeapon {
	out := []BestMapWeapon{}
	for _, inp := range inputs {
		if !inp.hasWeapons || len(inp.weapons.ByWeapon) == 0 {
			continue
		}
		type cand struct {
			name string
			st   parser.WeaponDetailStat
			kd   float64
			elig bool
		}
		cands := []cand{}
		for name, st := range inp.weapons.ByWeapon {
			if st.Category == "utility_other" || st.Category == "" {
				continue
			}
			if st.Kills == 0 && st.Damage == 0 {
				continue
			}
			kd := float64(st.Kills)
			if st.Deaths > 0 {
				kd = float64(st.Kills) / float64(st.Deaths)
			}
			elig := st.Kills >= 3 || st.Damage >= 250
			cands = append(cands, cand{name: name, st: st, kd: kd, elig: elig})
		}
		if len(cands) == 0 {
			continue
		}
		sort.Slice(cands, func(i, j int) bool {
			if cands[i].elig != cands[j].elig {
				return cands[i].elig
			}
			iK3 := cands[i].st.Kills >= 3
			jK3 := cands[j].st.Kills >= 3
			if iK3 != jK3 {
				return iK3
			}
			if cands[i].kd != cands[j].kd {
				return cands[i].kd > cands[j].kd
			}
			if cands[i].st.Kills != cands[j].st.Kills {
				return cands[i].st.Kills > cands[j].st.Kills
			}
			if cands[i].st.Damage != cands[j].st.Damage {
				return cands[i].st.Damage > cands[j].st.Damage
			}
			return cands[i].name < cands[j].name
		})
		best := cands[0]
		hsPct := 0.0
		if best.st.Kills > 0 {
			hsPct = (float64(best.st.Headshots) / float64(best.st.Kills)) * 100.0
		}
		lowSample := !best.elig || best.st.Kills < 3
		note := ""
		if lowSample {
			note = "Amostra baixa (< 3 abates)"
		}
		out = append(out, BestMapWeapon{
			MapName:      inp.mapName,
			MatchesCount: inp.matchesCount,
			WeaponName:   best.name,
			Category:     weaponCategoryLabel(best.st.Category),
			Kills:        best.st.Kills,
			Deaths:       best.st.Deaths,
			KD:           best.kd,
			HeadshotPct:  hsPct,
			Damage:       best.st.Damage,
			LowSample:    lowSample,
			Note:         note,
		})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].MatchesCount != out[j].MatchesCount {
			return out[i].MatchesCount > out[j].MatchesCount
		}
		return out[i].MapName < out[j].MapName
	})
	return out
}

func buildWeaponUsageReport(side string, m parser.WeaponCategoryMap, hasField bool, activeMap string, mapInputs []mapWeaponInput) WeaponUsageReport {
	raw := []struct {
		key   string
		label string
		stat  parser.WeaponCategoryStat
	}{
		{key: "rifle", label: "Rifle", stat: m.Rifle},
		{key: "sniper", label: "AWP / Sniper", stat: m.Sniper},
		{key: "smg", label: "SMG", stat: m.SMG},
		{key: "pistol", label: "Pistol", stat: m.Pistol},
		{key: "shotgun", label: "Shotgun", stat: m.Shotgun},
		{key: "heavy", label: "Heavy", stat: m.Heavy},
		{key: "utility_other", label: "Utility / Outros", stat: m.UtilityOther},
	}

	totalKills := 0
	totalDamage := 0
	for _, r := range raw {
		totalKills += r.stat.Kills
		totalDamage += r.stat.Damage
	}

	rows := []WeaponClassRow{}
	for _, r := range raw {
		st := r.stat
		if st.Kills == 0 && st.Deaths == 0 && st.Damage == 0 && st.RoundsUsed == 0 && st.Shots == 0 {
			continue
		}
		kd := float64(st.Kills)
		if st.Deaths > 0 {
			kd = float64(st.Kills) / float64(st.Deaths)
		}
		hsPct := 0.0
		if st.Kills > 0 {
			hsPct = (float64(st.Headshots) / float64(st.Kills)) * 100.0
		}
		dmgShare := 0.0
		if totalDamage > 0 {
			dmgShare = (float64(st.Damage) / float64(totalDamage)) * 100.0
		}
		accPct := 0.0
		if st.Shots > 0 {
			accPct = (float64(st.Hits) / float64(st.Shots)) * 100.0
		}
		rows = append(rows, WeaponClassRow{
			Key:            r.key,
			Label:          r.label,
			Kills:          st.Kills,
			Deaths:         st.Deaths,
			KD:             kd,
			Headshots:      st.Headshots,
			HeadshotPct:    hsPct,
			Damage:         st.Damage,
			DamageSharePct: dmgShare,
			Hits:           st.Hits,
			Shots:          st.Shots,
			AccuracyPct:    accPct,
			OpeningKills:   st.OpeningKills,
			OpeningDeaths:  st.OpeningDeaths,
			OpeningDiff:    st.OpeningKills - st.OpeningDeaths,
			RoundsUsed:     st.RoundsUsed,
			Weapons:        buildWeaponDetailRows(m.ByWeapon, r.key),
		})
	}

	bestByMap := []BestMapWeapon{}
	if activeMap == "" {
		bestByMap = buildBestWeaponsByMap(mapInputs)
	}

	if !hasField || len(rows) == 0 {
		return WeaponUsageReport{
			Side:        side,
			HasData:     false,
			Insight:     "Sem dados por tipo de arma neste recorte. Reimporte a demo para coletar Rifle, AWP/Sniper, SMG e Pistol.",
			InsightTone: "neutral",
			Categories:  []WeaponClassRow{},
			BestByMap:   bestByMap,
		}
	}

	sort.Slice(rows, func(i, j int) bool {
		if rows[i].Damage != rows[j].Damage {
			return rows[i].Damage > rows[j].Damage
		}
		if rows[i].Kills != rows[j].Kills {
			return rows[i].Kills > rows[j].Kills
		}
		if rows[i].RoundsUsed != rows[j].RoundsUsed {
			return rows[i].RoundsUsed > rows[j].RoundsUsed
		}
		return rows[i].Key < rows[j].Key
	})

	top := rows[0]
	insight := fmt.Sprintf("Maior impacto com %s: %.0f%% do dano total (%d abate(s), K/D %.2f) no recorte %s.", top.Label, top.DamageSharePct, top.Kills, top.KD, sideFilterLabel(side))
	tone := "neutral"
	if top.Kills >= 5 && top.KD >= 1.25 {
		tone = "ok"
	} else if top.Deaths >= 5 && top.KD < 0.75 {
		tone = "attention"
		insight = fmt.Sprintf("Atenção com %s: K/D %.2f (%d/%d) no recorte %s — revise distância e utilitária antes de abrir.", top.Label, top.KD, top.Kills, top.Deaths, sideFilterLabel(side))
	}

	return WeaponUsageReport{
		Side:        side,
		HasData:     true,
		TotalKills:  totalKills,
		TotalDamage: totalDamage,
		TopCategory: top.Label,
		Insight:     insight,
		InsightTone: tone,
		Categories:  rows,
		BestByMap:   bestByMap,
	}
}

func themeOrder(theme string) int {
	switch theme {
	case "Mira & Movimentação":
		return 0
	case "Trocas & Abertura":
		return 1
	case "Utilitários & Economia":
		return 2
	default:
		return 3
	}
}

func buildTrainingVideos(ruleHits map[string]int) []TrainingVideo {
	out := make([]TrainingVideo, 0, len(curatedTrainingVideos))
	for _, v := range curatedTrainingVideos {
		item := v
		item.Matched = ruleHits[v.RuleID] > 0
		out = append(out, item)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Matched != out[j].Matched {
			return out[i].Matched
		}
		ti, tj := themeOrder(out[i].Theme), themeOrder(out[j].Theme)
		if ti != tj {
			return ti < tj
		}
		return out[i].ID < out[j].ID
	})
	return out
}

// GetCoachOverview lê o SQLite e monta o estado de treinador sem misturar múltiplos jogadores.
func GetCoachOverview(dbPath string, selectedSteamID string, mapName string, sideFilter string) (CoachOverview, error) {
	activeSide := normalizeSideFilter(sideFilter)
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return CoachOverview{}, err
	}
	defer db.Close()

	allRows, err := fetchRows(db, "", "")
	if err != nil {
		return CoachOverview{}, err
	}
	if len(allRows) == 0 {
		return CoachOverview{
			Players:           []PlayerIdentity{},
			AvailableMaps:     []string{},
			SelectedSide:      activeSide,
			PrimaryKpis:       []CoachKpi{},
			TrainingPlan:      []CoachCallout{},
			TrainingVideos:    buildTrainingVideos(nil),
			CombatHighlights:  []CoachCallout{},
			CombatBars:        []CoachBarItem{},
			EconomyHighlights: []CoachCallout{},
			EconomyBars:       []CoachBarItem{},
			UtilityBars:       []CoachBarItem{},
			MapTeamNotes:      []string{},
			MapSideBars:       []CoachBarItem{},
			MapComparisons:    []MapStatRow{},
			Matches:           []CoachMatchCard{},
			TickExplanation:   tickExplanationText,
		}, nil
	}

	players := buildPlayers(allRows)
	activeSID := strings.TrimSpace(selectedSteamID)
	validSID := false
	for _, p := range players {
		if p.SteamID == activeSID {
			validSID = true
			break
		}
	}
	if !validSID {
		if len(players) == 1 {
			activeSID = players[0].SteamID
		} else {
			return CoachOverview{
				Players:              players,
				AvailableMaps:        []string{},
				SelectedSide:         activeSide,
				NeedsPlayerSelection: true,
				HasMatches:           true,
				PrimaryKpis:          []CoachKpi{},
				TrainingPlan:         []CoachCallout{},
				TrainingVideos:       buildTrainingVideos(nil),
				CombatHighlights:     []CoachCallout{},
				CombatBars:           []CoachBarItem{},
				EconomyHighlights:    []CoachCallout{},
				EconomyBars:          []CoachBarItem{},
				UtilityBars:          []CoachBarItem{},
				MapTeamNotes:         []string{},
				MapSideBars:          []CoachBarItem{},
				MapComparisons:       []MapStatRow{},
				Matches:              []CoachMatchCard{},
				TickExplanation:      tickExplanationText,
			}, nil
		}
	}

	playerLabel := activeSID
	availableMaps := []string{}
	for _, p := range players {
		if p.SteamID == activeSID {
			playerLabel = p.DisplayName
			if p.Maps != nil {
				availableMaps = p.Maps
			}
			break
		}
	}

	activeMap := strings.TrimSpace(mapName)
	mapValid := false
	for _, m := range availableMaps {
		if m == activeMap {
			mapValid = true
			break
		}
	}
	if !mapValid {
		activeMap = ""
	}

	rows, err := fetchRows(db, activeSID, activeMap)
	if err != nil {
		return CoachOverview{}, err
	}

	var totalRounds, validRounds, wonRounds, lostRounds int
	var kills, deaths, assists, openK, openD int
	ruleHits := map[string]int{}
	ruleTarget := map[string]rawRow{}
	var adrSum, adrTakenSum, headRateSum, legsRateSum float64
	var adrCount, hitgroupCount, kitRounds, kitEligible, misalignedTotal, econEligible, zeroKitRounds int
	var utilDeaths, utilEligible, utilTotal, flashLost, smokeLost, molyLost, heLost int
	var ctPlayed, ctWon, tPlayed, tWon int
	var bodyAcc parser.BodyHitGroups
	var hasBodyData bool
	var flashAcc parser.FlashMetrics
	var hasFlashData bool
	var phaseAcc parser.PhaseKillsDeaths
	var hasPhaseData bool
	var weaponAcc parser.WeaponCategoryMap
	var hasWeaponData bool
	matches := []CoachMatchCard{}
	allMoments := []CombatMoment{}
	type mapAcc struct {
		matches    int
		won        int
		lost       int
		ctPlayed   int
		ctWon      int
		tPlayed    int
		tWon       int
		kills      int
		deaths     int
		adrSum     float64
		adrCount   int
		winRates   []float64
		issueHits  map[string]int
		zoneHits   map[string]int
		weapons    parser.WeaponCategoryMap
		hasWeapons bool
	}
	mapStats := map[string]*mapAcc{}

	for _, r := range rows {
		diag, bundle := decodePayload(r)
		ct, hasCT := diag.Aggregations.BySide["CT"]
		if hasCT {
			ctPlayed += ct.RoundsPlayed
			ctWon += ct.RoundsWon
		}
		tr, hasTR := diag.Aggregations.BySide["T"]
		if hasTR {
			tPlayed += tr.RoundsPlayed
			tWon += tr.RoundsWon
		}

		// Estatísticas respeitando o filtro de lado com fallback seguro caso by_side não exista.
		rowTotal := r.RoundsTotal
		rowValid := r.RoundsValid
		rowWon := r.RoundsWon
		rowLost := r.RoundsLost
		rowK := r.Kills
		rowD := r.Deaths
		rowA := r.Assists
		rowOpenK := 0
		rowOpenD := 0
		if hasCT {
			rowOpenK += ct.OpeningKills
			rowOpenD += ct.OpeningDeath
		}
		if hasTR {
			rowOpenK += tr.OpeningKills
			rowOpenD += tr.OpeningDeath
		}

		if activeSide == "ct" && hasCT && ct.RoundsPlayed > 0 {
			rowTotal = ct.RoundsPlayed
			rowValid = ct.RoundsPlayed
			rowWon = ct.RoundsWon
			rowLost = ct.RoundsPlayed - ct.RoundsWon
			rowK = ct.Kills
			rowD = ct.Deaths
			rowA = ct.Assists
			rowOpenK = ct.OpeningKills
			rowOpenD = ct.OpeningDeath
		} else if activeSide == "tr" && hasTR && tr.RoundsPlayed > 0 {
			rowTotal = tr.RoundsPlayed
			rowValid = tr.RoundsPlayed
			rowWon = tr.RoundsWon
			rowLost = tr.RoundsPlayed - tr.RoundsWon
			rowK = tr.Kills
			rowD = tr.Deaths
			rowA = tr.Assists
			rowOpenK = tr.OpeningKills
			rowOpenD = tr.OpeningDeath
		}

		totalRounds += rowTotal
		validRounds += rowValid
		wonRounds += rowWon
		lostRounds += rowLost
		kills += rowK
		deaths += rowD
		assists += rowA
		openK += rowOpenK
		openD += rowOpenD

		rules := parseRules(r.TriggeredRulesJSON)
		shortTags := make([]string, 0, len(rules))
		for _, rid := range rules {
			ruleHits[rid]++
			if _, exists := ruleTarget[rid]; !exists {
				ruleTarget[rid] = r
			}
			if rc, ok := ruleCopyMap[rid]; ok {
				shortTags = append(shortTags, rc.short)
			}
		}

		type groupKey struct {
			ruleID  string
			context string
		}
		type groupAcc struct {
			title      string
			cause      string
			nextAction string
			tone       string
			rounds     []int
			seenRound  map[int]struct{}
			count      int
		}
		groupedEv := map[groupKey]*groupAcc{}
		for _, p := range diag.Priorities {
			rc := ruleCopyMap[p.RuleID]
			tone := "attention"
			if p.Severity == "high" {
				tone = "priority"
			}
			for _, ev := range p.EvidenceSample {
				ctx := strings.TrimSpace(ev.Context)
				k := groupKey{ruleID: p.RuleID, context: ctx}
				g, exists := groupedEv[k]
				if !exists {
					g = &groupAcc{
						title:      firstNonEmpty(rc.title, p.Title),
						cause:      firstNonEmpty(rc.cause, p.Title),
						nextAction: firstNonEmpty(p.RecommendedFocus, rc.action),
						tone:       tone,
						seenRound:  map[int]struct{}{},
					}
					groupedEv[k] = g
				}
				g.count++
				if ev.Round > 0 {
					if _, ok := g.seenRound[ev.Round]; !ok {
						g.seenRound[ev.Round] = struct{}{}
						g.rounds = append(g.rounds, ev.Round)
					}
				}
			}
		}
		denomRounds := rowValid
		if denomRounds <= 0 {
			denomRounds = 1
		}
		for k, g := range groupedEv {
			sort.Ints(g.rounds)
			roundTags := make([]string, 0, len(g.rounds))
			for _, rn := range g.rounds {
				roundTags = append(roundTags, fmt.Sprintf("R%d", rn))
			}
			situation := g.title
			if k.context != "" {
				situation = k.context + " · " + g.title
			}
			rate := float64(g.count) / float64(denomRounds)
			freqLabel := fmt.Sprintf("%dx na partida · %.2f/round", g.count, rate)
			roundsSummary := "Rounds variados"
			if len(roundTags) > 0 {
				roundsSummary = strings.Join(roundTags, ", ")
			}
			allMoments = append(allMoments, CombatMoment{
				MapName:        r.Map,
				Situation:      situation,
				FrequencyLabel: freqLabel,
				Occurrences:    g.count,
				PerRoundRate:   rate,
				RoundsSummary:  roundsSummary,
				RuleTitle:      g.title,
				Cause:          g.cause,
				NextAction:     g.nextAction,
				Tone:           g.tone,
				DemoSHA256:     r.DemoSHA256,
				SteamID:        r.FocusSteamID,
				Ruleset:        r.RulesetVersion,
			})
		}

		// Acumula comparativo por mapa entre múltiplas partidas.
		ma, ok := mapStats[r.Map]
		if !ok {
			ma = &mapAcc{
				issueHits: map[string]int{},
				zoneHits:  map[string]int{},
			}
			mapStats[r.Map] = ma
		}
		ma.matches++
		ma.won += rowWon
		ma.lost += rowLost
		ma.kills += rowK
		ma.deaths += rowD
		if hasCT {
			ma.ctPlayed += ct.RoundsPlayed
			ma.ctWon += ct.RoundsWon
		}
		if hasTR {
			ma.tPlayed += tr.RoundsPlayed
			ma.tWon += tr.RoundsWon
		}
		if rowWon+rowLost > 0 {
			ma.winRates = append(ma.winRates, float64(rowWon)/float64(rowWon+rowLost))
		}
		for _, rid := range rules {
			if rc, exists := ruleCopyMap[rid]; exists {
				ma.issueHits[rc.short]++
			}
		}
		if bundle != nil {
			if bundle.CombatSignals != nil {
				ma.adrSum += bundle.CombatSignals.Adr.Adr
				ma.adrCount++
			}
			if bundle.Insights != nil {
				for _, h := range bundle.Insights.ZoneHotspots {
					name := strings.TrimSpace(h.Name)
					if name == "" {
						continue
					}
					if h.Kind == "site" {
						ma.zoneHits["Site "+name] += h.SitePlants
					} else {
						ma.zoneHits[name] += h.Deaths
					}
				}
			}
		}

		if bundle != nil {
			if bundle.CombatSignals != nil {
				adrSum += bundle.CombatSignals.Adr.Adr
				adrTakenSum += bundle.CombatSignals.Adr.Taken
				adrCount++
				hg := bundle.CombatSignals.Hitgroup
				if hg.Status != "insufficient_data" && (hg.HeadRate > 0 || hg.LegsRate > 0) {
					headRateSum += hg.HeadRate
					legsRateSum += hg.LegsRate
					hitgroupCount++
				}
				if bhg := bundle.CombatSignals.BodyHitGroups; bhg != nil {
					hasBodyData = true
					sel := selectSideBodyHitGroups(bhg, activeSide)
					addBodyHitGroups(&bodyAcc, sel)
				}
				if rp := bundle.CombatSignals.RoundPhases; rp != nil {
					hasPhaseData = true
					sel := selectSideRoundPhases(rp, activeSide)
					addRoundPhases(&phaseAcc, sel)
				}
				if ws := bundle.CombatSignals.WeaponStats; ws != nil {
					hasWeaponData = true
					sel := selectSideWeaponStats(ws, activeSide)
					addWeaponCategoryMap(&weaponAcc, sel)
					ma.hasWeapons = true
					addWeaponCategoryMap(&ma.weapons, sel)
				}
			}
			if bundle.EconomySignals != nil {
				kitRounds += bundle.EconomySignals.Kit.KitRounds
				kitEligible += bundle.EconomySignals.Kit.Eligible
				zeroKitRounds += bundle.EconomySignals.Kit.ZeroTeamKit
				misalignedTotal += bundle.EconomySignals.Individual.Misaligned
				econEligible += bundle.EconomySignals.Individual.Eligible
			}
			if bundle.DemoSignals != nil {
				u := bundle.DemoSignals.UtilityLost
				utilDeaths += u.WithUtility
				utilEligible += u.Eligible
				utilTotal += u.TotalLost
				flashLost += u.ByType.Flash
				smokeLost += u.ByType.Smoke
				molyLost += u.ByType.Molotov
				heLost += u.ByType.HE
				if fi := bundle.DemoSignals.FlashImpact; fi != nil {
					hasFlashData = true
					sel := selectSideFlashMetrics(fi, activeSide)
					flashAcc.EnemiesFlashed += sel.EnemiesFlashed
					flashAcc.TeamFlashed += sel.TeamFlashed
					flashAcc.FlashAssists += sel.FlashAssists
				}
			}
		}

		kdVal := float64(rowK)
		if rowD > 0 {
			kdVal = float64(rowK) / float64(rowD)
		}
		pLabel := playerLabel
		if r.PlayerName.Valid && strings.TrimSpace(r.PlayerName.String) != "" {
			pLabel = r.PlayerName.String
		}
		roundsLabel := fmt.Sprintf("%d/%d rounds válidos", rowValid, rowTotal)
		if activeSide != "all" {
			roundsLabel = fmt.Sprintf("%d rounds (%s)", rowValid, sideFilterLabel(activeSide))
		}
		matches = append(matches, CoachMatchCard{
			DemoSHA256:      r.DemoSHA256,
			FocusSteamID:    r.FocusSteamID,
			RulesetVersion:  r.RulesetVersion,
			MapName:         r.Map,
			PlayerLabel:     pLabel,
			ScoreLabel:      fmt.Sprintf("%d–%d", rowWon, rowLost),
			KDALabel:        fmt.Sprintf("%d/%d/%d", rowK, rowD, rowA),
			KDValue:         fmt.Sprintf("%.2f", kdVal),
			RoundsLabel:     roundsLabel,
			FocusTags:       shortTags,
			HasFullAnalysis: r.HasAuxiliarySignals == 1,
		})
	}

	// Plano de treino ordenado por recorrência
	ruleIDs := make([]string, 0, len(ruleHits))
	for rid := range ruleHits {
		ruleIDs = append(ruleIDs, rid)
	}
	sort.Slice(ruleIDs, func(i, j int) bool {
		if ruleHits[ruleIDs[i]] != ruleHits[ruleIDs[j]] {
			return ruleHits[ruleIDs[i]] > ruleHits[ruleIDs[j]]
		}
		return ruleIDs[i] < ruleIDs[j]
	})

	trainingPlan := make([]CoachCallout, 0, len(ruleIDs))
	for _, rid := range ruleIDs {
		rc, ok := ruleCopyMap[rid]
		if !ok {
			continue
		}
		cnt := ruleHits[rid]
		tone := "attention"
		badge := fmt.Sprintf("%d/%d partida(s)", cnt, len(rows))
		if cnt >= 2 {
			tone = "priority"
			badge = fmt.Sprintf("Prioridade · %d/%d jogos", cnt, len(rows))
		}
		target := ruleTarget[rid]
		trainingPlan = append(trainingPlan, CoachCallout{
			Title:         rc.title,
			Tone:          tone,
			Badge:         badge,
			Cause:         rc.cause,
			Impact:        rc.impact,
			NextAction:    rc.action,
			RuleID:        rid,
			TargetDemoSHA: target.DemoSHA256,
			TargetSteamID: target.FocusSteamID,
			TargetRuleset: target.RulesetVersion,
		})
	}

	var headline *CoachCallout
	if len(trainingPlan) > 0 {
		top := trainingPlan[0]
		headline = &top
	} else {
		okCallout := CoachCallout{
			Title:      "Fundamentos estáveis neste recorte",
			Tone:       "ok",
			Badge:      "Bom ritmo",
			Cause:      "Nenhum hábito negativo se destacou acima do limite conservador.",
			Impact:     "Sem perda recorrente clara nos fundamentos analisados.",
			NextAction: "Continue mantendo o ritmo e abra uma partida se quiser revisar detalhes.",
		}
		headline = &okCallout
	}

	openDiff := openK - openD
	openTone := "ok"
	if openDiff < 0 {
		openTone = "attention"
	}
	adrStr := "—"
	adrTakenStr := "—"
	adrHint := "Sem dados de combate nas demos"
	adrTone := "neutral"
	combatBars := []CoachBarItem{}
	if adrCount > 0 {
		avgAdr := adrSum / float64(adrCount)
		avgTaken := adrTakenSum / float64(adrCount)
		diff := avgAdr - avgTaken
		adrStr = fmt.Sprintf("%.0f", avgAdr)
		adrTakenStr = fmt.Sprintf("%.0f", avgTaken)
		adrHint = fmt.Sprintf("%+.0f de saldo/round", diff)
		if diff >= 0 {
			adrTone = "ok"
		} else {
			adrTone = "attention"
		}
		combatBars = append(combatBars,
			CoachBarItem{Label: "Dano causado", Ratio: clamp01(avgAdr / 120), Display: fmt.Sprintf("%.0f/round", avgAdr), Tone: "ok"},
			CoachBarItem{Label: "Dano sofrido", Ratio: clamp01(avgTaken / 120), Display: fmt.Sprintf("%.0f/round", avgTaken), Tone: "attention"},
		)
	}
	hsStr := "—"
	hsHint := "Ingira demo completa para HS%"
	if hitgroupCount > 0 {
		avgHead := headRateSum / float64(hitgroupCount)
		avgLegs := legsRateSum / float64(hitgroupCount)
		hsStr = pct(avgHead)
		hsHint = fmt.Sprintf("Acertos na cabeça · pernas %s", pct(avgLegs))
		combatBars = append(combatBars,
			CoachBarItem{Label: "Acertos na cabeça (HS%)", Ratio: clamp01(avgHead), Display: hsStr, Tone: "ok"},
			CoachBarItem{Label: "Acertos nas pernas", Ratio: clamp01(avgLegs), Display: pct(avgLegs), Tone: "neutral"},
		)
	}

	kitStr := "—"
	kitHint := "Ingira a demo completa para ver kit CT"
	kitTone := "neutral"
	economyBars := []CoachBarItem{}
	economyHighlights := []CoachCallout{}
	if kitEligible > 0 {
		rate := float64(kitRounds) / float64(kitEligible)
		kitStr = pct(rate)
		kitHint = fmt.Sprintf("%d/%d rounds CT · %d sem kit no time", kitRounds, kitEligible, zeroKitRounds)
		if rate < 0.5 || zeroKitRounds > 0 {
			kitTone = "attention"
			economyHighlights = append(economyHighlights, CoachCallout{
				Title:      "Kit de desarme (CT) faltando na defesa",
				Tone:       "attention",
				Badge:      "Kit CT",
				Cause:      fmt.Sprintf("Posse em %s dos rounds comprados de CT.", pct(rate)),
				Impact:     fmt.Sprintf("%d round(s) com o time inteiro sem kit para desarmar.", zeroKitRounds),
				NextAction: "Priorize 1–2 kits divididos entre os jogadores que seguram os bombsites antes de comprar outra granada.",
			})
		} else {
			kitTone = "ok"
		}
		economyBars = append(economyBars, CoachBarItem{
			Label: "Posse de kit CT", Ratio: clamp01(rate), Display: kitStr, Tone: kitTone,
		})
	}
	if econEligible > 0 {
		alignRate := 1.0 - float64(misalignedTotal)/float64(econEligible)
		economyBars = append(economyBars, CoachBarItem{
			Label: "Alinhamento de compras", Ratio: clamp01(alignRate), Display: pct(alignRate), Tone: "ok",
		})
	}

	utilityBars := []CoachBarItem{}
	if utilEligible > 0 && utilTotal > 0 {
		denom := float64(utilTotal)
		utilityBars = []CoachBarItem{
			{Label: "Flashes", Ratio: float64(flashLost) / denom, Display: fmt.Sprintf("%d não usada(s)", flashLost), Tone: "neutral"},
			{Label: "Smokes", Ratio: float64(smokeLost) / denom, Display: fmt.Sprintf("%d não usada(s)", smokeLost), Tone: "neutral"},
			{Label: "Molotovs", Ratio: float64(molyLost) / denom, Display: fmt.Sprintf("%d não usada(s)", molyLost), Tone: "neutral"},
			{Label: "HEs", Ratio: float64(heLost) / denom, Display: fmt.Sprintf("%d não usada(s)", heLost), Tone: "neutral"},
		}
		if float64(utilDeaths)/float64(utilEligible) >= 0.45 {
			economyHighlights = append(economyHighlights, CoachCallout{
				Title:      "Granadas ficando guardadas ao cair",
				Tone:       "attention",
				Badge:      "Utilitárias",
				Cause:      fmt.Sprintf("Você caiu com granada sem usar em %d de %d mortes.", utilDeaths, utilEligible),
				Impact:     "Menos espaço ganho e menos suporte antes da troca decisiva.",
				NextAction: "Defina um momento fixo no início do round para usar uma flash ou smoke útil antes do duelo.",
			})
		}
	}

	mapSideBars := []CoachBarItem{}
	if ctPlayed > 0 || tPlayed > 0 {
		ctWR := 0.0
		if ctPlayed > 0 {
			ctWR = float64(ctWon) / float64(ctPlayed)
		}
		tWR := 0.0
		if tPlayed > 0 {
			tWR = float64(tWon) / float64(tPlayed)
		}
		mapSideBars = []CoachBarItem{
			{Label: "Defesa (CT)", Ratio: ctWR, Display: pct(ctWR), Tone: "neutral"},
			{Label: "Ataque (T)", Ratio: tWR, Display: pct(tWR), Tone: "neutral"},
		}
	}

	wr := 0.0
	if wonRounds+lostRounds > 0 {
		wr = float64(wonRounds) / float64(wonRounds+lostRounds)
	}
	kd := float64(kills)
	if deaths > 0 {
		kd = float64(kills) / float64(deaths)
	}

	var ctWR, tWR float64
	if ctPlayed > 0 {
		ctWR = float64(ctWon) / float64(ctPlayed)
	}
	if tPlayed > 0 {
		tWR = float64(tWon) / float64(tPlayed)
	}
	dominantSide := "—"
	dominantSideHint := "Sem rounds por lado"
	if ctPlayed > 0 || tPlayed > 0 {
		switch {
		case ctWR-tWR >= 0.05:
			dominantSide = "CT"
		case tWR-ctWR >= 0.05:
			dominantSide = "TR"
		default:
			dominantSide = "Equilibrado"
		}
		dominantSideHint = fmt.Sprintf("CT %s vs TR %s", pct(ctWR), pct(tWR))
	}

	openingHint := fmt.Sprintf("%dV / %dD", openK, openD)
	if tradeAlerts := ruleHits["RULE-TRD-001"]; tradeAlerts > 0 {
		openingHint += fmt.Sprintf(" · %d alerta(s) de troca", tradeAlerts)
	}

	econRateStr := "—"
	econHintStr := "Ingira demo completa para economia"
	if econEligible > 0 {
		aligned := econEligible - misalignedTotal
		econRateStr = pct(float64(aligned) / float64(econEligible))
		econHintStr = fmt.Sprintf("%d/%d rounds alinhados", aligned, econEligible)
	}

	hudSummary := &HudSummary{
		DominantSide:     dominantSide,
		DominantSideHint: dominantSideHint,
		CTWinRate:        ctWR,
		TWinRate:         tWR,
		CTRoundsLabel:    fmt.Sprintf("%d/%d", ctWon, ctPlayed),
		TRoundsLabel:     fmt.Sprintf("%d/%d", tWon, tPlayed),
		KDValue:          fmt.Sprintf("%.2f", kd),
		KDALabel:         fmt.Sprintf("%d/%d/%d", kills, deaths, assists),
		ADRValue:         adrStr,
		ADRHint:          adrHint,
		OpeningDiff:      fmt.Sprintf("%+d", openDiff),
		OpeningHint:      openingHint,
		EconomyRate:      econRateStr,
		EconomyHint:      econHintStr,
		KitCTRate:        kitStr,
		KitCTHint:        kitHint,
		KitCTTone:        kitTone,
	}

	combatHighlights := make([]CoachCallout, 0, 3)
	for _, c := range trainingPlan {
		if c.RuleID == "RULE-MOV-001" || c.RuleID == "RULE-OPN-001" || c.RuleID == "RULE-TRD-001" {
			combatHighlights = append(combatHighlights, c)
		}
	}

	sort.Slice(allMoments, func(i, j int) bool {
		if allMoments[i].Occurrences != allMoments[j].Occurrences {
			return allMoments[i].Occurrences > allMoments[j].Occurrences
		}
		if allMoments[i].PerRoundRate != allMoments[j].PerRoundRate {
			return allMoments[i].PerRoundRate > allMoments[j].PerRoundRate
		}
		if allMoments[i].MapName != allMoments[j].MapName {
			return allMoments[i].MapName < allMoments[j].MapName
		}
		return allMoments[i].Situation < allMoments[j].Situation
	})
	combatMoments := make([]CombatMoment, 0, 12)
	for _, m := range allMoments {
		if len(combatMoments) >= 12 {
			break
		}
		combatMoments = append(combatMoments, m)
	}

	mapNames := make([]string, 0, len(mapStats))
	for name := range mapStats {
		mapNames = append(mapNames, name)
	}
	sort.Slice(mapNames, func(i, j int) bool {
		if mapStats[mapNames[i]].matches != mapStats[mapNames[j]].matches {
			return mapStats[mapNames[i]].matches > mapStats[mapNames[j]].matches
		}
		return mapNames[i] < mapNames[j]
	})
	mapComparisons := make([]MapStatRow, 0, len(mapNames))
	for _, mName := range mapNames {
		ma := mapStats[mName]
		mWR := 0.0
		if ma.won+ma.lost > 0 {
			mWR = float64(ma.won) / float64(ma.won+ma.lost)
		}
		mCTWR := 0.0
		if ma.ctPlayed > 0 {
			mCTWR = float64(ma.ctWon) / float64(ma.ctPlayed)
		}
		mTWR := 0.0
		if ma.tPlayed > 0 {
			mTWR = float64(ma.tWon) / float64(ma.tPlayed)
		}
		mKD := float64(ma.kills)
		if ma.deaths > 0 {
			mKD = float64(ma.kills) / float64(ma.deaths)
		}
		mADR := "—"
		if ma.adrCount > 0 {
			mADR = fmt.Sprintf("%.0f", ma.adrSum/float64(ma.adrCount))
		}
		trendLabel := "Base inicial"
		trendTone := "neutral"
		if len(ma.winRates) >= 2 {
			mid := len(ma.winRates) / 2
			var first, second float64
			for i := 0; i < mid; i++ {
				first += ma.winRates[i]
			}
			first /= float64(mid)
			for i := mid; i < len(ma.winRates); i++ {
				second += ma.winRates[i]
			}
			second /= float64(len(ma.winRates) - mid)
			switch {
			case second-first >= 0.08:
				trendLabel = "Em alta"
				trendTone = "ok"
			case first-second >= 0.08:
				trendLabel = "Em queda"
				trendTone = "attention"
			default:
				trendLabel = "Estável"
				trendTone = "neutral"
			}
		}
		topIssues := topMapKeys(ma.issueHits, 3)
		hotZones := topMapKeys(ma.zoneHits, 3)
		mapComparisons = append(mapComparisons, MapStatRow{
			MapName:      mName,
			MatchesCount: ma.matches,
			WinRate:      mWR,
			WinRateLabel: pct(mWR),
			CTWinRate:    mCTWR,
			TWinRate:     mTWR,
			CTLabel:      pct(mCTWR),
			TLabel:       pct(mTWR),
			KDValue:      fmt.Sprintf("%.2f", mKD),
			ADRValue:     mADR,
			TrendLabel:   trendLabel,
			TrendTone:    trendTone,
			TopIssues:    topIssues,
			HotZones:     hotZones,
		})
	}

	tradeLabel := "Sem alertas"
	tradeTone := "ok"
	if trHits := ruleHits["RULE-TRD-001"]; trHits > 0 {
		tradeLabel = fmt.Sprintf("%d partida(s) c/ alerta", trHits)
		if trHits >= 2 {
			tradeTone = "priority"
		} else {
			tradeTone = "attention"
		}
	}

	combatSummary := &CombatSummary{
		SideLabel:    sideFilterLabel(activeSide),
		KDValue:      fmt.Sprintf("%.2f", kd),
		KDALabel:     fmt.Sprintf("%d/%d/%d", kills, deaths, assists),
		ADRValue:     adrStr,
		ADRTaken:     adrTakenStr,
		ADRHint:      adrHint,
		HSValue:      hsStr,
		HSHint:       hsHint,
		OpeningLabel: fmt.Sprintf("%d FK / %d FD (%+d)", openK, openD, openDiff),
		OpeningTone:  openTone,
		TradeLabel:   tradeLabel,
		TradeTone:    tradeTone,
		Moments:      combatMoments,
	}

	roleInput := RoleAffinityInput{
		Side:          activeSide,
		Rounds:        validRounds,
		Kills:         kills,
		Deaths:        deaths,
		Assists:       assists,
		OpeningKills:  openK,
		OpeningDeaths: openD,
	}
	if adrCount > 0 {
		roleInput.AvgADR = adrSum / float64(adrCount)
		roleInput.HasADR = true
	}
	if hitgroupCount > 0 {
		roleInput.HeadRate = headRateSum / float64(hitgroupCount)
		roleInput.HasHeadRate = true
	}
	if kitEligible > 0 && activeSide != "tr" {
		roleInput.KitRate = float64(kitRounds) / float64(kitEligible)
		roleInput.HasKitRate = true
	}
	if econEligible > 0 {
		roleInput.EconAlignRate = 1.0 - float64(misalignedTotal)/float64(econEligible)
		roleInput.HasEconRate = true
	}
	if utilEligible > 0 {
		roleInput.UtilUseRate = 1.0 - float64(utilDeaths)/float64(utilEligible)
		roleInput.HasUtilRate = true
	}
	if hasFlashData {
		roleInput.EnemiesFlashed = flashAcc.EnemiesFlashed
		roleInput.FlashAssists = flashAcc.FlashAssists
		roleInput.HasFlashStats = true
	}
	mapWeaponInputs := make([]mapWeaponInput, 0, len(mapStats))
	for mName, ma := range mapStats {
		mapWeaponInputs = append(mapWeaponInputs, mapWeaponInput{
			mapName:      mName,
			matchesCount: ma.matches,
			weapons:      ma.weapons,
			hasWeapons:   ma.hasWeapons,
		})
	}
	hitgroupStats := buildHitGroupStats(activeSide, bodyAcc, hasBodyData)
	flashSummary := buildFlashSummary(activeSide, flashAcc, hasFlashData, utilDeaths, utilTotal)
	roundPhases := buildRoundPhaseSummary(activeSide, phaseAcc, hasPhaseData)
	weaponStats := buildWeaponUsageReport(activeSide, weaponAcc, hasWeaponData, activeMap, mapWeaponInputs)

	roleProfile := ComputeRoleAffinity(roleInput)
	isIGL := readIsIGL(db, activeSID)

	return CoachOverview{
		Players:             players,
		AvailableMaps:       availableMaps,
		SelectedSteamID:     activeSID,
		SelectedPlayerLabel: playerLabel,
		SelectedMap:         activeMap,
		SelectedSide:        activeSide,
		HasMatches:          true,
		RoleProfile:         &roleProfile,
		IsIGL:               isIGL,
		Headline:            headline,
		HudSummary:          hudSummary,
		CombatSummary:       combatSummary,
		HitgroupStats:       &hitgroupStats,
		FlashSummary:        &flashSummary,
		RoundPhases:         &roundPhases,
		WeaponStats:         &weaponStats,
		PrimaryKpis: []CoachKpi{
			{Label: "Impacto nas aberturas", Value: fmt.Sprintf("%+d", openDiff), Hint: fmt.Sprintf("%d venc. / %d perd.", openK, openD), Tone: openTone, Badge: "Duelos iniciais"},
			{Label: "Dano por round", Value: adrStr, Hint: adrHint, Tone: adrTone, Badge: "Combate"},
			{Label: "Kit CT e compras", Value: kitStr, Hint: kitHint, Tone: kitTone, Badge: "Economia"},
			{Label: "Partidas analisadas", Value: fmt.Sprintf("%d", len(rows)), Hint: fmt.Sprintf("%d/%d rounds válidos", validRounds, totalRounds), Tone: "neutral", Badge: "Base"},
		},
		TeamContext: &TeamContext{
			Score:   fmt.Sprintf("%d rounds vencidos e %d perdidos (%s)", wonRounds, lostRounds, pct(wr)),
			Matches: fmt.Sprintf("%d partida(s) selecionada(s)", len(rows)),
			KDA:     fmt.Sprintf("%d abates / %d mortes / %d assist. (K/D %.2f)", kills, deaths, assists, kd),
			Note:    "Resultado do time serve como contexto — sua evolução real aparece nos hábitos individuais acima.",
		},
		TrainingPlan:      trainingPlan,
		TrainingVideos:    buildTrainingVideos(ruleHits),
		CombatHighlights:  combatHighlights,
		CombatBars:        combatBars,
		EconomyHighlights: economyHighlights,
		EconomyBars:       economyBars,
		UtilityBars:       utilityBars,
		MapTeamNotes:      []string{},
		MapSideBars:       mapSideBars,
		MapComparisons:    mapComparisons,
		Matches:           matches,
		TickExplanation:   tickExplanationText,
		TechnicalAudit: TechnicalAudit{
			FocusSteamID: activeSID,
		},
	}, nil
}

// GetMatchDetail retorna a visão detalhada de 1 partida com auditoria técnica isolada.
func GetMatchDetail(dbPath string, demoSHA256 string, focusSteamID string, rulesetVersion string, sideFilter string) (CoachMatchDetail, error) {
	activeSide := normalizeSideFilter(sideFilter)
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return CoachMatchDetail{}, err
	}
	defer db.Close()

	rows, err := fetchRows(db, focusSteamID, "")
	if err != nil {
		return CoachMatchDetail{}, err
	}
	var target *rawRow
	for i := range rows {
		r := &rows[i]
		if r.DemoSHA256 == demoSHA256 && (rulesetVersion == "" || r.RulesetVersion == rulesetVersion) {
			target = r
			break
		}
	}
	if target == nil {
		return CoachMatchDetail{}, errors.New("partida não encontrada no banco local")
	}

	diag, bundle := decodePayload(*target)
	pLabel := target.FocusSteamID
	if target.PlayerName.Valid && strings.TrimSpace(target.PlayerName.String) != "" {
		pLabel = strings.TrimSpace(target.PlayerName.String)
	}

	focusItems := make([]CoachCallout, 0, len(diag.Priorities))
	rawMoments := []string{}
	for _, p := range diag.Priorities {
		rc := ruleCopyMap[p.RuleID]
		ctxCounts := map[string]int{}
		ctxRounds := map[string][]int{}
		ctxSeen := map[string]map[int]struct{}{}
		for _, ev := range p.EvidenceSample {
			// Preserva referência técnica bruta apenas dentro do drawer recolhido.
			raw := parser.FormatMoment(ev.Round, ev.Tick)
			if strings.TrimSpace(ev.Context) != "" {
				raw += " · " + strings.TrimSpace(ev.Context)
			}
			rawMoments = append(rawMoments, raw)

			label := strings.TrimSpace(ev.Context)
			if label == "" {
				label = "Situação geral"
			}
			ctxCounts[label]++
			if _, ok := ctxSeen[label]; !ok {
				ctxSeen[label] = map[int]struct{}{}
			}
			if ev.Round > 0 {
				if _, exists := ctxSeen[label][ev.Round]; !exists {
					ctxSeen[label][ev.Round] = struct{}{}
					ctxRounds[label] = append(ctxRounds[label], ev.Round)
				}
			}
		}
		labels := make([]string, 0, len(ctxCounts))
		for lbl := range ctxCounts {
			labels = append(labels, lbl)
		}
		sort.Slice(labels, func(i, j int) bool {
			if ctxCounts[labels[i]] != ctxCounts[labels[j]] {
				return ctxCounts[labels[i]] > ctxCounts[labels[j]]
			}
			return labels[i] < labels[j]
		})
		moments := make([]string, 0, len(labels))
		for _, lbl := range labels {
			rounds := ctxRounds[lbl]
			sort.Ints(rounds)
			rTags := make([]string, 0, len(rounds))
			for _, rn := range rounds {
				rTags = append(rTags, fmt.Sprintf("R%d", rn))
			}
			chip := fmt.Sprintf("%s · %dx", lbl, ctxCounts[lbl])
			if len(rTags) > 0 {
				chip += fmt.Sprintf(" (%s)", strings.Join(rTags, ", "))
			}
			moments = append(moments, chip)
		}
		tone := "attention"
		if p.Severity == "high" {
			tone = "priority"
		}
		focusItems = append(focusItems, CoachCallout{
			Title:           firstNonEmpty(rc.title, p.Title),
			Tone:            tone,
			Badge:           fmt.Sprintf("Prioridade #%d", p.Rank),
			Cause:           firstNonEmpty(rc.cause, p.Title),
			Impact:          firstNonEmpty(rc.impact, "Aumenta a chance de perder o round."),
			NextAction:      firstNonEmpty(p.RecommendedFocus, rc.action),
			EvidenceMoments: moments,
			RuleID:          p.RuleID,
		})
	}

	recs := []RecommendationItem{}
	if bundle != nil && bundle.Recommendations != nil {
		for _, g := range bundle.Recommendations.Groups {
			short := ruleCopyMap[g.RuleID].short
			if short == "" {
				short = "Treino"
			}
			for _, it := range g.Items {
				recs = append(recs, RecommendationItem{
					RuleShort:      short,
					Title:          it.Title,
					Source:         it.Source,
					URL:            firstNonEmpty(it.TimestampedURL, it.URL),
					PracticalFocus: it.PracticalFocus,
					WhenToApply:    it.WhenToApply,
				})
			}
		}
	}

	combatNotes := []string{}
	economyNotes := []string{}
	mapNotes := []string{}
	if bundle != nil {
		if bundle.CombatSignals != nil {
			combatNotes = append(combatNotes,
				fmt.Sprintf("Dano médio por round: %.0f causado vs %.0f sofrido.", bundle.CombatSignals.Adr.Adr, bundle.CombatSignals.Adr.Taken),
				fmt.Sprintf("Mira na cabeça em %s dos acertos diretos.", pct(bundle.CombatSignals.Hitgroup.HeadRate)),
			)
		}
		if bundle.EconomySignals != nil {
			economyNotes = append(economyNotes,
				fmt.Sprintf("Kit de desarme (CT): %d de %d rounds comprados.", bundle.EconomySignals.Kit.KitRounds, bundle.EconomySignals.Kit.Eligible),
				fmt.Sprintf("Compras desalinhadas com o time: %d round(s).", bundle.EconomySignals.Individual.Misaligned),
			)
		}
		if bundle.DemoSignals != nil && bundle.DemoSignals.UtilityLost.Eligible > 0 {
			u := bundle.DemoSignals.UtilityLost
			economyNotes = append(economyNotes, fmt.Sprintf("Granadas guardadas ao cair em %d de %d mortes.", u.WithUtility, u.Eligible))
		}
		if bundle.Insights != nil {
			for _, h := range bundle.Insights.ZoneHotspots {
				if h.Kind == "site" {
					mapNotes = append(mapNotes, fmt.Sprintf("Contexto coletivo no Site %s: %d plant(s).", h.Name, h.SitePlants))
				} else {
					mapNotes = append(mapNotes, fmt.Sprintf("Zona %s: %d morte(s) sua(s), %d sem troca.", h.Name, h.Deaths, h.UntradedDeath))
				}
			}
		}
	}

	headline := "Boa partida sem alertas críticos confirmados"
	if len(focusItems) > 0 {
		headline = focusItems[0].Title
	}
	sideBars := []CoachBarItem{}
	ct := diag.Aggregations.BySide["CT"]
	tr := diag.Aggregations.BySide["T"]
	if ct.RoundsPlayed > 0 || tr.RoundsPlayed > 0 {
		ctWR := 0.0
		if ct.RoundsPlayed > 0 {
			ctWR = float64(ct.RoundsWon) / float64(ct.RoundsPlayed)
		}
		tWR := 0.0
		if tr.RoundsPlayed > 0 {
			tWR = float64(tr.RoundsWon) / float64(tr.RoundsPlayed)
		}
		sideBars = []CoachBarItem{
			{Label: "Defesa (CT)", Ratio: ctWR, Display: fmt.Sprintf("%dV–%dD (%s)", ct.RoundsWon, ct.RoundsPlayed-ct.RoundsWon, pct(ctWR)), Tone: "neutral"},
			{Label: "Ataque (T)", Ratio: tWR, Display: fmt.Sprintf("%dV–%dD (%s)", tr.RoundsWon, tr.RoundsPlayed-tr.RoundsWon, pct(tWR)), Tone: "neutral"},
		}
	}

	scoreContext := fmt.Sprintf("Contexto de equipe: %d–%d", target.RoundsWon, target.RoundsLost)
	kdaLabel := fmt.Sprintf("%d abates / %d mortes / %d assistências", target.Kills, target.Deaths, target.Assists)
	if activeSide == "ct" && ct.RoundsPlayed > 0 {
		scoreContext = fmt.Sprintf("Lado CT: %dV–%dD", ct.RoundsWon, ct.RoundsPlayed-ct.RoundsWon)
		kdaLabel = fmt.Sprintf("%d abates / %d mortes / %d assistências (CT)", ct.Kills, ct.Deaths, ct.Assists)
	} else if activeSide == "tr" && tr.RoundsPlayed > 0 {
		scoreContext = fmt.Sprintf("Lado TR: %dV–%dD", tr.RoundsWon, tr.RoundsPlayed-tr.RoundsWon)
		kdaLabel = fmt.Sprintf("%d abates / %d mortes / %d assistências (TR)", tr.Kills, tr.Deaths, tr.Assists)
	}

	return CoachMatchDetail{
		MapName:         target.Map,
		PlayerLabel:     pLabel,
		SelectedSide:    activeSide,
		ScoreContext:    scoreContext,
		KDALabel:        kdaLabel,
		Headline:        headline,
		FocusItems:      focusItems,
		Recommendations: recs,
		SideBars:        sideBars,
		CombatNotes:     combatNotes,
		EconomyNotes:    economyNotes,
		MapNotes:        mapNotes,
		TickExplanation: tickExplanationText,
		TechnicalAudit: TechnicalAudit{
			FocusSteamID:   target.FocusSteamID,
			DemoSHA256:     target.DemoSHA256,
			RulesetVersion: target.RulesetVersion,
			PayloadKind:    target.PayloadKind,
			RawMoments:     rawMoments,
			RawJSON:        target.PayloadJSON,
		},
	}, nil
}

func topMapKeys(counts map[string]int, limit int) []string {
	keys := make([]string, 0, len(counts))
	for k := range counts {
		keys = append(keys, k)
	}
	sort.Slice(keys, func(i, j int) bool {
		if counts[keys[i]] != counts[keys[j]] {
			return counts[keys[i]] > counts[keys[j]]
		}
		return keys[i] < keys[j]
	})
	if len(keys) > limit {
		keys = keys[:limit]
	}
	return keys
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
