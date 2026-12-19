package store

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"strings"

	"cs2evolution/internal/parser"

	_ "modernc.org/sqlite"
)

// DefaultDBPath aponta para o histórico local SQLite na raiz do projeto.
const (
	EnvDBPath           = "CS2_AGENT_DB"
	DefaultDBPath       = ".cs2_agent/history.db"
	ParentDefaultDBPath = "../.cs2_agent/history.db"
)

// DatabaseStatus resume a situação atual do arquivo history.db.
type DatabaseStatus struct {
	Path         string   `json:"path"`
	Exists       bool     `json:"exists"`
	MatchesCount int      `json:"matchesCount"`
	PlayersCount int      `json:"playersCount"`
	Error        string   `json:"error,omitempty"`
	TriedPaths   []string `json:"triedPaths,omitempty"`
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

// TechnicalAudit fica oculto em drawer/accordion (IC95%, auditoria L5, SHA e JSON bruto).
type TechnicalAudit struct {
	FocusSteamID   string `json:"focusSteamId"`
	DemoSHA256     string `json:"demoSha256,omitempty"`
	RulesetVersion string `json:"rulesetVersion,omitempty"`
	PayloadKind    string `json:"payloadKind,omitempty"`
	RawJSON        string `json:"rawJson,omitempty"`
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

// CoachOverview agrega o estado da interface de treinador para um jogador/mapa.
type CoachOverview struct {
	Players              []PlayerIdentity `json:"players"`
	AvailableMaps        []string         `json:"availableMaps"`
	SelectedSteamID      string           `json:"selectedSteamId"`
	SelectedPlayerLabel  string           `json:"selectedPlayerLabel"`
	SelectedMap          string           `json:"selectedMap"`
	NeedsPlayerSelection bool             `json:"needsPlayerSelection"`
	HasMatches           bool             `json:"hasMatches"`
	Headline             *CoachCallout    `json:"headline,omitempty"`
	HudSummary           *HudSummary      `json:"hudSummary,omitempty"`
	PrimaryKpis          []CoachKpi       `json:"primaryKpis"`
	TeamContext          *TeamContext     `json:"teamContext,omitempty"`
	TrainingPlan         []CoachCallout   `json:"trainingPlan"`
	CombatHighlights     []CoachCallout   `json:"combatHighlights"`
	CombatBars           []CoachBarItem   `json:"combatBars"`
	EconomyHighlights    []CoachCallout   `json:"economyHighlights"`
	EconomyBars          []CoachBarItem   `json:"economyBars"`
	UtilityBars          []CoachBarItem   `json:"utilityBars"`
	MapTeamNotes         []string         `json:"mapTeamNotes"`
	MapSideBars          []CoachBarItem   `json:"mapSideBars"`
	Matches              []CoachMatchCard `json:"matches"`
	TickExplanation      string           `json:"tickExplanation"`
	TechnicalAudit       TechnicalAudit   `json:"technicalAudit"`
}

// CoachMatchDetail entrega a visão detalhada de 1 partida com auditoria técnica isolada.
type CoachMatchDetail struct {
	MapName         string               `json:"mapName"`
	PlayerLabel     string               `json:"playerLabel"`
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

// ResolveDBPath resolve o caminho do SQLite history.db.
// Quando path é vazio, tenta em ordem: CS2_AGENT_DB, .cs2_agent/history.db e ../.cs2_agent/history.db.
func ResolveDBPath(path string) (string, []string, error) {
	if trimmed := strings.TrimSpace(path); trimmed != "" {
		abs := absOrRaw(trimmed)
		tried := []string{abs}
		info, err := os.Stat(trimmed)
		if err != nil {
			return abs, tried, fmt.Errorf("banco local não encontrado. Caminhos tentados: %s", abs)
		}
		if info.IsDir() {
			return abs, tried, fmt.Errorf("'%s' é um diretório; informe o arquivo history.db", abs)
		}
		return abs, tried, nil
	}

	rawCandidates := make([]string, 0, 3)
	if envPath := strings.TrimSpace(os.Getenv(EnvDBPath)); envPath != "" {
		rawCandidates = append(rawCandidates, envPath)
	}
	rawCandidates = append(rawCandidates, filepath.FromSlash(DefaultDBPath), filepath.FromSlash(ParentDefaultDBPath))

	seen := make(map[string]struct{}, len(rawCandidates))
	tried := make([]string, 0, len(rawCandidates))
	for _, c := range rawCandidates {
		abs := absOrRaw(c)
		if _, exists := seen[abs]; exists {
			continue
		}
		seen[abs] = struct{}{}
		tried = append(tried, abs)

		info, err := os.Stat(c)
		if err == nil {
			if info.IsDir() {
				return abs, tried, fmt.Errorf("'%s' é um diretório; informe o arquivo history.db", abs)
			}
			return abs, tried, nil
		}
	}

	primary := ""
	if len(tried) > 0 {
		primary = tried[0]
	}
	return primary, tried, fmt.Errorf("banco local não encontrado. Caminhos tentados: %s", strings.Join(tried, "; "))
}

func openReadOnly(path string) (*sql.DB, string, []string, error) {
	target, tried, err := ResolveDBPath(path)
	if err != nil {
		return nil, target, tried, err
	}
	db, err := sql.Open("sqlite", target)
	if err != nil {
		return nil, target, tried, fmt.Errorf("falha ao abrir SQLite '%s': %w", target, err)
	}
	return db, target, tried, nil
}

// GetDatabaseStatus inspeciona o arquivo history.db sem criá-lo.
func GetDatabaseStatus(dbPath string) DatabaseStatus {
	db, target, tried, err := openReadOnly(dbPath)
	if err != nil {
		return DatabaseStatus{
			Path:       target,
			Exists:     false,
			Error:      err.Error(),
			TriedPaths: tried,
		}
	}
	defer db.Close()

	var matchesCount int
	var playersCount int
	if err := db.QueryRow("SELECT COUNT(*) FROM matches").Scan(&matchesCount); err != nil {
		return DatabaseStatus{Path: target, Exists: true, Error: fmt.Sprintf("erro ao consultar matches: %v", err)}
	}
	_ = db.QueryRow("SELECT COUNT(DISTINCT focus_steamid) FROM matches").Scan(&playersCount)
	return DatabaseStatus{
		Path:         target,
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

// GetCoachOverview lê o SQLite e monta o estado de treinador sem misturar múltiplos jogadores.
func GetCoachOverview(dbPath string, selectedSteamID string, mapName string) (CoachOverview, error) {
	db, _, _, err := openReadOnly(dbPath)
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
			Players:         []PlayerIdentity{},
			AvailableMaps:   []string{},
			PrimaryKpis:     []CoachKpi{},
			TrainingPlan:    []CoachCallout{},
			CombatHighlights: []CoachCallout{},
			CombatBars:      []CoachBarItem{},
			EconomyHighlights: []CoachCallout{},
			EconomyBars:     []CoachBarItem{},
			UtilityBars:     []CoachBarItem{},
			MapTeamNotes:    []string{},
			MapSideBars:     []CoachBarItem{},
			Matches:         []CoachMatchCard{},
			TickExplanation: tickExplanationText,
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
				NeedsPlayerSelection: true,
				HasMatches:           true,
				PrimaryKpis:          []CoachKpi{},
				TrainingPlan:         []CoachCallout{},
				CombatHighlights:     []CoachCallout{},
				CombatBars:           []CoachBarItem{},
				EconomyHighlights:    []CoachCallout{},
				EconomyBars:          []CoachBarItem{},
				UtilityBars:          []CoachBarItem{},
				MapTeamNotes:         []string{},
				MapSideBars:          []CoachBarItem{},
				Matches:              []CoachMatchCard{},
				TickExplanation:      tickExplanationText,
			}, nil
		}
	}

	playerLabel := activeSID
	var availableMaps []string
	for _, p := range players {
		if p.SteamID == activeSID {
			playerLabel = p.DisplayName
			availableMaps = p.Maps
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
	var adrSum, adrTakenSum float64
	var adrCount, kitRounds, kitEligible, misalignedTotal, econEligible, zeroKitRounds int
	var utilDeaths, utilEligible, utilTotal, flashLost, smokeLost, molyLost, heLost int
	var ctPlayed, ctWon, tPlayed, tWon int
	var matches []CoachMatchCard

	for _, r := range rows {
		totalRounds += r.RoundsTotal
		validRounds += r.RoundsValid
		wonRounds += r.RoundsWon
		lostRounds += r.RoundsLost
		kills += r.Kills
		deaths += r.Deaths
		assists += r.Assists

		diag, bundle := decodePayload(r)
		if ct, ok := diag.Aggregations.BySide["CT"]; ok {
			openK += ct.OpeningKills
			openD += ct.OpeningDeath
			ctPlayed += ct.RoundsPlayed
			ctWon += ct.RoundsWon
		}
		if tr, ok := diag.Aggregations.BySide["T"]; ok {
			openK += tr.OpeningKills
			openD += tr.OpeningDeath
			tPlayed += tr.RoundsPlayed
			tWon += tr.RoundsWon
		}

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

		if bundle != nil {
			if bundle.CombatSignals != nil {
				adrSum += bundle.CombatSignals.Adr.Adr
				adrTakenSum += bundle.CombatSignals.Adr.Taken
				adrCount++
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
			}
		}

		kdVal := float64(r.Kills)
		if r.Deaths > 0 {
			kdVal = float64(r.Kills) / float64(r.Deaths)
		}
		pLabel := playerLabel
		if r.PlayerName.Valid && strings.TrimSpace(r.PlayerName.String) != "" {
			pLabel = r.PlayerName.String
		}
		matches = append(matches, CoachMatchCard{
			DemoSHA256:      r.DemoSHA256,
			FocusSteamID:    r.FocusSteamID,
			RulesetVersion:  r.RulesetVersion,
			MapName:         r.Map,
			PlayerLabel:     pLabel,
			ScoreLabel:      fmt.Sprintf("%d–%d", r.RoundsWon, r.RoundsLost),
			KDALabel:        fmt.Sprintf("%d/%d/%d", r.Kills, r.Deaths, r.Assists),
			KDValue:         fmt.Sprintf("%.2f", kdVal),
			RoundsLabel:     fmt.Sprintf("%d/%d rounds válidos", r.RoundsValid, r.RoundsTotal),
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
	adrHint := "Sem dados de combate nas demos"
	adrTone := "neutral"
	var combatBars []CoachBarItem
	if adrCount > 0 {
		avgAdr := adrSum / float64(adrCount)
		avgTaken := adrTakenSum / float64(adrCount)
		diff := avgAdr - avgTaken
		adrStr = fmt.Sprintf("%.0f", avgAdr)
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

	kitStr := "—"
	kitHint := "Ingira a demo completa para ver kit CT"
	kitTone := "neutral"
	var economyBars []CoachBarItem
	var economyHighlights []CoachCallout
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

	var utilityBars []CoachBarItem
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

	var mapSideBars []CoachBarItem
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

	return CoachOverview{
		Players:             players,
		AvailableMaps:       availableMaps,
		SelectedSteamID:     activeSID,
		SelectedPlayerLabel: playerLabel,
		SelectedMap:         activeMap,
		HasMatches:          true,
		Headline:            headline,
		HudSummary:          hudSummary,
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
		CombatHighlights:  []CoachCallout{},
		CombatBars:        combatBars,
		EconomyHighlights: economyHighlights,
		EconomyBars:       economyBars,
		UtilityBars:       utilityBars,
		MapTeamNotes:      []string{},
		MapSideBars:       mapSideBars,
		Matches:           matches,
		TickExplanation:   tickExplanationText,
		TechnicalAudit: TechnicalAudit{
			FocusSteamID: activeSID,
		},
	}, nil
}

// GetMatchDetail retorna a visão detalhada de 1 partida com auditoria técnica isolada.
func GetMatchDetail(dbPath string, demoSHA256 string, focusSteamID string, rulesetVersion string) (CoachMatchDetail, error) {
	db, _, _, err := openReadOnly(dbPath)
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
	for _, p := range diag.Priorities {
		rc := ruleCopyMap[p.RuleID]
		moments := make([]string, 0, len(p.EvidenceSample))
		for _, ev := range p.EvidenceSample {
			m := parser.FormatMoment(ev.Round, ev.Tick)
			if strings.TrimSpace(ev.Context) != "" {
				m += " · " + strings.TrimSpace(ev.Context)
			}
			moments = append(moments, m)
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

	var recs []RecommendationItem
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

	var combatNotes, economyNotes, mapNotes []string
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
	var sideBars []CoachBarItem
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

	return CoachMatchDetail{
		MapName:         target.Map,
		PlayerLabel:     pLabel,
		ScoreContext:    fmt.Sprintf("Contexto de equipe: %d–%d", target.RoundsWon, target.RoundsLost),
		KDALabel:        fmt.Sprintf("%d abates / %d mortes / %d assistências", target.Kills, target.Deaths, target.Assists),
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
			RawJSON:        target.PayloadJSON,
		},
	}, nil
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
