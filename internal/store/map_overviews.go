package store

import (
	"encoding/json"
	"fmt"
	"math"
	"os"
	"path/filepath"
	"sort"
	"strings"
	"sync"

	"cs2evolution/internal/parser"
)

// RadarCanvasSize é a resolução de referência (1024×1024) usada pelos arquivos
// resource/overviews/*.txt do CS2 e pela convenção do demoinfocs-golang.
const RadarCanvasSize = 1024.0

// VerticalSection descreve um andar de radar por faixa de altitude (eixo Z),
// seguindo o bloco `verticalsections` de resource/overviews/*.txt (ex.: de_nuke).
type VerticalSection struct {
	Name        string  `json:"name"`
	AltitudeMin float64 `json:"altitudeMin"`
	AltitudeMax float64 `json:"altitudeMax"`
}

// MapOverview armazena os metadados oficiais de projeção do radar 2D de um mapa.
type MapOverview struct {
	Map              string            `json:"map"`
	PosX             float64           `json:"posX"`
	PosY             float64           `json:"posY"`
	Scale            float64           `json:"scale"`
	VerticalSections []VerticalSection `json:"verticalSections,omitempty"`
}

// Metadados locais no formato de resource/overviews/*.txt (CS2), sem ler a instalação do jogo.
var mapOverviews = map[string]MapOverview{
	"de_mirage": {
		Map:   "de_mirage",
		PosX:  -3230,
		PosY:  1713,
		Scale: 5.0,
	},
	"de_inferno": {
		Map:   "de_inferno",
		PosX:  -2087,
		PosY:  3870,
		Scale: 4.9,
	},
	"de_dust2": {
		Map:   "de_dust2",
		PosX:  -2476,
		PosY:  3239,
		Scale: 4.4,
	},
	"de_nuke": {
		Map:   "de_nuke",
		PosX:  -3453,
		PosY:  2887,
		Scale: 7.0,
		VerticalSections: []VerticalSection{
			{Name: "lower", AltitudeMin: -10000, AltitudeMax: -495},
			{Name: "upper", AltitudeMin: -495, AltitudeMax: 10000},
		},
	},
	"de_ancient": {
		Map:   "de_ancient",
		PosX:  -2953,
		PosY:  2164,
		Scale: 5.0,
	},
}

func cloneMapOverview(src MapOverview) MapOverview {
	out := src
	if len(src.VerticalSections) > 0 {
		out.VerticalSections = make([]VerticalSection, len(src.VerticalSections))
		copy(out.VerticalSections, src.VerticalSections)
	} else {
		out.VerticalSections = []VerticalSection{}
	}
	return out
}

// GetMapOverview retorna os metadados oficiais de overview para o mapa informado.
func GetMapOverview(mapName string) (MapOverview, bool) {
	key := strings.ToLower(strings.TrimSpace(mapName))
	ov, ok := mapOverviews[key]
	if !ok {
		return MapOverview{}, false
	}
	return cloneMapOverview(ov), true
}

// ListSupportedMapOverviews retorna todos os mapas suportados em ordem alfabética determinística.
func ListSupportedMapOverviews() []MapOverview {
	keys := make([]string, 0, len(mapOverviews))
	for k := range mapOverviews {
		keys = append(keys, k)
	}
	sort.Strings(keys)

	out := make([]MapOverview, 0, len(keys))
	for _, k := range keys {
		out = append(out, cloneMapOverview(mapOverviews[k]))
	}
	return out
}

func resolveOverviewFloor(ov MapOverview, z float64) string {
	if len(ov.VerticalSections) == 0 {
		return "default"
	}
	for _, sec := range ov.VerticalSections {
		if z >= sec.AltitudeMin && z < sec.AltitudeMax {
			return sec.Name
		}
	}
	// Fallback seguro nos extremos exatos fora das faixas declaradas.
	lowest := ov.VerticalSections[0]
	highest := ov.VerticalSections[0]
	for _, sec := range ov.VerticalSections[1:] {
		if sec.AltitudeMin < lowest.AltitudeMin {
			lowest = sec
		}
		if sec.AltitudeMax > highest.AltitudeMax {
			highest = sec
		}
	}
	if z < lowest.AltitudeMin {
		return lowest.Name
	}
	return highest.Name
}

func isFinite(v float64) bool {
	return !math.IsNaN(v) && !math.IsInf(v, 0)
}

// WorldToRadarPixels converte coordenadas de mundo (x, y, z) para pixels no canvas 1024×1024
// seguindo a fórmula oficial:
//
//	pixelX = (x - pos_x) / scale
//	pixelY = (pos_y - y) / scale
func WorldToRadarPixels(mapName string, x, y, z float64) (pixelX, pixelY float64, floor string, ok bool) {
	if !isFinite(x) || !isFinite(y) || !isFinite(z) {
		return 0, 0, "", false
	}
	ov, exists := GetMapOverview(mapName)
	if !exists || ov.Scale <= 0 {
		return 0, 0, "", false
	}
	pixelX = (x - ov.PosX) / ov.Scale
	pixelY = (ov.PosY - y) / ov.Scale
	floor = resolveOverviewFloor(ov, z)
	return pixelX, pixelY, floor, true
}

// WorldToRadar converte coordenadas de mundo (x, y, z) para coordenadas normalizadas
// de radar (u, v) na escala 0.0–1.0 (pixel / 1024.0) e identifica o andar (`floor`).
func WorldToRadar(mapName string, x, y, z float64) (u, v float64, floor string, ok bool) {
	pixelX, pixelY, resolvedFloor, valid := WorldToRadarPixels(mapName, x, y, z)
	if !valid {
		return 0, 0, "", false
	}
	return pixelX / RadarCanvasSize, pixelY / RadarCanvasSize, resolvedFloor, true
}

// RadarPoint representa um evento posicional real já convertido para (u, v) normalizado (0.0–1.0).
type RadarPoint struct {
	U       float64 `json:"u"`
	V       float64 `json:"v"`
	Floor   string  `json:"floor"` // "default" | "upper" | "lower"
	Type    string  `json:"type"`  // "spawn_ct" | "spawn_tr" | "death" | "plant"
	Side    string  `json:"side,omitempty"`
	SteamID string  `json:"steamId,omitempty"`
	Label   string  `json:"label,omitempty"`
	Round   int     `json:"round,omitempty"`
}

// RadarDemoOption identifica uma demo disponível com coordenadas posicionais para o mapa.
type RadarDemoOption struct {
	DemoSHA256  string `json:"demoSha256"`
	SourceFile  string `json:"sourceFile"`
	PointsCount int  `json:"pointsCount"`
	HasSteamID  bool `json:"hasSteamId"`
}

// RadarValidationOverlay reúne pontos reais projetados com WorldToRadar para conferência visual do PNG.
type RadarValidationOverlay struct {
	MapName                   string            `json:"mapName"`
	DemoSHA256                string            `json:"demoSha256,omitempty"`
	SourceFile                string            `json:"sourceFile,omitempty"`
	TotalFound                int               `json:"totalFound"`
	LegacyDemosWithoutSteamID int               `json:"legacyDemosWithoutSteamId"`
	Points                    []RadarPoint      `json:"points"`
	AvailableDemos            []RadarDemoOption `json:"availableDemos"`
	Note                      string            `json:"note,omitempty"`
}

func demoHasDeathSteamID(points []RadarPoint) bool {
	hasDeaths := false
	for _, pt := range points {
		if pt.Type == "death" {
			hasDeaths = true
			if strings.TrimSpace(pt.SteamID) != "" {
				return true
			}
		}
	}
	return !hasDeaths
}

// ProjectParsedPositions converte todos os eventos posicionais de um ParsedDemo usando WorldToRadar.
func ProjectParsedPositions(parsed *parser.ParsedDemo) RadarValidationOverlay {
	if parsed == nil {
		return RadarValidationOverlay{
			Points:         []RadarPoint{},
			AvailableDemos: []RadarDemoOption{},
			Note:           "Demo inválida para projeção.",
		}
	}
	pts := []RadarPoint{}
	for _, ev := range parsed.Positions {
		u, v, floor, ok := WorldToRadar(parsed.Map, ev.X, ev.Y, ev.Z)
		if !ok {
			continue
		}
		pts = append(pts, RadarPoint{
			U:       u,
			V:       v,
			Floor:   floor,
			Type:    ev.Type,
			Side:    ev.Side,
			SteamID: ev.SteamID64,
			Label:   ev.Label,
			Round:   ev.Round,
		})
	}
	hasSteamID := demoHasDeathSteamID(pts)
	legacyCount := 0
	note := ""
	demos := []RadarDemoOption{}
	if len(pts) == 0 {
		note = "Esta demo ainda não possui coordenadas salvas. Reimporte a demo para capturar spawns, plants e mortes."
	} else {
		if !hasSteamID {
			legacyCount = 1
		}
		demos = append(demos, RadarDemoOption{
			DemoSHA256:  parsed.DemoSHA256,
			SourceFile:  parsed.SourceFile,
			PointsCount: len(pts),
			HasSteamID:  hasSteamID,
		})
	}
	return RadarValidationOverlay{
		MapName:                   strings.ToLower(strings.TrimSpace(parsed.Map)),
		DemoSHA256:                parsed.DemoSHA256,
		SourceFile:                parsed.SourceFile,
		TotalFound:                len(pts),
		LegacyDemosWithoutSteamID: legacyCount,
		Points:                    pts,
		AvailableDemos:            demos,
		Note:                      note,
	}
}

type parsedPositionsOnly struct {
	DemoSHA256 string                       `json:"demo_sha256"`
	SourceFile string                       `json:"source_file"`
	Map        string                       `json:"map"`
	Positions  []parser.ParsedPositionEvent `json:"positions"`
}

type radarCacheEntry struct {
	modTimeNano int64
	size        int64
	hasPoints   bool
	option      RadarDemoOption
	overlay     RadarValidationOverlay
}

var (
	radarCacheMu sync.RWMutex
	radarCache   = map[string]radarCacheEntry{}
)

func loadCachedParsedPositions(jsonPath string, needOverlay bool) (radarCacheEntry, bool) {
	info, err := os.Stat(jsonPath)
	if err != nil {
		radarCacheMu.Lock()
		delete(radarCache, jsonPath)
		radarCacheMu.Unlock()
		return radarCacheEntry{}, false
	}
	modTimeNano := info.ModTime().UnixNano()
	size := info.Size()

	radarCacheMu.RLock()
	cached, ok := radarCache[jsonPath]
	radarCacheMu.RUnlock()
	if ok && cached.modTimeNano == modTimeNano && cached.size == size {
		if !needOverlay || len(cached.overlay.Points) > 0 || !cached.hasPoints {
			return cached, true
		}
	}

	raw, rErr := os.ReadFile(jsonPath)
	if rErr != nil {
		return radarCacheEntry{}, false
	}
	var slim parsedPositionsOnly
	if uErr := json.Unmarshal(raw, &slim); uErr != nil {
		return radarCacheEntry{}, false
	}

	entry := radarCacheEntry{
		modTimeNano: modTimeNano,
		size:        size,
	}
	if len(slim.Positions) == 0 {
		radarCacheMu.Lock()
		radarCache[jsonPath] = entry
		radarCacheMu.Unlock()
		return entry, true
	}

	if needOverlay {
		ov := ProjectParsedPositions(&parser.ParsedDemo{
			DemoSHA256: slim.DemoSHA256,
			SourceFile: slim.SourceFile,
			Map:        slim.Map,
			Positions:  slim.Positions,
		})
		if len(ov.Points) > 0 {
			entry.hasPoints = true
			entry.overlay = ov
			entry.option = ov.AvailableDemos[0]
		}
	} else {
		validCount := 0
		hasDeaths := false
		hasDeathSteamID := false
		for _, ev := range slim.Positions {
			if _, _, _, valid := WorldToRadar(slim.Map, ev.X, ev.Y, ev.Z); !valid {
				continue
			}
			validCount++
			if ev.Type == "death" {
				hasDeaths = true
				if strings.TrimSpace(ev.SteamID64) != "" {
					hasDeathSteamID = true
				}
			}
		}
		if validCount > 0 {
			entry.hasPoints = true
			entry.option = RadarDemoOption{
				DemoSHA256:  slim.DemoSHA256,
				SourceFile:  slim.SourceFile,
				PointsCount: validCount,
				HasSteamID:  !hasDeaths || hasDeathSteamID,
			}
		}
	}

	radarCacheMu.Lock()
	radarCache[jsonPath] = entry
	radarCacheMu.Unlock()
	return entry, true
}

// GetMapMovementPoints lê eventos posicionais das partidas salvas em parsed/<sha256>.json
// para o mapa informado. Quando demoSHA256 é vazio, consolida todas as demos do mapa com posições.
func GetMapMovementPoints(dbPath string, mapName string, demoSHA256 string) (RadarValidationOverlay, error) {
	normMap := strings.ToLower(strings.TrimSpace(mapName))
	targetSHA := strings.TrimSpace(demoSHA256)
	if normMap == "" {
		return RadarValidationOverlay{
			Points:         []RadarPoint{},
			AvailableDemos: []RadarDemoOption{},
			Note:           "Mapa não informado.",
		}, nil
	}
	if _, ok := GetMapOverview(normMap); !ok {
		return RadarValidationOverlay{
			MapName:        normMap,
			Points:         []RadarPoint{},
			AvailableDemos: []RadarDemoOption{},
			Note:           fmt.Sprintf("Mapa '%s' ainda não possui metadados de overview (pos_x/pos_y/scale).", normMap),
		}, nil
	}

	db, dataDir, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return RadarValidationOverlay{}, err
	}
	defer db.Close()

	rows, err := db.Query(`
		SELECT DISTINCT demo_sha256
		FROM matches
		WHERE LOWER(map) = ?
		ORDER BY ingested_at DESC`,
		normMap,
	)
	if err != nil {
		return RadarValidationOverlay{}, err
	}
	shas := []string{}
	for rows.Next() {
		var sha string
		if err := rows.Scan(&sha); err == nil && strings.TrimSpace(sha) != "" {
			shas = append(shas, strings.TrimSpace(sha))
		}
	}
	_ = rows.Close()

	if len(shas) == 0 {
		return RadarValidationOverlay{
			MapName:        normMap,
			Points:         []RadarPoint{},
			AvailableDemos: []RadarDemoOption{},
			Note:           fmt.Sprintf("Nenhuma demo de %s encontrada no histórico local.", normMap),
		}, nil
	}

	parsedDir := filepath.Join(dataDir, ParsedFolderName)
	sawAnyJSON := false
	available := []RadarDemoOption{}
	combined := []RadarPoint{}
	legacyCount := 0
	var selectedOverlay *RadarValidationOverlay

	for _, sha := range shas {
		isTarget := targetSHA != "" && strings.EqualFold(sha, targetSHA)
		needOverlay := targetSHA == "" || isTarget
		jsonPath := filepath.Join(parsedDir, sha+".json")
		entry, ok := loadCachedParsedPositions(jsonPath, needOverlay)
		if !ok {
			continue
		}
		sawAnyJSON = true
		if !entry.hasPoints {
			continue
		}
		available = append(available, entry.option)
		if targetSHA != "" {
			if isTarget {
				cp := entry.overlay
				selectedOverlay = &cp
			}
		} else {
			if !entry.option.HasSteamID {
				legacyCount++
			}
			combined = append(combined, entry.overlay.Points...)
		}
	}

	if targetSHA != "" {
		if selectedOverlay != nil {
			selectedOverlay.AvailableDemos = available
			return *selectedOverlay, nil
		}
		return RadarValidationOverlay{
			MapName:        normMap,
			DemoSHA256:     targetSHA,
			Points:         []RadarPoint{},
			AvailableDemos: available,
			Note:           fmt.Sprintf("A partida selecionada em %s não possui coordenadas salvas.", normMap),
		}, nil
	}

	if len(combined) > 0 {
		sourceLabel := available[0].SourceFile
		demoSHA := available[0].DemoSHA256
		if len(available) > 1 {
			sourceLabel = fmt.Sprintf("%d partidas consolidadas", len(available))
			demoSHA = ""
		}
		return RadarValidationOverlay{
			MapName:                   normMap,
			DemoSHA256:                demoSHA,
			SourceFile:                sourceLabel,
			TotalFound:                len(combined),
			LegacyDemosWithoutSteamID: legacyCount,
			Points:                    combined,
			AvailableDemos:            available,
		}, nil
	}

	note := fmt.Sprintf("Demos de %s encontradas não possuem coordenadas salvas. Reimporte uma demo de %s para visualizar a movimentação.", normMap, normMap)
	if !sawAnyJSON {
		note = fmt.Sprintf("JSON em parsed/ não encontrado para %s. Reimporte a demo para visualizar a movimentação.", normMap)
	}
	return RadarValidationOverlay{
		MapName:        normMap,
		Points:         []RadarPoint{},
		AvailableDemos: available,
		Note:           note,
	}, nil
}
