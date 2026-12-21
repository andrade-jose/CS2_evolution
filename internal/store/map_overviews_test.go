package store

import (
	"math"
	"path/filepath"
	"testing"

	"cs2evolution/internal/parser"
)

func almostEqual(a, b, eps float64) bool {
	return math.Abs(a-b) <= eps
}

func TestWorldToRadarOriginAndCorners(t *testing.T) {
	overviews := ListSupportedMapOverviews()
	if len(overviews) != 5 {
		t.Fatalf("esperava 5 mapas suportados, obtido %d", len(overviews))
	}

	const eps = 1e-9
	for _, ov := range overviews {
		// Canto superior esquerdo: (pos_x, pos_y) -> (0, 0)
		u, v, floor, ok := WorldToRadar(ov.Map, ov.PosX, ov.PosY, 0)
		if !ok {
			t.Fatalf("%s: esperava ok=true na origem", ov.Map)
		}
		if !almostEqual(u, 0, eps) || !almostEqual(v, 0, eps) {
			t.Fatalf("%s: origem esperada (0, 0), obtido (%.6f, %.6f)", ov.Map, u, v)
		}
		if ov.Map == "de_nuke" && floor != "upper" {
			t.Fatalf("de_nuke z=0 deveria ser upper, obtido %q", floor)
		}
		if ov.Map != "de_nuke" && floor != "default" {
			t.Fatalf("%s deveria retornar floor=default, obtido %q", ov.Map, floor)
		}

		// Centro do canvas 1024x1024 -> (0.5, 0.5)
		midX := ov.PosX + 512.0*ov.Scale
		midY := ov.PosY - 512.0*ov.Scale
		u, v, _, ok = WorldToRadar(ov.Map, midX, midY, 0)
		if !ok || !almostEqual(u, 0.5, eps) || !almostEqual(v, 0.5, eps) {
			t.Fatalf("%s: centro esperado (0.5, 0.5), obtido (%.6f, %.6f) ok=%v", ov.Map, u, v, ok)
		}

		// Canto inferior direito do canvas 1024x1024 -> (1.0, 1.0)
		endX := ov.PosX + RadarCanvasSize*ov.Scale
		endY := ov.PosY - RadarCanvasSize*ov.Scale
		u, v, _, ok = WorldToRadar(ov.Map, endX, endY, 0)
		if !ok || !almostEqual(u, 1.0, eps) || !almostEqual(v, 1.0, eps) {
			t.Fatalf("%s: canto inferior direito esperado (1, 1), obtido (%.6f, %.6f) ok=%v", ov.Map, u, v, ok)
		}
	}
}

func TestWorldToRadarKnownPoints(t *testing.T) {
	cases := []struct {
		mapName string
		x, y, z float64
		wantU   float64
		wantV   float64
		floor   string
	}{
		// Normalização de nome (espaços / maiúsculas) + ponto (0,0) em de_mirage
		{
			mapName: " DE_MIRAGE ",
			x:       0, y: 0, z: 0,
			wantU: 3230.0 / 5.0 / 1024.0,
			wantV: 1713.0 / 5.0 / 1024.0,
			floor: "default",
		},
		{
			mapName: "de_inferno",
			x:       0, y: 0, z: 0,
			wantU: 2087.0 / 4.9 / 1024.0,
			wantV: 3870.0 / 4.9 / 1024.0,
			floor: "default",
		},
		{
			mapName: "de_dust2",
			x:       0, y: 0, z: 0,
			wantU: 2476.0 / 4.4 / 1024.0,
			wantV: 3239.0 / 4.4 / 1024.0,
			floor: "default",
		},
		{
			mapName: "de_ancient",
			x:       0, y: 0, z: 0,
			wantU: 2953.0 / 5.0 / 1024.0,
			wantV: 2164.0 / 5.0 / 1024.0,
			floor: "default",
		},
	}

	const eps = 1e-9
	for _, tc := range cases {
		u, v, floor, ok := WorldToRadar(tc.mapName, tc.x, tc.y, tc.z)
		if !ok {
			t.Fatalf("%s: esperava ok=true", tc.mapName)
		}
		if !almostEqual(u, tc.wantU, eps) || !almostEqual(v, tc.wantV, eps) || floor != tc.floor {
			t.Fatalf("%s: obtido (%.6f, %.6f, %q), esperado (%.6f, %.6f, %q)",
				tc.mapName, u, v, floor, tc.wantU, tc.wantV, tc.floor)
		}
	}
}

func TestWorldToRadarNukeVerticalSections(t *testing.T) {
	cases := []struct {
		z         float64
		wantFloor string
	}{
		{-12000, "lower"}, // abaixo de AltitudeMin extremo -> fallback seguro
		{-700, "lower"},
		{-495.1, "lower"},
		{-495.0, "upper"},
		{-100, "upper"},
		{15000, "upper"}, // acima de AltitudeMax extremo -> fallback seguro
	}

	for _, tc := range cases {
		u, v, floor, ok := WorldToRadar("de_nuke", -3453, 2887, tc.z)
		if !ok {
			t.Fatalf("de_nuke z=%.1f: esperava ok=true", tc.z)
		}
		if !almostEqual(u, 0, 1e-9) || !almostEqual(v, 0, 1e-9) {
			t.Fatalf("de_nuke z=%.1f: esperava (0, 0), obtido (%.6f, %.6f)", tc.z, u, v)
		}
		if floor != tc.wantFloor {
			t.Fatalf("de_nuke z=%.1f: esperava floor=%q, obtido %q", tc.z, tc.wantFloor, floor)
		}
	}
}

func TestWorldToRadarUnknownAndInvalidInputs(t *testing.T) {
	if _, _, _, ok := WorldToRadar("de_inexistente", 0, 0, 0); ok {
		t.Fatal("esperava ok=false para mapa inexistente")
	}
	if _, _, _, ok := WorldToRadar("de_mirage", math.NaN(), 0, 0); ok {
		t.Fatal("esperava ok=false para x=NaN")
	}
	if _, _, _, ok := WorldToRadar("de_mirage", 0, math.Inf(1), 0); ok {
		t.Fatal("esperava ok=false para y=+Inf")
	}
	if _, _, _, ok := WorldToRadar("de_nuke", 0, 0, math.Inf(-1)); ok {
		t.Fatal("esperava ok=false para z=-Inf")
	}
}

func TestProjectParsedPositionsAndGetMapRadarPoints(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	dbPath := filepath.Join(baseDir, DBFileName)

	// Mapa sem demo salva retorna lista vazia não-nula + nota amigável
	empty, err := GetMapMovementPoints(dbPath, "de_mirage", "")
	if err != nil {
		t.Fatalf("erro inesperado em mapa vazio: %v", err)
	}
	if empty.Points == nil || len(empty.Points) != 0 || empty.Note == "" {
		t.Fatalf("esperava overlay vazio com nota explicativa: %+v", empty)
	}

	// Demo de de_nuke com pontos em upper (z=-100) e lower (z=-700)
	parsed := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee",
		SourceFile:    "nuke_pos.dem",
		Map:           "de_nuke",
		Tickrate:      64,
		RoundsTotal:   2,
		ScoreCT:       1,
		ScoreTR:       1,
		Positions: []parser.ParsedPositionEvent{
			{Type: "spawn_ct", Side: "CT", Label: "Spawn CT", Round: 1, X: 2500, Y: -400, Z: -100},
			{Type: "spawn_tr", Side: "TR", Label: "Spawn TR", Round: 1, X: -1800, Y: -1000, Z: -100},
			{Type: "plant", Side: "TR", Label: "Plant B", Round: 1, X: 600, Y: -1000, Z: -700},
			{Type: "death", Side: "CT", Label: "Bomb A", Round: 2, X: 500, Y: -900, Z: -400},
		},
		Players: []parser.ParsedPlayer{
			{SteamID64: "76561198000000555", Name: "RadarTester", RoundsPlayed: 2, Kills: 1, Deaths: 1},
		},
	}

	if _, err := SaveAndIndexParsedDemo(baseDir, parsed); err != nil {
		t.Fatalf("erro salvando demo de teste: %v", err)
	}

	ov, err := GetMapMovementPoints(dbPath, "de_nuke", "")
	if err != nil {
		t.Fatalf("erro em GetMapMovementPoints(de_nuke): %v", err)
	}
	if ov.TotalFound != 4 || len(ov.Points) != 4 || ov.SourceFile != "nuke_pos.dem" {
		t.Fatalf("overlay inesperado: %+v", ov)
	}
	if ov.Points[0].Type != "spawn_ct" || ov.Points[0].Floor != "upper" {
		t.Fatalf("spawn_ct esperado no upper: %+v", ov.Points[0])
	}
	if ov.Points[2].Type != "plant" || ov.Points[2].Floor != "lower" {
		t.Fatalf("plant B esperado no lower: %+v", ov.Points[2])
	}

	// Segunda demo no mesmo mapa valida consolidação e filtro por demoSHA256
	parsed2 := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
		SourceFile:    "nuke_pos_2.dem",
		Map:           "de_nuke",
		Tickrate:      64,
		RoundsTotal:   2,
		ScoreCT:       2,
		ScoreTR:       0,
		Positions: []parser.ParsedPositionEvent{
			{Type: "death", Side: "TR", Label: "Outside", Round: 1, X: -200, Y: -1500, Z: -400},
		},
		Players: []parser.ParsedPlayer{
			{SteamID64: "76561198000000556", Name: "RadarTester2", RoundsPlayed: 2, Kills: 1, Deaths: 1},
		},
	}
	if _, err := SaveAndIndexParsedDemo(baseDir, parsed2); err != nil {
		t.Fatalf("erro salvando segunda demo de teste: %v", err)
	}

	all, err := GetMapMovementPoints(dbPath, "de_nuke", "")
	if err != nil {
		t.Fatalf("erro consolidando demos de_nuke: %v", err)
	}
	if all.TotalFound != 5 || len(all.AvailableDemos) != 2 {
		t.Fatalf("esperava 5 pontos em 2 demos consolidadas: %+v", all)
	}

	onlySecond, err := GetMapMovementPoints(dbPath, "de_nuke", parsed2.DemoSHA256)
	if err != nil {
		t.Fatalf("erro filtrando demo específica: %v", err)
	}
	if onlySecond.TotalFound != 1 || onlySecond.SourceFile != "nuke_pos_2.dem" || len(onlySecond.AvailableDemos) != 2 {
		t.Fatalf("filtro por demoSHA256 inesperado: %+v", onlySecond)
	}
}

func TestGetMapMovementPointsTracksLegacyDemosWithoutSteamID(t *testing.T) {
	baseDir := t.TempDir()
	t.Cleanup(CloseAllDBs)
	dbPath := filepath.Join(baseDir, DBFileName)

	withSteamID := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",
		SourceFile:    "with_sid.dem",
		Map:           "de_mirage",
		Tickrate:      64,
		RoundsTotal:   2,
		ScoreCT:       1,
		ScoreTR:       1,
		Positions: []parser.ParsedPositionEvent{
			{Type: "death", Side: "CT", SteamID64: "76561198000000111", Label: "Mid", Round: 1, X: 0, Y: 0, Z: 0},
		},
		Players: []parser.ParsedPlayer{
			{SteamID64: "76561198000000111", Name: "PlayerA", RoundsPlayed: 2, Deaths: 1},
		},
	}
	legacyNoSteamID := &parser.ParsedDemo{
		SchemaVersion: parser.NativeSchemaVersion,
		DemoSHA256:    "bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb",
		SourceFile:    "legacy_no_sid.dem",
		Map:           "de_mirage",
		Tickrate:      64,
		RoundsTotal:   2,
		ScoreCT:       1,
		ScoreTR:       1,
		Positions: []parser.ParsedPositionEvent{
			{Type: "death", Side: "TR", SteamID64: "", Label: "A Site", Round: 1, X: 100, Y: -100, Z: 0},
		},
		Players: []parser.ParsedPlayer{
			{SteamID64: "76561198000000111", Name: "PlayerA", RoundsPlayed: 2, Deaths: 1},
		},
	}

	if _, err := SaveAndIndexParsedDemo(baseDir, withSteamID); err != nil {
		t.Fatalf("erro salvando demo com steamid: %v", err)
	}
	if _, err := SaveAndIndexParsedDemo(baseDir, legacyNoSteamID); err != nil {
		t.Fatalf("erro salvando demo legada: %v", err)
	}

	all, err := GetMapMovementPoints(dbPath, "de_mirage", "")
	if err != nil {
		t.Fatalf("erro consolidando mirage: %v", err)
	}
	if all.LegacyDemosWithoutSteamID != 1 {
		t.Fatalf("esperava LegacyDemosWithoutSteamID=1, obtido %d", all.LegacyDemosWithoutSteamID)
	}
	byFile := map[string]bool{}
	for _, d := range all.AvailableDemos {
		byFile[d.SourceFile] = d.HasSteamID
	}
	if !byFile["with_sid.dem"] || byFile["legacy_no_sid.dem"] {
		t.Fatalf("flags HasSteamID inesperadas: %+v", all.AvailableDemos)
	}

	onlyNew, err := GetMapMovementPoints(dbPath, "de_mirage", withSteamID.DemoSHA256)
	if err != nil {
		t.Fatalf("erro filtrando demo com steamid: %v", err)
	}
	if onlyNew.LegacyDemosWithoutSteamID != 0 {
		t.Fatalf("esperava LegacyDemosWithoutSteamID=0 para demo nova, obtido %d", onlyNew.LegacyDemosWithoutSteamID)
	}

	onlyLegacy, err := GetMapMovementPoints(dbPath, "de_mirage", legacyNoSteamID.DemoSHA256)
	if err != nil {
		t.Fatalf("erro filtrando demo legada: %v", err)
	}
	if onlyLegacy.LegacyDemosWithoutSteamID != 1 {
		t.Fatalf("esperava LegacyDemosWithoutSteamID=1 para demo legada, obtido %d", onlyLegacy.LegacyDemosWithoutSteamID)
	}
}
