package store

import (
	"os"
	"path/filepath"
	"strings"
	"testing"

	"cs2evolution/internal/parser"
)

func TestSaveAndIndexParsedDemoInTempDir(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	sha := "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc"

	parsed := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    sha,
		SourceFile:    "match_mirage.dem",
		Map:           "de_mirage",
		Tickrate:      64,
		RoundsTotal:   24,
		ScoreCT:       13,
		ScoreTR:       11,
		SitePlants:    map[string]int{"A": 6, "B": 4},
		Players: []parser.ParsedPlayer{
			{
				SteamID64:       "76561198000000111",
				Name:            "TesterBR",
				RoundsPlayed:    24,
				RoundsWon:       13,
				RoundsLost:      11,
				CTRoundsPlayed:  12,
				CTRoundsWon:     7,
				CTKills:         10,
				CTDeaths:        7,
				CTAssists:       2,
				CTOpeningKills:  2,
				CTOpeningDeaths: 1,
				TRRoundsPlayed:  12,
				TRRoundsWon:     6,
				TRKills:         9,
				TRDeaths:        8,
				TRAssists:       3,
				TROpeningKills:  1,
				TROpeningDeaths: 2,
				Kills:           19,
				Deaths:          15,
				Assists:         5,
				DamageDealt:     2160,
				DamageTaken:     1800,
				HitsTotal:       40,
				HeadHits:        12,
				LegHits:         4,
				CTBuyRounds:     10,
				CTKitRounds:     6,
				UntradedDeaths:  9,
				ZoneDeaths:      map[string]int{"Mid": 5},
				ZoneUntraded:    map[string]int{"Mid": 4},
				TradeEvidence: []parser.ParsedEvidence{
					{Round: 5, Tick: 32000, Context: "Mid"},
					{Round: 11, Tick: 71000, Context: "Mid"},
				},
			},
		},
	}

	res, err := SaveAndIndexParsedDemo(baseDir, parsed)
	if err != nil {
		t.Fatalf("erro indexando demo: %v", err)
	}
	if res.Skipped || res.PlayersIndexed != 1 {
		t.Fatalf("resultado inesperado: %+v", res)
	}
	if _, err := os.Stat(filepath.Join(baseDir, "parsed", sha+".json")); err != nil {
		t.Fatalf("esperava arquivo parsed/<sha>.json criado: %v", err)
	}

	// Segunda tentativa deve detectar duplicidade por SHA-256
	dup, err := SaveAndIndexParsedDemo(baseDir, parsed)
	if err != nil {
		t.Fatalf("erro verificando duplicidade: %v", err)
	}
	if !dup.Skipped {
		t.Fatalf("esperava Skipped=true na reimportação, obtido %+v", dup)
	}

	dbPath := filepath.Join(baseDir, DBFileName)
	overview, err := GetCoachOverview(dbPath, "", "", "all")
	if err != nil {
		t.Fatalf("erro carregando overview após ingestão: %v", err)
	}
	if !overview.HasMatches || len(overview.Matches) != 1 || overview.Matches[0].MapName != "de_mirage" {
		t.Fatalf("overview inesperado após ingestão: %+v", overview)
	}
	if overview.CombatSummary == nil || overview.CombatSummary.HSValue != "30%" {
		t.Fatalf("esperava HS%% 30%%, obtido %+v", overview.CombatSummary)
	}
}

func TestIngestDemoDirectoryIsolatesFailures(t *testing.T) {
	baseDir := t.TempDir()
	demosDir := t.TempDir()

	_ = os.WriteFile(filepath.Join(demosDir, "a_bad.dem"), []byte("INVALID-1"), 0o600)
	_ = os.WriteFile(filepath.Join(demosDir, "b_empty.dem"), []byte{}, 0o600)
	_ = os.WriteFile(filepath.Join(demosDir, "c_bad.dem.bz2"), []byte("NOT-BZ2"), 0o600)
	_ = os.WriteFile(filepath.Join(demosDir, "d_bad.dem.gz"), []byte("NOT-GZ"), 0o600)
	_ = os.WriteFile(filepath.Join(demosDir, "e_bad.zip"), []byte("NOT-ZIP"), 0o600)

	batch, err := IngestDemoDirectory(baseDir, demosDir)
	if err != nil {
		t.Fatalf("erro inesperado no lote: %v", err)
	}
	if batch.Processed != 5 || batch.Failed != 5 || len(batch.Results) != 5 {
		t.Fatalf("lote deveria processar os 5 arquivos isolando falhas: %+v", batch)
	}
	if batch.Errors == nil || len(batch.Errors) != 5 {
		t.Fatalf("esperava Errors preenchido com 5 itens: %+v", batch.Errors)
	}
	for _, r := range batch.Results {
		if r.Error == "" {
			t.Fatalf("esperava Error preenchido no resultado falho: %+v", r)
		}
		if strings.Contains(r.Error, "\n") || strings.Contains(strings.ToLower(r.Error), "goroutine") {
			t.Fatalf("erro não deve conter stacktrace: %q", r.Error)
		}
	}
}

func TestClearMatchHistoryPreservesPreferencesAndTactics(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	sha := "dddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddddd"
	parsed := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    sha,
		SourceFile:    "clear_test.dem",
		Map:           "de_inferno",
		Tickrate:      64,
		RoundsTotal:   24,
		ScoreCT:       12,
		ScoreTR:       12,
		Players: []parser.ParsedPlayer{
			{
				SteamID64:    "76561198000000777",
				Name:         "KeepMe",
				RoundsPlayed: 24,
				Kills:        18,
				Deaths:       14,
				Assists:      5,
			},
		},
	}

	if _, err := SaveAndIndexParsedDemo(baseDir, parsed); err != nil {
		t.Fatalf("erro indexando demo: %v", err)
	}
	_, parsedDir, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		t.Fatalf("erro obtendo layout: %v", err)
	}
	if err := SetPreferredPlayer(dbPath, "76561198000000777", "KeepMe"); err != nil {
		t.Fatalf("erro salvando preferred player: %v", err)
	}
	if err := SetIsIGL(dbPath, "76561198000000777", true); err != nil {
		t.Fatalf("erro salvando is_igl: %v", err)
	}
	customTactic, err := SaveTactic(dbPath, TacticInput{
		Map:       "de_inferno",
		Side:      "TR",
		Category:  "Execute",
		Title:     "Exec B personalizada",
		Summary:   "Smoke CT + caixão.",
		Positions: "Banana: 4 · Mid: 1",
	})
	if err != nil {
		t.Fatalf("erro salvando tática customizada: %v", err)
	}

	// 1) Limpeza preservando preferências e táticas (keepPreferences=true)
	res, err := ClearMatchHistory(dbPath, true)
	if err != nil {
		t.Fatalf("erro em ClearMatchHistory(true): %v", err)
	}
	if res.DeletedMatches != 1 || res.DeletedJSONs != 1 || !res.KeptPreferences {
		t.Fatalf("resultado inesperado em ClearMatchHistory(true): %+v", res)
	}
	if _, err := os.Stat(filepath.Join(parsedDir, sha+".json")); !os.IsNotExist(err) {
		t.Fatalf("esperava JSON removido de parsed/, err=%v", err)
	}
	ov, err := GetCoachOverview(dbPath, "", "", "all")
	if err != nil || ov.HasMatches {
		t.Fatalf("esperava histórico vazio após limpeza: hasMatches=%v err=%v", ov.HasMatches, err)
	}
	pref, err := GetPreferredPlayer(dbPath)
	if err != nil || pref.SteamID != "76561198000000777" || !pref.IsIGL {
		t.Fatalf("preferências deveriam permanecer intactas: %+v (err=%v)", pref, err)
	}
	tactics, err := ListTactics(dbPath, "de_inferno", "TR", "Execute")
	if err != nil {
		t.Fatalf("erro listando táticas após limpeza: %v", err)
	}
	foundCustom := false
	for _, tc := range tactics {
		if tc.ID == customTactic.ID && tc.IsCustom {
			foundCustom = true
			break
		}
	}
	if !foundCustom {
		t.Fatalf("tática customizada deveria ser preservada quando keepPreferences=true")
	}

	// 2) Limpeza completa (keepPreferences=false) remove preferências e táticas customizadas
	if _, err := ClearMatchHistory(dbPath, false); err != nil {
		t.Fatalf("erro em ClearMatchHistory(false): %v", err)
	}
	prefAfter, err := GetPreferredPlayer(dbPath)
	if err != nil || prefAfter.SteamID != "" || prefAfter.IsIGL {
		t.Fatalf("esperava preferências limpas com keepPreferences=false: %+v (err=%v)", prefAfter, err)
	}
	tacticsAfter, err := ListTactics(dbPath, "de_inferno", "TR", "Execute")
	if err != nil {
		t.Fatalf("erro listando táticas pós-limpeza completa: %v", err)
	}
	for _, tc := range tacticsAfter {
		if tc.IsCustom {
			t.Fatalf("tática customizada não deveria restar com keepPreferences=false: %+v", tc)
		}
	}
}
