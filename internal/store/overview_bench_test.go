package store

import (
	"fmt"
	"testing"

	"cs2evolution/internal/parser"
)

func BenchmarkGetCoachOverview(b *testing.B) {
	baseDir := b.TempDir()
	b.Cleanup(CloseAllDBs)
	maps := []string{"de_mirage", "de_inferno", "de_dust2", "de_nuke", "de_ancient"}
	focusSID := "76561198000001000"

	for d := 0; d < 15; d++ {
		mapName := maps[d%len(maps)]
		sha := fmt.Sprintf("%064x", d+1)
		players := make([]parser.ParsedPlayer, 0, 5)
		for p := 0; p < 5; p++ {
			sid := fmt.Sprintf("7656119800000100%d", p)
			players = append(players, parser.ParsedPlayer{
				SteamID64:         sid,
				Name:              fmt.Sprintf("Player%d", p),
				RoundsPlayed:      24,
				RoundsWon:         13,
				RoundsLost:        11,
				CTRoundsPlayed:    12,
				CTRoundsWon:       7,
				CTKills:           10,
				CTDeaths:          7,
				CTAssists:         3,
				CTOpeningKills:    2,
				CTOpeningDeaths:   1,
				TRRoundsPlayed:    12,
				TRRoundsWon:       6,
				TRKills:           9,
				TRDeaths:          8,
				TRAssists:         3,
				TROpeningKills:    1,
				TROpeningDeaths:   2,
				Kills:             19,
				Deaths:            15,
				Assists:           6,
				DamageDealt:       1920,
				DamageTaken:       1650,
				HitsTotal:         42,
				HeadHits:          14,
				LegHits:           5,
				CTBuyRounds:       10,
				CTKitRounds:       8,
				ZeroTeamKitRounds: 0,
				EconRounds:        12,
				MisalignedBuys:    1,
				DeathsWithUtility: 3,
				FlashLost:         2,
				SmokeLost:         1,
				UntradedDeaths:    9,
				BodyHitGroups: &parser.SideBodyHitGroups{
					All: parser.BodyHitGroups{
						Head:    parser.HitGroupBucket{Hits: 10, Damage: 680},
						Chest:   parser.HitGroupBucket{Hits: 14, Damage: 460},
						Stomach: parser.HitGroupBucket{Hits: 8, Damage: 280},
						Arms:    parser.HitGroupBucket{Hits: 5, Damage: 120},
						Legs:    parser.HitGroupBucket{Hits: 5, Damage: 110},
					},
				},
				FlashStats: &parser.SideFlashMetrics{
					All: parser.FlashMetrics{EnemiesFlashed: 12, TeamFlashed: 1, FlashAssists: 3},
				},
				RoundPhases: &parser.SideRoundPhases{
					All: parser.PhaseKillsDeaths{
						EarlyKills: 3, EarlyDeaths: 4,
						MidKills: 9, MidDeaths: 6,
						LateKills: 7, LateDeaths: 5,
					},
				},
				WeaponStats: &parser.SideWeaponStats{
					All: parser.WeaponCategoryMap{
						Rifle:  parser.WeaponCategoryStat{Kills: 12, Deaths: 9, Headshots: 6, Damage: 1240, Hits: 26, Shots: 90, OpeningKills: 2, OpeningDeaths: 2, RoundsUsed: 16},
						Sniper: parser.WeaponCategoryStat{Kills: 3, Deaths: 2, Headshots: 1, Damage: 310, Hits: 4, Shots: 7, RoundsUsed: 4},
						Pistol: parser.WeaponCategoryStat{Kills: 4, Deaths: 4, Headshots: 2, Damage: 370, Hits: 12, Shots: 34, RoundsUsed: 4},
						ByWeapon: map[string]parser.WeaponDetailStat{
							"AK-47":  {Category: "rifle", Kills: 7, Deaths: 5, Headshots: 4, Damage: 720, Hits: 15, Shots: 52, RoundsUsed: 9},
							"M4A1-S": {Category: "rifle", Kills: 5, Deaths: 4, Headshots: 2, Damage: 520, Hits: 11, Shots: 38, RoundsUsed: 7},
							"AWP":    {Category: "sniper", Kills: 3, Deaths: 2, Headshots: 1, Damage: 310, Hits: 4, Shots: 7, RoundsUsed: 4},
							"USP-S":  {Category: "pistol", Kills: 4, Deaths: 4, Headshots: 2, Damage: 370, Hits: 12, Shots: 34, RoundsUsed: 4},
						},
					},
				},
				BuyTiers: &parser.SideBuyTierStats{
					All: parser.BuyTierMap{
						Eco:   parser.BuyTierStat{RoundsPlayed: 3, RoundsWon: 1, Kills: 2, Deaths: 3, Damage: 190},
						Force: parser.BuyTierStat{RoundsPlayed: 5, RoundsWon: 2, Kills: 4, Deaths: 4, Damage: 380},
						Full:  parser.BuyTierStat{RoundsPlayed: 16, RoundsWon: 10, Kills: 13, Deaths: 8, Damage: 1350},
					},
				},
				ZoneDeaths:   map[string]int{"Mid": 5, "A Site": 4, "B Site": 3},
				ZoneUntraded: map[string]int{"Mid": 4, "A Site": 2},
				TradeEvidence: []parser.ParsedEvidence{
					{Round: 3, Tick: 14000, Context: "Mid"},
					{Round: 7, Tick: 41000, Context: "Mid"},
					{Round: 12, Tick: 76000, Context: "A Site"},
				},
				OpeningEvidence: []parser.ParsedEvidence{
					{Round: 5, Tick: 26000, Context: "Mid"},
				},
			})
		}

		parsed := &parser.ParsedDemo{
			SchemaVersion: parser.NativeSchemaVersion,
			DemoSHA256:    sha,
			SourceFile:    fmt.Sprintf("bench_%02d_%s.dem", d+1, mapName),
			Map:           mapName,
			Tickrate:      64,
			RoundsTotal:   24,
			ScoreCT:       13,
			ScoreTR:       11,
			SitePlants:    map[string]int{"A": 6, "B": 4},
			Players:       players,
			Positions: []parser.ParsedPositionEvent{
				{Type: "death", Side: "CT", SteamID64: focusSID, Label: "Mid", Round: 3, X: 0, Y: 0, Z: 0},
				{Type: "plant", Side: "TR", SteamID64: focusSID, Label: "Plant A", Round: 4, X: 200, Y: -200, Z: 0},
			},
		}
		if _, err := SaveAndIndexParsedDemo(baseDir, parsed); err != nil {
			b.Fatalf("erro indexando demo de benchmark %d: %v", d+1, err)
		}
	}

	_, _, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		b.Fatalf("erro layout: %v", err)
	}

	b.ResetTimer()
	for i := 0; i < b.N; i++ {
		if _, err := GetCoachOverview(dbPath, focusSID, "", "all"); err != nil {
			b.Fatalf("erro em GetCoachOverview: %v", err)
		}
	}
}
