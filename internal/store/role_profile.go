package store

import (
	"fmt"
	"math"
	"sort"
	"strings"
)

type RoleAffinity struct {
	ClosestRole string `json:"closestRole"` // "AWPer" | "Rifler" | "Suporte"
	AWPerPct    int    `json:"awperPct"`
	RiflerPct   int    `json:"riflerPct"`
	SupportPct  int    `json:"supportPct"`
	Summary     string `json:"summary"`
	Side        string `json:"side"` // "all" | "ct" | "tr"
	HasData     bool   `json:"hasData"`
}

// RoleAffinityInput reúne métricas já disponíveis no recorte (com fallback seguro 0).
type RoleAffinityInput struct {
	Side           string
	Rounds         int
	Kills          int
	Deaths         int
	Assists        int
	OpeningKills   int
	OpeningDeaths  int
	AvgADR         float64
	HasADR         bool
	HeadRate       float64
	HasHeadRate    bool
	KitRate        float64
	HasKitRate     bool
	EconAlignRate  float64
	HasEconRate    bool
	UtilUseRate    float64
	HasUtilRate    bool
	EnemiesFlashed int
	FlashAssists   int
	HasFlashStats  bool
}


type TrainingVideo struct {
	ID             string   `json:"id"`
	Theme          string   `json:"theme"`
	Title          string   `json:"title"`
	Channel        string   `json:"channel"`
	URL            string   `json:"url"`
	TimestampLabel string   `json:"timestampLabel"`
	PracticalFocus string   `json:"practicalFocus"`
	WhenToApply    string   `json:"whenToApply"`
	RuleID         string   `json:"ruleId"`
	Roles          []string `json:"roles"`
	Matched        bool     `json:"matched"`
}


var curatedTrainingVideos = []TrainingVideo{
	{
		ID:             "vid-mov-taco-strafe",
		Theme:          "Mira & Movimentação",
		Title:          "Mecânica de Freio (Counter-Strafing), Controle de Spray e Previsão de Cenário",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=rwaukteFbFI&t=33s",
		TimestampLabel: "00:33–03:36",
		PracticalFocus: "Aplicar counter-strafe com tecla oposta, controlar o recuo inicial e antecipar ângulos com a mira.",
		WhenToApply:    "Quando o diagnóstico indicar tiros em movimento ou dificuldade de parada antes de disparar.",
		RuleID:         "RULE-MOV-001",
		Roles:          []string{"Rifler"},
	},
	{
		ID:             "vid-mov-voo-aiming",
		Theme:          "Mira & Movimentação",
		Title:          "Stop AIMING Like a Noob // CS2 Aiming Guide",
		Channel:        "voocsgo",
		URL:            "https://www.youtube.com/watch?v=DN3gxr5Tpus",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Combinar pre-stopping, visualização de ângulos e microajustes após o primeiro tiro.",
		WhenToApply:    "Quando abrir ângulos e trocar tiros priorizando posicionamento de mira e controle de passo.",
		RuleID:         "RULE-MOV-001",
		Roles:          []string{"Rifler", "AWPer"},
	},
	{
		ID:             "vid-trd-taco-mirage",
		Theme:          "Trocas & Abertura",
		Title:          "Taco analisa DEMO de inscrito na FACEIT sem dó (ep. 3)",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=iEeGLj2pVQ0",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Dosar agressividade e evitar entrar sozinho em áreas perigosas sem suporte ou sincronização.",
		WhenToApply:    "Quando morrer isolado (sem troca) no ataque ou em situações de retake.",
		RuleID:         "RULE-TRD-001",
		Roles:          []string{"Rifler", "Suporte"},
	},
	{
		ID:             "vid-trd-taco-cache",
		Theme:          "Trocas & Abertura",
		Title:          "Como DOMINAR a NOVA CACHE de CT igual um PRO PLAYER",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=43zidXO_8GE",
		TimestampLabel: "Vídeo completo",
		PracticalFocus: "Coordenar posicionamento cruzado e utilitários CT para apoiar trocas e segurar o meio.",
		WhenToApply:    "Quando jogar de CT e precisar evitar mortes isoladas e sincronizar rotações.",
		RuleID:         "RULE-TRD-001",
		Roles:          []string{"AWPer", "Suporte"},
	},
	{
		ID:             "vid-opn-dnx-dust2",
		Theme:          "Trocas & Abertura",
		Title:          "Dicas práticas para não perder trocação no CS2",
		Channel:        "DNX - CSGO",
		URL:            "https://www.youtube.com/watch?v=Gc5uzOWfe2M&t=445s",
		TimestampLabel: "07:25–08:19",
		PracticalFocus: "Ler o radar para antecipar posições e usar strafe + utilitários para abrir duelos vantajosos.",
		WhenToApply:    "Quando disputar duelos de abertura (FK/FD) ou avanços de bombsite.",
		RuleID:         "RULE-OPN-001",
		Roles:          []string{"AWPer", "Rifler"},
	},
	{
		ID:             "vid-utl-devil-flash",
		Theme:          "Utilitários & Economia",
		Title:          "Maitriser les Flash sur CS2 #1 (Pop-flash e suporte)",
		Channel:        "DEVIL",
		URL:            "https://www.youtube.com/watch?v=6Bdo4Cg5tQM&t=170s",
		TimestampLabel: "02:50–11:15",
		PracticalFocus: "Executar pop-flashes rápidas, dosar força do arremesso e evitar cegar aliados.",
		WhenToApply:    "Quando utilitárias estiverem ficando sem uso ao cair ou cegando companheiros.",
		RuleID:         "RULE-UTL-001",
		Roles:          []string{"Suporte"},
	},
	{
		ID:             "vid-eco-taco-pistols",
		Theme:          "Utilitários & Economia",
		Title:          "Como vencer os rounds PISTOLS no CS2 (aula completa)",
		Channel:        "TACOCS",
		URL:            "https://www.youtube.com/watch?v=z2j0JESdxYE&t=15s",
		TimestampLabel: "00:15+",
		PracticalFocus: "Adaptar cadência de tiro, distância de combate e mira ao tipo de pistola e economia.",
		WhenToApply:    "Quando disputar rounds pistol ou eco exigindo disciplina e gestão de risco.",
		RuleID:         "RULE-ECO-001",
		Roles:          []string{"Rifler", "Suporte"},
	},
	{
		ID:             "vid-eco-dnx-solo",
		Theme:          "Utilitários & Economia",
		Title:          "Dicas para melhorar e gerir economia em solo queue no CS2",
		Channel:        "DNX - CSGO",
		URL:            "https://www.youtube.com/watch?v=fEdjAY5rUiY&t=466s",
		TimestampLabel: "07:46–14:33",
		PracticalFocus: "Evitar compras desesperadas, segurar economia com disciplina e buscar trocas em equipe.",
		WhenToApply:    "Quando houver compras desalinhadas com o time ou rounds econômicos difíceis.",
		RuleID:         "RULE-ECO-001",
		Roles:          []string{"AWPer", "Suporte"},
	},
}

// ComputeRoleAffinity calcula de forma determinística a proximidade normalizada (soma 100%)
// entre AWPer, Rifler e Suporte a partir das métricas já disponíveis no recorte.
func ComputeRoleAffinity(in RoleAffinityInput) RoleAffinity {
	side := normalizeSideFilter(in.Side)
	if in.Rounds <= 0 || (in.Kills == 0 && in.Deaths == 0 && in.Assists == 0) {
		return RoleAffinity{
			ClosestRole: "Rifler",
			AWPerPct:    33,
			RiflerPct:   34,
			SupportPct:  33,
			Summary:     "Ainda há poucos dados neste recorte para diferenciar seu estilo — importe mais demos para refinar o perfil.",
			Side:        side,
			HasData:     false,
		}
	}

	rounds := float64(in.Rounds)
	kpr := float64(in.Kills) / rounds
	dpr := float64(in.Deaths) / rounds
	apr := float64(in.Assists) / rounds
	kd := float64(in.Kills)
	if in.Deaths > 0 {
		kd = float64(in.Kills) / float64(in.Deaths)
	}
	assistToKill := float64(in.Assists)
	if in.Kills > 0 {
		assistToKill = float64(in.Assists) / float64(in.Kills)
	}
	openTotal := in.OpeningKills + in.OpeningDeaths
	openRate := float64(openTotal) / rounds
	openWR := 0.5
	if openTotal > 0 {
		openWR = float64(in.OpeningKills) / float64(openTotal)
	}

	// Base comum (10.0) evita extremos de 0% ou 100% em amostras curtas.
	awperScore := 10.0 +
		clamp01((0.75-dpr)/0.45)*28.0 +
		clamp01((kd-0.85)/1.15)*22.0 +
		clamp01((0.30-assistToKill)/0.30)*8.0
	if openTotal > 0 {
		awperScore += openWR * clamp01(float64(openTotal)/4.0) * 18.0
	}
	if in.HasHeadRate {
		awperScore += clamp01((0.45-in.HeadRate)/0.30) * 24.0
	}

	riflerScore := 10.0 +
		clamp01(kpr/1.0)*26.0 +
		clamp01(openRate/0.30)*18.0
	if in.HasADR {
		riflerScore += clamp01((in.AvgADR-55.0)/45.0) * 26.0
	} else {
		riflerScore += clamp01(kpr/0.95) * 16.0
	}
	if in.HasHeadRate {
		riflerScore += clamp01((in.HeadRate-0.28)/0.32) * 26.0
	}

	supportScore := 10.0 +
		clamp01(apr/0.35)*28.0 +
		clamp01(assistToKill/0.55)*22.0
	if in.HasUtilRate {
		supportScore += clamp01(in.UtilUseRate) * 22.0
	}
	if in.HasKitRate && side != "tr" {
		supportScore += clamp01(in.KitRate) * 20.0
	}
	if in.HasEconRate {
		supportScore += clamp01(in.EconAlignRate) * 14.0
	}
	if in.HasFlashStats && in.Rounds > 0 {
		supportScore += clamp01((float64(in.EnemiesFlashed)/rounds)/0.60)*16.0 +
			clamp01((float64(in.FlashAssists)/rounds)/0.15)*10.0
	}

	total := awperScore + riflerScore + supportScore
	if total <= 0 {
		return RoleAffinity{
			ClosestRole: "Rifler",
			AWPerPct:    33,
			RiflerPct:   34,
			SupportPct:  33,
			Summary:     "Ainda há poucos dados neste recorte para diferenciar seu estilo — importe mais demos para refinar o perfil.",
			Side:        side,
			HasData:     false,
		}
	}

	// Normalização por maior resto (largest remainder) com desempate determinístico: Rifler, AWPer, Suporte.
	type roleBucket struct {
		name  string
		order int
		raw   float64
		floor int
		rem   float64
	}
	buckets := []roleBucket{
		{name: "Rifler", order: 0, raw: (riflerScore / total) * 100.0},
		{name: "AWPer", order: 1, raw: (awperScore / total) * 100.0},
		{name: "Suporte", order: 2, raw: (supportScore / total) * 100.0},
	}
	sumFloor := 0
	for i := range buckets {
		f := int(math.Floor(buckets[i].raw))
		buckets[i].floor = f
		buckets[i].rem = buckets[i].raw - float64(f)
		sumFloor += f
	}
	remaining := 100 - sumFloor
	sort.SliceStable(buckets, func(i, j int) bool {
		if math.Abs(buckets[i].rem-buckets[j].rem) > 1e-9 {
			return buckets[i].rem > buckets[j].rem
		}
		return buckets[i].order < buckets[j].order
	})
	for i := 0; i < remaining && i < len(buckets); i++ {
		buckets[i].floor++
	}

	pctMap := map[string]int{}
	for _, b := range buckets {
		pctMap[b.name] = b.floor
	}
	awperPct := pctMap["AWPer"]
	riflerPct := pctMap["Rifler"]
	supportPct := pctMap["Suporte"]

	// closestRole sempre corresponde ao maior percentual inteiro (desempate determinístico: Rifler, AWPer, Suporte).
	closest := "Rifler"
	bestPct := riflerPct
	if awperPct > bestPct {
		closest = "AWPer"
		bestPct = awperPct
	}
	if supportPct > bestPct {
		closest = "Suporte"
	}

	scopeText := sideFilterLabel(side)
	var summary string
	switch closest {
	case "AWPer":
		parts := []string{fmt.Sprintf("K/D %.2f e %.2f mortes/round no recorte %s", kd, dpr, scopeText)}
		if openTotal > 0 {
			parts = append(parts, fmt.Sprintf("%s de conversão em aberturas (%dV/%dD)", pct(openWR), in.OpeningKills, in.OpeningDeaths))
		}
		if in.HasHeadRate {
			parts = append(parts, fmt.Sprintf("HS%% em %s (perfil mais seletivo no corpo)", pct(in.HeadRate)))
		}
		summary = "Sobrevivência e eficiência elevam sua afinidade com AWPer: " + strings.Join(parts, ", ") + "."
	case "Suporte":
		parts := []string{fmt.Sprintf("%.2f assistências/round no recorte %s", apr, scopeText)}
		if in.HasUtilRate {
			parts = append(parts, fmt.Sprintf("uso de granadas antes de cair em %s", pct(in.UtilUseRate)))
		}
		if in.HasKitRate && side != "tr" {
			parts = append(parts, fmt.Sprintf("kit CT em %s", pct(in.KitRate)))
		}
		if in.HasEconRate {
			parts = append(parts, fmt.Sprintf("economia alinhada em %s", pct(in.EconAlignRate)))
		}
		if in.HasFlashStats && (in.EnemiesFlashed > 0 || in.FlashAssists > 0) {
			parts = append(parts, fmt.Sprintf("%d inimigo(s) cegado(s) e %d assist. de flash", in.EnemiesFlashed, in.FlashAssists))
		}
		summary = "Seu jogo coletivo se destaca como Suporte: " + strings.Join(parts, ", ") + "."
	default:
		parts := []string{fmt.Sprintf("%.2f abates/round (K/D %.2f) no recorte %s", kpr, kd, scopeText)}
		if in.HasADR {
			parts = append(parts, fmt.Sprintf("ADR de %.0f", in.AvgADR))
		}
		if in.HasHeadRate {
			parts = append(parts, fmt.Sprintf("HS%% de %s", pct(in.HeadRate)))
		}
		if openTotal > 0 {
			parts = append(parts, fmt.Sprintf("presença em %d duelos iniciais", openTotal))
		}
		summary = "Volume de combate e iniciativa aproximam você de Rifler: " + strings.Join(parts, ", ") + "."
	}

	return RoleAffinity{
		ClosestRole: closest,
		AWPerPct:    awperPct,
		RiflerPct:   riflerPct,
		SupportPct:  supportPct,
		Summary:     summary,
		Side:        side,
		HasData:     true,
	}
}

func themeOrder(theme string) int {
	switch theme {
	case "Mira & Movimentação":
		return 0
	case "Trocas & Abertura":
		return 1
	case "Utilitários & Economia":
		return 2
	default:
		return 3
	}
}

func buildTrainingVideos(ruleHits map[string]int) []TrainingVideo {
	out := make([]TrainingVideo, 0, len(curatedTrainingVideos))
	for _, v := range curatedTrainingVideos {
		item := v
		item.Matched = ruleHits[v.RuleID] > 0
		out = append(out, item)
	}
	sort.Slice(out, func(i, j int) bool {
		if out[i].Matched != out[j].Matched {
			return out[i].Matched
		}
		ti, tj := themeOrder(out[i].Theme), themeOrder(out[j].Theme)
		if ti != tj {
			return ti < tj
		}
		return out[i].ID < out[j].ID
	})
	return out
}

