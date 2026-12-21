package store

import (
	"errors"
	"fmt"
	"sort"
	"strings"

	"cs2evolution/internal/parser"
)

func GetMatchDetail(dbPath string, demoSHA256 string, focusSteamID string, rulesetVersion string, sideFilter string) (CoachMatchDetail, error) {
	activeSide := normalizeSideFilter(sideFilter)
	db, _, _, err := getSharedDB(dbPath)
	if err != nil {
		return CoachMatchDetail{}, err
	}

	target, err := fetchMatchRow(db, demoSHA256, focusSteamID, rulesetVersion)
	if err != nil {
		return CoachMatchDetail{}, err
	}
	if target == nil {
		return CoachMatchDetail{}, errors.New("partida não encontrada no banco local")
	}

	diag, bundle, err := decodePayload(*target)
	if err != nil {
		return CoachMatchDetail{}, err
	}
	pLabel := target.FocusSteamID
	if target.PlayerName.Valid && strings.TrimSpace(target.PlayerName.String) != "" {
		pLabel = strings.TrimSpace(target.PlayerName.String)
	}

	focusItems := make([]CoachCallout, 0, len(diag.Priorities))
	rawMoments := []string{}
	for _, p := range diag.Priorities {
		rc := ruleCopyMap[p.RuleID]
		ctxCounts := map[string]int{}
		ctxRounds := map[string][]int{}
		ctxSeen := map[string]map[int]struct{}{}
		for _, ev := range p.EvidenceSample {
			// Preserva referência técnica bruta apenas dentro do drawer recolhido.
			raw := parser.FormatMoment(ev.Round, ev.Tick)
			if strings.TrimSpace(ev.Context) != "" {
				raw += " · " + strings.TrimSpace(ev.Context)
			}
			rawMoments = append(rawMoments, raw)

			label := strings.TrimSpace(ev.Context)
			if label == "" {
				label = "Situação geral"
			}
			ctxCounts[label]++
			if _, ok := ctxSeen[label]; !ok {
				ctxSeen[label] = map[int]struct{}{}
			}
			if ev.Round > 0 {
				if _, exists := ctxSeen[label][ev.Round]; !exists {
					ctxSeen[label][ev.Round] = struct{}{}
					ctxRounds[label] = append(ctxRounds[label], ev.Round)
				}
			}
		}
		labels := make([]string, 0, len(ctxCounts))
		for lbl := range ctxCounts {
			labels = append(labels, lbl)
		}
		sort.Slice(labels, func(i, j int) bool {
			if ctxCounts[labels[i]] != ctxCounts[labels[j]] {
				return ctxCounts[labels[i]] > ctxCounts[labels[j]]
			}
			return labels[i] < labels[j]
		})
		moments := make([]string, 0, len(labels))
		for _, lbl := range labels {
			rounds := ctxRounds[lbl]
			sort.Ints(rounds)
			rTags := make([]string, 0, len(rounds))
			for _, rn := range rounds {
				rTags = append(rTags, fmt.Sprintf("R%d", rn))
			}
			chip := fmt.Sprintf("%s · %dx", lbl, ctxCounts[lbl])
			if len(rTags) > 0 {
				chip += fmt.Sprintf(" (%s)", strings.Join(rTags, ", "))
			}
			moments = append(moments, chip)
		}
		tone := "attention"
		if p.Severity == "high" {
			tone = "priority"
		}
		focusItems = append(focusItems, CoachCallout{
			Title:           firstNonEmpty(rc.title, p.Title),
			Tone:            tone,
			Badge:           fmt.Sprintf("Prioridade #%d", p.Rank),
			Cause:           firstNonEmpty(rc.cause, p.Title),
			Impact:          firstNonEmpty(rc.impact, "Aumenta a chance de perder o round."),
			NextAction:      firstNonEmpty(p.RecommendedFocus, rc.action),
			EvidenceMoments: moments,
			RuleID:          p.RuleID,
		})
	}

	recs := []RecommendationItem{}
	if bundle != nil && bundle.Recommendations != nil {
		for _, g := range bundle.Recommendations.Groups {
			short := ruleCopyMap[g.RuleID].short
			if short == "" {
				short = "Treino"
			}
			for _, it := range g.Items {
				recs = append(recs, RecommendationItem{
					RuleShort:      short,
					Title:          it.Title,
					Source:         it.Source,
					URL:            firstNonEmpty(it.TimestampedURL, it.URL),
					PracticalFocus: it.PracticalFocus,
					WhenToApply:    it.WhenToApply,
				})
			}
		}
	}

	combatNotes := []string{}
	economyNotes := []string{}
	mapNotes := []string{}
	if bundle != nil {
		if bundle.CombatSignals != nil {
			combatNotes = append(combatNotes,
				fmt.Sprintf("Dano médio por round: %.0f causado vs %.0f sofrido.", bundle.CombatSignals.Adr.Adr, bundle.CombatSignals.Adr.Taken),
				fmt.Sprintf("Mira na cabeça em %s dos acertos diretos.", pct(bundle.CombatSignals.Hitgroup.HeadRate)),
			)
		}
		if bundle.EconomySignals != nil {
			economyNotes = append(economyNotes,
				fmt.Sprintf("Kit de desarme (CT): %d de %d rounds comprados.", bundle.EconomySignals.Kit.KitRounds, bundle.EconomySignals.Kit.Eligible),
				fmt.Sprintf("Compras desalinhadas com o time: %d round(s).", bundle.EconomySignals.Individual.Misaligned),
			)
		}
		if bundle.DemoSignals != nil && bundle.DemoSignals.UtilityLost.Eligible > 0 {
			u := bundle.DemoSignals.UtilityLost
			economyNotes = append(economyNotes, fmt.Sprintf("Granadas guardadas ao cair em %d de %d mortes.", u.WithUtility, u.Eligible))
		}
		if bundle.Insights != nil {
			for _, h := range bundle.Insights.ZoneHotspots {
				if h.Kind == "site" {
					mapNotes = append(mapNotes, fmt.Sprintf("Contexto coletivo no Site %s: %d plant(s).", h.Name, h.SitePlants))
				} else {
					mapNotes = append(mapNotes, fmt.Sprintf("Zona %s: %d morte(s) sua(s), %d sem troca.", h.Name, h.Deaths, h.UntradedDeath))
				}
			}
		}
	}

	headline := "Boa partida sem alertas críticos confirmados"
	if len(focusItems) > 0 {
		headline = focusItems[0].Title
	}
	sideBars := []CoachBarItem{}
	ct := diag.Aggregations.BySide["CT"]
	tr := diag.Aggregations.BySide["T"]
	if ct.RoundsPlayed > 0 || tr.RoundsPlayed > 0 {
		ctWR := 0.0
		if ct.RoundsPlayed > 0 {
			ctWR = float64(ct.RoundsWon) / float64(ct.RoundsPlayed)
		}
		tWR := 0.0
		if tr.RoundsPlayed > 0 {
			tWR = float64(tr.RoundsWon) / float64(tr.RoundsPlayed)
		}
		sideBars = []CoachBarItem{
			{Label: "Defesa (CT)", Ratio: ctWR, Display: fmt.Sprintf("%dV–%dD (%s)", ct.RoundsWon, ct.RoundsPlayed-ct.RoundsWon, pct(ctWR)), Tone: "neutral"},
			{Label: "Ataque (T)", Ratio: tWR, Display: fmt.Sprintf("%dV–%dD (%s)", tr.RoundsWon, tr.RoundsPlayed-tr.RoundsWon, pct(tWR)), Tone: "neutral"},
		}
	}

	scoreContext := fmt.Sprintf("Contexto de equipe: %d–%d", target.RoundsWon, target.RoundsLost)
	kdaLabel := fmt.Sprintf("%d abates / %d mortes / %d assistências", target.Kills, target.Deaths, target.Assists)
	if activeSide == "ct" && ct.RoundsPlayed > 0 {
		scoreContext = fmt.Sprintf("Lado CT: %dV–%dD", ct.RoundsWon, ct.RoundsPlayed-ct.RoundsWon)
		kdaLabel = fmt.Sprintf("%d abates / %d mortes / %d assistências (CT)", ct.Kills, ct.Deaths, ct.Assists)
	} else if activeSide == "tr" && tr.RoundsPlayed > 0 {
		scoreContext = fmt.Sprintf("Lado TR: %dV–%dD", tr.RoundsWon, tr.RoundsPlayed-tr.RoundsWon)
		kdaLabel = fmt.Sprintf("%d abates / %d mortes / %d assistências (TR)", tr.Kills, tr.Deaths, tr.Assists)
	}

	return CoachMatchDetail{
		MapName:         target.Map,
		PlayerLabel:     pLabel,
		SelectedSide:    activeSide,
		ScoreContext:    scoreContext,
		KDALabel:        kdaLabel,
		Headline:        headline,
		FocusItems:      focusItems,
		Recommendations: recs,
		SideBars:        sideBars,
		CombatNotes:     combatNotes,
		EconomyNotes:    economyNotes,
		MapNotes:        mapNotes,
		TechnicalAudit: TechnicalAudit{
			FocusSteamID:   target.FocusSteamID,
			DemoSHA256:     target.DemoSHA256,
			RulesetVersion: target.RulesetVersion,
			PayloadKind:    target.PayloadKind,
			RawMoments:     rawMoments,
			RawJSON:        target.PayloadJSON,
		},
	}, nil
}
