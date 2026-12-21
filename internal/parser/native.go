package parser

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"log"
	"os"
	"path/filepath"
	"runtime/debug"
	"sort"
	"strconv"
	"strings"

	demoinfocs "github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs"
	"github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs/common"
	"github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs/events"
	"github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs/msg"
)

// NativeSchemaVersion identifica o formato JSON nativo salvo em parsed/<sha256>.json.
const NativeSchemaVersion = "2.0.0-native"

// MaxPositionEvents define o teto de eventos posicionais salvos por demo para evitar JSON excessivo.
const MaxPositionEvents = 600

// IsValidEnemyKill retorna true apenas para eliminações legítimas entre times opostos,
// ignorando team kills e suicídios.
func IsValidEnemyKill(killer, victim *common.Player) bool {
	if killer == nil || victim == nil || killer.IsBot {
		return false
	}
	if killer.SteamID64 != 0 && killer.SteamID64 == victim.SteamID64 {
		return false
	}
	return killer.Team != victim.Team
}

// ParsedEvidence registra uma ocorrência bruta extraída diretamente da demo.
type ParsedEvidence struct {
	Round   int    `json:"round"`
	Tick    int    `json:"tick"`
	Context string `json:"context"`
}

// HitGroupBucket acumula acertos e dano de armas de fogo em uma região do corpo.
type HitGroupBucket struct {
	Hits   int `json:"hits"`
	Damage int `json:"damage"`
}

// BodyHitGroups agrupa acertos e dano em 5 regiões do corpo.
type BodyHitGroups struct {
	Head    HitGroupBucket `json:"head"`
	Chest   HitGroupBucket `json:"chest"`
	Stomach HitGroupBucket `json:"stomach"`
	Arms    HitGroupBucket `json:"arms"`
	Legs    HitGroupBucket `json:"legs"`
}

// SideBodyHitGroups separa o mapa de dano por região em All, CT e TR.
type SideBodyHitGroups struct {
	All BodyHitGroups `json:"all"`
	CT  BodyHitGroups `json:"ct"`
	TR  BodyHitGroups `json:"tr"`
}

// FlashMetrics consolida o impacto real de flashes do jogador.
type FlashMetrics struct {
	EnemiesFlashed int `json:"enemies_flashed"`
	TeamFlashed    int `json:"team_flashed"`
	FlashAssists   int `json:"flash_assists"`
}

// SideFlashMetrics separa os dados de flash em All, CT e TR.
type SideFlashMetrics struct {
	All FlashMetrics `json:"all"`
	CT  FlashMetrics `json:"ct"`
	TR  FlashMetrics `json:"tr"`
}

// PhaseKillsDeaths separa kills e mortes por fase do round.
type PhaseKillsDeaths struct {
	EarlyKills  int `json:"early_kills"`
	EarlyDeaths int `json:"early_deaths"`
	MidKills    int `json:"mid_kills"`
	MidDeaths   int `json:"mid_deaths"`
	LateKills   int `json:"late_kills"`
	LateDeaths  int `json:"late_deaths"`
}

// SideRoundPhases separa as fases do round em All, CT e TR.
type SideRoundPhases struct {
	All PhaseKillsDeaths `json:"all"`
	CT  PhaseKillsDeaths `json:"ct"`
	TR  PhaseKillsDeaths `json:"tr"`
}

// WeaponCategoryStat agrega métricas de combate e uso para uma categoria de arma.
type WeaponCategoryStat struct {
	Kills         int `json:"kills"`
	Deaths        int `json:"deaths"`
	Headshots     int `json:"headshots"`
	Damage        int `json:"damage"`
	Hits          int `json:"hits"`
	Shots         int `json:"shots"`
	OpeningKills  int `json:"opening_kills"`
	OpeningDeaths int `json:"opening_deaths"`
	RoundsUsed    int `json:"rounds_used"`
}

// WeaponDetailStat agrega métricas de combate e uso para uma arma específica.
type WeaponDetailStat struct {
	Category      string `json:"category"`
	Kills         int    `json:"kills"`
	Deaths        int    `json:"deaths"`
	Headshots     int    `json:"headshots"`
	Damage        int    `json:"damage"`
	Hits          int    `json:"hits"`
	Shots         int    `json:"shots"`
	OpeningKills  int    `json:"opening_kills"`
	OpeningDeaths int    `json:"opening_deaths"`
	RoundsUsed    int    `json:"rounds_used"`
}

// WeaponCategoryMap separa as estatísticas nas 7 categorias oficiais de arma e por arma específica.
type WeaponCategoryMap struct {
	Rifle        WeaponCategoryStat          `json:"rifle"`
	Sniper       WeaponCategoryStat          `json:"sniper"`
	SMG          WeaponCategoryStat          `json:"smg"`
	Pistol       WeaponCategoryStat          `json:"pistol"`
	Shotgun      WeaponCategoryStat          `json:"shotgun"`
	Heavy        WeaponCategoryStat          `json:"heavy"`
	UtilityOther WeaponCategoryStat          `json:"utility_other"`
	ByWeapon     map[string]WeaponDetailStat `json:"by_weapon,omitempty"`
}

// SideWeaponStats separa o uso por categoria de arma em All, CT e TR.
type SideWeaponStats struct {
	All WeaponCategoryMap `json:"all"`
	CT  WeaponCategoryMap `json:"ct"`
	TR  WeaponCategoryMap `json:"tr"`
}

// CanonicalWeaponName retorna o nome legível e estável de exibição para um equipamento do CS2.
func CanonicalWeaponName(w *common.Equipment) string {
	if w == nil {
		return ""
	}
	switch w.Type {
	case common.EqAK47:
		return "AK-47"
	case common.EqM4A1:
		return "M4A1-S"
	case common.EqM4A4:
		return "M4A4"
	case common.EqAWP:
		return "AWP"
	case common.EqSSG08:
		return "SSG 08"
	case common.EqScar20:
		return "SCAR-20"
	case common.EqG3SG1:
		return "G3SG1"
	case common.EqAUG:
		return "AUG"
	case common.EqSG553:
		return "SG 553"
	case common.EqGalil:
		return "Galil AR"
	case common.EqFamas:
		return "FAMAS"
	case common.EqUSP:
		return "USP-S"
	case common.EqP2000:
		return "P2000"
	case common.EqGlock:
		return "Glock-18"
	case common.EqDeagle:
		return "Desert Eagle"
	case common.EqP250:
		return "P250"
	case common.EqFiveSeven:
		return "Five-SeveN"
	case common.EqTec9:
		return "Tec-9"
	case common.EqCZ:
		return "CZ75-Auto"
	case common.EqDualBerettas:
		return "Dual Berettas"
	case common.EqRevolver:
		return "R8 Revolver"
	case common.EqMP9:
		return "MP9"
	case common.EqMac10:
		return "MAC-10"
	case common.EqMP7:
		return "MP7"
	case common.EqMP5:
		return "MP5-SD"
	case common.EqUMP:
		return "UMP-45"
	case common.EqP90:
		return "P90"
	case common.EqBizon:
		return "PP-Bizon"
	case common.EqNova:
		return "Nova"
	case common.EqXM1014:
		return "XM1014"
	case common.EqSwag7:
		return "MAG-7"
	case common.EqSawedOff:
		return "Sawed-Off"
	case common.EqM249:
		return "M249"
	case common.EqNegev:
		return "Negev"
	case common.EqHE:
		return "HE Grenade"
	case common.EqMolotov:
		return "Molotov"
	case common.EqIncendiary:
		return "Incendiary"
	case common.EqKnife:
		return "Knife"
	case common.EqZeus:
		return "Zeus x27"
	default:
		return strings.TrimSpace(w.String())
	}
}

// ClassifyWeaponCategory mapeia um equipamento do CS2 para uma das 7 categorias:
// "rifle", "sniper", "smg", "pistol", "shotgun", "heavy" ou "utility_other".
func ClassifyWeaponCategory(w *common.Equipment) string {
	if w == nil {
		return "utility_other"
	}
	switch w.Type {
	case common.EqAWP, common.EqSSG08, common.EqScar20, common.EqG3SG1:
		return "sniper"
	case common.EqAK47, common.EqM4A4, common.EqM4A1, common.EqGalil, common.EqFamas, common.EqSG553, common.EqAUG:
		return "rifle"
	case common.EqNova, common.EqXM1014, common.EqSwag7, common.EqSawedOff:
		return "shotgun"
	case common.EqM249, common.EqNegev:
		return "heavy"
	}
	switch w.Class() {
	case common.EqClassSMG:
		return "smg"
	case common.EqClassPistols:
		return "pistol"
	default:
		return "utility_other"
	}
}

// WeaponCategoryBucket retorna o ponteiro do bucket correspondente à categoria.
func WeaponCategoryBucket(m *WeaponCategoryMap, category string) *WeaponCategoryStat {
	if m == nil {
		return nil
	}
	switch category {
	case "rifle":
		return &m.Rifle
	case "sniper":
		return &m.Sniper
	case "smg":
		return &m.SMG
	case "pistol":
		return &m.Pistol
	case "shotgun":
		return &m.Shotgun
	case "heavy":
		return &m.Heavy
	default:
		return &m.UtilityOther
	}
}

func primaryWeaponEquipment(pl *common.Player) *common.Equipment {
	if pl == nil {
		return nil
	}
	var best *common.Equipment
	bestRank := 0
	for _, w := range pl.Weapons() {
		if w == nil {
			continue
		}
		cat := ClassifyWeaponCategory(w)
		rank := 0
		switch cat {
		case "sniper", "rifle", "heavy":
			rank = 3
		case "smg", "shotgun":
			rank = 2
		case "pistol":
			rank = 1
		}
		if rank > bestRank {
			bestRank = rank
			best = w
		}
	}
	return best
}

func applyByWeaponStat(m *WeaponCategoryMap, name string, category string, fn func(*WeaponCategoryStat)) {
	if m == nil || name == "" || fn == nil {
		return
	}
	if m.ByWeapon == nil {
		m.ByWeapon = map[string]WeaponDetailStat{}
	}
	cur := m.ByWeapon[name]
	if cur.Category == "" {
		cur.Category = category
	}
	tmp := WeaponCategoryStat{
		Kills:         cur.Kills,
		Deaths:        cur.Deaths,
		Headshots:     cur.Headshots,
		Damage:        cur.Damage,
		Hits:          cur.Hits,
		Shots:         cur.Shots,
		OpeningKills:  cur.OpeningKills,
		OpeningDeaths: cur.OpeningDeaths,
		RoundsUsed:    cur.RoundsUsed,
	}
	fn(&tmp)
	cur.Kills = tmp.Kills
	cur.Deaths = tmp.Deaths
	cur.Headshots = tmp.Headshots
	cur.Damage = tmp.Damage
	cur.Hits = tmp.Hits
	cur.Shots = tmp.Shots
	cur.OpeningKills = tmp.OpeningKills
	cur.OpeningDeaths = tmp.OpeningDeaths
	cur.RoundsUsed = tmp.RoundsUsed
	m.ByWeapon[name] = cur
}

func recordWeaponStat(s *SideWeaponStats, team common.Team, category string, fn func(*WeaponCategoryStat)) {
	if s == nil || fn == nil {
		return
	}
	if b := WeaponCategoryBucket(&s.All, category); b != nil {
		fn(b)
	}
	if team == common.TeamCounterTerrorists {
		if b := WeaponCategoryBucket(&s.CT, category); b != nil {
			fn(b)
		}
	} else if team == common.TeamTerrorists {
		if b := WeaponCategoryBucket(&s.TR, category); b != nil {
			fn(b)
		}
	}
}

func recordEquipmentStat(s *SideWeaponStats, team common.Team, w *common.Equipment, fn func(*WeaponCategoryStat)) {
	if s == nil || fn == nil {
		return
	}
	category := ClassifyWeaponCategory(w)
	recordWeaponStat(s, team, category, fn)
	name := CanonicalWeaponName(w)
	if name == "" {
		return
	}
	applyByWeaponStat(&s.All, name, category, fn)
	if team == common.TeamCounterTerrorists {
		applyByWeaponStat(&s.CT, name, category, fn)
	} else if team == common.TeamTerrorists {
		applyByWeaponStat(&s.TR, name, category, fn)
	}
}

// BuyTierStat agrega desempenho por faixa econômica de compra do round.
type BuyTierStat struct {
	RoundsPlayed int `json:"rounds_played"`
	RoundsWon    int `json:"rounds_won"`
	Kills        int `json:"kills"`
	Deaths       int `json:"deaths"`
	Damage       int `json:"damage"`
}

// BuyTierMap separa o desempenho em eco, force e full buy.
type BuyTierMap struct {
	Eco   BuyTierStat `json:"eco"`
	Force BuyTierStat `json:"force"`
	Full  BuyTierStat `json:"full"`
}

// SideBuyTierStats separa o desempenho por tipo de compra em All, CT e TR.
type SideBuyTierStats struct {
	All BuyTierMap `json:"all"`
	CT  BuyTierMap `json:"ct"`
	TR  BuyTierMap `json:"tr"`
}

// ClassifyBuyTier classifica o valor de equipamento do jogador em "eco", "force" ou "full".
func ClassifyBuyTier(equipValue int, team common.Team) string {
	if equipValue < 1700 {
		return "eco"
	}
	switch team {
	case common.TeamCounterTerrorists:
		if equipValue >= 3800 {
			return "full"
		}
		return "force"
	case common.TeamTerrorists:
		if equipValue >= 3400 {
			return "full"
		}
		return "force"
	default:
		if equipValue >= 3600 {
			return "full"
		}
		return "force"
	}
}

// BuyTierBucket retorna o ponteiro do bucket correspondente ao tipo de compra.
func BuyTierBucket(m *BuyTierMap, tier string) *BuyTierStat {
	if m == nil {
		return nil
	}
	switch tier {
	case "eco":
		return &m.Eco
	case "force":
		return &m.Force
	case "full":
		return &m.Full
	default:
		return nil
	}
}

func recordBuyTierStat(s *SideBuyTierStats, team common.Team, tier string, fn func(*BuyTierStat)) {
	if s == nil || tier == "" || fn == nil {
		return
	}
	if b := BuyTierBucket(&s.All, tier); b != nil {
		fn(b)
	}
	if team == common.TeamCounterTerrorists {
		if b := BuyTierBucket(&s.CT, tier); b != nil {
			fn(b)
		}
	} else if team == common.TeamTerrorists {
		if b := BuyTierBucket(&s.TR, tier); b != nil {
			fn(b)
		}
	}
}

// ParsedPlayer consolida métricas reais por jogador na partida.
type ParsedPlayer struct {
	SteamID64         string             `json:"steamid64"`
	Name              string             `json:"name"`
	RoundsPlayed      int                `json:"rounds_played"`
	RoundsWon         int                `json:"rounds_won"`
	RoundsLost        int                `json:"rounds_lost"`
	CTRoundsPlayed    int                `json:"ct_rounds_played"`
	CTRoundsWon       int                `json:"ct_rounds_won"`
	CTKills           int                `json:"ct_kills"`
	CTDeaths          int                `json:"ct_deaths"`
	CTAssists         int                `json:"ct_assists"`
	CTOpeningKills    int                `json:"ct_opening_kills"`
	CTOpeningDeaths   int                `json:"ct_opening_deaths"`
	TRRoundsPlayed    int                `json:"tr_rounds_played"`
	TRRoundsWon       int                `json:"tr_rounds_won"`
	TRKills           int                `json:"tr_kills"`
	TRDeaths          int                `json:"tr_deaths"`
	TRAssists         int                `json:"tr_assists"`
	TROpeningKills    int                `json:"tr_opening_kills"`
	TROpeningDeaths   int                `json:"tr_opening_deaths"`
	Kills             int                `json:"kills"`
	Deaths            int                `json:"deaths"`
	Assists           int                `json:"assists"`
	Headshots         int                `json:"headshots"`
	DamageDealt       int                `json:"damage_dealt"`
	DamageTaken       int                `json:"damage_taken"`
	HitsTotal         int                `json:"hits_total"`
	HeadHits          int                `json:"head_hits"`
	LegHits           int                `json:"leg_hits"`
	CTBuyRounds       int                `json:"ct_buy_rounds"`
	CTKitRounds       int                `json:"ct_kit_rounds"`
	ZeroTeamKitRounds int                `json:"zero_team_kit_rounds"`
	EconRounds        int                `json:"econ_rounds"`
	MisalignedBuys    int                `json:"misaligned_buys"`
	TotalSpent        int                `json:"total_spent"`
	DeathsWithUtility int                `json:"deaths_with_utility"`
	FlashLost         int                `json:"flash_lost"`
	SmokeLost         int                `json:"smoke_lost"`
	MolotovLost       int                `json:"molotov_lost"`
	HELost            int                `json:"he_lost"`
	UntradedDeaths    int                `json:"untraded_deaths"`
	BodyHitGroups     *SideBodyHitGroups `json:"body_hitgroups,omitempty"`
	FlashStats        *SideFlashMetrics  `json:"flash_stats,omitempty"`
	RoundPhases       *SideRoundPhases   `json:"round_phases,omitempty"`
	WeaponStats       *SideWeaponStats   `json:"weapon_stats,omitempty"`
	BuyTiers          *SideBuyTierStats  `json:"buy_tiers,omitempty"`
	ZoneDeaths        map[string]int     `json:"zone_deaths,omitempty"`
	ZoneUntraded      map[string]int     `json:"zone_untraded,omitempty"`
	TradeEvidence     []ParsedEvidence   `json:"trade_evidence,omitempty"`
	OpeningEvidence   []ParsedEvidence   `json:"opening_evidence,omitempty"`
}

// IsFirearmWeapon retorna true apenas para armas de fogo (pistolas, SMGs, pesadas e rifles),
// ignorando granadas, faca/zeus, equipamento e dano de mundo.
func IsFirearmWeapon(w *common.Equipment) bool {
	if w == nil {
		return false
	}
	switch w.Class() {
	case common.EqClassPistols, common.EqClassSMG, common.EqClassHeavy, common.EqClassRifle:
		return true
	default:
		return false
	}
}

// ClassifyHitGroup agrupa hitgroups da engine em 5 regiões corporais.
func ClassifyHitGroup(hg events.HitGroup) string {
	switch hg {
	case events.HitGroupHead:
		return "head"
	case events.HitGroupChest:
		return "chest"
	case events.HitGroupStomach:
		return "stomach"
	case events.HitGroupLeftArm, events.HitGroupRightArm:
		return "arms"
	case events.HitGroupLeftLeg, events.HitGroupRightLeg:
		return "legs"
	default:
		return ""
	}
}

// RecordBodyHit contabiliza +1 acerto e +damage na região correspondente.
func RecordBodyHit(target *BodyHitGroups, hg events.HitGroup, damage int) bool {
	if target == nil || damage <= 0 {
		return false
	}
	switch ClassifyHitGroup(hg) {
	case "head":
		target.Head.Hits++
		target.Head.Damage += damage
	case "chest":
		target.Chest.Hits++
		target.Chest.Damage += damage
	case "stomach":
		target.Stomach.Hits++
		target.Stomach.Damage += damage
	case "arms":
		target.Arms.Hits++
		target.Arms.Damage += damage
	case "legs":
		target.Legs.Hits++
		target.Legs.Damage += damage
	default:
		return false
	}
	return true
}

// ClassifyRoundPhase classifica o tempo decorrido desde o fim do freeze time:
// early (1:55–1:35 / <20s), mid (1:35–0:50 / 20s–65s), late (0:50–0:00 / >=65s).
func ClassifyRoundPhase(elapsedSec float64) string {
	if elapsedSec < 20.0 {
		return "early"
	}
	if elapsedSec < 65.0 {
		return "mid"
	}
	return "late"
}

// RecordRoundPhaseEvent incrementa kill ou death na fase correspondente.
func RecordRoundPhaseEvent(target *PhaseKillsDeaths, phase string, isKill bool) {
	if target == nil {
		return
	}
	switch phase {
	case "early":
		if isKill {
			target.EarlyKills++
		} else {
			target.EarlyDeaths++
		}
	case "mid":
		if isKill {
			target.MidKills++
		} else {
			target.MidDeaths++
		}
	default:
		if isKill {
			target.LateKills++
		} else {
			target.LateDeaths++
		}
	}
}

// ParsedPositionEvent guarda coordenadas 3D reais (x, y, z) de eventos-chave
// para validação visual de projeção WorldToRadar sobre os radares PNG.
type ParsedPositionEvent struct {
	Type      string  `json:"type"` // "spawn_ct" | "spawn_tr" | "death" | "plant"
	Side      string  `json:"side,omitempty"`
	SteamID64 string  `json:"steamid64,omitempty"`
	Label     string  `json:"label,omitempty"`
	Round     int     `json:"round,omitempty"`
	X         float64 `json:"x"`
	Y         float64 `json:"y"`
	Z         float64 `json:"z"`
}

// ParsedDemo representa o resultado estruturado completo da ingestão nativa em Go.
type ParsedDemo struct {
	SchemaVersion string                `json:"schema_version"`
	DemoSHA256    string                `json:"demo_sha256"`
	SourceFile    string                `json:"source_file"`
	Map           string                `json:"map"`
	Tickrate      float64               `json:"tickrate"`
	RoundsTotal   int                   `json:"rounds_total"`
	ScoreCT       int                   `json:"score_ct"`
	ScoreTR       int                   `json:"score_tr"`
	SitePlants         map[string]int        `json:"site_plants,omitempty"`
	Positions          []ParsedPositionEvent `json:"positions,omitempty"`
	IsTruncated        bool                  `json:"is_truncated,omitempty"`
	PositionsTruncated bool                  `json:"positions_truncated,omitempty"`
	Players            []ParsedPlayer        `json:"players"`
}

type pendingDeath struct {
	victimID uint64
	killerID uint64
	team     common.Team
	round    int
	tick     int
	zone     string
	traded   bool
}

func sha256File(path string) (string, error) {
	f, err := os.Open(path)
	if err != nil {
		return "", err
	}
	defer f.Close()

	h := sha256.New()
	if _, err := io.Copy(h, f); err != nil {
		return "", err
	}
	return hex.EncodeToString(h.Sum(nil)), nil
}

func sanitizeParseError(fileName string, err error) error {
	if err == nil {
		return nil
	}
	if errors.Is(err, demoinfocs.ErrInvalidFileType) {
		return fmt.Errorf("arquivo '%s' não é uma demo válida de CS2", fileName)
	}
	if errors.Is(err, demoinfocs.ErrUnexpectedEndOfDemo) || errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF) {
		return fmt.Errorf("demo '%s' parece inválida ou truncada (sem rounds válidos)", fileName)
	}
	raw := strings.TrimSpace(err.Error())
	lower := strings.ToLower(raw)
	if strings.Contains(raw, "\n") || strings.Contains(lower, "goroutine") || strings.Contains(lower, "panic") || strings.Contains(lower, "runtime error") {
		log.Printf("[parser] falha interna ao processar '%s': %s", fileName, raw)
		return fmt.Errorf("falha ao decodificar entidades da demo '%s' (formato/patch incompatível com o parser atual)", fileName)
	}
	return fmt.Errorf("erro ao processar demo '%s': %s", fileName, raw)
}

// ParseDemoFile descompacta (se necessário) e processa a demo nativamente com demoinfocs-golang/v5.
func ParseDemoFile(srcPath string) (parsed *ParsedDemo, retErr error) {
	fileName := filepath.Base(strings.TrimSpace(srcPath))
	defer func() {
		if r := recover(); r != nil {
			log.Printf("[parser] panic recuperado ao decodificar '%s': %v\n%s", fileName, r, string(debug.Stack()))
			parsed = nil
			retErr = fmt.Errorf("falha ao decodificar entidades da demo '%s' (formato/patch incompatível com o parser atual)", fileName)
		}
	}()

	demPath, cleanup, err := ExtractDemoToTemp(srcPath)
	if err != nil {
		return nil, err
	}
	defer cleanup()

	sha, err := sha256File(demPath)
	if err != nil {
		return nil, fmt.Errorf("erro ao calcular SHA-256 de '%s': %w", fileName, err)
	}

	f, err := os.Open(demPath)
	if err != nil {
		return nil, fmt.Errorf("erro ao abrir '%s': %w", fileName, err)
	}
	defer f.Close()

	p := demoinfocs.NewParser(f)
	defer p.Close()

	result := &ParsedDemo{
		SchemaVersion: NativeSchemaVersion,
		DemoSHA256:    sha,
		SourceFile:    fileName,
		SitePlants:    map[string]int{},
	}

	p.RegisterNetMessageHandler(func(m *msg.CDemoFileHeader) {
		if result.Map == "" && m != nil {
			result.Map = strings.TrimSpace(m.GetMapName())
		}
	})
	p.RegisterNetMessageHandler(func(m *msg.CSVCMsg_ServerInfo) {
		if result.Map == "" && m != nil {
			result.Map = strings.TrimSpace(m.GetMapName())
		}
	})

	playersMap := map[uint64]*ParsedPlayer{}
	roundTeam := map[uint64]common.Team{}
	roundBuyTier := map[uint64]string{}
	roundNum := 0
	roundLiveStartTick := 0
	openingRecorded := false
	var pending []pendingDeath

	getPlayer := func(pl *common.Player) *ParsedPlayer {
		if pl == nil || pl.IsBot || pl.SteamID64 == 0 {
			return nil
		}
		acc, ok := playersMap[pl.SteamID64]
		if !ok {
			acc = &ParsedPlayer{
				SteamID64:     strconv.FormatUint(pl.SteamID64, 10),
				Name:          strings.TrimSpace(pl.Name),
				BodyHitGroups: &SideBodyHitGroups{},
				FlashStats:    &SideFlashMetrics{},
				RoundPhases:   &SideRoundPhases{},
				WeaponStats:   &SideWeaponStats{},
				BuyTiers:      &SideBuyTierStats{},
				ZoneDeaths:    map[string]int{},
				ZoneUntraded:  map[string]int{},
			}
			playersMap[pl.SteamID64] = acc
		} else {
			if acc.Name == "" && strings.TrimSpace(pl.Name) != "" {
				acc.Name = strings.TrimSpace(pl.Name)
			}
			if acc.BodyHitGroups == nil {
				acc.BodyHitGroups = &SideBodyHitGroups{}
			}
			if acc.FlashStats == nil {
				acc.FlashStats = &SideFlashMetrics{}
			}
			if acc.RoundPhases == nil {
				acc.RoundPhases = &SideRoundPhases{}
			}
			if acc.WeaponStats == nil {
				acc.WeaponStats = &SideWeaponStats{}
			}
			if acc.BuyTiers == nil {
				acc.BuyTiers = &SideBuyTierStats{}
			}
		}
		return acc
	}

	flushPendingTrades := func() {
		for _, pd := range pending {
			if pd.traded {
				continue
			}
			if acc, ok := playersMap[pd.victimID]; ok {
				acc.UntradedDeaths++
				if pd.zone != "" {
					acc.ZoneUntraded[pd.zone]++
				}
				acc.TradeEvidence = append(acc.TradeEvidence, ParsedEvidence{
					Round:   pd.round,
					Tick:    pd.tick,
					Context: pd.zone,
				})
			}
		}
		pending = nil
	}

	p.RegisterEventHandler(func(e events.MatchStart) {
		// Descarta resíduos de knife round ou restart inicial sem arriscar perda no meio da partida.
		if result.RoundsTotal <= 2 {
			playersMap = map[uint64]*ParsedPlayer{}
			roundTeam = map[uint64]common.Team{}
			roundBuyTier = map[uint64]string{}
			roundNum = 0
			roundLiveStartTick = 0
			openingRecorded = false
			pending = nil
			result.RoundsTotal = 0
			result.ScoreCT = 0
			result.ScoreTR = 0
			result.SitePlants = map[string]int{}
			result.Positions = nil
			result.PositionsTruncated = false
		}
	})

	p.RegisterEventHandler(func(e events.RoundFreezetimeEnd) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() {
			return
		}
		roundNum++
		roundLiveStartTick = gs.IngameTick()
		openingRecorded = false
		roundTeam = map[uint64]common.Team{}
		roundBuyTier = map[uint64]string{}

		var ctEquipSum, ctCount, ctKits int
		var trEquipSum, trCount int
		ctPlayers := []*common.Player{}
		trPlayers := []*common.Player{}

		for _, pl := range gs.Participants().Playing() {
			if pl == nil || pl.IsBot || pl.SteamID64 == 0 {
				continue
			}
			acc := getPlayer(pl)
			if acc == nil {
				continue
			}
			roundTeam[pl.SteamID64] = pl.Team
			acc.RoundsPlayed++
			acc.TotalSpent += pl.MoneySpentThisRound()
			equip := pl.EquipmentValueCurrent()
			tier := ClassifyBuyTier(equip, pl.Team)
			roundBuyTier[pl.SteamID64] = tier
			recordBuyTierStat(acc.BuyTiers, pl.Team, tier, func(st *BuyTierStat) {
				st.RoundsPlayed++
			})
			if primaryEq := primaryWeaponEquipment(pl); primaryEq != nil {
				recordEquipmentStat(acc.WeaponStats, pl.Team, primaryEq, func(st *WeaponCategoryStat) {
					st.RoundsUsed++
				})
			}

			// Captura spawns dos 2 primeiros rounds para validação visual no radar.
			if roundNum <= 2 {
				pos := pl.Position()
				if pos.X != 0 || pos.Y != 0 {
					evType := ""
					evSide := ""
					if pl.Team == common.TeamCounterTerrorists {
						evType = "spawn_ct"
						evSide = "CT"
					} else if pl.Team == common.TeamTerrorists {
						evType = "spawn_tr"
						evSide = "TR"
					}
					if evType != "" {
						if len(result.Positions) < MaxPositionEvents {
							result.Positions = append(result.Positions, ParsedPositionEvent{
								Type:      evType,
								Side:      evSide,
								SteamID64: strconv.FormatUint(pl.SteamID64, 10),
								Label:     fmt.Sprintf("Spawn %s", evSide),
								Round:     roundNum,
								X:         pos.X,
								Y:         pos.Y,
								Z:         pos.Z,
							})
						} else {
							result.PositionsTruncated = true
						}
					}
				}
			}

			if pl.Team == common.TeamCounterTerrorists {
				acc.CTRoundsPlayed++
				ctEquipSum += equip
				ctCount++
				if pl.HasDefuseKit() {
					ctKits++
				}
				ctPlayers = append(ctPlayers, pl)
			} else if pl.Team == common.TeamTerrorists {
				acc.TRRoundsPlayed++
				trEquipSum += equip
				trCount++
				trPlayers = append(trPlayers, pl)
			}
		}

		// Disciplina de Kit CT e alinhamento básico de compra por time.
		if ctCount > 0 {
			avgCT := float64(ctEquipSum) / float64(ctCount)
			isBuy := avgCT >= 2500
			for _, pl := range ctPlayers {
				acc := getPlayer(pl)
				if acc == nil {
					continue
				}
				if isBuy {
					acc.CTBuyRounds++
					if pl.HasDefuseKit() {
						acc.CTKitRounds++
					}
					if ctKits == 0 {
						acc.ZeroTeamKitRounds++
					}
				}
				if avgCT >= 3200 || avgCT <= 1500 {
					acc.EconRounds++
					ev := float64(pl.EquipmentValueCurrent())
					if (avgCT >= 3200 && ev < 1600) || (avgCT <= 1500 && ev >= 3200) {
						acc.MisalignedBuys++
					}
				}
			}
		}
		if trCount > 0 {
			avgTR := float64(trEquipSum) / float64(trCount)
			if avgTR >= 3200 || avgTR <= 1500 {
				for _, pl := range trPlayers {
					acc := getPlayer(pl)
					if acc == nil {
						continue
					}
					acc.EconRounds++
					ev := float64(pl.EquipmentValueCurrent())
					if (avgTR >= 3200 && ev < 1600) || (avgTR <= 1500 && ev >= 3200) {
						acc.MisalignedBuys++
					}
				}
			}
		}
	})

	p.RegisterEventHandler(func(e events.WeaponFire) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() || roundNum == 0 || e.Shooter == nil || !IsFirearmWeapon(e.Weapon) {
			return
		}
		if shooter := getPlayer(e.Shooter); shooter != nil {
			recordEquipmentStat(shooter.WeaponStats, e.Shooter.Team, e.Weapon, func(st *WeaponCategoryStat) {
				st.Shots++
			})
		}
	})

	p.RegisterEventHandler(func(e events.PlayerHurt) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() || roundNum == 0 {
			return
		}
		if e.Attacker == nil || e.Player == nil || e.Attacker.Team == e.Player.Team {
			return
		}
		dmg := e.HealthDamageTaken
		if dmg <= 0 {
			dmg = e.HealthDamage
		}
		if att := getPlayer(e.Attacker); att != nil {
			att.DamageDealt += dmg
			if dmg > 0 {
				if tier := roundBuyTier[e.Attacker.SteamID64]; tier != "" {
					recordBuyTierStat(att.BuyTiers, e.Attacker.Team, tier, func(st *BuyTierStat) {
						st.Damage += dmg
					})
				}
				recordEquipmentStat(att.WeaponStats, e.Attacker.Team, e.Weapon, func(st *WeaponCategoryStat) {
					st.Damage += dmg
					if IsFirearmWeapon(e.Weapon) {
						st.Hits++
					}
				})
			}
			if IsFirearmWeapon(e.Weapon) && dmg > 0 {
				att.HitsTotal++
				switch e.HitGroup {
				case events.HitGroupHead:
					att.HeadHits++
				case events.HitGroupLeftLeg, events.HitGroupRightLeg:
					att.LegHits++
				}
				RecordBodyHit(&att.BodyHitGroups.All, e.HitGroup, dmg)
				if e.Attacker.Team == common.TeamCounterTerrorists {
					RecordBodyHit(&att.BodyHitGroups.CT, e.HitGroup, dmg)
				} else if e.Attacker.Team == common.TeamTerrorists {
					RecordBodyHit(&att.BodyHitGroups.TR, e.HitGroup, dmg)
				}
			}
		}
		if vic := getPlayer(e.Player); vic != nil {
			vic.DamageTaken += dmg
		}
	})

	p.RegisterEventHandler(func(e events.PlayerFlashed) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() || roundNum == 0 {
			return
		}
		if e.Attacker == nil || e.Player == nil || !e.Player.IsAlive() {
			return
		}
		if e.Attacker.SteamID64 != 0 && e.Attacker.SteamID64 == e.Player.SteamID64 {
			return
		}
		att := getPlayer(e.Attacker)
		if att == nil {
			return
		}
		if e.Attacker.Team != e.Player.Team {
			att.FlashStats.All.EnemiesFlashed++
			if e.Attacker.Team == common.TeamCounterTerrorists {
				att.FlashStats.CT.EnemiesFlashed++
			} else if e.Attacker.Team == common.TeamTerrorists {
				att.FlashStats.TR.EnemiesFlashed++
			}
		} else {
			att.FlashStats.All.TeamFlashed++
			if e.Attacker.Team == common.TeamCounterTerrorists {
				att.FlashStats.CT.TeamFlashed++
			} else if e.Attacker.Team == common.TeamTerrorists {
				att.FlashStats.TR.TeamFlashed++
			}
		}
	})

	p.RegisterEventHandler(func(e events.Kill) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() || roundNum == 0 {
			return
		}
		tick := gs.IngameTick()
		tr := p.TickRate()
		if tr <= 0 {
			tr = 64
		}
		elapsedSec := float64(tick-roundLiveStartTick) / tr
		if elapsedSec < 0 {
			elapsedSec = 0
		}
		phase := ClassifyRoundPhase(elapsedSec)
		tradeWindow := int(tr * 4)

		killer := getPlayer(e.Killer)
		victim := getPlayer(e.Victim)
		assister := getPlayer(e.Assister)

		validEnemyKill := IsValidEnemyKill(e.Killer, e.Victim)
		if validEnemyKill {
			if killer != nil {
				killer.Kills++
				if tier := roundBuyTier[e.Killer.SteamID64]; tier != "" {
					recordBuyTierStat(killer.BuyTiers, e.Killer.Team, tier, func(st *BuyTierStat) {
						st.Kills++
					})
				}
				if e.IsHeadshot {
					killer.Headshots++
				}
				recordEquipmentStat(killer.WeaponStats, e.Killer.Team, e.Weapon, func(st *WeaponCategoryStat) {
					st.Kills++
					if e.IsHeadshot {
						st.Headshots++
					}
				})
				RecordRoundPhaseEvent(&killer.RoundPhases.All, phase, true)
				if e.Killer.Team == common.TeamCounterTerrorists {
					killer.CTKills++
					RecordRoundPhaseEvent(&killer.RoundPhases.CT, phase, true)
				} else if e.Killer.Team == common.TeamTerrorists {
					killer.TRKills++
					RecordRoundPhaseEvent(&killer.RoundPhases.TR, phase, true)
				}
			}
		}
		if validEnemyKill && e.Assister != nil && !e.Assister.IsBot && assister != nil && e.Victim != nil && e.Assister.Team != e.Victim.Team {
			assister.Assists++
			if e.Assister.Team == common.TeamCounterTerrorists {
				assister.CTAssists++
			} else if e.Assister.Team == common.TeamTerrorists {
				assister.TRAssists++
			}
			if e.AssistedFlash {
				assister.FlashStats.All.FlashAssists++
				if e.Assister.Team == common.TeamCounterTerrorists {
					assister.FlashStats.CT.FlashAssists++
				} else if e.Assister.Team == common.TeamTerrorists {
					assister.FlashStats.TR.FlashAssists++
				}
			}
		}

		// Marca mortes anteriores como trocadas quando o assassino cai em até 4s.
		if e.Victim != nil && e.Victim.SteamID64 != 0 {
			for i := range pending {
				if !pending[i].traded && pending[i].killerID == e.Victim.SteamID64 && tick-pending[i].tick <= tradeWindow {
					if e.Killer == nil || e.Killer.Team == pending[i].team {
						pending[i].traded = true
					}
				}
			}
		}

		if e.Victim != nil && victim != nil {
			victim.Deaths++
			if tier := roundBuyTier[e.Victim.SteamID64]; tier != "" {
				recordBuyTierStat(victim.BuyTiers, e.Victim.Team, tier, func(st *BuyTierStat) {
					st.Deaths++
				})
			}
			recordEquipmentStat(victim.WeaponStats, e.Victim.Team, e.Victim.ActiveWeapon(), func(st *WeaponCategoryStat) {
				st.Deaths++
			})
			RecordRoundPhaseEvent(&victim.RoundPhases.All, phase, false)
			zone := strings.TrimSpace(e.Victim.LastPlaceName())
			if zone != "" {
				victim.ZoneDeaths[zone]++
			}
			if len(result.Positions) < MaxPositionEvents {
				pos := e.Victim.Position()
				if pos.X != 0 || pos.Y != 0 {
					sideLabel := ""
					if e.Victim.Team == common.TeamCounterTerrorists {
						sideLabel = "CT"
					} else if e.Victim.Team == common.TeamTerrorists {
						sideLabel = "TR"
					}
					lbl := zone
					if lbl == "" {
						lbl = "Morte"
					}
					result.Positions = append(result.Positions, ParsedPositionEvent{
						Type:      "death",
						Side:      sideLabel,
						SteamID64: strconv.FormatUint(e.Victim.SteamID64, 10),
						Label:     lbl,
						Round:     roundNum,
						X:         pos.X,
						Y:         pos.Y,
						Z:         pos.Z,
					})
				}
			} else {
				result.PositionsTruncated = true
			}
			if e.Victim.Team == common.TeamCounterTerrorists {
				victim.CTDeaths++
				RecordRoundPhaseEvent(&victim.RoundPhases.CT, phase, false)
			} else if e.Victim.Team == common.TeamTerrorists {
				victim.TRDeaths++
				RecordRoundPhaseEvent(&victim.RoundPhases.TR, phase, false)
			}

			// Utilitárias carregadas na morte.
			hasUtil := false
			for _, w := range e.Victim.Weapons() {
				if w == nil {
					continue
				}
				switch w.Type {
				case common.EqFlash:
					victim.FlashLost++
					hasUtil = true
				case common.EqSmoke:
					victim.SmokeLost++
					hasUtil = true
				case common.EqMolotov, common.EqIncendiary:
					victim.MolotovLost++
					hasUtil = true
				case common.EqHE:
					victim.HELost++
					hasUtil = true
				}
			}
			if hasUtil {
				victim.DeathsWithUtility++
			}

			if e.Killer != nil && e.Killer.SteamID64 != 0 && e.Killer.Team != e.Victim.Team {
				pending = append(pending, pendingDeath{
					victimID: e.Victim.SteamID64,
					killerID: e.Killer.SteamID64,
					team:     e.Victim.Team,
					round:    roundNum,
					tick:     tick,
					zone:     zone,
				})
			}
		}

		if !openingRecorded && e.Killer != nil && e.Victim != nil && e.Killer.Team != e.Victim.Team {
			openingRecorded = true
			if killer != nil {
				recordEquipmentStat(killer.WeaponStats, e.Killer.Team, e.Weapon, func(st *WeaponCategoryStat) {
					st.OpeningKills++
				})
				if e.Killer.Team == common.TeamCounterTerrorists {
					killer.CTOpeningKills++
				} else if e.Killer.Team == common.TeamTerrorists {
					killer.TROpeningKills++
				}
			}
			if victim != nil {
				recordEquipmentStat(victim.WeaponStats, e.Victim.Team, e.Victim.ActiveWeapon(), func(st *WeaponCategoryStat) {
					st.OpeningDeaths++
				})
				ctx := strings.TrimSpace(e.Victim.LastPlaceName())
				if e.Victim.Team == common.TeamCounterTerrorists {
					victim.CTOpeningDeaths++
				} else if e.Victim.Team == common.TeamTerrorists {
					victim.TROpeningDeaths++
				}
				victim.OpeningEvidence = append(victim.OpeningEvidence, ParsedEvidence{
					Round:   roundNum,
					Tick:    tick,
					Context: ctx,
				})
			}
		}
	})

	p.RegisterEventHandler(func(e events.BombPlanted) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() {
			return
		}
		site := strings.ToUpper(strings.TrimSpace(string(e.Site)))
		if site == "A" || site == "B" {
			result.SitePlants[site]++
			if e.Player != nil {
				pos := e.Player.Position()
				if pos.X != 0 || pos.Y != 0 {
					result.Positions = append(result.Positions, ParsedPositionEvent{
						Type:      "plant",
						Side:      "TR",
						SteamID64: strconv.FormatUint(e.Player.SteamID64, 10),
						Label:     "Plant " + site,
						Round:     roundNum,
						X:         pos.X,
						Y:         pos.Y,
						Z:         pos.Z,
					})
				}
			}
		}
	})

	p.RegisterEventHandler(func(e events.RoundEnd) {
		gs := p.GameState()
		if gs.IsWarmupPeriod() || roundNum == 0 {
			return
		}
		flushPendingTrades()
		result.RoundsTotal++
		if e.Winner == common.TeamCounterTerrorists {
			result.ScoreCT++
		} else if e.Winner == common.TeamTerrorists {
			result.ScoreTR++
		}
		for sid, team := range roundTeam {
			acc, ok := playersMap[sid]
			if !ok {
				continue
			}
			if team == e.Winner {
				acc.RoundsWon++
				if tier := roundBuyTier[sid]; tier != "" {
					recordBuyTierStat(acc.BuyTiers, team, tier, func(st *BuyTierStat) {
						st.RoundsWon++
					})
				}
				if team == common.TeamCounterTerrorists {
					acc.CTRoundsWon++
				} else if team == common.TeamTerrorists {
					acc.TRRoundsWon++
				}
			} else if e.Winner == common.TeamCounterTerrorists || e.Winner == common.TeamTerrorists {
				acc.RoundsLost++
			}
		}
	})

	parseErr := p.ParseToEnd()
	flushPendingTrades()
	if parseErr != nil && !errors.Is(parseErr, demoinfocs.ErrUnexpectedEndOfDemo) {
		return nil, sanitizeParseError(fileName, parseErr)
	}
	if parseErr != nil && errors.Is(parseErr, demoinfocs.ErrUnexpectedEndOfDemo) && result.RoundsTotal == 0 {
		return nil, fmt.Errorf("demo '%s' parece inválida ou truncada (sem rounds válidos)", fileName)
	}
	if parseErr != nil && errors.Is(parseErr, demoinfocs.ErrUnexpectedEndOfDemo) && result.RoundsTotal > 0 {
		result.IsTruncated = true
	}

	if result.Map == "" {
		result.Map = "mapa_desconhecido"
	}
	result.Tickrate = p.TickRate()
	if result.Tickrate <= 0 {
		result.Tickrate = 64
	}

	players := make([]ParsedPlayer, 0, len(playersMap))
	for _, acc := range playersMap {
		if acc.RoundsPlayed == 0 && acc.Kills == 0 && acc.Deaths == 0 {
			continue
		}
		players = append(players, *acc)
	}
	sort.Slice(players, func(i, j int) bool {
		return players[i].SteamID64 < players[j].SteamID64
	})
	result.Players = players
	return result, nil
}
