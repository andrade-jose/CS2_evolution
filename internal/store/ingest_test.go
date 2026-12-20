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

	batch, err := IngestDemoDirectory(baseDir, demosDir)
	if err != nil {
		t.Fatalf("erro inesperado no lote: %v", err)
	}
	if batch.Processed != 2 || batch.Failed != 2 || len(batch.Results) != 2 {
		t.Fatalf("lote deveria processar os 2 arquivos isolando falhas: %+v", batch)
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
