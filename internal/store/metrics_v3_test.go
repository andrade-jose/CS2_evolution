package store

import (
	"math"
	"testing"

	"cs2evolution/internal/parser"
)

func TestLegacyJSONFallbackSafe(t *testing.T) {
	dbPath := createTestDB(t)

	for _, side := range []string{"all", "ct", "tr"} {
		ov, err := GetCoachOverview(dbPath, "76561198000000001", "", side)
		if err != nil {
			t.Fatalf("erro em GetCoachOverview(%s) com JSON legado: %v", side, err)
		}
		if ov.HitgroupStats == nil {
			t.Fatalf("HitgroupStats não deve ser nil (%s)", side)
		}
		if ov.HitgroupStats.HasData || len(ov.HitgroupStats.Regions) != 5 {
			t.Fatalf("fallback HitgroupStats inesperado (%s): %+v", side, ov.HitgroupStats)
		}
		if ov.FlashSummary == nil || ov.FlashSummary.HasData {
			t.Fatalf("fallback FlashSummary inesperado (%s): %+v", side, ov.FlashSummary)
		}
		if ov.RoundPhases == nil || ov.RoundPhases.HasData || len(ov.RoundPhases.Phases) != 3 {
			t.Fatalf("fallback RoundPhases inesperado (%s): %+v", side, ov.RoundPhases)
		}
		if ov.WeaponStats == nil || ov.WeaponStats.HasData || len(ov.WeaponStats.Categories) != 0 {
			t.Fatalf("fallback WeaponStats inesperado (%s): %+v", side, ov.WeaponStats)
		}
	}
}

func TestHitGroupFlashAndRoundPhasesAggregation(t *testing.T) {
	baseDir := t.TempDir()
	parsed := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "cccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccccc",
		SourceFile:    "metrics_v3.dem",
		Map:           "de_mirage",
		Tickrate:      64,
		RoundsTotal:   24,
		ScoreCT:       13,
		ScoreTR:       11,
		SitePlants:    map[string]int{"A": 6, "B": 4},
		Players: []parser.ParsedPlayer{
			{
				SteamID64:         "76561198000000999",
				Name:              "CoachTester",
				RoundsPlayed:      24,
				RoundsWon:         13,
				RoundsLost:        11,
				CTRoundsPlayed:    12,
				CTRoundsWon:       7,
				CTKills:           10,
				CTDeaths:          7,
				CTAssists:         6,
				TRRoundsPlayed:    12,
				TRRoundsWon:       6,
				TRKills:           9,
				TRDeaths:          8,
				TRAssists:         5,
				Kills:             19,
				Deaths:            15,
				Assists:           11,
				DamageDealt:       1800,
				DamageTaken:       1500,
				HitsTotal:         20,
				HeadHits:          2,
				LegHits:           6,
				CTBuyRounds:       10,
				CTKitRounds:       9,
				EconRounds:        12,
				MisalignedBuys:    1,
				DeathsWithUtility: 2,
				FlashLost:         2,
				SmokeLost:         1,
				BodyHitGroups: &parser.SideBodyHitGroups{
					All: parser.BodyHitGroups{
						Head:    parser.HitGroupBucket{Hits: 2, Damage: 200},
						Chest:   parser.HitGroupBucket{Hits: 4, Damage: 120},
						Stomach: parser.HitGroupBucket{Hits: 6, Damage: 200},
						Arms:    parser.HitGroupBucket{Hits: 2, Damage: 40},
						Legs:    parser.HitGroupBucket{Hits: 6, Damage: 140},
					},
					CT: parser.BodyHitGroups{
						Head:    parser.HitGroupBucket{Hits: 1, Damage: 100},
						Chest:   parser.HitGroupBucket{Hits: 3, Damage: 90},
						Stomach: parser.HitGroupBucket{Hits: 2, Damage: 68},
						Arms:    parser.HitGroupBucket{Hits: 1, Damage: 20},
						Legs:    parser.HitGroupBucket{Hits: 3, Damage: 70},
					},
					TR: parser.BodyHitGroups{
						Head:    parser.HitGroupBucket{Hits: 1, Damage: 100},
						Chest:   parser.HitGroupBucket{Hits: 1, Damage: 30},
						Stomach: parser.HitGroupBucket{Hits: 4, Damage: 132},
						Arms:    parser.HitGroupBucket{Hits: 1, Damage: 20},
						Legs:    parser.HitGroupBucket{Hits: 3, Damage: 70},
					},
				},
				FlashStats: &parser.SideFlashMetrics{
					All: parser.FlashMetrics{EnemiesFlashed: 14, TeamFlashed: 2, FlashAssists: 4},
					CT:  parser.FlashMetrics{EnemiesFlashed: 6, TeamFlashed: 1, FlashAssists: 2},
					TR:  parser.FlashMetrics{EnemiesFlashed: 8, TeamFlashed: 1, FlashAssists: 2},
				},
				RoundPhases: &parser.SideRoundPhases{
					All: parser.PhaseKillsDeaths{
						EarlyKills: 3, EarlyDeaths: 5,
						MidKills: 9, MidDeaths: 6,
						LateKills: 7, LateDeaths: 4,
					},
					CT: parser.PhaseKillsDeaths{
						EarlyKills: 1, EarlyDeaths: 2,
						MidKills: 5, MidDeaths: 3,
						LateKills: 4, LateDeaths: 2,
					},
					TR: parser.PhaseKillsDeaths{
						EarlyKills: 2, EarlyDeaths: 3,
						MidKills: 4, MidDeaths: 3,
						LateKills: 3, LateDeaths: 2,
					},
				},
				WeaponStats: &parser.SideWeaponStats{
					All: parser.WeaponCategoryMap{
						Rifle:  parser.WeaponCategoryStat{Kills: 10, Deaths: 7, Headshots: 5, Damage: 1050, Hits: 24, Shots: 80, OpeningKills: 2, OpeningDeaths: 1, RoundsUsed: 14},
						Sniper: parser.WeaponCategoryStat{Kills: 5, Deaths: 2, Headshots: 1, Damage: 510, Hits: 6, Shots: 10, OpeningKills: 1, OpeningDeaths: 0, RoundsUsed: 6},
						Pistol: parser.WeaponCategoryStat{Kills: 4, Deaths: 6, Headshots: 2, Damage: 240, Hits: 9, Shots: 30, OpeningKills: 0, OpeningDeaths: 2, RoundsUsed: 4},
					},
					CT: parser.WeaponCategoryMap{
						Sniper: parser.WeaponCategoryStat{Kills: 5, Deaths: 2, Headshots: 1, Damage: 510, Hits: 6, Shots: 10, OpeningKills: 1, OpeningDeaths: 0, RoundsUsed: 6},
						Rifle:  parser.WeaponCategoryStat{Kills: 3, Deaths: 3, Headshots: 1, Damage: 320, Hits: 8, Shots: 25, RoundsUsed: 4},
					},
					TR: parser.WeaponCategoryMap{
						Rifle:  parser.WeaponCategoryStat{Kills: 7, Deaths: 4, Headshots: 4, Damage: 730, Hits: 16, Shots: 55, OpeningKills: 2, OpeningDeaths: 1, RoundsUsed: 10},
						Pistol: parser.WeaponCategoryStat{Kills: 4, Deaths: 6, Headshots: 2, Damage: 240, Hits: 9, Shots: 30, OpeningKills: 0, OpeningDeaths: 2, RoundsUsed: 4},
					},
				},
			},
		},
	}

	if _, err := SaveAndIndexParsedDemo(baseDir, parsed); err != nil {
		t.Fatalf("erro indexando demo v3: %v", err)
	}
	_, _, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		t.Fatalf("erro obtendo layout: %v", err)
	}

	ovAll, err := GetCoachOverview(dbPath, "76561198000000999", "", "all")
	if err != nil {
		t.Fatalf("erro em GetCoachOverview(all): %v", err)
	}
	if ovAll.HitgroupStats == nil || !ovAll.HitgroupStats.HasData {
		t.Fatalf("esperava HitgroupStats com dados: %+v", ovAll.HitgroupStats)
	}
	if ovAll.HitgroupStats.TotalHits != 20 || ovAll.HitgroupStats.TotalDamage != 700 {
		t.Fatalf("totais de hitgroup inesperados: %+v", ovAll.HitgroupStats)
	}
	// 12/20 (60%) em estômago+pernas -> insight deve alertar mira baixa
	if ovAll.HitgroupStats.InsightTone != "attention" {
		t.Fatalf("esperava InsightTone=attention para mira baixa: %+v", ovAll.HitgroupStats)
	}
	if math.Abs(ovAll.HitgroupStats.Regions[0].HitPct-10.0) > 0.01 {
		t.Fatalf("esperava 10%% na cabeça, obtido %.2f%%", ovAll.HitgroupStats.Regions[0].HitPct)
	}

	if ovAll.FlashSummary == nil || !ovAll.FlashSummary.HasData {
		t.Fatalf("esperava FlashSummary com dados: %+v", ovAll.FlashSummary)
	}
	if ovAll.FlashSummary.EnemiesFlashed != 14 || ovAll.FlashSummary.TeamFlashed != 2 || ovAll.FlashSummary.FlashAssists != 4 {
		t.Fatalf("flash stats inesperados: %+v", ovAll.FlashSummary)
	}
	if ovAll.FlashSummary.UtilLostTotal != 3 || ovAll.FlashSummary.UtilLostDeaths != 2 {
		t.Fatalf("sobras na morte inesperadas: %+v", ovAll.FlashSummary)
	}

	if ovAll.RoundPhases == nil || !ovAll.RoundPhases.HasData {
		t.Fatalf("esperava RoundPhases com dados: %+v", ovAll.RoundPhases)
	}
	if ovAll.RoundPhases.Phases[0].Diff != -2 || ovAll.RoundPhases.Phases[1].Diff != 3 || ovAll.RoundPhases.Phases[2].Diff != 3 {
		t.Fatalf("diffs por fase inesperados: %+v", ovAll.RoundPhases.Phases)
	}
	if ovAll.WeaponStats == nil || !ovAll.WeaponStats.HasData || len(ovAll.WeaponStats.Categories) != 3 {
		t.Fatalf("WeaponStats(all) inesperado: %+v", ovAll.WeaponStats)
	}
	if ovAll.WeaponStats.Categories[0].Key != "rifle" || ovAll.WeaponStats.TopCategory != "Rifle" {
		t.Fatalf("esperava Rifle em 1º no all: %+v", ovAll.WeaponStats.Categories)
	}
	if math.Abs(ovAll.WeaponStats.Categories[0].HeadshotPct-50.0) > 0.01 || math.Abs(ovAll.WeaponStats.Categories[0].AccuracyPct-30.0) > 0.01 {
		t.Fatalf("HS%%/precisão de Rifle inesperados: %+v", ovAll.WeaponStats.Categories[0])
	}

	// Verifica filtro CT
	ovCT, err := GetCoachOverview(dbPath, "76561198000000999", "", "ct")
	if err != nil {
		t.Fatalf("erro em GetCoachOverview(ct): %v", err)
	}
	if ovCT.HitgroupStats.TotalHits != 10 || ovCT.FlashSummary.EnemiesFlashed != 6 || ovCT.RoundPhases.Phases[0].Kills != 1 {
		t.Fatalf("recorte CT inesperado: hit=%+v flash=%+v phases=%+v", ovCT.HitgroupStats, ovCT.FlashSummary, ovCT.RoundPhases)
	}
	if ovCT.WeaponStats == nil || !ovCT.WeaponStats.HasData || ovCT.WeaponStats.Categories[0].Key != "sniper" {
		t.Fatalf("esperava Sniper em 1º no CT: %+v", ovCT.WeaponStats)
	}

	// Verifica reforço de Suporte em ComputeRoleAffinity com flashes
	withoutFlash := ComputeRoleAffinity(RoleAffinityInput{
		Side: "all", Rounds: 24, Kills: 16, Deaths: 15, Assists: 8,
		AvgADR: 72, HasADR: true, HeadRate: 0.34, HasHeadRate: true,
	})
	withFlash := ComputeRoleAffinity(RoleAffinityInput{
		Side: "all", Rounds: 24, Kills: 16, Deaths: 15, Assists: 8,
		AvgADR: 72, HasADR: true, HeadRate: 0.34, HasHeadRate: true,
		EnemiesFlashed: 18, FlashAssists: 5, HasFlashStats: true,
	})
	if withFlash.SupportPct <= withoutFlash.SupportPct {
		t.Fatalf("esperava aumento de SupportPct com flashes reais: sem=%d%% com=%d%%", withoutFlash.SupportPct, withFlash.SupportPct)
	}
}
