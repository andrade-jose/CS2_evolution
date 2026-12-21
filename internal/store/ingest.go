package store

import (
	"encoding/json"
	"fmt"
	"os"
	"path/filepath"
	"sort"
	"time"

	"cs2evolution/internal/parser"
)

const nativeRulesetVersion = "2.0.0-native"

// IngestResult resume o resultado da importação nativa de 1 arquivo de demo.
type IngestResult struct {
	DemoSHA256     string `json:"demoSha256"`
	FileName       string `json:"fileName"`
	MapName        string `json:"mapName"`
	PlayersIndexed int    `json:"playersIndexed"`
	Skipped        bool   `json:"skipped"`
	JSONPath       string `json:"jsonPath"`
	Note           string `json:"note"`
	Error          string `json:"error,omitempty"`
}

// BatchIngestResult consolida a importação de múltiplos arquivos de uma pasta.
type BatchIngestResult struct {
	Processed int            `json:"processed"`
	Imported  int            `json:"imported"`
	Skipped   int            `json:"skipped"`
	Failed    int            `json:"failed"`
	Results   []IngestResult `json:"results"`
	Errors    []string       `json:"errors,omitempty"`
}

type bundleZone struct {
	Kind          string `json:"kind"`
	Name          string `json:"name"`
	Deaths        int    `json:"deaths"`
	UntradedDeath int    `json:"untraded_deaths"`
	SitePlants    int    `json:"site_plants"`
}

func buildNativeBundle(parsed *parser.ParsedDemo, pl parser.ParsedPlayer) (string, []string, error) {
	rounds := pl.RoundsPlayed
	if rounds <= 0 {
		rounds = parsed.RoundsTotal
	}
	if rounds <= 0 {
		rounds = 1
	}

	adr := float64(pl.DamageDealt) / float64(rounds)
	adrTaken := float64(pl.DamageTaken) / float64(rounds)
	headRate := 0.0
	legsRate := 0.0
	hgStatus := "insufficient_data"
	if pl.HitsTotal >= 5 {
		hgStatus = "ok"
		headRate = float64(pl.HeadHits) / float64(pl.HitsTotal)
		legsRate = float64(pl.LegHits) / float64(pl.HitsTotal)
	}

	kitRate := 0.0
	kitStatus := "insufficient_data"
	if pl.CTBuyRounds > 0 {
		kitStatus = "ok"
		kitRate = float64(pl.CTKitRounds) / float64(pl.CTBuyRounds)
	}
	econRate := 0.0
	econStatus := "insufficient_data"
	if pl.EconRounds > 0 {
		econStatus = "ok"
		econRate = float64(pl.MisalignedBuys) / float64(pl.EconRounds)
	}
	utilRate := 0.0
	utilStatus := "insufficient_data"
	if pl.Deaths > 0 {
		utilStatus = "ok"
		utilRate = float64(pl.DeathsWithUtility) / float64(pl.Deaths)
	}

	triggered := []string{}
	priorities := []rawPriority{}
	addPriority := func(ruleID, title, sev, focus string, evs []parser.ParsedEvidence) {
		triggered = append(triggered, ruleID)
		sample := make([]rawEvidence, 0, len(evs))
		for _, ev := range evs {
			sample = append(sample, rawEvidence{
				Round:   ev.Round,
				Tick:    ev.Tick,
				Context: ev.Context,
			})
		}
		priorities = append(priorities, rawPriority{
			Rank:             len(priorities) + 1,
			RuleID:           ruleID,
			Title:            title,
			Severity:         sev,
			RecommendedFocus: focus,
			EvidenceSample:   sample,
		})
	}

	// Regras determinísticas conservadoras sobre os dados extraídos nativamente.
	if pl.Deaths >= 6 && float64(pl.UntradedDeaths)/float64(pl.Deaths) >= 0.55 {
		sev := "medium"
		if float64(pl.UntradedDeaths)/float64(pl.Deaths) >= 0.72 {
			sev = "high"
		}
		addPriority(
			"RULE-TRD-001",
			"Mortes isoladas, sem troca",
			sev,
			"Confirme no radar se há um aliado a 1–2s antes de abrir o ângulo.",
			pl.TradeEvidence,
		)
	}
	openK := pl.CTOpeningKills + pl.TROpeningKills
	openD := pl.CTOpeningDeaths + pl.TROpeningDeaths
	if openK+openD >= 4 && openD-openK >= 2 {
		addPriority(
			"RULE-OPN-001",
			"Aberturas custando o início do round",
			"medium",
			"Peça flash ou aguarde informação antes de disputar o primeiro duelo.",
			pl.OpeningEvidence,
		)
	}
	if pl.EconRounds >= 6 && float64(pl.MisalignedBuys)/float64(pl.EconRounds) >= 0.3 {
		addPriority(
			"RULE-ECO-001",
			"Compras fora do ritmo da equipe",
			"medium",
			"Confirme no início do round se o time fará save ou compra cheia.",
			nil,
		)
	}

	zones := []bundleZone{}
	for _, site := range []string{"A", "B"} {
		if cnt := parsed.SitePlants[site]; cnt > 0 {
			zones = append(zones, bundleZone{
				Kind:       "site",
				Name:       site,
				SitePlants: cnt,
			})
		}
	}
	zoneNames := make([]string, 0, len(pl.ZoneDeaths))
	for zn := range pl.ZoneDeaths {
		zoneNames = append(zoneNames, zn)
	}
	sort.Slice(zoneNames, func(i, j int) bool {
		if pl.ZoneDeaths[zoneNames[i]] != pl.ZoneDeaths[zoneNames[j]] {
			return pl.ZoneDeaths[zoneNames[i]] > pl.ZoneDeaths[zoneNames[j]]
		}
		return zoneNames[i] < zoneNames[j]
	})
	for _, zn := range zoneNames {
		if len(zones) >= 8 {
			break
		}
		zones = append(zones, bundleZone{
			Kind:          "place",
			Name:          zn,
			Deaths:        pl.ZoneDeaths[zn],
			UntradedDeath: pl.ZoneUntraded[zn],
		})
	}

	payload := map[string]any{
		"diagnostic": map[string]any{
			"meta": map[string]any{
				"demo_sha256":     parsed.DemoSHA256,
				"map":             parsed.Map,
				"source":          "native_go",
				"focus_steamid":   pl.SteamID64,
				"ruleset_version": nativeRulesetVersion,
			},
			"aggregations": map[string]any{
				"rounds_total": parsed.RoundsTotal,
				"rounds_valid": pl.RoundsPlayed,
				"by_side": map[string]any{
					"CT": map[string]any{
						"rounds_played":  pl.CTRoundsPlayed,
						"rounds_won":     pl.CTRoundsWon,
						"kills":          pl.CTKills,
						"deaths":         pl.CTDeaths,
						"assists":        pl.CTAssists,
						"opening_kills":  pl.CTOpeningKills,
						"opening_deaths": pl.CTOpeningDeaths,
					},
					"T": map[string]any{
						"rounds_played":  pl.TRRoundsPlayed,
						"rounds_won":     pl.TRRoundsWon,
						"kills":          pl.TRKills,
						"deaths":         pl.TRDeaths,
						"assists":        pl.TRAssists,
						"opening_kills":  pl.TROpeningKills,
						"opening_deaths": pl.TROpeningDeaths,
					},
				},
			},
			"priorities":  priorities,
			"status_note": "extraído nativamente em Go via demoinfocs-golang/v5",
		},
		"combat_signals": map[string]any{
			"adr_summary": map[string]any{
				"adr":                   adr,
				"adr_taken":             adrTaken,
				"damage_diff_per_round": adr - adrTaken,
				"status":                "ok",
			},
			"hitgroup_distribution": map[string]any{
				"status":         hgStatus,
				"head_hit_rate":  headRate,
				"legs_hit_rate":  legsRate,
			},
			"body_hitgroups": pl.BodyHitGroups,
			"round_phases":   pl.RoundPhases,
			"weapon_stats":   pl.WeaponStats,
			"trade_summary": map[string]any{
				"untraded_deaths": pl.UntradedDeaths,
				"deaths":          pl.Deaths,
			},
		},
		"economy_signals": map[string]any{
			"individual_economy": map[string]any{
				"status":            econStatus,
				"misaligned_rounds": pl.MisalignedBuys,
				"eligible_rounds":   pl.EconRounds,
				"misaligned_rate":   econRate,
			},
			"defuse_kit_discipline": map[string]any{
				"status":                   kitStatus,
				"focus_kit_rounds":         pl.CTKitRounds,
				"ct_kit_eligible_rounds":   pl.CTBuyRounds,
				"focus_kit_rate":           kitRate,
				"zero_team_kit_buy_rounds": pl.ZeroTeamKitRounds,
			},
			"buy_tiers": pl.BuyTiers,
		},
		"demo_signals": map[string]any{
			"utility_lost_on_death": map[string]any{
				"status":                  utilStatus,
				"eligible_deaths":         pl.Deaths,
				"deaths_with_utility":     pl.DeathsWithUtility,
				"total_utilities_lost":    pl.FlashLost + pl.SmokeLost + pl.MolotovLost + pl.HELost,
				"death_with_utility_rate": utilRate,
				"by_type": map[string]any{
					"flash":   pl.FlashLost,
					"smoke":   pl.SmokeLost,
					"molotov": pl.MolotovLost,
					"he":      pl.HELost,
				},
			},
			"flash_impact": pl.FlashStats,
		},
		"insights": map[string]any{
			"zone_hotspots": zones,
		},
	}

	b, err := json.Marshal(payload)
	if err != nil {
		return "", nil, err
	}
	return string(b), triggered, nil
}

// SaveAndIndexParsedDemo grava parsed/<sha256>.json e indexa a partida no SQLite evitando duplicidade por SHA-256.
func SaveAndIndexParsedDemo(baseDir string, parsed *parser.ParsedDemo) (IngestResult, error) {
	if parsed == nil || parsed.DemoSHA256 == "" {
		return IngestResult{}, fmt.Errorf("dados de demo inválidos para indexação")
	}
	_, parsedDir, dbPath, err := EnsureDataLayout(baseDir)
	if err != nil {
		return IngestResult{}, err
	}
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return IngestResult{}, err
	}
	defer db.Close()

	jsonPath := filepath.Join(parsedDir, parsed.DemoSHA256+".json")
	var existing int
	_ = db.QueryRow("SELECT COUNT(*) FROM matches WHERE demo_sha256 = ?", parsed.DemoSHA256).Scan(&existing)
	if existing > 0 {
		if _, statErr := os.Stat(jsonPath); statErr == nil {
			return IngestResult{
				DemoSHA256:     parsed.DemoSHA256,
				FileName:       parsed.SourceFile,
				MapName:        parsed.Map,
				PlayersIndexed: existing,
				Skipped:        true,
				JSONPath:       jsonPath,
				Note:           "Partida já importada anteriormente (SHA-256 duplicado).",
			}, nil
		}
	}

	rawJSON, err := json.MarshalIndent(parsed, "", "  ")
	if err != nil {
		return IngestResult{}, fmt.Errorf("erro ao serializar JSON da demo: %w", err)
	}
	if err := os.WriteFile(jsonPath, rawJSON, 0o600); err != nil {
		return IngestResult{}, fmt.Errorf("erro ao salvar '%s': %w", jsonPath, err)
	}

	now := time.Now().UTC().Format(time.RFC3339)
	indexed := 0
	for _, pl := range parsed.Players {
		bundleJSON, triggered, bErr := buildNativeBundle(parsed, pl)
		if bErr != nil {
			return IngestResult{}, bErr
		}
		trigBytes, _ := json.Marshal(triggered)
		res, execErr := db.Exec(`
			INSERT OR IGNORE INTO matches (
				demo_sha256, focus_steamid, ruleset_version, player_name, map, source,
				rounds_total, rounds_valid, rounds_won, rounds_lost, kills, deaths, assists,
				triggered_rules_json, has_auxiliary_signals, payload_kind, payload_json, ingested_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`,
			parsed.DemoSHA256, pl.SteamID64, nativeRulesetVersion, pl.Name, parsed.Map, "native_go",
			parsed.RoundsTotal, pl.RoundsPlayed, pl.RoundsWon, pl.RoundsLost, pl.Kills, pl.Deaths, pl.Assists,
			string(trigBytes), 1, "diagnose_bundle", bundleJSON, now,
		)
		if execErr != nil {
			return IngestResult{}, fmt.Errorf("erro ao indexar jogador %s: %w", pl.SteamID64, execErr)
		}
		if affected, _ := res.RowsAffected(); affected > 0 {
			indexed++
		}
	}

	return IngestResult{
		DemoSHA256:     parsed.DemoSHA256,
		FileName:       parsed.SourceFile,
		MapName:        parsed.Map,
		PlayersIndexed: indexed,
		Skipped:        false,
		JSONPath:       jsonPath,
		Note:           fmt.Sprintf("Importada com sucesso: %s (%d jogador(es)).", parsed.Map, indexed),
	}, nil
}

// IngestDemoFile descompacta (se necessário), faz o parse nativo em Go e indexa no armazenamento oficial.
func IngestDemoFile(baseDir string, filePath string) (IngestResult, error) {
	parsed, err := parser.ParseDemoFile(filePath)
	if err != nil {
		return IngestResult{}, err
	}
	return SaveAndIndexParsedDemo(baseDir, parsed)
}

func safeIngestDemoFile(baseDir string, filePath string) (res IngestResult, err error) {
	defer func() {
		if r := recover(); r != nil {
			res = IngestResult{}
			err = fmt.Errorf("falha ao decodificar entidades da demo '%s' (formato/patch incompatível com o parser atual)", filepath.Base(filePath))
		}
	}()
	return IngestDemoFile(baseDir, filePath)
}

// IngestDemoDirectory importa todos os arquivos .dem/.bz2/.gz/.zip encontrados em uma pasta local.
// Falhas em uma demo são registradas no resultado daquele arquivo sem interromper o restante do lote.
func IngestDemoDirectory(baseDir string, dirPath string) (BatchIngestResult, error) {
	entries, err := parser.ScanDemoDirectory(dirPath, 3)
	if err != nil {
		return BatchIngestResult{}, err
	}
	batch := BatchIngestResult{
		Processed: len(entries),
		Results:   make([]IngestResult, 0, len(entries)),
		Errors:    []string{},
	}
	for _, entry := range entries {
		res, iErr := safeIngestDemoFile(baseDir, entry.Path)
		if iErr != nil {
			msg := iErr.Error()
			batch.Failed++
			batch.Results = append(batch.Results, IngestResult{
				FileName: entry.FileName,
				Note:     msg,
				Error:    msg,
			})
			batch.Errors = append(batch.Errors, fmt.Sprintf("%s: %s", entry.FileName, msg))
			continue
		}
		batch.Results = append(batch.Results, res)
		if res.Skipped {
			batch.Skipped++
		} else {
			batch.Imported++
		}
	}
	return batch, nil
}
