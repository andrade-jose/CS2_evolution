package store

import (
	"database/sql"
	"encoding/json"
	"errors"
	"fmt"
	"strings"
	"time"
)

const settingTacticsSeeded = "tactics_seeded"

// Tactic representa uma jogada armazenada no playbook offline (tabela `tactics`).
type Tactic struct {
	ID           int64  `json:"id"`
	Map          string `json:"map"`
	Side         string `json:"side"`
	Category     string `json:"category"`
	Title        string `json:"title"`
	Summary      string `json:"summary"`
	Positions    string `json:"positions"`
	SpawnNotes   string `json:"spawnNotes"`
	UtilityNotes string `json:"utilityNotes"`
	BoardJSON    string `json:"boardJson"`
	IsCustom     bool   `json:"isCustom"`
	CreatedAt    string `json:"createdAt"`
	UpdatedAt    string `json:"updatedAt"`
}

// TacticInput carrega os campos para criação (ID <= 0) ou edição (ID > 0) de uma tática.
type TacticInput struct {
	ID           int64  `json:"id"`
	Map          string `json:"map"`
	Side         string `json:"side"`
	Category     string `json:"category"`
	Title        string `json:"title"`
	Summary      string `json:"summary"`
	Positions    string `json:"positions"`
	SpawnNotes   string `json:"spawnNotes"`
	UtilityNotes string `json:"utilityNotes"`
	BoardJSON    string `json:"boardJson"`
}

var validTacticCategories = map[string]string{
	"default":   "Default",
	"spawn":     "Spawn",
	"execute":   "Execute",
	"rush":      "Rush",
	"retake":    "Retake",
	"eco/force": "Eco/Force",
}

func normalizeTacticSide(side string) (string, bool) {
	switch strings.ToUpper(strings.TrimSpace(side)) {
	case "CT":
		return "CT", true
	case "TR", "T":
		return "TR", true
	default:
		return "", false
	}
}

func normalizeTacticCategory(cat string) (string, bool) {
	if canonical, ok := validTacticCategories[strings.ToLower(strings.TrimSpace(cat))]; ok {
		return canonical, true
	}
	return "", false
}

var defaultTacticsSeed = []TacticInput{
	// === DE_MIRAGE (CT) ===
	{
		Map:          "de_mirage",
		Side:         "CT",
		Category:     "Default",
		Title:        "Base 2-1-2 com controle de Meio",
		Summary:      "Estrutura sólida para PUG com dupla flexível no A, AWPer/âncora no Janelão e âncora + suporte no B.",
		Positions:    "A: 2 (Âncora CT/Escada + Conector) · Mid: 1 (Janelão) · B: 2 (Âncora Van/Bancada + Short/Catwalk)",
		SpawnNotes:   "Mantenha o padrão quando ninguém tiver spawn avançado para Caverna/Palácio ou Top Mid.",
		UtilityNotes: "Smoke Janelão/Top Mid inicial, molotov Rampa/Palácio no primeiro sinal de barulho e flash de apoio do Conector.",
	},
	{
		Map:          "de_mirage",
		Side:         "CT",
		Category:     "Spawn",
		Title:        "Pressão rápida Top Mid por spawn",
		Summary:      "Quebra o padrão com avanço imediato no Janelão ou Conector para punir TR descuidado antes do setup.",
		Positions:    "Mid: 2 (Spawn #1 abre Janelão/Short + Conector dá suporte de flash) · A: 2 · B: 1 âncora",
		SpawnNotes:   "Só vale com o melhor spawn de Janelão ou Conector e pelo menos 1 aliado pronto para flashar e trocar.",
		UtilityNotes: "Flash alta do Conector sobre o Meio + molotov Top Mid se ouvir passos rápidos; recite imediatamente após o pick.",
	},
	{
		Map:          "de_mirage",
		Side:         "CT",
		Category:     "Retake",
		Title:        "Retake coordenado no Bomb A",
		Summary:      "Evita entrar um por um no A: sincronize CT, Selva e Conector com smoke para isolar a Rampa/Palácio.",
		Positions:    "CT/Ticket: 2 (suporte e defuser) · Jungle/Selva: 2 (pressão cruzada) · Conector/Short: 1 lurker/flank",
		SpawnNotes:   "Se tiver menos de 3 vivos e sem kit ou smoke, avalie save imediato para proteger a economia.",
		UtilityNotes: "Smoke Cabine/Rampa para cortar linhas longas, molotov Tetris/Default e flash dupla saindo da Base CT.",
	},
	// === DE_MIRAGE (TR) ===
	{
		Map:          "de_mirage",
		Side:         "TR",
		Category:     "Default",
		Title:        "Controle de Meio 1-3-1",
		Summary:      "Força rotações CT garantindo presença em Palácio, controle de Meio e alerta contra avanço no Apartamento B.",
		Positions:    "Palácio/A: 1 ponta · Mid: 3 (Top Mid + Underpass + suporte com smoke) · Apps B: 1 lurker/vigia",
		SpawnNotes:   "Com spawn ruim para Meio, priorize segurar agressão CT na Rampa e no Apartamento antes de avançar.",
		UtilityNotes: "Smoke Janelão + smoke Short/Connector e molotov no Conector para quebrar o triângulo CT.",
	},
	{
		Map:          "de_mirage",
		Side:         "TR",
		Category:     "Spawn",
		Title:        "Abertura rápida no Palácio / Ramp",
		Summary:      "Aproveita o spawn de entrada para disputar Rampa A no tempo seco antes da smoke CT cair.",
		Positions:    "Ramp: 2 (entry + trade imediato) · Palácio: 1 (apoio) · Mid: 2 (pressão para segurar rotação)",
		SpawnNotes:   "Apenas com o primeiro spawn de Rampa; se cair smoke/molo CT imediata, congele e retome o Default.",
		UtilityNotes: "Flash alta pela saída da Rampa para cegar Stairs/CT e smoke Stairs caso o domínio evolua para Execute.",
	},
	{
		Map:          "de_mirage",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Execute padrão no Bomb A (3 Smokes)",
		Summary:      "Fechamento clássico que neutraliza Stairs, Jungle e CT para entrada sincronizada de Rampa + Palácio.",
		Positions:    "Rampa: 3 (entry, trade, planter) · Palácio: 2 (sai sincronizado após o boom das smokes)",
		SpawnNotes:   "Melhor quando o time tem utilitárias completas e restam menos de 55s após segurar o Default.",
		UtilityNotes: "Smokes em Stairs, Jungle/Conector e CT Ticket + molotov embaixo do Palácio/Sanduíche + flash dupla sobre Rampa.",
	},
	{
		Map:          "de_mirage",
		Side:         "TR",
		Category:     "Eco/Force",
		Title:        "Split B rápido em round forçado",
		Summary:      "Compacta o time com pistolas/SMGs entre Underpass → Short e Apartamento B para explorar vantagem numérica.",
		Positions:    "Underpass/Short: 2 (pressão lateral) · Apps B: 3 (entrada conjunta sem parar na janela)",
		SpawnNotes:   "Funciona bem em pistol ou eco quando o CT tende a rotacionar cedo para o Meio.",
		UtilityNotes: "1 smoke Market (se sobrar dinheiro) e flash curta na saída do Apartamento.",
	},

	// === DE_INFERNO (CT) ===
	{
		Map:          "de_inferno",
		Side:         "CT",
		Category:     "Default",
		Title:        "Controle 2B-3A com disputa de Banana",
		Summary:      "Padrão estável garantindo utilitárias na Banana para negar informação e mantendo 3 jogadores flexíveis no A.",
		Positions:    "Banana/B: 2 (ângulo avançado + suporte de utility) · Meio/A: 3 (Apps, Short/Varanda, Pit/Arco)",
		SpawnNotes:   "Após o combo inicial na Banana, libere o 2º jogador para reforçar o Meio se o TR estiver calmo.",
		UtilityNotes: "Molotov Carro/Saco de Areia + HE na entrada da Banana logo cedo; reserve 1 smoke para os últimos 30s no B.",
	},
	{
		Map:          "de_inferno",
		Side:         "CT",
		Category:     "Spawn",
		Title:        "Agressão dupla na Banana por spawn",
		Summary:      "Disputa o espaço até o Top Banana nos primeiros segundos para ganhar controle do mapa inteiro cedo.",
		Positions:    "Banana: 2 (entry no muro/carro + flasher atrás) · A: 3 (recuados em ângulos seguros)",
		SpawnNotes:   "Exige o melhor spawn B e combinação de flash antes de abrir para não cair para HE/molo.",
		UtilityNotes: "HE no Muro/Tronco + flash por cima da porta da Base + molotov Meio/Tronco para travar o avanço.",
	},
	{
		Map:          "de_inferno",
		Side:         "CT",
		Category:     "Retake",
		Title:        "Retake no Bomb B por CT e Ruína",
		Summary:      "Sincroniza saída de CT Spawn e Ruína (Construção) evitando duelos isolados na smoke CT.",
		Positions:    "CT Spawn: 2 (abertura coordenada) · Ruína/Construção: 2 (ponta e defuser) · Banana flank: 1 (quando vivo)",
		SpawnNotes:   "Sem utilitárias ou em 2v4, priorize save — Inferno recompensa manter rifles e kits.",
		UtilityNotes: "Molotov New Box/Primeira/Segunda caixa e flash alta saindo da Construção antes de entrar no site.",
	},
	// === DE_INFERNO (TR) ===
	{
		Map:          "de_inferno",
		Side:         "TR",
		Category:     "Default",
		Title:        "Troca de utilitárias na Banana + Controle Meio",
		Summary:      "Quebra o estoque de granadas do CT na Banana antes de decidir entre finalizar B ou explodir no A.",
		Positions:    "Banana: 2 (segura e troca utilitária) · Meio/2º Meio: 2 (vigia Apps e Short) · Base/Lurk: 1",
		SpawnNotes:   "Nunca force a entrada na Banana nos primeiros 20s enquanto o CT ainda tiver molotov e HE.",
		UtilityNotes: "Molotov Muro/Sandbag para tirar o primeiro ângulo e smoke para apagar o fogo CT no Tronco.",
	},
	{
		Map:          "de_inferno",
		Side:         "TR",
		Category:     "Spawn",
		Title:        "Pressão rápida no Meio → Apartamentos",
		Summary:      "Aproveita spawn adiantado no Meio para ganhar Boiler/Short rápido antes da defesa fechar a Varanda.",
		Positions:    "Meio/Short: 2 · Apps/Escada: 2 · Banana (fake/info): 1",
		SpawnNotes:   "Vale quando o CT prioriza 2 jogadores agressivos na Banana e deixa o A apenas com 1 âncora no Pit.",
		UtilityNotes: "Smoke Moto/Long ou Arch + molotov Boiler/Short e flash pela saída do Apartamento.",
	},
	{
		Map:          "de_inferno",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Execute no Bomb B (CT + Caixão)",
		Summary:      "Bloqueia totalmente a rotação do A e a mira elevada do Caixão para plant seguro na primeira/segunda.",
		Positions:    "Banana: 4 (entry, trade, suporte, planter) · Meio/Apps: 1 (corta rotação lenta)",
		SpawnNotes:   "Ideal após queimar as smokes CT da Banana durante o Default.",
		UtilityNotes: "Smokes CT e Caixão + molotov Dark/New Box + flashs altas em cima da fonte.",
	},
	{
		Map:          "de_inferno",
		Side:         "TR",
		Category:     "Rush",
		Title:        "Rush Meio → Short A no pistol",
		Summary:      "Ritmo acelerado saindo pelo Meio para encurtar a distância contra USPs e dominar o A em bloco.",
		Positions:    "Meio: 4 (bloco compacto em direção ao Short) · 2º Meio/Apps: 1 (fecha atrás)",
		SpawnNotes:   "Eficaz no pistol round e em ecos com Kevlar ou Tec-9.",
		UtilityNotes: "Smoke curta na passagem do Meio ou 2 flashes altas na entrada da Varanda.",
	},

	// === DE_DUST2 (CT) ===
	{
		Map:          "de_dust2",
		Side:         "CT",
		Category:     "Default",
		Title:        "Estrutura 2A-1Mid-2B (segurança Fundo)",
		Summary:      "Evita perder o Fundo de graça no início e protege o Meio com informação rápida para rotacionar.",
		Positions:    "A/Fundo: 2 (âncora + suporte para disputa inicial) · Mid: 1 (info/AWP) · B: 2 (âncora site + suporte janela/porta)",
		SpawnNotes:   "Se o TR nunca pressionar B, desloque o 2º jogador do B para o Meio/Short (Catwalk).",
		UtilityNotes: "Flash alta no Fundo para frear rush, smoke Portas do Meio e molotov Escuro/Túnel se ouvir barulho.",
	},
	{
		Map:          "de_dust2",
		Side:         "CT",
		Category:     "Spawn",
		Title:        "Disputa agressiva de Fundo (Long A) por spawn",
		Summary:      "Ganha a curva do Fundo logo no início com suporte de pop-flash e trava meio mapa do TR.",
		Positions:    "Fundo: 2 (spawn #1 corre para a curva + #2 flasha e cobre) · Short/A: 1 · Mid: 1 · B: 1",
		SpawnNotes:   "Obrigatório ter o spawn mais próximo da Porta do Fundo; sem ele, jogue recuado de Carro/Site.",
		UtilityNotes: "Molotov dentro da Porta do Fundo + flash dupla alta sobre o prédio para cegar quem sai das portas.",
	},
	{
		Map:          "de_dust2",
		Side:         "CT",
		Category:     "Retake",
		Title:        "Retake no Bomb B por Portas e Janela",
		Summary:      "Retake disciplinado coordenando entrada pela Janela e pelas Portas ao mesmo tempo para eliminar ângulos cruzados.",
		Positions:    "Porta B: 2 (entry + defuser) · Janela B: 2 (suporte e cruzamento) · Túnel flank: 1 (se vivo)",
		SpawnNotes:   "Se o bomb estiver plantado para o Fundo/Túnel sem smokes, avalie save imediato.",
		UtilityNotes: "Smoke Porta/Túnel se ainda disponível, molotov Platô/Big Box e flash alta pela Janela.",
	},
	// === DE_DUST2 (TR) ===
	{
		Map:          "de_dust2",
		Side:         "TR",
		Category:     "Default",
		Title:        "Controle de Meio → Short (Catwalk)",
		Summary:      "Divide a defesa CT mantendo alerta no Fundo e pressionando o Meio para liberar a subida da Varanda.",
		Positions:    "Long/Fundo: 2 (pega informação/impede avanço) · Mid/Xbox: 2 · Escuro/B: 1 (vigia)",
		SpawnNotes:   "Aproveite para variar o ritmo quando o CT estiver jogando passivo com AWP no Mid.",
		UtilityNotes: "Smoke Xbox para atravessar para a Varanda sem levar tiro das Portas + flash na curva da Catwalk.",
	},
	{
		Map:          "de_dust2",
		Side:         "TR",
		Category:     "Spawn",
		Title:        "Avanço rápido Fundo A por spawn",
		Summary:      "Sai das Portas do Fundo em bloco aproveitando o melhor spawn para punir o CT ainda se posicionando.",
		Positions:    "Fundo: 3 (entry, trade, flasher) · Mid/Short: 2 (pressiona rotação e segura CT)",
		SpawnNotes:   "Só funciona se os 2 primeiros spawns saírem imediatamente sem parar para trocar tiro na porta.",
		UtilityNotes: "Flash alta pela porta do Fundo (corner) + molotov no Carro/Pit + smoke CT Cross.",
	},
	{
		Map:          "de_dust2",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Split B (Mid para B + Túnel)",
		Summary:      "Pressiona simultaneamente as Portas do B vindas do Meio e o Túnel Escuro, quebrando a mira cruzada CT.",
		Positions:    "Mid→B: 3 (smoke CT, passa rápido para a Porta) · Túnel B: 2 (espera contato do Meio para sair)",
		SpawnNotes:   "Excelente contra CTs que ficam muito passivos no Platô/Site B esperando rush direto no Túnel.",
		UtilityNotes: "Smoke CT Spawn (via Mid) + flash pela Porta do B + molotov Platô/Carro.",
	},

	// === DE_NUKE (CT) ===
	{
		Map:          "de_nuke",
		Side:         "CT",
		Category:     "Default",
		Title:        "Formação clássica 3 cima / 1 fora / 1 rampa",
		Summary:      "Mantém presença forte no A/Hut/Squeaky, vigia o Fora (Outside) com mobilidade e trava a Rampa.",
		Positions:    "Outside: 1 (AWP/info) · A/Main/Hut: 2 (Heaven + solo/cubby) · Rampa: 1 · Rotação/Vent/B: 1",
		SpawnNotes:   "Se o TR cruzar o Fora com parede de smokes, desça imediatamente um jogador para reforçar o B.",
		UtilityNotes: "Molotov Hut/Squeaky nos primeiros segundos, HE na porta Squeaky e smoke Outside/Rampa atrasada.",
	},
	{
		Map:          "de_nuke",
		Side:         "CT",
		Category:     "Spawn",
		Title:        "Pressão rápida no Fora (Outside) por spawn",
		Summary:      "Ameaça a saída do T-Outside ou Lobby cedo para impedir a parede gratuita de smokes do TR.",
		Positions:    "Outside: 2 (AWPer + suporte de flash) · Rampa: 1 · A: 2",
		SpawnNotes:   "Use apenas quando tiver o spawn mais próximo do Mini/Garage e sempre com rota de recuo limpa.",
		UtilityNotes: "Flash alta pela Garagem + molotov na saída do Red Box/T-Outside.",
	},
	{
		Map:          "de_nuke",
		Side:         "CT",
		Category:     "Retake",
		Title:        "Retake rápido no Bomb A (Heaven + Main)",
		Summary:      "Aproveita o controle vertical descendo de Heaven ao mesmo tempo em que um aliado abre por Main/Rampa.",
		Positions:    "Heaven: 2 (altura e defuse) · Main/Garage: 2 (pressão cruzada) · Rampa: 1",
		SpawnNotes:   "Evite pular direto no site sem limpar Hut/Vents — prefira flash dupla de cima.",
		UtilityNotes: "Molotov dentro da Hut/Default e flash alta jogada de Heaven para cegar quem segura atrás dos silos.",
	},
	// === DE_NUKE (TR) ===
	{
		Map:          "de_nuke",
		Side:         "TR",
		Category:     "Default",
		Title:        "Domínio de Lobby e pressão de som no A",
		Summary:      "Estabiliza o Lobby para ameaçar Hut, Squeaky e Rampa enquanto prepara o setup de smokes no Fora.",
		Positions:    "Lobby/Squeaky: 2 · Rampa: 1 (info/troca) · Outside: 2 (prepara smokes do muro)",
		SpawnNotes:   "Jogue com paciência nos primeiros 25s para escutar rotações de Vent/Mini.",
		UtilityNotes: "Quebra de janelas/porta Squeaky + molotov Trophy/Hut se o CT agressivar.",
	},
	{
		Map:          "de_nuke",
		Side:         "TR",
		Category:     "Spawn",
		Title:        "Corrida rápida pela Rampa por spawn",
		Summary:      "Força o primeiro duelo na Rampa antes do CT se posicionar com molotov/HE no ângulo elevado.",
		Positions:    "Rampa: 3 (entry, trade, suporte) · Lobby/A: 2 (segura flanco e ameaça Vent)",
		SpawnNotes:   "Ideal com os melhores spawns de Lobby/Rampa; se entrar fumaça/fogo forte, volte para o Default.",
		UtilityNotes: "Flash alta pela quina da Rampa + molotov para tirar o âncora de Trophy/Rampa baixa.",
	},
	{
		Map:          "de_nuke",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Parede de Smokes no Fora → Secret (Bomb B)",
		Summary:      "Corta visão de Heaven, Garage e Main para cruzar até o Secret e atacar o Bomb B com superioridade.",
		Positions:    "Outside/Secret: 4 (cruza junto pela linha de smokes) · Lobby/A: 1 (lurker/pressão Vent)",
		SpawnNotes:   "Funciona melhor em full buy quando o time consegue bancar ao menos 2–3 smokes alinhadas.",
		UtilityNotes: "Smokes Cross/Red + Garage/Main + flash para sair do Secret sem levar tiro de Rampa/Single.",
	},

	// === DE_ANCIENT (CT) ===
	{
		Map:          "de_ancient",
		Side:         "CT",
		Category:     "Default",
		Title:        "Controle 1A-3Mid/Cave-1B com disputa de Meio",
		Summary:      "Foca utilitárias na região mais importante da Ancient (Meio/Cave) sem abandonar o alerta no A e no B.",
		Positions:    "A: 1 (âncora Donut/Main) · Mid: 2 (Red Room + apoio Donut) · B/Cave: 2 (Lane/Ramp + âncora B)",
		SpawnNotes:   "Caso perca o Meio cedo, recue o jogador de Donut para reforçar o A imediatamente.",
		UtilityNotes: "Molotov + HE na saída do Meio/Cave nos primeiros segundos e smoke no A Main atrasada.",
	},
	{
		Map:          "de_ancient",
		Side:         "CT",
		Category:     "Spawn",
		Title:        "Pressão rápida na B Ramp / Lane por spawn",
		Summary:      "Disputa o espaço inicial do B (Ramp/Lane) com utilitárias pesadas para ganhar metade do mapa.",
		Positions:    "B Ramp: 2 (entry + flash/HE) · Mid: 2 · A: 1",
		SpawnNotes:   "Funciona com spawn rápido do B e boa coordenação de molotov/HE para punir TR entrando seco.",
		UtilityNotes: "Smoke/molotov na entrada da Rampa B + flash dupla acima da porta da Lane.",
	},
	{
		Map:          "de_ancient",
		Side:         "CT",
		Category:     "Retake",
		Title:        "Retake coordenado no Bomb B (Cave + Lane)",
		Summary:      "Divide o foco do TR atacando pela Cave e pela Lane/CT ao mesmo tempo para garantir espaço de defuse.",
		Positions:    "Lane/CT: 2 · Cave/Jaguar: 2 (ponta e cobertura) · Flanco Main B: 1",
		SpawnNotes:   "Priorize salvar armas se o bomb estiver plantado para o escuro/B Main sem utilitárias.",
		UtilityNotes: "Molotov Pillar/Default + smoke na saída B Main e flash alta pela Cave.",
	},
	// === DE_ANCIENT (TR) ===
	{
		Map:          "de_ancient",
		Side:         "TR",
		Category:     "Default",
		Title:        "Disputa de Meio 1-3-1 para abrir Cave/Donut",
		Summary:      "Garante controle do centro do mapa para ameaçar igualmente Donut (A) e Cave (B) no mid-round.",
		Positions:    "A Main: 1 (info/vigia) · Mid: 3 (Red Room/Donut/suporte) · B Ramp: 1 (lurker)",
		SpawnNotes:   "Mantenha distância inicial no Meio nos primeiros segundos para não tomar o combo de HE do CT.",
		UtilityNotes: "Smoke Red Room/Donut + molotov na entrada da Cave caso o CT empurre forte.",
	},
	{
		Map:          "de_ancient",
		Side:         "TR",
		Category:     "Spawn",
		Title:        "Corrida agressiva no B Ramp por spawn",
		Summary:      "Aproveita spawn favorável no B para dominar a Rampa e empurrar até a Lane antes da smoke CT.",
		Positions:    "B Ramp: 3 (entry, trade, suporte) · Mid: 1 (trava rotação Donut) · A: 1",
		SpawnNotes:   "Se sofrer HE + molotov simultâneos na Rampa, pause e gire para o Meio.",
		UtilityNotes: "Flash alta para a Rampa B + molotov Dark/Cubby ao pisar no topo.",
	},
	{
		Map:          "de_ancient",
		Side:         "TR",
		Category:     "Execute",
		Title:        "Execute sincronizado no Bomb B (Cave + Main)",
		Summary:      "Fecha os três ângulos principais da defesa do B e entra em pinça pela Cave e pela Rampa.",
		Positions:    "B Main: 3 (entry, trade, planter) · Cave: 2 (sincroniza saída com as smokes)",
		SpawnNotes:   "Alta eficiência quando o time já conquistou o Meio e forçou o CT a recuar para o site.",
		UtilityNotes: "Smokes Long/Short/Cave-CT + molotov Pillar/Ninja + flash dupla pela saída B Main.",
	},
}

func ensureTacticsSeeded(db *sql.DB) error {
	var seeded string
	if err := db.QueryRow("SELECT value FROM app_settings WHERE key = ?", settingTacticsSeeded).Scan(&seeded); err == nil && seeded == "1" {
		return nil
	}

	var count int
	if err := db.QueryRow("SELECT COUNT(*) FROM tactics").Scan(&count); err != nil {
		return err
	}
	if count == 0 {
		tx, err := db.Begin()
		if err != nil {
			return err
		}
		stmt, err := tx.Prepare(`
			INSERT INTO tactics (
				map, side, category, title, summary, positions,
				spawn_notes, utility_notes, is_custom, created_at, updated_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?)
		`)
		if err != nil {
			_ = tx.Rollback()
			return err
		}
		now := time.Now().UTC().Format(time.RFC3339)
		for _, t := range defaultTacticsSeed {
			if _, err := stmt.Exec(
				t.Map, t.Side, t.Category, t.Title, t.Summary, t.Positions,
				t.SpawnNotes, t.UtilityNotes, now, now,
			); err != nil {
				_ = stmt.Close()
				_ = tx.Rollback()
				return err
			}
		}
		_ = stmt.Close()
		if _, err := tx.Exec(`
			INSERT INTO app_settings (key, value) VALUES (?, '1')
			ON CONFLICT(key) DO UPDATE SET value = '1'`,
			settingTacticsSeeded,
		); err != nil {
			_ = tx.Rollback()
			return err
		}
		return tx.Commit()
	}

	_, err := db.Exec(`
		INSERT INTO app_settings (key, value) VALUES (?, '1')
		ON CONFLICT(key) DO UPDATE SET value = '1'`,
		settingTacticsSeeded,
	)
	return err
}

func ensureTacticsBoardColumn(db *sql.DB) error {
	rows, err := db.Query("PRAGMA table_info(tactics)")
	if err != nil {
		return err
	}
	hasBoard := false
	for rows.Next() {
		var cid int
		var name, colType string
		var notNull, pk int
		var dflt sql.NullString
		if err := rows.Scan(&cid, &name, &colType, &notNull, &dflt, &pk); err != nil {
			_ = rows.Close()
			return err
		}
		if strings.EqualFold(name, "board_json") {
			hasBoard = true
		}
	}
	if err := rows.Err(); err != nil {
		_ = rows.Close()
		return err
	}
	if err := rows.Close(); err != nil {
		return err
	}
	if hasBoard {
		return nil
	}
	_, err = db.Exec("ALTER TABLE tactics ADD COLUMN board_json TEXT NOT NULL DEFAULT ''")
	return err
}

// ListTactics retorna as táticas filtradas por mapa, lado e categoria, sempre como slice não-nula.
func ListTactics(dbPath string, mapFilter string, sideFilter string, categoryFilter string) ([]Tactic, error) {
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return nil, err
	}
	defer db.Close()

	clauses := []string{}
	args := []any{}
	if mf := strings.ToLower(strings.TrimSpace(mapFilter)); mf != "" && mf != "all" {
		clauses = append(clauses, "LOWER(map) = ?")
		args = append(args, mf)
	}
	if sf := strings.TrimSpace(sideFilter); sf != "" && !strings.EqualFold(sf, "all") && !strings.EqualFold(sf, "todos") {
		if norm, ok := normalizeTacticSide(sf); ok {
			clauses = append(clauses, "side = ?")
			args = append(args, norm)
		}
	}
	if cf := strings.TrimSpace(categoryFilter); cf != "" && !strings.EqualFold(cf, "all") && !strings.EqualFold(cf, "todas") {
		if norm, ok := normalizeTacticCategory(cf); ok {
			clauses = append(clauses, "category = ?")
			args = append(args, norm)
		} else {
			clauses = append(clauses, "LOWER(category) = ?")
			args = append(args, strings.ToLower(cf))
		}
	}

	where := ""
	if len(clauses) > 0 {
		where = "WHERE " + strings.Join(clauses, " AND ") + " "
	}
	query := "SELECT id, map, side, category, title, summary, positions, spawn_notes, utility_notes, COALESCE(board_json, ''), is_custom, created_at, updated_at " +
		"FROM tactics " + where +
		"ORDER BY map ASC, side ASC, is_custom DESC, category ASC, title ASC, id ASC"

	rows, err := db.Query(query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()

	out := []Tactic{}
	for rows.Next() {
		var t Tactic
		var isCustom int
		if err := rows.Scan(
			&t.ID, &t.Map, &t.Side, &t.Category, &t.Title, &t.Summary,
			&t.Positions, &t.SpawnNotes, &t.UtilityNotes, &t.BoardJSON, &isCustom, &t.CreatedAt, &t.UpdatedAt,
		); err != nil {
			return nil, err
		}
		t.IsCustom = isCustom == 1
		out = append(out, t)
	}
	return out, rows.Err()
}

// SaveTactic cria uma nova tática (ID <= 0) ou atualiza uma existente (ID > 0), marcando is_custom = 1.
func SaveTactic(dbPath string, input TacticInput) (Tactic, error) {
	mapName := strings.ToLower(strings.TrimSpace(input.Map))
	if mapName == "" {
		return Tactic{}, errors.New("informe o mapa da tática")
	}
	side, ok := normalizeTacticSide(input.Side)
	if !ok {
		return Tactic{}, errors.New("lado inválido: use CT ou TR")
	}
	category, ok := normalizeTacticCategory(input.Category)
	if !ok {
		return Tactic{}, errors.New("categoria inválida: use Default, Spawn, Execute, Rush, Retake ou Eco/Force")
	}
	title := strings.TrimSpace(input.Title)
	if title == "" {
		return Tactic{}, errors.New("informe o título da tática")
	}
	summary := strings.TrimSpace(input.Summary)
	if summary == "" {
		return Tactic{}, errors.New("informe o resumo da tática")
	}
	positions := strings.TrimSpace(input.Positions)
	if positions == "" {
		return Tactic{}, errors.New("informe a divisão de posições dos jogadores")
	}
	spawnNotes := strings.TrimSpace(input.SpawnNotes)
	utilityNotes := strings.TrimSpace(input.UtilityNotes)
	boardJSON := strings.TrimSpace(input.BoardJSON)
	if boardJSON != "" && !json.Valid([]byte(boardJSON)) {
		return Tactic{}, errors.New("board_json inválido: informe um JSON válido para os keyframes do quadro tático")
	}

	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return Tactic{}, err
	}
	defer db.Close()

	now := time.Now().UTC().Format(time.RFC3339)
	if input.ID <= 0 {
		res, err := db.Exec(`
			INSERT INTO tactics (
				map, side, category, title, summary, positions,
				spawn_notes, utility_notes, board_json, is_custom, created_at, updated_at
			) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)`,
			mapName, side, category, title, summary, positions,
			spawnNotes, utilityNotes, boardJSON, now, now,
		)
		if err != nil {
			return Tactic{}, fmt.Errorf("erro ao salvar tática: %w", err)
		}
		id, err := res.LastInsertId()
		if err != nil {
			return Tactic{}, err
		}
		return Tactic{
			ID:           id,
			Map:          mapName,
			Side:         side,
			Category:     category,
			Title:        title,
			Summary:      summary,
			Positions:    positions,
			SpawnNotes:   spawnNotes,
			UtilityNotes: utilityNotes,
			BoardJSON:    boardJSON,
			IsCustom:     true,
			CreatedAt:    now,
			UpdatedAt:    now,
		}, nil
	}

	var createdAt string
	if err := db.QueryRow("SELECT created_at FROM tactics WHERE id = ?", input.ID).Scan(&createdAt); err != nil {
		if errors.Is(err, sql.ErrNoRows) {
			return Tactic{}, fmt.Errorf("tática #%d não encontrada", input.ID)
		}
		return Tactic{}, err
	}
	if _, err := db.Exec(`
		UPDATE tactics
		SET map = ?, side = ?, category = ?, title = ?, summary = ?, positions = ?,
		    spawn_notes = ?, utility_notes = ?, board_json = ?, is_custom = 1, updated_at = ?
		WHERE id = ?`,
		mapName, side, category, title, summary, positions,
		spawnNotes, utilityNotes, boardJSON, now, input.ID,
	); err != nil {
		return Tactic{}, fmt.Errorf("erro ao atualizar tática #%d: %w", input.ID, err)
	}
	return Tactic{
		ID:           input.ID,
		Map:          mapName,
		Side:         side,
		Category:     category,
		Title:        title,
		Summary:      summary,
		Positions:    positions,
		SpawnNotes:   spawnNotes,
		UtilityNotes: utilityNotes,
		BoardJSON:    boardJSON,
		IsCustom:     true,
		CreatedAt:    createdAt,
		UpdatedAt:    now,
	}, nil
}

// DeleteTactic remove uma tática do playbook pelo ID.
func DeleteTactic(dbPath string, id int64) error {
	if id <= 0 {
		return errors.New("ID inválido para exclusão")
	}
	db, _, _, err := OpenAndInitDB(dbPath)
	if err != nil {
		return err
	}
	defer db.Close()

	res, err := db.Exec("DELETE FROM tactics WHERE id = ?", id)
	if err != nil {
		return fmt.Errorf("erro ao excluir tática #%d: %w", id, err)
	}
	affected, _ := res.RowsAffected()
	if affected == 0 {
		return fmt.Errorf("tática #%d não encontrada", id)
	}
	return nil
}
