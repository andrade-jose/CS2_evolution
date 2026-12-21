package store

import (
	"fmt"
	"sort"
	"strings"

	"cs2evolution/internal/parser"
)

func GetCoachOverview(dbPath string, selectedSteamID string, mapName string, sideFilter string) (CoachOverview, error) {
	activeSide := normalizeSideFilter(sideFilter)
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return CoachOverview{}, err
	}

	players, err := fetchPlayerIdentities(db)
	if err != nil {
		return CoachOverview{}, err
	}
	if len(players) == 0 {
		return CoachOverview{
			Players:           []PlayerIdentity{},
			AvailableMaps:     []string{},
			SelectedSide:      activeSide,
			PositiveSignals:   []MetricSignal{},
			PrimaryKpis:       []CoachKpi{},
			TrainingPlan:      []CoachCallout{},
			TrainingVideos:    buildTrainingVideos(nil),
			CombatHighlights:  []CoachCallout{},
			CombatBars:        []CoachBarItem{},
			EconomyHighlights: []CoachCallout{},
			EconomyBars:       []CoachBarItem{},
			UtilityBars:       []CoachBarItem{},
			Matches:           []CoachMatchCard{},
		}, nil
	}

	activeSID := strings.TrimSpace(selectedSteamID)
	validSID := false
	for _, p := range players {
		if p.SteamID == activeSID {
			validSID = true
			break
		}
	}
	if !validSID {
		if len(players) == 1 {
			activeSID = players[0].SteamID
		} else {
			return CoachOverview{
				Players:              players,
				AvailableMaps:        []string{},
				SelectedSide:         activeSide,
				NeedsPlayerSelection: true,
				HasMatches:           true,
				PositiveSignals:      []MetricSignal{},
				PrimaryKpis:          []CoachKpi{},
				TrainingPlan:         []CoachCallout{},
				TrainingVideos:       buildTrainingVideos(nil),
				CombatHighlights:     []CoachCallout{},
				CombatBars:           []CoachBarItem{},
				EconomyHighlights:    []CoachCallout{},
				EconomyBars:          []CoachBarItem{},
				UtilityBars:          []CoachBarItem{},
				Matches:              []CoachMatchCard{},
			}, nil
		}
	}

	playerLabel := activeSID
	availableMaps := []string{}
	for _, p := range players {
		if p.SteamID == activeSID {
			playerLabel = p.DisplayName
			if p.Maps != nil {
				availableMaps = p.Maps
			}
			break
		}
	}

	activeMap := strings.TrimSpace(mapName)
	mapValid := false
	for _, m := range availableMaps {
		if m == activeMap {
			mapValid = true
			break
		}
	}
	if !mapValid {
		activeMap = ""
	}

	rows, err := fetchRows(db, activeSID, activeMap)
	if err != nil {
		return CoachOverview{}, err
	}

	var totalRounds, validRounds, wonRounds, lostRounds int
	var kills, deaths, assists, openK, openD int
	ruleHits := map[string]int{}
	ruleTarget := map[string]rawRow{}
	var adrSum, adrTakenSum, headRateSum, legsRateSum float64
	var adrCount, hitgroupCount, kitRounds, kitEligible, misalignedTotal, econEligible, zeroKitRounds int
	var utilDeaths, utilEligible, utilTotal, flashLost, smokeLost, molyLost, heLost int
	var ctPlayed, ctWon, tPlayed, tWon int
	var bodyAcc parser.BodyHitGroups
	var hasBodyData bool
	var flashAcc parser.FlashMetrics
	var hasFlashData bool
	var phaseAcc parser.PhaseKillsDeaths
	var hasPhaseData bool
	var weaponAcc parser.WeaponCategoryMap
	var hasWeaponData bool
	var buyTierAcc parser.BuyTierMap
	var hasBuyTierData bool
	var tradeUntraded, tradeDeaths int
	var hasTradeData bool
	matches := []CoachMatchCard{}
	allMoments := []CombatMoment{}
	type mapAcc struct {
		matches    int
		weapons    parser.WeaponCategoryMap
		hasWeapons bool
	}
	mapStats := map[string]*mapAcc{}

	for _, r := range rows {
		diag, bundle, err := decodePayload(r)
		if err != nil {
			return CoachOverview{}, err
		}
		ct, hasCT := diag.Aggregations.BySide["CT"]
		if hasCT {
			ctPlayed += ct.RoundsPlayed
			ctWon += ct.RoundsWon
		}
		tr, hasTR := diag.Aggregations.BySide["T"]
		if hasTR {
			tPlayed += tr.RoundsPlayed
			tWon += tr.RoundsWon
		}

		// Estatísticas respeitando o filtro de lado com fallback seguro caso by_side não exista.
		rowTotal := r.RoundsTotal
		rowValid := r.RoundsValid
		rowWon := r.RoundsWon
		rowLost := r.RoundsLost
		rowK := r.Kills
		rowD := r.Deaths
		rowA := r.Assists
		rowOpenK := 0
		rowOpenD := 0
		if hasCT {
			rowOpenK += ct.OpeningKills
			rowOpenD += ct.OpeningDeath
		}
		if hasTR {
			rowOpenK += tr.OpeningKills
			rowOpenD += tr.OpeningDeath
		}

		if activeSide == "ct" && hasCT && ct.RoundsPlayed > 0 {
			rowTotal = ct.RoundsPlayed
			rowValid = ct.RoundsPlayed
			rowWon = ct.RoundsWon
			rowLost = ct.RoundsPlayed - ct.RoundsWon
			rowK = ct.Kills
			rowD = ct.Deaths
			rowA = ct.Assists
			rowOpenK = ct.OpeningKills
			rowOpenD = ct.OpeningDeath
		} else if activeSide == "tr" && hasTR && tr.RoundsPlayed > 0 {
			rowTotal = tr.RoundsPlayed
			rowValid = tr.RoundsPlayed
			rowWon = tr.RoundsWon
			rowLost = tr.RoundsPlayed - tr.RoundsWon
			rowK = tr.Kills
			rowD = tr.Deaths
			rowA = tr.Assists
			rowOpenK = tr.OpeningKills
			rowOpenD = tr.OpeningDeath
		}

		totalRounds += rowTotal
		validRounds += rowValid
		wonRounds += rowWon
		lostRounds += rowLost
		kills += rowK
		deaths += rowD
		assists += rowA
		openK += rowOpenK
		openD += rowOpenD

		rules := parseRules(r.TriggeredRulesJSON)
		shortTags := make([]string, 0, len(rules))
		for _, rid := range rules {
			ruleHits[rid]++
			if _, exists := ruleTarget[rid]; !exists {
				ruleTarget[rid] = r
			}
			if rc, ok := ruleCopyMap[rid]; ok {
				shortTags = append(shortTags, rc.short)
			}
		}

		type groupKey struct {
			ruleID  string
			context string
		}
		type groupAcc struct {
			title      string
			cause      string
			nextAction string
			tone       string
			rounds     []int
			seenRound  map[int]struct{}
			count      int
		}
		groupedEv := map[groupKey]*groupAcc{}
		for _, p := range diag.Priorities {
			rc := ruleCopyMap[p.RuleID]
			tone := "attention"
			if p.Severity == "high" {
				tone = "priority"
			}
			for _, ev := range p.EvidenceSample {
				ctx := strings.TrimSpace(ev.Context)
				k := groupKey{ruleID: p.RuleID, context: ctx}
				g, exists := groupedEv[k]
				if !exists {
					g = &groupAcc{
						title:      firstNonEmpty(rc.title, p.Title),
						cause:      firstNonEmpty(rc.cause, p.Title),
						nextAction: firstNonEmpty(p.RecommendedFocus, rc.action),
						tone:       tone,
						seenRound:  map[int]struct{}{},
					}
					groupedEv[k] = g
				}
				g.count++
				if ev.Round > 0 {
					if _, ok := g.seenRound[ev.Round]; !ok {
						g.seenRound[ev.Round] = struct{}{}
						g.rounds = append(g.rounds, ev.Round)
					}
				}
			}
		}
		denomRounds := rowValid
		if denomRounds <= 0 {
			denomRounds = 1
		}
		for k, g := range groupedEv {
			sort.Ints(g.rounds)
			roundTags := make([]string, 0, len(g.rounds))
			for _, rn := range g.rounds {
				roundTags = append(roundTags, fmt.Sprintf("R%d", rn))
			}
			situation := g.title
			if k.context != "" {
				situation = k.context + " · " + g.title
			}
			rate := float64(g.count) / float64(denomRounds)
			freqLabel := fmt.Sprintf("%dx na partida · %.2f/round", g.count, rate)
			roundsSummary := "Rounds variados"
			if len(roundTags) > 0 {
				roundsSummary = strings.Join(roundTags, ", ")
			}
			allMoments = append(allMoments, CombatMoment{
				MapName:        r.Map,
				Situation:      situation,
				FrequencyLabel: freqLabel,
				Occurrences:    g.count,
				PerRoundRate:   rate,
				RoundsSummary:  roundsSummary,
				RuleTitle:      g.title,
				RuleID:         k.ruleID,
				Category:       RuleCategory(k.ruleID),
				Cause:          g.cause,
				NextAction:     g.nextAction,
				Tone:           g.tone,
				DemoSHA256:     r.DemoSHA256,
				SteamID:        r.FocusSteamID,
				Ruleset:        r.RulesetVersion,
			})
		}

		ma, ok := mapStats[r.Map]
		if !ok {
			ma = &mapAcc{}
			mapStats[r.Map] = ma
		}
		ma.matches++

		if bundle != nil {
			if bundle.CombatSignals != nil {
				adrSum += bundle.CombatSignals.Adr.Adr
				adrTakenSum += bundle.CombatSignals.Adr.Taken
				adrCount++
				hg := bundle.CombatSignals.Hitgroup
				if hg.Status != "insufficient_data" && (hg.HeadRate > 0 || hg.LegsRate > 0) {
					headRateSum += hg.HeadRate
					legsRateSum += hg.LegsRate
					hitgroupCount++
				}
				if bhg := bundle.CombatSignals.BodyHitGroups; bhg != nil {
					hasBodyData = true
					sel := selectSideBodyHitGroups(bhg, activeSide)
					addBodyHitGroups(&bodyAcc, sel)
				}
				if rp := bundle.CombatSignals.RoundPhases; rp != nil {
					hasPhaseData = true
					sel := selectSideRoundPhases(rp, activeSide)
					addRoundPhases(&phaseAcc, sel)
				}
				if ws := bundle.CombatSignals.WeaponStats; ws != nil {
					hasWeaponData = true
					sel := selectSideWeaponStats(ws, activeSide)
					addWeaponCategoryMap(&weaponAcc, sel)
					ma.hasWeapons = true
					addWeaponCategoryMap(&ma.weapons, sel)
				}
				if ts := bundle.CombatSignals.TradeSummary; ts != nil && ts.Deaths > 0 {
					hasTradeData = true
					tradeUntraded += ts.UntradedDeaths
					tradeDeaths += ts.Deaths
				}
			}
			if bundle.EconomySignals != nil {
				kitRounds += bundle.EconomySignals.Kit.KitRounds
				kitEligible += bundle.EconomySignals.Kit.Eligible
				zeroKitRounds += bundle.EconomySignals.Kit.ZeroTeamKit
				misalignedTotal += bundle.EconomySignals.Individual.Misaligned
				econEligible += bundle.EconomySignals.Individual.Eligible
				if bt := bundle.EconomySignals.BuyTiers; bt != nil {
					hasBuyTierData = true
					sel := selectSideBuyTiers(bt, activeSide)
					addBuyTierMap(&buyTierAcc, sel)
				}
			}
			if bundle.DemoSignals != nil {
				u := bundle.DemoSignals.UtilityLost
				utilDeaths += u.WithUtility
				utilEligible += u.Eligible
				utilTotal += u.TotalLost
				flashLost += u.ByType.Flash
				smokeLost += u.ByType.Smoke
				molyLost += u.ByType.Molotov
				heLost += u.ByType.HE
				if fi := bundle.DemoSignals.FlashImpact; fi != nil {
					hasFlashData = true
					sel := selectSideFlashMetrics(fi, activeSide)
					flashAcc.EnemiesFlashed += sel.EnemiesFlashed
					flashAcc.TeamFlashed += sel.TeamFlashed
					flashAcc.FlashAssists += sel.FlashAssists
				}
			}
		}

		kdVal := float64(rowK)
		if rowD > 0 {
			kdVal = float64(rowK) / float64(rowD)
		}
		pLabel := playerLabel
		if r.PlayerName.Valid && strings.TrimSpace(r.PlayerName.String) != "" {
			pLabel = r.PlayerName.String
		}
		roundsLabel := fmt.Sprintf("%d/%d rounds válidos", rowValid, rowTotal)
		if activeSide != "all" {
			roundsLabel = fmt.Sprintf("%d rounds (%s)", rowValid, sideFilterLabel(activeSide))
		}
		matches = append(matches, CoachMatchCard{
			DemoSHA256:      r.DemoSHA256,
			FocusSteamID:    r.FocusSteamID,
			RulesetVersion:  r.RulesetVersion,
			MapName:         r.Map,
			PlayerLabel:     pLabel,
			ScoreLabel:      fmt.Sprintf("%d–%d", rowWon, rowLost),
			KDALabel:        fmt.Sprintf("%d/%d/%d", rowK, rowD, rowA),
			KDValue:         fmt.Sprintf("%.2f", kdVal),
			RoundsLabel:     roundsLabel,
			FocusTags:       shortTags,
			HasFullAnalysis: r.HasAuxiliarySignals == 1,
		})
	}

	// Plano de treino ordenado por recorrência
	ruleIDs := make([]string, 0, len(ruleHits))
	for rid := range ruleHits {
		ruleIDs = append(ruleIDs, rid)
	}
	sort.Slice(ruleIDs, func(i, j int) bool {
		if ruleHits[ruleIDs[i]] != ruleHits[ruleIDs[j]] {
			return ruleHits[ruleIDs[i]] > ruleHits[ruleIDs[j]]
		}
		return ruleIDs[i] < ruleIDs[j]
	})

	trainingPlan := make([]CoachCallout, 0, len(ruleIDs))
	for _, rid := range ruleIDs {
		rc, ok := ruleCopyMap[rid]
		if !ok {
			continue
		}
		cnt := ruleHits[rid]
		tone := "attention"
		badge := fmt.Sprintf("%d/%d partida(s)", cnt, len(rows))
		if cnt >= 2 {
			tone = "priority"
			badge = fmt.Sprintf("Prioridade · %d/%d jogos", cnt, len(rows))
		}
		target := ruleTarget[rid]
		trainingPlan = append(trainingPlan, CoachCallout{
			Title:         rc.title,
			Tone:          tone,
			Badge:         badge,
			Cause:         rc.cause,
			Impact:        rc.impact,
			NextAction:    rc.action,
			RuleID:        rid,
			TargetDemoSHA: target.DemoSHA256,
			TargetSteamID: target.FocusSteamID,
			TargetRuleset: target.RulesetVersion,
		})
	}

	var headline *CoachCallout
	if len(trainingPlan) > 0 {
		top := trainingPlan[0]
		headline = &top
	} else {
		okCallout := CoachCallout{
			Title:      "Fundamentos estáveis neste recorte",
			Tone:       "ok",
			Badge:      "Bom ritmo",
			Cause:      "Nenhum hábito negativo se destacou acima do limite conservador.",
			Impact:     "Sem perda recorrente clara nos fundamentos analisados.",
			NextAction: "Continue mantendo o ritmo e abra uma partida se quiser revisar detalhes.",
		}
		headline = &okCallout
	}

	openDiff := openK - openD
	openTone := "ok"
	if openDiff < 0 {
		openTone = "attention"
	}
	adrStr := "—"
	adrTakenStr := "—"
	adrHint := "Sem dados de combate nas demos"
	adrTone := "neutral"
	combatBars := []CoachBarItem{}
	if adrCount > 0 {
		avgAdr := adrSum / float64(adrCount)
		avgTaken := adrTakenSum / float64(adrCount)
		diff := avgAdr - avgTaken
		adrStr = fmt.Sprintf("%.0f", avgAdr)
		adrTakenStr = fmt.Sprintf("%.0f", avgTaken)
		adrHint = fmt.Sprintf("%+.0f de saldo/round", diff)
		if diff >= 0 {
			adrTone = "ok"
		} else {
			adrTone = "attention"
		}
		combatBars = append(combatBars,
			CoachBarItem{Label: "Dano causado", Ratio: clamp01(avgAdr / 120), Display: fmt.Sprintf("%.0f/round", avgAdr), Tone: "ok"},
			CoachBarItem{Label: "Dano sofrido", Ratio: clamp01(avgTaken / 120), Display: fmt.Sprintf("%.0f/round", avgTaken), Tone: "attention"},
		)
	}
	hsStr := "—"
	hsHint := "Ingira demo completa para HS%"
	if hitgroupCount > 0 {
		avgHead := headRateSum / float64(hitgroupCount)
		avgLegs := legsRateSum / float64(hitgroupCount)
		hsStr = pct(avgHead)
		hsHint = fmt.Sprintf("Acertos na cabeça · pernas %s", pct(avgLegs))
		combatBars = append(combatBars,
			CoachBarItem{Label: "Acertos na cabeça (HS%)", Ratio: clamp01(avgHead), Display: hsStr, Tone: "ok"},
			CoachBarItem{Label: "Acertos nas pernas", Ratio: clamp01(avgLegs), Display: pct(avgLegs), Tone: "neutral"},
		)
	}

	kitStr := "—"
	kitHint := "Ingira a demo completa para ver kit CT"
	kitTone := "neutral"
	economyBars := []CoachBarItem{}
	economyHighlights := []CoachCallout{}
	if kitEligible > 0 {
		rate := float64(kitRounds) / float64(kitEligible)
		kitStr = pct(rate)
		kitHint = fmt.Sprintf("%d/%d rounds CT · %d sem kit no time", kitRounds, kitEligible, zeroKitRounds)
		if rate < 0.5 || zeroKitRounds > 0 {
			kitTone = "attention"
			economyHighlights = append(economyHighlights, CoachCallout{
				Title:      "Kit de desarme (CT) faltando na defesa",
				Tone:       "attention",
				Badge:      "Kit CT",
				Cause:      fmt.Sprintf("Posse em %s dos rounds comprados de CT.", pct(rate)),
				Impact:     fmt.Sprintf("%d round(s) com o time inteiro sem kit para desarmar.", zeroKitRounds),
				NextAction: "Priorize 1–2 kits divididos entre os jogadores que seguram os bombsites antes de comprar outra granada.",
			})
		} else {
			kitTone = "ok"
		}
		economyBars = append(economyBars, CoachBarItem{
			Label: "Posse de kit CT", Ratio: clamp01(rate), Display: kitStr, Tone: kitTone,
		})
	}
	if econEligible > 0 {
		alignRate := 1.0 - float64(misalignedTotal)/float64(econEligible)
		economyBars = append(economyBars, CoachBarItem{
			Label: "Alinhamento de compras", Ratio: clamp01(alignRate), Display: pct(alignRate), Tone: "ok",
		})
	}

	utilityBars := []CoachBarItem{}
	if utilEligible > 0 && utilTotal > 0 {
		denom := float64(utilTotal)
		utilityBars = []CoachBarItem{
			{Label: "Flashes", Ratio: float64(flashLost) / denom, Display: fmt.Sprintf("%d não usada(s)", flashLost), Tone: "neutral"},
			{Label: "Smokes", Ratio: float64(smokeLost) / denom, Display: fmt.Sprintf("%d não usada(s)", smokeLost), Tone: "neutral"},
			{Label: "Molotovs", Ratio: float64(molyLost) / denom, Display: fmt.Sprintf("%d não usada(s)", molyLost), Tone: "neutral"},
			{Label: "HEs", Ratio: float64(heLost) / denom, Display: fmt.Sprintf("%d não usada(s)", heLost), Tone: "neutral"},
		}
		if float64(utilDeaths)/float64(utilEligible) >= 0.45 {
			economyHighlights = append(economyHighlights, CoachCallout{
				Title:      "Granadas ficando guardadas ao cair",
				Tone:       "attention",
				Badge:      "Utilitárias",
				Cause:      fmt.Sprintf("Você caiu com granada sem usar em %d de %d mortes.", utilDeaths, utilEligible),
				Impact:     "Menos espaço ganho e menos suporte antes da troca decisiva.",
				NextAction: "Defina um momento fixo no início do round para usar uma flash ou smoke útil antes do duelo.",
			})
		}
	}

	wr := 0.0
	if wonRounds+lostRounds > 0 {
		wr = float64(wonRounds) / float64(wonRounds+lostRounds)
	}
	kd := float64(kills)
	if deaths > 0 {
		kd = float64(kills) / float64(deaths)
	}

	var ctWR, tWR float64
	if ctPlayed > 0 {
		ctWR = float64(ctWon) / float64(ctPlayed)
	}
	if tPlayed > 0 {
		tWR = float64(tWon) / float64(tPlayed)
	}
	dominantSide := "—"
	dominantSideHint := "Sem rounds por lado"
	if ctPlayed > 0 || tPlayed > 0 {
		switch {
		case ctWR-tWR >= 0.05:
			dominantSide = "CT"
		case tWR-ctWR >= 0.05:
			dominantSide = "TR"
		default:
			dominantSide = "Equilibrado"
		}
		dominantSideHint = fmt.Sprintf("CT %s vs TR %s", pct(ctWR), pct(tWR))
	}

	openingHint := fmt.Sprintf("%dV / %dD", openK, openD)
	if tradeAlerts := ruleHits["RULE-TRD-001"]; tradeAlerts > 0 {
		openingHint += fmt.Sprintf(" · %d alerta(s) de troca", tradeAlerts)
	}

	econRateStr := "—"
	econHintStr := "Ingira demo completa para economia"
	if econEligible > 0 {
		aligned := econEligible - misalignedTotal
		econRateStr = pct(float64(aligned) / float64(econEligible))
		econHintStr = fmt.Sprintf("%d/%d rounds alinhados", aligned, econEligible)
	}

	hudSummary := &HudSummary{
		DominantSide:     dominantSide,
		DominantSideHint: dominantSideHint,
		CTWinRate:        ctWR,
		TWinRate:         tWR,
		CTRoundsLabel:    fmt.Sprintf("%d/%d", ctWon, ctPlayed),
		TRoundsLabel:     fmt.Sprintf("%d/%d", tWon, tPlayed),
		KDValue:          fmt.Sprintf("%.2f", kd),
		KDALabel:         fmt.Sprintf("%d/%d/%d", kills, deaths, assists),
		ADRValue:         adrStr,
		ADRHint:          adrHint,
		OpeningDiff:      fmt.Sprintf("%+d", openDiff),
		OpeningHint:      openingHint,
		EconomyRate:      econRateStr,
		EconomyHint:      econHintStr,
		KitCTRate:        kitStr,
		KitCTHint:        kitHint,
		KitCTTone:        kitTone,
	}

	combatHighlights := make([]CoachCallout, 0, 3)
	for _, c := range trainingPlan {
		if c.RuleID == "RULE-MOV-001" || c.RuleID == "RULE-OPN-001" || c.RuleID == "RULE-TRD-001" {
			combatHighlights = append(combatHighlights, c)
		}
	}
	trainingPlan = DiversifyCallouts(trainingPlan, 6, 2)
	combatHighlights = DiversifyCallouts(combatHighlights, 4, 2)
	combatMoments := DiversifyCombatMoments(allMoments, 12, 3)

	tradeLabel := "Sem alertas"
	tradeTone := "ok"
	if trHits := ruleHits["RULE-TRD-001"]; trHits > 0 {
		tradeLabel = fmt.Sprintf("%d partida(s) c/ alerta", trHits)
		if trHits >= 2 {
			tradeTone = "priority"
		} else {
			tradeTone = "attention"
		}
	}

	combatSummary := &CombatSummary{
		SideLabel:    sideFilterLabel(activeSide),
		KDValue:      fmt.Sprintf("%.2f", kd),
		KDALabel:     fmt.Sprintf("%d/%d/%d", kills, deaths, assists),
		ADRValue:     adrStr,
		ADRTaken:     adrTakenStr,
		ADRHint:      adrHint,
		HSValue:      hsStr,
		HSHint:       hsHint,
		OpeningLabel: fmt.Sprintf("%d FK / %d FD (%+d)", openK, openD, openDiff),
		OpeningTone:  openTone,
		TradeLabel:   tradeLabel,
		TradeTone:    tradeTone,
		Moments:      combatMoments,
	}

	roleInput := RoleAffinityInput{
		Side:          activeSide,
		Rounds:        validRounds,
		Kills:         kills,
		Deaths:        deaths,
		Assists:       assists,
		OpeningKills:  openK,
		OpeningDeaths: openD,
	}
	if adrCount > 0 {
		roleInput.AvgADR = adrSum / float64(adrCount)
		roleInput.HasADR = true
	}
	if hitgroupCount > 0 {
		roleInput.HeadRate = headRateSum / float64(hitgroupCount)
		roleInput.HasHeadRate = true
	}
	if kitEligible > 0 && activeSide != "tr" {
		roleInput.KitRate = float64(kitRounds) / float64(kitEligible)
		roleInput.HasKitRate = true
	}
	if econEligible > 0 {
		roleInput.EconAlignRate = 1.0 - float64(misalignedTotal)/float64(econEligible)
		roleInput.HasEconRate = true
	}
	if utilEligible > 0 {
		roleInput.UtilUseRate = 1.0 - float64(utilDeaths)/float64(utilEligible)
		roleInput.HasUtilRate = true
	}
	if hasFlashData {
		roleInput.EnemiesFlashed = flashAcc.EnemiesFlashed
		roleInput.FlashAssists = flashAcc.FlashAssists
		roleInput.HasFlashStats = true
	}
	mapWeaponInputs := make([]mapWeaponInput, 0, len(mapStats))
	for mName, ma := range mapStats {
		mapWeaponInputs = append(mapWeaponInputs, mapWeaponInput{
			mapName:      mName,
			matchesCount: ma.matches,
			weapons:      ma.weapons,
			hasWeapons:   ma.hasWeapons,
		})
	}
	hitgroupStats := buildHitGroupStats(activeSide, bodyAcc, hasBodyData)
	flashSummary := buildFlashSummary(activeSide, flashAcc, hasFlashData, utilDeaths, utilTotal, utilEligible, validRounds)
	roundPhases := buildRoundPhaseSummary(activeSide, phaseAcc, hasPhaseData)
	weaponStats := buildWeaponUsageReport(activeSide, weaponAcc, hasWeaponData, activeMap, mapWeaponInputs)
	economyUtility := buildEconomyUtilitySummary(
		activeSide, validRounds,
		utilDeaths, utilEligible, utilTotal,
		flashAcc, hasFlashData,
		kitRounds, kitEligible, zeroKitRounds,
		buyTierAcc, hasBuyTierData,
	)
	positiveSignals := BuildPositiveSignals(PositiveSignalsInput{
		Side:           activeSide,
		ValidRounds:    validRounds,
		OpenKills:      openK,
		OpenDeaths:     openD,
		WeaponStats:    weaponStats,
		HasTradeData:   hasTradeData,
		TradeDeaths:    tradeDeaths,
		UntradedDeaths: tradeUntraded,
		EconomyUtility: economyUtility,
		RoundPhases:    roundPhases,
	})

	roleProfile := ComputeRoleAffinity(roleInput)
	isIGL := readIsIGL(db, activeSID)

	return CoachOverview{
		Players:             players,
		AvailableMaps:       availableMaps,
		SelectedSteamID:     activeSID,
		SelectedPlayerLabel: playerLabel,
		SelectedMap:         activeMap,
		SelectedSide:        activeSide,
		HasMatches:          true,
		RoleProfile:         &roleProfile,
		IsIGL:               isIGL,
		Headline:            headline,
		HudSummary:          hudSummary,
		CombatSummary:       combatSummary,
		HitgroupStats:       &hitgroupStats,
		FlashSummary:        &flashSummary,
		RoundPhases:         &roundPhases,
		WeaponStats:         &weaponStats,
		EconomyUtility:      &economyUtility,
		PositiveSignals:     positiveSignals,
		PrimaryKpis: []CoachKpi{
			{Label: "Impacto nas aberturas", Value: fmt.Sprintf("%+d", openDiff), Hint: fmt.Sprintf("%d venc. / %d perd.", openK, openD), Tone: openTone, Badge: "Duelos iniciais"},
			{Label: "Dano por round", Value: adrStr, Hint: adrHint, Tone: adrTone, Badge: "Combate"},
			{Label: "Kit CT e compras", Value: kitStr, Hint: kitHint, Tone: kitTone, Badge: "Economia"},
			{Label: "Partidas analisadas", Value: fmt.Sprintf("%d", len(rows)), Hint: fmt.Sprintf("%d/%d rounds válidos", validRounds, totalRounds), Tone: "neutral", Badge: "Base"},
		},
		TeamContext: &TeamContext{
			Score:   fmt.Sprintf("%d rounds vencidos e %d perdidos (%s)", wonRounds, lostRounds, pct(wr)),
			Matches: fmt.Sprintf("%d partida(s) selecionada(s)", len(rows)),
			KDA:     fmt.Sprintf("%d abates / %d mortes / %d assist. (K/D %.2f)", kills, deaths, assists, kd),
			Note:    "Resultado do time serve como contexto — sua evolução real aparece nos hábitos individuais acima.",
		},
		TrainingPlan:      trainingPlan,
		TrainingVideos:    buildTrainingVideos(ruleHits),
		CombatHighlights:  combatHighlights,
		CombatBars:        combatBars,
		EconomyHighlights: economyHighlights,
		EconomyBars:       economyBars,
		UtilityBars:       utilityBars,
		Matches:           matches,
		TechnicalAudit: TechnicalAudit{
			FocusSteamID: activeSID,
		},
	}, nil
}

