package store

import (
	"math"
	"testing"

	"cs2evolution/internal/parser"
)

func TestPositiveSignalsGenerationAndCaps(t *testing.T) {
	in := PositiveSignalsInput{
		Side:        "all",
		ValidRounds: 24,
		OpenKills:   6,
		OpenDeaths:  2,
		WeaponStats: WeaponUsageReport{
			HasData: true,
			Categories: []WeaponClassRow{
				{
					Key:         "rifle",
					Label:       "Rifle",
					Kills:       12,
					Deaths:      7,
					KD:          1.71,
					HeadshotPct: 50.0,
					Weapons: []WeaponDetailRow{
						{Name: "AK-47", Category: "rifle", Kills: 10, Deaths: 5, KD: 2.0, HeadshotPct: 60.0},
					},
				},
			},
		},
		HasTradeData:   true,
		TradeDeaths:    10,
		UntradedDeaths: 3, // 70% traded
		EconomyUtility: EconomyUtilitySummary{
			HasUtilityData:       true,
			UtilEligibleDeaths:   12,
			UtilLostDeaths:       2, // 16.7% sobrando
			UtilLostDeathRate:    2.0 / 12.0,
			HasFlashData:         true,
			FlashAssists:         4,
			FlashAssistsPerRound: 4.0 / 24.0,
			EnemiesFlashed:       14,
			TeamFlashed:          1,
			HasKitData:           true,
			CTBuyRounds:          10,
			CTKitRounds:          9,
			CTKitRate:            0.90,
			ZeroTeamKitRounds:    0,
			HasBuyTierData:       true,
			BuyTiers: []BuyTierRow{
				{Key: "eco", Label: "Eco", RoundsPlayed: 3, RoundsWon: 2, Kills: 3, Deaths: 2, Damage: 240},
				{Key: "force", Label: "Forçado", RoundsPlayed: 3, RoundsWon: 2, Kills: 4, Deaths: 3, Damage: 320},
				{Key: "full", Label: "Compra Cheia", RoundsPlayed: 18, RoundsWon: 10, Kills: 14, Deaths: 9, Damage: 1450},
			},
		},
		RoundPhases: RoundPhaseSummary{
			HasData: true,
			Phases: []RoundPhaseBucket{
				{Key: "early", Label: "Início", TimeSpan: "1:55–1:35", Kills: 5, Deaths: 2, Diff: 3},
				{Key: "mid", Label: "Meio", TimeSpan: "1:35–0:50", Kills: 8, Deaths: 7, Diff: 1},
				{Key: "late", Label: "Fim", TimeSpan: "0:50–0:00", Kills: 6, Deaths: 4, Diff: 2},
			},
		},
	}

	sigs := BuildPositiveSignals(in)
	if len(sigs) == 0 {
		t.Fatal("esperava sinais positivos gerados")
	}
	if len(sigs) > 6 {
		t.Fatalf("esperava no máximo 6 sinais, obtido %d: %+v", len(sigs), sigs)
	}
	catCount := map[string]int{}
	for _, s := range sigs {
		if s.LowSample || s.Sample < s.MinSample {
			t.Fatalf("sinal não deveria ter amostra abaixo do mínimo: %+v", s)
		}
		catCount[s.Category]++
		if catCount[s.Category] > 2 {
			t.Fatalf("categoria %q excedeu limite de 2 sinais: %+v", s.Category, sigs)
		}
	}

	// Determinismo
	sigs2 := BuildPositiveSignals(in)
	if len(sigs2) != len(sigs) {
		t.Fatalf("resultado não determinístico: %d vs %d", len(sigs), len(sigs2))
	}
	for i := range sigs {
		if sigs[i].ID != sigs2[i].ID {
			t.Fatalf("ordem não determinística em %d: %q vs %q", i, sigs[i].ID, sigs2[i].ID)
		}
	}
}

func TestPositiveSignalsBlocksLowSamples(t *testing.T) {
	in := PositiveSignalsInput{
		Side:        "all",
		ValidRounds: 4,
		OpenKills:   2,
		OpenDeaths:  0, // 100%, mas sample 2 < 6
		WeaponStats: WeaponUsageReport{
			HasData: true,
			Categories: []WeaponClassRow{
				{
					Key: "rifle", Label: "Rifle", Kills: 3, Deaths: 0, KD: 3.0, HeadshotPct: 100.0,
					Weapons: []WeaponDetailRow{
						{Name: "AK-47", Category: "rifle", Kills: 3, Deaths: 0, KD: 3.0, HeadshotPct: 100.0},
					},
				},
			},
		},
		HasTradeData:   true,
		TradeDeaths:    3, // < 8
		UntradedDeaths: 0,
		EconomyUtility: EconomyUtilitySummary{
			HasUtilityData:       true,
			UtilEligibleDeaths:   3, // < 8
			UtilLostDeaths:       0,
			UtilLostDeathRate:    0,
			HasFlashData:         true,
			FlashAssists:         2,
			FlashAssistsPerRound: 0.5,
			EnemiesFlashed:       4,
			TeamFlashed:          0,
			HasKitData:           true,
			CTBuyRounds:          2, // < 6
			CTKitRounds:          2,
			CTKitRate:            1.0,
			HasBuyTierData:       true,
			BuyTiers: []BuyTierRow{
				{Key: "eco", Label: "Eco", RoundsPlayed: 2, RoundsWon: 2, Kills: 4, Deaths: 0, Damage: 400},
			},
		},
		RoundPhases: RoundPhaseSummary{
			HasData: true,
			Phases: []RoundPhaseBucket{
				{Key: "early", Label: "Início", TimeSpan: "1:55–1:35", Kills: 3, Deaths: 0, Diff: 3},
			},
		},
	}

	sigs := BuildPositiveSignals(in)
	if sigs == nil || len(sigs) != 0 {
		t.Fatalf("esperava 0 sinais positivos em amostra baixa, obtido: %+v", sigs)
	}
}

func TestNegativePatternDiversity(t *testing.T) {
	moments := []CombatMoment{}
	// 8 ocorrências dominantes de trocas (RULE-TRD-001)
	for i := 0; i < 8; i++ {
		moments = append(moments, CombatMoment{
			MapName:      "de_mirage",
			RuleID:       "RULE-TRD-001",
			Situation:    "Troca " + string(rune('A'+i)),
			Occurrences:  10 - i,
			PerRoundRate: float64(10-i) / 24.0,
		})
	}
	// 2 aberturas (RULE-OPN-001) e 2 economia (RULE-ECO-001) com menor contagem
	for i := 0; i < 2; i++ {
		moments = append(moments, CombatMoment{
			MapName:      "de_mirage",
			RuleID:       "RULE-OPN-001",
			Situation:    "Abertura " + string(rune('A'+i)),
			Occurrences:  2,
			PerRoundRate: 2.0 / 24.0,
		})
		moments = append(moments, CombatMoment{
			MapName:      "de_mirage",
			RuleID:       "RULE-ECO-001",
			Situation:    "Economia " + string(rune('A'+i)),
			Occurrences:  1,
			PerRoundRate: 1.0 / 24.0,
		})
	}

	out := DiversifyCombatMoments(moments, 12, 3)
	if len(out) != 7 {
		t.Fatalf("esperava 7 momentos (3 trocas + 2 abertura + 2 economia), obtido %d: %+v", len(out), out)
	}
	counts := map[string]int{}
	for _, m := range out {
		counts[m.Category]++
	}
	if counts["trocas"] != 3 || counts["abertura"] != 2 || counts["economia"] != 2 {
		t.Fatalf("contagem por categoria inesperada: %+v", counts)
	}
	// Top 3 deve conter 1 de cada categoria (round-robin)
	top3Cats := map[string]bool{out[0].Category: true, out[1].Category: true, out[2].Category: true}
	if len(top3Cats) != 3 {
		t.Fatalf("esperava 3 categorias distintas no top 3, obtido: %+v", out[:3])
	}
}

func TestEconomyUtilityAndBuyTiersInOverview(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	parsed := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "9999999999999999999999999999999999999999999999999999999999999999",
		SourceFile:    "econ_util.dem",
		Map:           "de_dust2",
		Tickrate:      64,
		RoundsTotal:   24,
		ScoreCT:       13,
		ScoreTR:       11,
		Players: []parser.ParsedPlayer{
			{
				SteamID64:         "76561198000000888",
				Name:              "SignalsTester",
				RoundsPlayed:      24,
				RoundsWon:         13,
				RoundsLost:        11,
				CTRoundsPlayed:    12,
				CTRoundsWon:       7,
				CTOpeningKills:    4,
				CTOpeningDeaths:   1,
				TRRoundsPlayed:    12,
				TRRoundsWon:       6,
				TROpeningKills:    2,
				TROpeningDeaths:   1,
				Kills:             20,
				Deaths:            12,
				Assists:           6,
				DamageDealt:       2100,
				DamageTaken:       1500,
				CTBuyRounds:       10,
				CTKitRounds:       9,
				ZeroTeamKitRounds: 0,
				DeathsWithUtility: 2,
				FlashLost:         2,
				UntradedDeaths:    4, // 8/12 traded = 67%
				FlashStats: &parser.SideFlashMetrics{
					All: parser.FlashMetrics{EnemiesFlashed: 14, TeamFlashed: 1, FlashAssists: 4},
					CT:  parser.FlashMetrics{EnemiesFlashed: 6, TeamFlashed: 0, FlashAssists: 2},
					TR:  parser.FlashMetrics{EnemiesFlashed: 8, TeamFlashed: 1, FlashAssists: 2},
				},
				BuyTiers: &parser.SideBuyTierStats{
					All: parser.BuyTierMap{
						Eco:   parser.BuyTierStat{RoundsPlayed: 2, RoundsWon: 1, Kills: 2, Deaths: 2, Damage: 160},
						Force: parser.BuyTierStat{RoundsPlayed: 4, RoundsWon: 2, Kills: 4, Deaths: 3, Damage: 320},
						Full:  parser.BuyTierStat{RoundsPlayed: 18, RoundsWon: 10, Kills: 14, Deaths: 7, Damage: 1620},
					},
					CT: parser.BuyTierMap{
						Eco:   parser.BuyTierStat{RoundsPlayed: 1, RoundsWon: 0, Kills: 1, Deaths: 1, Damage: 80},
						Force: parser.BuyTierStat{RoundsPlayed: 2, RoundsWon: 1, Kills: 2, Deaths: 1, Damage: 150},
						Full:  parser.BuyTierStat{RoundsPlayed: 9, RoundsWon: 6, Kills: 8, Deaths: 3, Damage: 800},
					},
				},
			},
		},
	}

	if _, err := SaveAndIndexParsedDemo(baseDir, parsed); err != nil {
		t.Fatalf("erro indexando demo: %v", err)
	}
	_, _, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		t.Fatalf("erro layout: %v", err)
	}

	ov, err := GetCoachOverview(dbPath, "76561198000000888", "", "all")
	if err != nil {
		t.Fatalf("erro GetCoachOverview: %v", err)
	}
	if ov.EconomyUtility == nil || !ov.EconomyUtility.HasBuyTierData || len(ov.EconomyUtility.BuyTiers) != 3 {
		t.Fatalf("EconomyUtility inesperado: %+v", ov.EconomyUtility)
	}
	eu := ov.EconomyUtility
	if math.Abs(eu.UtilLostDeathRate-(2.0/12.0)) > 0.001 {
		t.Fatalf("UtilLostDeathRate inesperado: %.4f", eu.UtilLostDeathRate)
	}
	if math.Abs(eu.FlashAssistsPerRound-(4.0/24.0)) > 0.001 {
		t.Fatalf("FlashAssistsPerRound inesperado: %.4f", eu.FlashAssistsPerRound)
	}
	if math.Abs(eu.CTKitRate-0.90) > 0.001 {
		t.Fatalf("CTKitRate inesperado: %.4f", eu.CTKitRate)
	}
	if !eu.BuyTiers[0].LowSample || eu.BuyTiers[1].LowSample || eu.BuyTiers[2].LowSample {
		t.Fatalf("flags LowSample nos BuyTiers inesperadas: %+v", eu.BuyTiers)
	}
	if math.Abs(ov.FlashSummary.FlashAssistsPerRound-(4.0/24.0)) > 0.001 || math.Abs(ov.FlashSummary.UtilLostDeathRate-(2.0/12.0)) > 0.001 {
		t.Fatalf("FlashSummary enriquecido inesperado: %+v", ov.FlashSummary)
	}
	if len(ov.PositiveSignals) == 0 {
		t.Fatalf("esperava sinais positivos na demo completa: %+v", ov.PositiveSignals)
	}

	// Filtro CT também reflete BuyTiers do lado CT
	ovCT, err := GetCoachOverview(dbPath, "76561198000000888", "", "ct")
	if err != nil {
		t.Fatalf("erro GetCoachOverview(ct): %v", err)
	}
	if ovCT.EconomyUtility == nil || !ovCT.EconomyUtility.HasBuyTierData || ovCT.EconomyUtility.BuyTiers[2].RoundsPlayed != 9 {
		t.Fatalf("BuyTiers CT inesperado: %+v", ovCT.EconomyUtility)
	}
}

func TestLegacyDemoFallbackForNewSignals(t *testing.T) {
	dbPath := createTestDB(t)
	ov, err := GetCoachOverview(dbPath, "76561198000000001", "", "all")
	if err != nil {
		t.Fatalf("erro em GetCoachOverview com demo legada: %v", err)
	}
	if ov.PositiveSignals == nil || len(ov.PositiveSignals) != 0 {
		t.Fatalf("esperava PositiveSignals vazio não-nulo para demo legada: %+v", ov.PositiveSignals)
	}
	if ov.EconomyUtility == nil || ov.EconomyUtility.HasBuyTierData || ov.EconomyUtility.BuyTiers == nil || len(ov.EconomyUtility.BuyTiers) != 0 {
		t.Fatalf("fallback EconomyUtility inesperado: %+v", ov.EconomyUtility)
	}
}
