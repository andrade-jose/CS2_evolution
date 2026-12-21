package store

import (
	"fmt"
	"sort"
	"strings"

	"cs2evolution/internal/parser"
)

// MetricSignal representa um sinal positivo objetivo respaldado por métrica e amostra mínima.
type MetricSignal struct {
	ID        string  `json:"id"`
	Category  string  `json:"category"`
	Title     string  `json:"title"`
	Metric    string  `json:"metric"`
	Value     string  `json:"value"`
	RawValue  float64 `json:"rawValue"`
	Sample    int     `json:"sample"`
	MinSample int     `json:"minSample"`
	LowSample bool    `json:"lowSample"`
	Detail    string  `json:"detail"`
}

// BuyTierRow resume o desempenho do jogador em uma faixa econômica de compra.
type BuyTierRow struct {
	Key          string  `json:"key"` // "eco" | "force" | "full"
	Label        string  `json:"label"`
	RoundsPlayed int     `json:"roundsPlayed"`
	RoundsWon    int     `json:"roundsWon"`
	WinRate      float64 `json:"winRate"`
	Kills        int     `json:"kills"`
	Deaths       int     `json:"deaths"`
	KD           float64 `json:"kd"`
	Damage       int     `json:"damage"`
	ADR          float64 `json:"adr"`
	LowSample    bool    `json:"lowSample"`
}

// EconomyUtilitySummary consolida métricas de economia, kits CT e granadas com fallback seguro.
type EconomyUtilitySummary struct {
	Side                 string       `json:"side"`
	HasUtilityData       bool         `json:"hasUtilityData"`
	UtilLostDeaths       int          `json:"utilLostDeaths"`
	UtilEligibleDeaths   int          `json:"utilEligibleDeaths"`
	UtilLostDeathRate    float64      `json:"utilLostDeathRate"`
	UtilTotalLost        int          `json:"utilTotalLost"`
	HasFlashData         bool         `json:"hasFlashData"`
	FlashAssists         int          `json:"flashAssists"`
	FlashAssistsPerRound float64      `json:"flashAssistsPerRound"`
	EnemiesFlashed       int          `json:"enemiesFlashed"`
	TeamFlashed          int          `json:"teamFlashed"`
	HasKitData           bool         `json:"hasKitData"`
	CTKitRounds          int          `json:"ctKitRounds"`
	CTBuyRounds          int          `json:"ctBuyRounds"`
	CTKitRate            float64      `json:"ctKitRate"`
	ZeroTeamKitRounds    int          `json:"zeroTeamKitRounds"`
	HasBuyTierData       bool         `json:"hasBuyTierData"`
	BuyTiers             []BuyTierRow `json:"buyTiers"`
}

// PositiveSignalsInput agrupa métricas já consolidadas para extração de sinais de incentivo.
type PositiveSignalsInput struct {
	Side           string
	ValidRounds    int
	OpenKills      int
	OpenDeaths     int
	WeaponStats    WeaponUsageReport
	HasTradeData   bool
	TradeDeaths    int
	UntradedDeaths int
	EconomyUtility EconomyUtilitySummary
	RoundPhases    RoundPhaseSummary
}

func selectSideBuyTiers(s *parser.SideBuyTierStats, side string) parser.BuyTierMap {
	if s == nil {
		return parser.BuyTierMap{}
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

func addBuyTierStat(dst *parser.BuyTierStat, src parser.BuyTierStat) {
	dst.RoundsPlayed += src.RoundsPlayed
	dst.RoundsWon += src.RoundsWon
	dst.Kills += src.Kills
	dst.Deaths += src.Deaths
	dst.Damage += src.Damage
}

func addBuyTierMap(dst *parser.BuyTierMap, src parser.BuyTierMap) {
	addBuyTierStat(&dst.Eco, src.Eco)
	addBuyTierStat(&dst.Force, src.Force)
	addBuyTierStat(&dst.Full, src.Full)
}

func buildEconomyUtilitySummary(
	side string,
	validRounds int,
	utilDeaths int,
	utilEligible int,
	utilTotal int,
	flash parser.FlashMetrics,
	hasFlashData bool,
	kitRounds int,
	kitEligible int,
	zeroKitRounds int,
	buyTiers parser.BuyTierMap,
	hasBuyTierData bool,
) EconomyUtilitySummary {
	summary := EconomyUtilitySummary{
		Side:               side,
		HasUtilityData:     utilEligible > 0,
		UtilLostDeaths:     utilDeaths,
		UtilEligibleDeaths: utilEligible,
		UtilTotalLost:      utilTotal,
		HasFlashData:       hasFlashData,
		FlashAssists:       flash.FlashAssists,
		EnemiesFlashed:     flash.EnemiesFlashed,
		TeamFlashed:        flash.TeamFlashed,
		HasKitData:         kitEligible > 0,
		CTKitRounds:        kitRounds,
		CTBuyRounds:        kitEligible,
		ZeroTeamKitRounds:  zeroKitRounds,
		HasBuyTierData:     false,
		BuyTiers:           []BuyTierRow{},
	}

	if utilEligible > 0 {
		summary.UtilLostDeathRate = float64(utilDeaths) / float64(utilEligible)
	}
	if hasFlashData && validRounds > 0 {
		summary.FlashAssistsPerRound = float64(flash.FlashAssists) / float64(validRounds)
	}
	if kitEligible > 0 {
		summary.CTKitRate = float64(kitRounds) / float64(kitEligible)
	}

	if hasBuyTierData {
		defs := []struct {
			key   string
			label string
			stat  parser.BuyTierStat
		}{
			{key: "eco", label: "Eco", stat: buyTiers.Eco},
			{key: "force", label: "Forçado", stat: buyTiers.Force},
			{key: "full", label: "Compra Cheia", stat: buyTiers.Full},
		}
		rows := make([]BuyTierRow, 0, len(defs))
		anyRounds := false
		for _, d := range defs {
			st := d.stat
			if st.RoundsPlayed > 0 {
				anyRounds = true
			}
			wr := 0.0
			adr := 0.0
			if st.RoundsPlayed > 0 {
				wr = float64(st.RoundsWon) / float64(st.RoundsPlayed)
				adr = float64(st.Damage) / float64(st.RoundsPlayed)
			}
			kd := float64(st.Kills)
			if st.Deaths > 0 {
				kd = float64(st.Kills) / float64(st.Deaths)
			}
			rows = append(rows, BuyTierRow{
				Key:          d.key,
				Label:        d.label,
				RoundsPlayed: st.RoundsPlayed,
				RoundsWon:    st.RoundsWon,
				WinRate:      wr,
				Kills:        st.Kills,
				Deaths:       st.Deaths,
				KD:           kd,
				Damage:       st.Damage,
				ADR:          adr,
				LowSample:    st.RoundsPlayed > 0 && st.RoundsPlayed < 3,
			})
		}
		if anyRounds {
			summary.HasBuyTierData = true
			summary.BuyTiers = rows
		}
	}

	return summary
}

// BuildPositiveSignals extrai até 6 sinais positivos objetivos com travas de amostra mínima
// e limite de até 2 sinais por categoria. Nunca inventa elogios em amostras pequenas.
func BuildPositiveSignals(in PositiveSignalsInput) []MetricSignal {
	type scoredSignal struct {
		sig      MetricSignal
		strength float64
	}
	candidates := []scoredSignal{}

	// 1. Duelos de abertura (FK - FD)
	openTotal := in.OpenKills + in.OpenDeaths
	if openTotal >= 6 {
		winRate := float64(in.OpenKills) / float64(openTotal)
		diff := in.OpenKills - in.OpenDeaths
		if diff >= 2 && winRate >= 0.58 {
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-OPN-001",
					Category:  "abertura",
					Title:     "Vantagem consistente nas aberturas",
					Metric:    "FK–FD",
					Value:     fmt.Sprintf("%+d (%d/%d)", diff, in.OpenKills, in.OpenDeaths),
					RawValue:  winRate,
					Sample:    openTotal,
					MinSample: 6,
					LowSample: false,
					Detail:    fmt.Sprintf("%.0f%% de aproveitamento nos %d primeiros duelos.", winRate*100, openTotal),
				},
				strength: winRate + float64(diff)*0.02,
			})
		}
	}

	// 2. Desempenho / precisão com a arma principal (prefere by_weapon; fallback para classe)
	if in.WeaponStats.HasData {
		type wCand struct {
			name string
			st   WeaponDetailRow
		}
		var bestW *wCand
		for _, cat := range in.WeaponStats.Categories {
			if cat.Key == "utility_other" {
				continue
			}
			for _, w := range cat.Weapons {
				if w.Kills < 6 {
					continue
				}
				if !((w.HeadshotPct >= 45.0 && w.KD >= 1.0) || w.KD >= 1.35) {
					continue
				}
				if bestW == nil || w.Kills > bestW.st.Kills || (w.Kills == bestW.st.Kills && w.KD > bestW.st.KD) {
					cp := w
					bestW = &wCand{name: w.Name, st: cp}
				}
			}
		}
		if bestW != nil {
			w := bestW.st
			metric := "K/D"
			val := fmt.Sprintf("%.2f", w.KD)
			detail := fmt.Sprintf("%d abates e %d mortes com %s.", w.Kills, w.Deaths, bestW.name)
			strength := w.KD * 0.5
			if w.HeadshotPct >= 45.0 && w.KD >= 1.0 {
				metric = "HS%"
				val = fmt.Sprintf("%.0f%%", w.HeadshotPct)
				detail = fmt.Sprintf("%.0f%% de headshot e K/D %.2f em %d abates com %s.", w.HeadshotPct, w.KD, w.Kills, bestW.name)
				strength = w.HeadshotPct / 100.0
			}
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-WPN-001",
					Category:  "arma",
					Title:     fmt.Sprintf("Alto impacto com %s", bestW.name),
					Metric:    metric,
					Value:     val,
					RawValue:  strength,
					Sample:    w.Kills,
					MinSample: 6,
					LowSample: false,
					Detail:    detail,
				},
				strength: strength,
			})
		} else {
			for _, cat := range in.WeaponStats.Categories {
				if cat.Key == "utility_other" || cat.Kills < 6 {
					continue
				}
				if (cat.HeadshotPct >= 45.0 && cat.KD >= 1.0) || cat.KD >= 1.35 {
					metric := "K/D"
					val := fmt.Sprintf("%.2f", cat.KD)
					detail := fmt.Sprintf("%d abates e %d mortes na classe %s.", cat.Kills, cat.Deaths, cat.Label)
					strength := cat.KD * 0.5
					if cat.HeadshotPct >= 45.0 && cat.KD >= 1.0 {
						metric = "HS%"
						val = fmt.Sprintf("%.0f%%", cat.HeadshotPct)
						detail = fmt.Sprintf("%.0f%% de headshot e K/D %.2f em %d abates na classe %s.", cat.HeadshotPct, cat.KD, cat.Kills, cat.Label)
						strength = cat.HeadshotPct / 100.0
					}
					candidates = append(candidates, scoredSignal{
						sig: MetricSignal{
							ID:        "POS-WPN-001",
							Category:  "arma",
							Title:     fmt.Sprintf("Alto impacto com %s", cat.Label),
							Metric:    metric,
							Value:     val,
							RawValue:  strength,
							Sample:    cat.Kills,
							MinSample: 6,
							LowSample: false,
							Detail:    detail,
						},
						strength: strength,
					})
					break
				}
			}
		}
	}

	// 3. Boa taxa de trades (mortes vingadas pelo time)
	if in.HasTradeData && in.TradeDeaths >= 8 {
		traded := in.TradeDeaths - in.UntradedDeaths
		if traded < 0 {
			traded = 0
		}
		tradedRate := float64(traded) / float64(in.TradeDeaths)
		if tradedRate >= 0.55 {
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-TRD-001",
					Category:  "trocas",
					Title:     "Boa sincronização de trocas",
					Metric:    "Taxa de trade",
					Value:     fmt.Sprintf("%.0f%%", tradedRate*100),
					RawValue:  tradedRate,
					Sample:    in.TradeDeaths,
					MinSample: 8,
					LowSample: false,
					Detail:    fmt.Sprintf("%d de %d mortes tiveram cobertura/troca da equipe.", traded, in.TradeDeaths),
				},
				strength: tradedRate,
			})
		}
	}

	// 4. Utilitárias bem aproveitadas antes de cair
	eu := in.EconomyUtility
	if eu.HasUtilityData && eu.UtilEligibleDeaths >= 8 && eu.UtilLostDeathRate <= 0.25 {
		cleanRate := 1.0 - eu.UtilLostDeathRate
		candidates = append(candidates, scoredSignal{
			sig: MetricSignal{
				ID:        "POS-UTL-001",
				Category:  "utilitarias",
				Title:     "Utilitárias usadas antes de morrer",
				Metric:    "Sobra na morte",
				Value:     fmt.Sprintf("%.0f%%", eu.UtilLostDeathRate*100),
				RawValue:  cleanRate,
				Sample:    eu.UtilEligibleDeaths,
				MinSample: 8,
				LowSample: false,
				Detail:    fmt.Sprintf("Apenas %d de %d mortes ocorreram com granada sobrando.", eu.UtilLostDeaths, eu.UtilEligibleDeaths),
			},
			strength: cleanRate,
		})
	}

	// 5. Impacto recorrente com flashes
	if eu.HasFlashData && in.ValidRounds >= 10 {
		enemiesPerRound := float64(eu.EnemiesFlashed) / float64(in.ValidRounds)
		if eu.FlashAssists >= 3 && eu.FlashAssistsPerRound >= 0.12 && eu.TeamFlashed <= eu.EnemiesFlashed/2 {
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-FLS-001",
					Category:  "flash",
					Title:     "Flashes gerando abates do time",
					Metric:    "Flash assist/rd",
					Value:     fmt.Sprintf("%.2f", eu.FlashAssistsPerRound),
					RawValue:  eu.FlashAssistsPerRound,
					Sample:    in.ValidRounds,
					MinSample: 10,
					LowSample: false,
					Detail:    fmt.Sprintf("%d assistência(s) de flash e %d inimigo(s) cego(s) (fogo amigo: %d).", eu.FlashAssists, eu.EnemiesFlashed, eu.TeamFlashed),
				},
				strength: 0.60 + eu.FlashAssistsPerRound,
			})
		} else if eu.EnemiesFlashed >= 10 && enemiesPerRound >= 0.45 && eu.TeamFlashed <= eu.EnemiesFlashed/3 {
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-FLS-001",
					Category:  "flash",
					Title:     "Bom volume de flashes eficientes",
					Metric:    "Inimigos cegos/rd",
					Value:     fmt.Sprintf("%.2f", enemiesPerRound),
					RawValue:  enemiesPerRound,
					Sample:    in.ValidRounds,
					MinSample: 10,
					LowSample: false,
					Detail:    fmt.Sprintf("%d inimigo(s) cego(s) em %d rounds com baixo fogo amigo (%d).", eu.EnemiesFlashed, in.ValidRounds, eu.TeamFlashed),
				},
				strength: 0.55 + enemiesPerRound*0.4,
			})
		}
	}

	// 6. Disciplina de kit CT
	if in.Side != "tr" && eu.HasKitData && eu.CTBuyRounds >= 6 && eu.CTKitRate >= 0.70 && eu.ZeroTeamKitRounds == 0 {
		candidates = append(candidates, scoredSignal{
			sig: MetricSignal{
				ID:        "POS-KIT-001",
				Category:  "economia",
				Title:     "Disciplina exemplar de Kit CT",
				Metric:    "Posse de kit",
				Value:     fmt.Sprintf("%.0f%%", eu.CTKitRate*100),
				RawValue:  eu.CTKitRate,
				Sample:    eu.CTBuyRounds,
				MinSample: 6,
				LowSample: false,
				Detail:    fmt.Sprintf("%d/%d rounds comprados de CT com kit e nenhum round do time sem kit.", eu.CTKitRounds, eu.CTBuyRounds),
			},
			strength: eu.CTKitRate,
		})
	}

	// 7. Impacto em rounds de economia / forçado
	if eu.HasBuyTierData {
		var efRounds, efWins, efKills, efDeaths, efDamage int
		for _, bt := range eu.BuyTiers {
			if bt.Key == "eco" || bt.Key == "force" {
				efRounds += bt.RoundsPlayed
				efWins += bt.RoundsWon
				efKills += bt.Kills
				efDeaths += bt.Deaths
				efDamage += bt.Damage
			}
		}
		if efRounds >= 4 {
			efADR := float64(efDamage) / float64(efRounds)
			efWR := float64(efWins) / float64(efRounds)
			efKD := float64(efKills)
			if efDeaths > 0 {
				efKD = float64(efKills) / float64(efDeaths)
			}
			if (efADR >= 65.0 && efKD >= 0.85) || efWR >= 0.45 {
				raw := efADR / 100.0
				val := fmt.Sprintf("%.0f ADR", efADR)
				metric := "Eco/Forçado"
				if efWR >= 0.45 && efADR < 65.0 {
					raw = efWR
					val = fmt.Sprintf("%.0f%% vit.", efWR*100)
				}
				candidates = append(candidates, scoredSignal{
					sig: MetricSignal{
						ID:        "POS-ECO-001",
						Category:  "economia",
						Title:     "Alto impacto em eco/forçado",
						Metric:    metric,
						Value:     val,
						RawValue:  raw,
						Sample:    efRounds,
						MinSample: 4,
						LowSample: false,
						Detail:    fmt.Sprintf("Em %d rounds eco/forçado: K/D %.2f, %.0f ADR e %.0f%% de vitórias.", efRounds, efKD, efADR, efWR*100),
					},
					strength: 0.50 + raw*0.5,
				})
			}
		}
	}

	// 8. Fase dominante do round
	if in.RoundPhases.HasData {
		var best *RoundPhaseBucket
		bestRate := 0.0
		for i := range in.RoundPhases.Phases {
			b := &in.RoundPhases.Phases[i]
			eng := b.Kills + b.Deaths
			if eng < 6 || b.Diff < 3 {
				continue
			}
			rate := float64(b.Kills) / float64(eng)
			if rate < 0.62 {
				continue
			}
			if best == nil || rate > bestRate || (rate == bestRate && b.Diff > best.Diff) {
				cp := *b
				best = &cp
				bestRate = rate
			}
		}
		if best != nil {
			eng := best.Kills + best.Deaths
			candidates = append(candidates, scoredSignal{
				sig: MetricSignal{
					ID:        "POS-PHS-001",
					Category:  "fases",
					Title:     fmt.Sprintf("Forte controle no %s de round", strings.ToLower(best.Label)),
					Metric:    "Saldo K–D",
					Value:     fmt.Sprintf("%+d (%d/%d)", best.Diff, best.Kills, best.Deaths),
					RawValue:  bestRate,
					Sample:    eng,
					MinSample: 6,
					LowSample: false,
					Detail:    fmt.Sprintf("%.0f%% de vitórias nos duelos durante a fase %s (%s).", bestRate*100, best.Label, best.TimeSpan),
				},
				strength: bestRate,
			})
		}
	}

	sort.Slice(candidates, func(i, j int) bool {
		if candidates[i].strength != candidates[j].strength {
			return candidates[i].strength > candidates[j].strength
		}
		if candidates[i].sig.Sample != candidates[j].sig.Sample {
			return candidates[i].sig.Sample > candidates[j].sig.Sample
		}
		return candidates[i].sig.ID < candidates[j].sig.ID
	})

	out := []MetricSignal{}
	catCount := map[string]int{}
	for _, c := range candidates {
		if len(out) >= 6 {
			break
		}
		if catCount[c.sig.Category] >= 2 {
			continue
		}
		catCount[c.sig.Category]++
		out = append(out, c.sig)
	}
	return out
}

// RuleCategory normaliza uma regra determinística para sua categoria analítica.
func RuleCategory(ruleID string) string {
	switch strings.TrimSpace(ruleID) {
	case "RULE-TRD-001":
		return "trocas"
	case "RULE-OPN-001":
		return "abertura"
	case "RULE-MOV-001":
		return "movimentacao"
	case "RULE-UTL-001":
		return "utilitarias"
	case "RULE-ECO-001":
		return "economia"
	default:
		return "geral"
	}
}

// DiversifyCombatMoments ordena deterministicamente e distribui os achados em rodadas por categoria
// (round-robin) respeitando maxPerCategory para que um único gatilho não domine todos os slots.
func DiversifyCombatMoments(moments []CombatMoment, maxTotal int, maxPerCategory int) []CombatMoment {
	if len(moments) == 0 || maxTotal <= 0 {
		return []CombatMoment{}
	}
	if maxPerCategory <= 0 {
		maxPerCategory = maxTotal
	}

	ordered := make([]CombatMoment, len(moments))
	copy(ordered, moments)
	sort.Slice(ordered, func(i, j int) bool {
		if ordered[i].Occurrences != ordered[j].Occurrences {
			return ordered[i].Occurrences > ordered[j].Occurrences
		}
		if ordered[i].PerRoundRate != ordered[j].PerRoundRate {
			return ordered[i].PerRoundRate > ordered[j].PerRoundRate
		}
		if ordered[i].MapName != ordered[j].MapName {
			return ordered[i].MapName < ordered[j].MapName
		}
		if ordered[i].RuleID != ordered[j].RuleID {
			return ordered[i].RuleID < ordered[j].RuleID
		}
		return ordered[i].Situation < ordered[j].Situation
	})

	buckets := map[string][]CombatMoment{}
	catOrder := []string{}
	for _, m := range ordered {
		cat := m.Category
		if cat == "" {
			cat = RuleCategory(m.RuleID)
			m.Category = cat
		}
		if _, exists := buckets[cat]; !exists {
			catOrder = append(catOrder, cat)
		}
		if len(buckets[cat]) < maxPerCategory {
			buckets[cat] = append(buckets[cat], m)
		}
	}

	out := make([]CombatMoment, 0, minInt(maxTotal, len(ordered)))
	for tier := 0; tier < maxPerCategory && len(out) < maxTotal; tier++ {
		for _, cat := range catOrder {
			if len(out) >= maxTotal {
				break
			}
			items := buckets[cat]
			if tier < len(items) {
				out = append(out, items[tier])
			}
		}
	}
	return out
}

// DiversifyCallouts aplica limite por categoria preservando a ordenação determinística recebida.
func DiversifyCallouts(items []CoachCallout, maxTotal int, maxPerCategory int) []CoachCallout {
	if len(items) == 0 || maxTotal <= 0 {
		return []CoachCallout{}
	}
	if maxPerCategory <= 0 {
		maxPerCategory = maxTotal
	}
	buckets := map[string][]CoachCallout{}
	catOrder := []string{}
	for _, item := range items {
		cat := RuleCategory(item.RuleID)
		if _, exists := buckets[cat]; !exists {
			catOrder = append(catOrder, cat)
		}
		if len(buckets[cat]) < maxPerCategory {
			buckets[cat] = append(buckets[cat], item)
		}
	}
	out := make([]CoachCallout, 0, minInt(maxTotal, len(items)))
	for tier := 0; tier < maxPerCategory && len(out) < maxTotal; tier++ {
		for _, cat := range catOrder {
			if len(out) >= maxTotal {
				break
			}
			b := buckets[cat]
			if tier < len(b) {
				out = append(out, b[tier])
			}
		}
	}
	return out
}

func minInt(a, b int) int {
	if a < b {
		return a
	}
	return b
}
