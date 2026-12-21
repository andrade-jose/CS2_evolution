package store

import (
	"database/sql"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

func createTestDB(t *testing.T) string {
	t.Helper()
	dbPath := filepath.Join(t.TempDir(), "history.db")
	t.Cleanup(CloseAllDBs)
	db, err := sql.Open("sqlite", dbPath)
	if err != nil {
		t.Fatalf("erro abrindo sqlite: %v", err)
	}
	defer db.Close()

	_, err = db.Exec(`
		CREATE TABLE matches (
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
			ingested_at TEXT NOT NULL
		);
	`)
	if err != nil {
		t.Fatalf("erro criando schema: %v", err)
	}
	payload := `{"meta":{"demo_sha256":"` + "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa" + `","map":"de_cache","source":"valve","focus_steamid":"76561198000000001","ruleset_version":"0.1.0"},"aggregations":{"rounds_total":24,"rounds_valid":24,"by_side":{"CT":{"rounds_played":12,"rounds_won":6,"kills":10,"deaths":8,"assists":3,"opening_kills":2,"opening_deaths":1},"T":{"rounds_played":12,"rounds_won":6,"kills":9,"deaths":9,"assists":2,"opening_kills":1,"opening_deaths":2}}},"priorities":[{"rank":1,"rule_id":"RULE-TRD-001","title":"Mortes sem troca","severity":"medium","recommended_focus":"Espere o aliado para entrar junto.","evidence_sample":[{"round":13,"tick":90209,"context":"Mid"}]}]}`
	_, err = db.Exec(
		`INSERT INTO matches (demo_sha256, focus_steamid, ruleset_version, player_name, map, source, rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json, ingested_at)
		 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "76561198000000001", "0.1.0", "mono_kawai", "de_cache", "valve", 24, 24, 12, 12, 19, 17, 5, `["RULE-TRD-001"]`, 0, "diagnostic_report", payload, "2026-12-19T00:00:00Z",
	)
	if err != nil {
		t.Fatalf("erro inserindo match 1: %v", err)
	}
	_, err = db.Exec(
		`INSERT INTO matches (demo_sha256, focus_steamid, ruleset_version, player_name, map, source, rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists, triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json, ingested_at)
		 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
		"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "76561198000000002", "0.1.0", "LastPanda", "de_nuke", "valve", 24, 24, 14, 10, 21, 15, 4, `[]`, 0, "diagnostic_report", payload, "2026-12-19T00:00:00Z",
	)
	if err != nil {
		t.Fatalf("erro inserindo match 2: %v", err)
	}
	return dbPath
}

func TestMandatoryPlayerSelectionAndDetail(t *testing.T) {
	dbPath := createTestDB(t)

	// Sem jogador selecionado com 2 perfis -> bloqueia mistura silenciosa
	overview, err := GetCoachOverview(dbPath, "", "", "all")
	if err != nil {
		t.Fatalf("erro inesperado: %v", err)
	}
	if !overview.NeedsPlayerSelection || len(overview.PrimaryKpis) != 0 {
		t.Fatalf("esperava seleção obrigatória de jogador, obtido: %+v", overview)
	}

	// Selecionando jogador 1 -> carrega KPIs e plano sem misturar com jogador 2
	chosen, err := GetCoachOverview(dbPath, "76561198000000001", "", "all")
	if err != nil {
		t.Fatalf("erro inesperado: %v", err)
	}
	if chosen.NeedsPlayerSelection || len(chosen.Matches) != 1 {
		t.Fatalf("esperava 1 partida filtrada, obtido: %+v", chosen)
	}
	if chosen.HudSummary == nil {
		t.Fatalf("esperava HudSummary preenchido, obtido nil")
	}
	if chosen.HudSummary.KDALabel != "19/17/5" {
		t.Fatalf("esperava KDALabel '19/17/5', obtido '%s'", chosen.HudSummary.KDALabel)
	}
	if chosen.HudSummary.DominantSide != "Equilibrado" {
		t.Fatalf("esperava DominantSide 'Equilibrado', obtido '%s'", chosen.HudSummary.DominantSide)
	}
	if chosen.CombatSummary == nil || len(chosen.CombatSummary.Moments) == 0 {
		t.Fatalf("esperava CombatSummary.Moments preenchido, obtido %+v", chosen.CombatSummary)
	}
	if strings.Contains(strings.ToLower(chosen.CombatSummary.Moments[0].Situation), "frame") ||
		strings.Contains(strings.ToLower(chosen.CombatSummary.Moments[0].FrequencyLabel), "frame") {
		t.Fatalf("situação/frequência não deve expor 'frame': %+v", chosen.CombatSummary.Moments[0])
	}
	if chosen.CombatSummary.Moments[0].Occurrences != 1 || !strings.Contains(chosen.CombatSummary.Moments[0].RoundsSummary, "R13") {
		t.Fatalf("momento de combate inesperado: %+v", chosen.CombatSummary.Moments[0])
	}
	matchedTrade := false
	for _, v := range chosen.TrainingVideos {
		if v.RuleID == "RULE-TRD-001" && v.Matched {
			matchedTrade = true
			break
		}
	}
	if !matchedTrade {
		t.Fatalf("esperava vídeo de RULE-TRD-001 marcado como Matched")
	}

	// Filtro CT e TR refletem K/D/A e rounds específicos do lado
	ctView, err := GetCoachOverview(dbPath, "76561198000000001", "", "ct")
	if err != nil {
		t.Fatalf("erro no filtro CT: %v", err)
	}
	if ctView.SelectedSide != "ct" || ctView.HudSummary == nil || ctView.HudSummary.KDALabel != "10/8/3" {
		t.Fatalf("esperava K/D/A CT '10/8/3', obtido: %+v", ctView.HudSummary)
	}
	trView, err := GetCoachOverview(dbPath, "76561198000000001", "", "tr")
	if err != nil {
		t.Fatalf("erro no filtro TR: %v", err)
	}
	if trView.SelectedSide != "tr" || trView.HudSummary == nil || trView.HudSummary.KDALabel != "9/9/2" {
		t.Fatalf("esperava K/D/A TR '9/9/2', obtido: %+v", trView.HudSummary)
	}

	detail, err := GetMatchDetail(dbPath, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "76561198000000001", "0.1.0", "all")
	if err != nil {
		t.Fatalf("erro no detalhe: %v", err)
	}
	if len(detail.FocusItems) != 1 || strings.Contains(strings.ToLower(detail.FocusItems[0].EvidenceMoments[0]), "frame") {
		t.Fatalf("evidência principal não deve expor 'frame': %+v", detail.FocusItems)
	}
	if len(detail.TechnicalAudit.RawMoments) != 1 || detail.TechnicalAudit.RawMoments[0] != "Round 13 · frame 90209 · Mid" {
		t.Fatalf("auditoria técnica deve preservar referência bruta: %+v", detail.TechnicalAudit.RawMoments)
	}
	if detail.Recommendations == nil || detail.CombatNotes == nil || detail.EconomyNotes == nil || detail.MapNotes == nil || detail.SideBars == nil || detail.FocusItems == nil {
		t.Fatalf("slices de GetMatchDetail não devem ser nil (evita JSON null no React): %+v", detail)
	}
	detailCT, err := GetMatchDetail(dbPath, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "76561198000000001", "0.1.0", "ct")
	if err != nil {
		t.Fatalf("erro no detalhe CT: %v", err)
	}
	if detailCT.SelectedSide != "ct" || !strings.Contains(detailCT.ScoreContext, "Lado CT") || !strings.Contains(detailCT.KDALabel, "10 abates") {
		t.Fatalf("detalhe CT inesperado: %+v", detailCT)
	}
}

func TestAutoInitInTempDir(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	dataDir, parsedDir, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		t.Fatalf("erro criando layout de dados: %v", err)
	}
	if _, err := os.Stat(parsedDir); err != nil {
		t.Fatalf("esperava pasta parsed/ criada: %v", err)
	}
	status := GetDatabaseStatus(dbPath)
	if !status.Exists || status.DataDir != dataDir || status.MatchesCount != 0 {
		t.Fatalf("status inesperado após inicialização automática: %+v", status)
	}
	overview, err := GetCoachOverview(dbPath, "", "", "all")
	if err != nil {
		t.Fatalf("erro abrindo overview em banco recém-criado: %v", err)
	}
	if overview.HasMatches {
		t.Fatalf("esperava HasMatches=false em banco vazio, obtido %+v", overview)
	}
}

func TestPreferredPlayerPersistence(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	dbPath := filepath.Join(baseDir, DBFileName)

	empty, err := GetPreferredPlayer(dbPath)
	if err != nil {
		t.Fatalf("erro lendo preferência vazia: %v", err)
	}
	if empty.SteamID != "" || empty.Name != "" {
		t.Fatalf("esperava preferência vazia, obtido: %+v", empty)
	}

	if err := SetPreferredPlayer(dbPath, "76561198000000123", "Tester"); err != nil {
		t.Fatalf("erro salvando preferência: %v", err)
	}
	got, err := GetPreferredPlayer(dbPath)
	if err != nil {
		t.Fatalf("erro recarregando preferência: %v", err)
	}
	if got.SteamID != "76561198000000123" || got.Name != "Tester" {
		t.Fatalf("preferência inesperada: %+v", got)
	}

	if err := SetPreferredPlayer(dbPath, "76561198000000456", "Outro"); err != nil {
		t.Fatalf("erro atualizando preferência: %v", err)
	}
	updated, err := GetPreferredPlayer(dbPath)
	if err != nil || updated.SteamID != "76561198000000456" || updated.Name != "Outro" {
		t.Fatalf("atualização de preferência inesperada: %+v (err=%v)", updated, err)
	}

	if err := SetPreferredPlayer(dbPath, "", ""); err != nil {
		t.Fatalf("erro limpando preferência: %v", err)
	}
	cleared, err := GetPreferredPlayer(dbPath)
	if err != nil || cleared.SteamID != "" {
		t.Fatalf("esperava preferência limpa, obtido: %+v (err=%v)", cleared, err)
	}
}

func TestCorruptedPayloadJSONReturnsError(t *testing.T) {
	dbPath := createTestDB(t)
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		t.Fatalf("erro abrindo db: %v", err)
	}
	if _, err := db.Exec(`UPDATE matches SET payload_json = '{not-json' WHERE focus_steamid = ?`, "76561198000000001"); err != nil {
		t.Fatalf("erro corrompendo payload_json: %v", err)
	}
	if _, err := GetCoachOverview(dbPath, "76561198000000001", "", "all"); err == nil {
		t.Fatal("esperava erro explícito em GetCoachOverview para payload_json corrompido")
	} else if !strings.Contains(err.Error(), "payload_json corrompido") {
		t.Fatalf("mensagem de erro inesperada em GetCoachOverview: %v", err)
	}
	if _, err := GetMatchDetail(dbPath, "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "76561198000000001", "0.1.0", "all"); err == nil {
		t.Fatal("esperava erro explícito em GetMatchDetail para payload_json corrompido")
	} else if !strings.Contains(err.Error(), "payload_json corrompido") {
		t.Fatalf("mensagem de erro inesperada em GetMatchDetail: %v", err)
	}
}
