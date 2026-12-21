package store

import (
	"fmt"
	"sort"

	"cs2evolution/internal/parser"
)

type HitGroupRegionStat struct {
	Key       string  `json:"key"`
	Label     string  `json:"label"`
	Hits      int     `json:"hits"`
	Damage    int     `json:"damage"`
	HitPct    float64 `json:"hitPct"`
	DamagePct float64 `json:"damagePct"`
}

// HitGroupStats consolida o mapa de dano por região do corpo no recorte ativo.
type HitGroupStats struct {
	Side        string               `json:"side"`
	TotalHits   int                  `json:"totalHits"`
	TotalDamage int                  `json:"totalDamage"`
	HasData     bool                 `json:"hasData"`
	Insight     string               `json:"insight"`
	InsightTone string               `json:"insightTone"` // "ok" | "attention" | "neutral"
	Regions     []HitGroupRegionStat `json:"regions"`
}

// FlashSummary consolida impacto de flashes e sobras de utilitárias na morte.
type FlashSummary struct {
	Side                 string  `json:"side"`
	EnemiesFlashed       int     `json:"enemiesFlashed"`
	TeamFlashed          int     `json:"teamFlashed"`
	FlashAssists         int     `json:"flashAssists"`
	FlashAssistsPerRound float64 `json:"flashAssistsPerRound"`
	UtilLostDeaths       int     `json:"utilLostDeaths"`
	UtilLostTotal        int     `json:"utilLostTotal"`
	UtilLostDeathRate    float64 `json:"utilLostDeathRate"`
	HasData              bool    `json:"hasData"`
	Summary              string  `json:"summary"`
	Tone                 string  `json:"tone"` // "ok" | "attention" | "neutral"
}

// RoundPhaseBucket resume kills e mortes de uma fase do round.
type RoundPhaseBucket struct {
	Key      string `json:"key"`
	Label    string `json:"label"`
	TimeSpan string `json:"timeSpan"`
	Kills    int    `json:"kills"`
	Deaths   int    `json:"deaths"`
	Diff     int    `json:"diff"`
	Tone     string `json:"tone"` // "ok" | "attention" | "neutral"
}

// RoundPhaseSummary consolida a distribuição de abates e mortes por fase do round.
type RoundPhaseSummary struct {
	Side    string             `json:"side"`
	HasData bool               `json:"hasData"`
	Summary string             `json:"summary"`
	Phases  []RoundPhaseBucket `json:"phases"`
}

// WeaponClassRow resume o desempenho de uma das 7 categorias de arma.
// WeaponDetailRow expõe métricas de uma arma específica dentro de uma categoria.
type WeaponDetailRow struct {
	Name          string  `json:"name"`
	Category      string  `json:"category"`
	Kills         int     `json:"kills"`
	Deaths        int     `json:"deaths"`
	KD            float64 `json:"kd"`
	Headshots     int     `json:"headshots"`
	HeadshotPct   float64 `json:"headshotPct"`
	Damage        int     `json:"damage"`
	Hits          int     `json:"hits"`
	Shots         int     `json:"shots"`
	AccuracyPct   float64 `json:"accuracyPct"`
	OpeningKills  int     `json:"openingKills"`
	OpeningDeaths int     `json:"openingDeaths"`
	OpeningDiff   int     `json:"openingDiff"`
	RoundsUsed    int     `json:"roundsUsed"`
}

// BestMapWeapon identifica a arma de melhor desempenho em um mapa no modo "Todos os mapas".
type BestMapWeapon struct {
	MapName      string  `json:"mapName"`
	MatchesCount int     `json:"matchesCount"`
	WeaponName   string  `json:"weaponName"`
	Category     string  `json:"category"`
	Kills        int     `json:"kills"`
	Deaths       int     `json:"deaths"`
	KD           float64 `json:"kd"`
	HeadshotPct  float64 `json:"headshotPct"`
	Damage       int     `json:"damage"`
	LowSample    bool    `json:"lowSample"`
	Note         string  `json:"note,omitempty"`
}

type WeaponClassRow struct {
	Key            string            `json:"key"`
	Label          string            `json:"label"`
	Kills          int               `json:"kills"`
	Deaths         int               `json:"deaths"`
	KD             float64           `json:"kd"`
	Headshots      int               `json:"headshots"`
	HeadshotPct    float64           `json:"headshotPct"`
	Damage         int               `json:"damage"`
	DamageSharePct float64           `json:"damageSharePct"`
	Hits           int               `json:"hits"`
	Shots          int               `json:"shots"`
	AccuracyPct    float64           `json:"accuracyPct"`
	OpeningKills   int               `json:"openingKills"`
	OpeningDeaths  int               `json:"openingDeaths"`
	OpeningDiff    int               `json:"openingDiff"`
	RoundsUsed     int               `json:"roundsUsed"`
	Weapons        []WeaponDetailRow `json:"weapons"`
}

// WeaponUsageReport consolida o uso e eficiência por tipo de arma no recorte ativo.
type WeaponUsageReport struct {
	Side        string           `json:"side"`
	HasData     bool             `json:"hasData"`
	TotalKills  int              `json:"totalKills"`
	TotalDamage int              `json:"totalDamage"`
	TopCategory string           `json:"topCategory"`
	Insight     string           `json:"insight"`
	InsightTone string           `json:"insightTone"` // "ok" | "attention" | "neutral"
	Categories  []WeaponClassRow `json:"categories"`
	BestByMap   []BestMapWeapon  `json:"bestByMap"`
}


func selectSideBodyHitGroups(s *parser.SideBodyHitGroups, side string) parser.BodyHitGroups {
	if s == nil {
		return parser.BodyHitGroups{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addBodyHitGroups(dst *parser.BodyHitGroups, src parser.BodyHitGroups) {
	dst.Head.Hits += src.Head.Hits
	dst.Head.Damage += src.Head.Damage
	dst.Chest.Hits += src.Chest.Hits
	dst.Chest.Damage += src.Chest.Damage
	dst.Stomach.Hits += src.Stomach.Hits
	dst.Stomach.Damage += src.Stomach.Damage
	dst.Arms.Hits += src.Arms.Hits
	dst.Arms.Damage += src.Arms.Damage
	dst.Legs.Hits += src.Legs.Hits
	dst.Legs.Damage += src.Legs.Damage
}

func selectSideFlashMetrics(s *parser.SideFlashMetrics, side string) parser.FlashMetrics {
	if s == nil {
		return parser.FlashMetrics{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func selectSideRoundPhases(s *parser.SideRoundPhases, side string) parser.PhaseKillsDeaths {
	if s == nil {
		return parser.PhaseKillsDeaths{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addRoundPhases(dst *parser.PhaseKillsDeaths, src parser.PhaseKillsDeaths) {
	dst.EarlyKills += src.EarlyKills
	dst.EarlyDeaths += src.EarlyDeaths
	dst.MidKills += src.MidKills
	dst.MidDeaths += src.MidDeaths
	dst.LateKills += src.LateKills
	dst.LateDeaths += src.LateDeaths
}

func buildHitGroupStats(side string, body parser.BodyHitGroups, hasField bool) HitGroupStats {
	rawRegions := []struct {
		key    string
		label  string
		bucket parser.HitGroupBucket
	}{
		{key: "head", label: "Cabeça", bucket: body.Head},
		{key: "chest", label: "Peito", bucket: body.Chest},
		{key: "stomach", label: "Estômago", bucket: body.Stomach},
		{key: "arms", label: "Braços", bucket: body.Arms},
		{key: "legs", label: "Pernas", bucket: body.Legs},
	}
	totalHits := 0
	totalDmg := 0
	for _, r := range rawRegions {
		totalHits += r.bucket.Hits
		totalDmg += r.bucket.Damage
	}

	regions := make([]HitGroupRegionStat, 0, len(rawRegions))
	for _, r := range rawRegions {
		hitPct := 0.0
		dmgPct := 0.0
		if totalHits > 0 {
			hitPct = (float64(r.bucket.Hits) / float64(totalHits)) * 100.0
		}
		if totalDmg > 0 {
			dmgPct = (float64(r.bucket.Damage) / float64(totalDmg)) * 100.0
		}
		regions = append(regions, HitGroupRegionStat{
			Key:       r.key,
			Label:     r.label,
			Hits:      r.bucket.Hits,
			Damage:    r.bucket.Damage,
			HitPct:    hitPct,
			DamagePct: dmgPct,
		})
	}

	if !hasField || totalHits == 0 {
		return HitGroupStats{
			Side:        side,
			TotalHits:   0,
			TotalDamage: 0,
			HasData:     false,
			Insight:     "Sem mapa de dano por região neste recorte. Reimporte a demo para coletar os 5 hitgroups.",
			InsightTone: "neutral",
			Regions:     regions,
		}
	}

	headPct := regions[0].HitPct
	stomachLegsPct := regions[2].HitPct + regions[4].HitPct
	insight := fmt.Sprintf("Distribuição equilibrada entre cabeça (%.1f%%) e tronco neste recorte (%s).", headPct, sideFilterLabel(side))
	tone := "neutral"
	switch {
	case totalHits >= 8 && stomachLegsPct >= 42.0:
		insight = fmt.Sprintf("Mira baixa: %.1f%% dos acertos caíram em estômago/pernas. Suba o crosshair pré-duelo para a linha do peito/cabeça.", stomachLegsPct)
		tone = "attention"
	case totalHits >= 8 && headPct >= 30.0:
		insight = fmt.Sprintf("Ótima altura de mira: %.1f%% dos acertos atingiram a cabeça no recorte %s.", headPct, sideFilterLabel(side))
		tone = "ok"
	case totalHits >= 8 && regions[4].HitPct >= 18.0:
		insight = fmt.Sprintf("%.1f%% dos acertos foram nas pernas. Ajuste o pré-aim acima da linha da cintura.", regions[4].HitPct)
		tone = "attention"
	}

	return HitGroupStats{
		Side:        side,
		TotalHits:   totalHits,
		TotalDamage: totalDmg,
		HasData:     true,
		Insight:     insight,
		InsightTone: tone,
		Regions:     regions,
	}
}

func buildFlashSummary(side string, f parser.FlashMetrics, hasField bool, utilLostDeaths int, utilLostTotal int, utilEligibleDeaths int, validRounds int) FlashSummary {
	utilRate := 0.0
	if utilEligibleDeaths > 0 {
		utilRate = float64(utilLostDeaths) / float64(utilEligibleDeaths)
	}
	if !hasField {
		return FlashSummary{
			Side:              side,
			UtilLostDeaths:    utilLostDeaths,
			UtilLostTotal:     utilLostTotal,
			UtilLostDeathRate: utilRate,
			HasData:           false,
			Summary:           "Sem métricas de flash neste recorte. Reimporte a demo para contabilizar inimigos/aliados cegos e assistências.",
			Tone:              "neutral",
		}
	}
	assistsPerRound := 0.0
	if validRounds > 0 {
		assistsPerRound = float64(f.FlashAssists) / float64(validRounds)
	}

	tone := "neutral"
	var summary string
	switch {
	case f.TeamFlashed >= 4 && f.TeamFlashed > f.EnemiesFlashed:
		tone = "attention"
		summary = fmt.Sprintf("Mais aliados (%d) do que inimigos (%d) cegos. Avise antes de lançar e ajuste flashes mais altas/curtas.", f.TeamFlashed, f.EnemiesFlashed)
	case f.EnemiesFlashed >= 5 && f.TeamFlashed <= f.EnemiesFlashed/2:
		tone = "ok"
		summary = fmt.Sprintf("Bom impacto de flash: %d inimigo(s) cego(s) e %d assistência(s) com baixo fogo amigo (%d).", f.EnemiesFlashed, f.FlashAssists, f.TeamFlashed)
	default:
		summary = fmt.Sprintf("%d inimigo(s) cego(s), %d aliado(s) cego(s) e %d assistência(s) de flash no recorte %s.", f.EnemiesFlashed, f.TeamFlashed, f.FlashAssists, sideFilterLabel(side))
	}

	return FlashSummary{
		Side:                 side,
		EnemiesFlashed:       f.EnemiesFlashed,
		TeamFlashed:          f.TeamFlashed,
		FlashAssists:         f.FlashAssists,
		FlashAssistsPerRound: assistsPerRound,
		UtilLostDeaths:       utilLostDeaths,
		UtilLostTotal:        utilLostTotal,
		UtilLostDeathRate:    utilRate,
		HasData:              true,
		Summary:              summary,
		Tone:                 tone,
	}
}

func buildRoundPhaseSummary(side string, p parser.PhaseKillsDeaths, hasField bool) RoundPhaseSummary {
	makeBucket := func(key, label, span string, kills, deaths int) RoundPhaseBucket {
		diff := kills - deaths
		tone := "neutral"
		if diff > 0 {
			tone = "ok"
		} else if diff < 0 {
			tone = "attention"
		}
		return RoundPhaseBucket{
			Key:      key,
			Label:    label,
			TimeSpan: span,
			Kills:    kills,
			Deaths:   deaths,
			Diff:     diff,
			Tone:     tone,
		}
	}

	phases := []RoundPhaseBucket{
		makeBucket("early", "Início", "1:55–1:35", p.EarlyKills, p.EarlyDeaths),
		makeBucket("mid", "Meio", "1:35–0:50", p.MidKills, p.MidDeaths),
		makeBucket("late", "Fim", "0:50–0:00", p.LateKills, p.LateDeaths),
	}

	totalEvents := p.EarlyKills + p.EarlyDeaths + p.MidKills + p.MidDeaths + p.LateKills + p.LateDeaths
	if !hasField || totalEvents == 0 {
		return RoundPhaseSummary{
			Side:    side,
			HasData: false,
			Summary: "Sem registros de fase do round neste recorte. Reimporte a demo para analisar início, meio e fim.",
			Phases:  phases,
		}
	}

	worst := phases[0]
	best := phases[0]
	for _, b := range phases[1:] {
		if b.Diff < worst.Diff {
			worst = b
		}
		if b.Diff > best.Diff {
			best = b
		}
	}
	summary := fmt.Sprintf("Saldo mais forte em %s (%+d) e mais pressionado em %s (%+d) no recorte %s.", best.Label, best.Diff, worst.Label, worst.Diff, sideFilterLabel(side))
	if worst.Diff == best.Diff {
		summary = fmt.Sprintf("Desempenho uniforme entre início, meio e fim no recorte %s.", sideFilterLabel(side))
	}

	return RoundPhaseSummary{
		Side:    side,
		HasData: true,
		Summary: summary,
		Phases:  phases,
	}
}

func selectSideWeaponStats(s *parser.SideWeaponStats, side string) parser.WeaponCategoryMap {
	if s == nil {
		return parser.WeaponCategoryMap{}
	}
	switch side {
	case "ct":
		return s.CT
	case "tr":
		return s.TR
	default:
		return s.All
	}
}

func addWeaponCategoryStat(dst *parser.WeaponCategoryStat, src parser.WeaponCategoryStat) {
	dst.Kills += src.Kills
	dst.Deaths += src.Deaths
	dst.Headshots += src.Headshots
	dst.Damage += src.Damage
	dst.Hits += src.Hits
	dst.Shots += src.Shots
	dst.OpeningKills += src.OpeningKills
	dst.OpeningDeaths += src.OpeningDeaths
	dst.RoundsUsed += src.RoundsUsed
}

func addWeaponCategoryMap(dst *parser.WeaponCategoryMap, src parser.WeaponCategoryMap) {
	addWeaponCategoryStat(&dst.Rifle, src.Rifle)
	addWeaponCategoryStat(&dst.Sniper, src.Sniper)
	addWeaponCategoryStat(&dst.SMG, src.SMG)
	addWeaponCategoryStat(&dst.Pistol, src.Pistol)
	addWeaponCategoryStat(&dst.Shotgun, src.Shotgun)
	addWeaponCategoryStat(&dst.Heavy, src.Heavy)
	addWeaponCategoryStat(&dst.UtilityOther, src.UtilityOther)
	if len(src.ByWeapon) > 0 {
		if dst.ByWeapon == nil {
			dst.ByWeapon = map[string]parser.WeaponDetailStat{}
		}
		for name, st := range src.ByWeapon {
			cur := dst.ByWeapon[name]
			if cur.Category == "" {
				cur.Category = st.Category
			}
			cur.Kills += st.Kills
			cur.Deaths += st.Deaths
			cur.Headshots += st.Headshots
			cur.Damage += st.Damage
			cur.Hits += st.Hits
			cur.Shots += st.Shots
			cur.OpeningKills += st.OpeningKills
			cur.OpeningDeaths += st.OpeningDeaths
			cur.RoundsUsed += st.RoundsUsed
			dst.ByWeapon[name] = cur
		}
	}
}

type mapWeaponInput struct {
	mapName      string
	matchesCount int
	weapons      parser.WeaponCategoryMap
	hasWeapons   bool
}

func weaponCategoryLabel(key string) string {
	switch key {
	case "rifle":
		return "Rifle"
	case "sniper":
		return "AWP / Sniper"
	case "smg":
		return "SMG"
	case "pistol":
		return "Pistol"
	case "shotgun":
		return "Shotgun"
	case "heavy":
		return "Heavy"
	default:
		return "Utility / Outros"
	}
}

func buildWeaponDetailRows(byWeapon map[string]parser.WeaponDetailStat, categoryKey string) []WeaponDetailRow {
	rows := []WeaponDetailRow{}
	for name, st := range byWeapon {
		if st.Category != categoryKey {
			continue
		}
		if st.Kills == 0 && st.Deaths == 0 && st.Damage == 0 && st.RoundsUsed == 0 && st.Shots == 0 {
			continue
		}
		kd := float64(st.Kills)
		if st.Deaths > 0 {
			kd = float64(st.Kills) / float64(st.Deaths)
		}
		hsPct := 0.0
		if st.Kills > 0 {
			hsPct = (float64(st.Headshots) / float64(st.Kills)) * 100.0
		}
		accPct := 0.0
		if st.Shots > 0 {
			accPct = (float64(st.Hits) / float64(st.Shots)) * 100.0
		}
		rows = append(rows, WeaponDetailRow{
			Name:          name,
			Category:      categoryKey,
			Kills:         st.Kills,
			Deaths:        st.Deaths,
			KD:            kd,
			Headshots:     st.Headshots,
			HeadshotPct:   hsPct,
			Damage:        st.Damage,
			Hits:          st.Hits,
			Shots:         st.Shots,
			AccuracyPct:   accPct,
			OpeningKills:  st.OpeningKills,
			OpeningDeaths: st.OpeningDeaths,
			OpeningDiff:   st.OpeningKills - st.OpeningDeaths,
			RoundsUsed:    st.RoundsUsed,
		})
	}
	sort.Slice(rows, func(i, j int) bool {
		if rows[i].Damage != rows[j].Damage {
			return rows[i].Damage > rows[j].Damage
		}
		if rows[i].Kills != rows[j].Kills {
			return rows[i].Kills > rows[j].Kills
		}
		if rows[i].RoundsUsed != rows[j].RoundsUsed {
			return rows[i].RoundsUsed > rows[j].RoundsUsed
		}
		return rows[i].Name < rows[j].Name
	})
	return rows
}

func buildBestWeaponsByMap(inputs []mapWeaponInput) []BestMapWeapon {
	out := []BestMapWeapon{}
	for _, inp := range inputs {
		if !inp.hasWeapons || len(inp.weapons.ByWeapon) == 0 {
			continue
		}
		type cand struct {
			name string
			st   parser.WeaponDetailStat
			kd   float64
			elig bool
		}
		cands := []cand{}
		for name, st := range inp.weapons.ByWeapon {
			if st.Category == "utility_other" || st.Category == "" {
				continue
			}
			if st.Kills == 0 && st.Damage == 0 {
				continue
			}
			kd := float64(st.Kills)
			if st.Deaths > 0 {
				kd = float64(st.Kills) / float64(st.Deaths)
			}
			elig := st.Kills >= 3 || st.Damage >= 250
			cands = append(cands, cand{name: name, st: st, kd: kd, elig: elig})
		}
		if len(cands) == 0 {
			continue
		}
		sort.Slice(cands, func(i, j int) bool {
			if cands[i].elig != cands[j].elig {
				return cands[i].elig
			}
			iK3 := cands[i].st.Kills >= 3
			jK3 := cands[j].st.Kills >= 3
			if iK3 != jK3 {
				return iK3
			}
			if cands[i].kd != cands[j].kd {
				return cands[i].kd > cands[j].kd
			}
			if cands[i].st.Kills != cands[j].st.Kills {
				return cands[i].st.Kills > cands[j].st.Kills
			}
			if cands[i].st.Damage != cands[j].st.Damage {
				return cands[i].st.Damage > cands[j].st.Damage
			}
			return cands[i].name < cands[j].name
		})
		best := cands[0]
		hsPct := 0.0
		if best.st.Kills > 0 {
			hsPct = (float64(best.st.Headshots) / float64(best.st.Kills)) * 100.0
		}
		lowSample := !best.elig || best.st.Kills < 3
		note := ""
		if lowSample {
			note = "Amostra baixa (< 3 abates)"
		}
		out = append(out, BestMapWeapon{
			MapName:      inp.mapName,
			MatchesCount: inp.matchesCount,
			WeaponName:   best.name,
			Category:     weaponCategoryLabel(best.st.Category),
			Kills:        best.st.Kills,
			Deaths:       best.st.Deaths,
			KD:           best.kd,
			HeadshotPct:  hsPct,
			Damage:       best.st.Damage,
			LowSample:    lowSample,
			Note:         note,
		})
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].MatchesCount != out[j].MatchesCount {
			return out[i].MatchesCount > out[j].MatchesCount
		}
		return out[i].MapName < out[j].MapName
	})
	return out
}

func buildWeaponUsageReport(side string, m parser.WeaponCategoryMap, hasField bool, activeMap string, mapInputs []mapWeaponInput) WeaponUsageReport {
	raw := []struct {
		key   string
		label string
		stat  parser.WeaponCategoryStat
	}{
		{key: "rifle", label: "Rifle", stat: m.Rifle},
		{key: "sniper", label: "AWP / Sniper", stat: m.Sniper},
		{key: "smg", label: "SMG", stat: m.SMG},
		{key: "pistol", label: "Pistol", stat: m.Pistol},
		{key: "shotgun", label: "Shotgun", stat: m.Shotgun},
		{key: "heavy", label: "Heavy", stat: m.Heavy},
		{key: "utility_other", label: "Utility / Outros", stat: m.UtilityOther},
	}

	totalKills := 0
	totalDamage := 0
	for _, r := range raw {
		totalKills += r.stat.Kills
		totalDamage += r.stat.Damage
	}

	rows := []WeaponClassRow{}
	for _, r := range raw {
		st := r.stat
		if st.Kills == 0 && st.Deaths == 0 && st.Damage == 0 && st.RoundsUsed == 0 && st.Shots == 0 {
			continue
		}
		kd := float64(st.Kills)
		if st.Deaths > 0 {
			kd = float64(st.Kills) / float64(st.Deaths)
		}
		hsPct := 0.0
		if st.Kills > 0 {
			hsPct = (float64(st.Headshots) / float64(st.Kills)) * 100.0
		}
		dmgShare := 0.0
		if totalDamage > 0 {
			dmgShare = (float64(st.Damage) / float64(totalDamage)) * 100.0
		}
		accPct := 0.0
		if st.Shots > 0 {
			accPct = (float64(st.Hits) / float64(st.Shots)) * 100.0
		}
		rows = append(rows, WeaponClassRow{
			Key:            r.key,
			Label:          r.label,
			Kills:          st.Kills,
			Deaths:         st.Deaths,
			KD:             kd,
			Headshots:      st.Headshots,
			HeadshotPct:    hsPct,
			Damage:         st.Damage,
			DamageSharePct: dmgShare,
			Hits:           st.Hits,
			Shots:          st.Shots,
			AccuracyPct:    accPct,
			OpeningKills:   st.OpeningKills,
			OpeningDeaths:  st.OpeningDeaths,
			OpeningDiff:    st.OpeningKills - st.OpeningDeaths,
			RoundsUsed:     st.RoundsUsed,
			Weapons:        buildWeaponDetailRows(m.ByWeapon, r.key),
		})
	}

	bestByMap := []BestMapWeapon{}
	if activeMap == "" {
		bestByMap = buildBestWeaponsByMap(mapInputs)
	}

	if !hasField || len(rows) == 0 {
		return WeaponUsageReport{
			Side:        side,
			HasData:     false,
			Insight:     "Sem dados por tipo de arma neste recorte. Reimporte a demo para coletar Rifle, AWP/Sniper, SMG e Pistol.",
			InsightTone: "neutral",
			Categories:  []WeaponClassRow{},
			BestByMap:   bestByMap,
		}
	}

	sort.Slice(rows, func(i, j int) bool {
		if rows[i].Damage != rows[j].Damage {
			return rows[i].Damage > rows[j].Damage
		}
		if rows[i].Kills != rows[j].Kills {
			return rows[i].Kills > rows[j].Kills
		}
		if rows[i].RoundsUsed != rows[j].RoundsUsed {
			return rows[i].RoundsUsed > rows[j].RoundsUsed
		}
		return rows[i].Key < rows[j].Key
	})

	top := rows[0]
	insight := fmt.Sprintf("Maior impacto com %s: %.0f%% do dano total (%d abate(s), K/D %.2f) no recorte %s.", top.Label, top.DamageSharePct, top.Kills, top.KD, sideFilterLabel(side))
	tone := "neutral"
	if top.Kills >= 5 && top.KD >= 1.25 {
		tone = "ok"
	} else if top.Deaths >= 5 && top.KD < 0.75 {
		tone = "attention"
		insight = fmt.Sprintf("Atenção com %s: K/D %.2f (%d/%d) no recorte %s — revise distância e utilitária antes de abrir.", top.Label, top.KD, top.Kills, top.Deaths, sideFilterLabel(side))
	}

	return WeaponUsageReport{
		Side:        side,
		HasData:     true,
		TotalKills:  totalKills,
		TotalDamage: totalDamage,
		TopCategory: top.Label,
		Insight:     insight,
		InsightTone: tone,
		Categories:  rows,
		BestByMap:   bestByMap,
	}
}
