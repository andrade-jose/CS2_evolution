package parser

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"

	"github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs/common"
	"github.com/markus-wa/demoinfocs-golang/v5/pkg/demoinfocs/events"
)

func TestParseDemoFileInvalidAndTruncated(t *testing.T) {
	dir := t.TempDir()

	// Arquivo com bytes inválidos (não é header Source 2 válido)
	badPath := filepath.Join(dir, "invalid.dem")
	if err := os.WriteFile(badPath, []byte("NOT-A-VALID-CS2-DEMO"), 0o600); err != nil {
		t.Fatalf("erro criando demo inválida: %v", err)
	}
	if _, err := ParseDemoFile(badPath); err == nil {
		t.Fatal("esperava erro controlado para demo inválida")
	} else {
		msg := strings.ToLower(err.Error())
		if strings.Contains(msg, "\n") || strings.Contains(msg, "goroutine") {
			t.Fatalf("erro não deve vazar stacktrace: %q", err.Error())
		}
	}

	// Arquivo vazio / truncado
	emptyPath := filepath.Join(dir, "truncated.dem")
	if err := os.WriteFile(emptyPath, []byte{}, 0o600); err != nil {
		t.Fatalf("erro criando demo vazia: %v", err)
	}
	if _, err := ParseDemoFile(emptyPath); err == nil {
		t.Fatal("esperava erro controlado para demo truncada")
	} else {
		msg := strings.ToLower(err.Error())
		if strings.Contains(msg, "\n") || strings.Contains(msg, "goroutine") {
			t.Fatalf("erro não deve vazar stacktrace: %q", err.Error())
		}
	}
}

func TestSanitizeParseErrorStripsStacktrace(t *testing.T) {
	raw := errors.New("panic: runtime error: invalid memory address\ngoroutine 1 [running]:\nmain.foo()")
	clean := sanitizeParseError("demo1.dem", raw)
	if clean == nil {
		t.Fatal("esperava erro não nulo")
	}
	msg := clean.Error()
	if strings.Contains(msg, "\n") || strings.Contains(strings.ToLower(msg), "goroutine") {
		t.Fatalf("stacktrace deveria ter sido removido: %q", msg)
	}
	if !strings.Contains(msg, "formato/patch incompatível") {
		t.Fatalf("mensagem amigável inesperada: %q", msg)
	}
}

func TestClassifyHitGroupAndFirearmFilter(t *testing.T) {
	// Filtro de armas de fogo
	firearms := []common.EquipmentType{
		common.EqAK47,
		common.EqM4A1,
		common.EqAWP,
		common.EqGlock,
		common.EqMP9,
		common.EqNova,
	}
	for _, eq := range firearms {
		if !IsFirearmWeapon(&common.Equipment{Type: eq}) {
			t.Errorf("esperava firearm=true para %v", eq)
		}
	}
	nonFirearms := []common.EquipmentType{
		common.EqHE,
		common.EqMolotov,
		common.EqIncendiary,
		common.EqFlash,
		common.EqSmoke,
		common.EqKnife,
		common.EqZeus,
		common.EqWorld,
		common.EqUnknown,
	}
	for _, eq := range nonFirearms {
		if IsFirearmWeapon(&common.Equipment{Type: eq}) {
			t.Errorf("esperava firearm=false para %v", eq)
		}
	}
	if IsFirearmWeapon(nil) {
		t.Error("esperava firearm=false para nil")
	}

	// Agrupamento das 5 regiões
	var body BodyHitGroups
	if !RecordBodyHit(&body, events.HitGroupHead, 100) {
		t.Fatal("esperava acerto head registrado")
	}
	if !RecordBodyHit(&body, events.HitGroupChest, 27) {
		t.Fatal("esperava acerto chest registrado")
	}
	if !RecordBodyHit(&body, events.HitGroupStomach, 34) {
		t.Fatal("esperava acerto stomach registrado")
	}
	if !RecordBodyHit(&body, events.HitGroupLeftArm, 20) || !RecordBodyHit(&body, events.HitGroupRightArm, 25) {
		t.Fatal("esperava acertos arms registrados")
	}
	if !RecordBodyHit(&body, events.HitGroupLeftLeg, 18) || !RecordBodyHit(&body, events.HitGroupRightLeg, 22) {
		t.Fatal("esperava acertos legs registrados")
	}
	if RecordBodyHit(&body, events.HitGroupGeneric, 15) || RecordBodyHit(&body, events.HitGroupGear, 10) {
		t.Fatal("esperava hitgroup generic/gear ignorados")
	}
	if body.Head != (HitGroupBucket{Hits: 1, Damage: 100}) ||
		body.Chest != (HitGroupBucket{Hits: 1, Damage: 27}) ||
		body.Stomach != (HitGroupBucket{Hits: 1, Damage: 34}) ||
		body.Arms != (HitGroupBucket{Hits: 2, Damage: 45}) ||
		body.Legs != (HitGroupBucket{Hits: 2, Damage: 40}) {
		t.Fatalf("agrupamento inesperado de hitgroups: %+v", body)
	}
}

func TestClassifyRoundPhase(t *testing.T) {
	cases := []struct {
		elapsed float64
		want    string
	}{
		{-2.0, "early"},
		{0.0, "early"},
		{19.9, "early"},
		{20.0, "mid"},
		{45.0, "mid"},
		{64.9, "mid"},
		{65.0, "late"},
		{105.0, "late"},
	}
	for _, tc := range cases {
		if got := ClassifyRoundPhase(tc.elapsed); got != tc.want {
			t.Errorf("ClassifyRoundPhase(%.1f) = %q, want %q", tc.elapsed, got, tc.want)
		}
	}

	var phases PhaseKillsDeaths
	RecordRoundPhaseEvent(&phases, "early", true)
	RecordRoundPhaseEvent(&phases, "early", false)
	RecordRoundPhaseEvent(&phases, "mid", true)
	RecordRoundPhaseEvent(&phases, "late", false)
	if phases.EarlyKills != 1 || phases.EarlyDeaths != 1 || phases.MidKills != 1 || phases.LateDeaths != 1 {
		t.Fatalf("contagem de fases inesperada: %+v", phases)
	}
}

func TestClassifyWeaponCategory(t *testing.T) {
	cases := []struct {
		eq   common.EquipmentType
		want string
	}{
		{common.EqAK47, "rifle"},
		{common.EqM4A1, "rifle"},
		{common.EqGalil, "rifle"},
		{common.EqAUG, "rifle"},
		{common.EqAWP, "sniper"},
		{common.EqSSG08, "sniper"},
		{common.EqScar20, "sniper"},
		{common.EqMP9, "smg"},
		{common.EqMac10, "smg"},
		{common.EqGlock, "pistol"},
		{common.EqDeagle, "pistol"},
		{common.EqNova, "shotgun"},
		{common.EqXM1014, "shotgun"},
		{common.EqSwag7, "shotgun"},
		{common.EqM249, "heavy"},
		{common.EqNegev, "heavy"},
		{common.EqHE, "utility_other"},
		{common.EqMolotov, "utility_other"},
		{common.EqKnife, "utility_other"},
		{common.EqZeus, "utility_other"},
	}
	for _, tc := range cases {
		if got := ClassifyWeaponCategory(&common.Equipment{Type: tc.eq}); got != tc.want {
			t.Errorf("ClassifyWeaponCategory(%v) = %q, want %q", tc.eq, got, tc.want)
		}
	}
	if got := ClassifyWeaponCategory(nil); got != "utility_other" {
		t.Errorf("ClassifyWeaponCategory(nil) = %q, want utility_other", got)
	}
}

func TestCanonicalWeaponNameAndRecordEquipmentStat(t *testing.T) {
	cases := []struct {
		eq   common.EquipmentType
		want string
	}{
		{common.EqAK47, "AK-47"},
		{common.EqM4A1, "M4A1-S"},
		{common.EqM4A4, "M4A4"},
		{common.EqAWP, "AWP"},
		{common.EqUSP, "USP-S"},
		{common.EqGlock, "Glock-18"},
		{common.EqDeagle, "Desert Eagle"},
		{common.EqMP9, "MP9"},
		{common.EqMac10, "MAC-10"},
	}
	for _, tc := range cases {
		if got := CanonicalWeaponName(&common.Equipment{Type: tc.eq}); got != tc.want {
			t.Errorf("CanonicalWeaponName(%v) = %q, want %q", tc.eq, got, tc.want)
		}
	}
	if got := CanonicalWeaponName(nil); got != "" {
		t.Errorf("CanonicalWeaponName(nil) = %q, want empty", got)
	}

	var stats SideWeaponStats
	ak := &common.Equipment{Type: common.EqAK47}
	recordEquipmentStat(&stats, common.TeamTerrorists, ak, func(st *WeaponCategoryStat) {
		st.Kills++
		st.Damage += 108
	})
	if stats.All.Rifle.Kills != 1 || stats.TR.Rifle.Kills != 1 || stats.CT.Rifle.Kills != 0 {
		t.Fatalf("bucket de categoria inesperado: %+v", stats)
	}
	detail, ok := stats.All.ByWeapon["AK-47"]
	if !ok || detail.Category != "rifle" || detail.Kills != 1 || detail.Damage != 108 {
		t.Fatalf("ByWeapon All inesperado: %+v", stats.All.ByWeapon)
	}
	trDetail, ok := stats.TR.ByWeapon["AK-47"]
	if !ok || trDetail.Kills != 1 {
		t.Fatalf("ByWeapon TR inesperado: %+v", stats.TR.ByWeapon)
	}
	if len(stats.CT.ByWeapon) != 0 {
		t.Fatalf("ByWeapon CT deveria estar vazio: %+v", stats.CT.ByWeapon)
	}
}

func TestClassifyBuyTierAndRecordBuyTierStat(t *testing.T) {
	cases := []struct {
		equip int
		team  common.Team
		want  string
	}{
		{800, common.TeamCounterTerrorists, "eco"},
		{1699, common.TeamTerrorists, "eco"},
		{1700, common.TeamCounterTerrorists, "force"},
		{3799, common.TeamCounterTerrorists, "force"},
		{3800, common.TeamCounterTerrorists, "full"},
		{3399, common.TeamTerrorists, "force"},
		{3400, common.TeamTerrorists, "full"},
	}
	for _, tc := range cases {
		if got := ClassifyBuyTier(tc.equip, tc.team); got != tc.want {
			t.Errorf("ClassifyBuyTier(%d, %v) = %q, want %q", tc.equip, tc.team, got, tc.want)
		}
	}

	var bt SideBuyTierStats
	recordBuyTierStat(&bt, common.TeamCounterTerrorists, "force", func(st *BuyTierStat) {
		st.RoundsPlayed++
		st.RoundsWon++
		st.Kills += 2
		st.Damage += 190
	})
	recordBuyTierStat(&bt, common.TeamTerrorists, "eco", func(st *BuyTierStat) {
		st.RoundsPlayed++
		st.Deaths++
	})
	if bt.All.Force.RoundsPlayed != 1 || bt.CT.Force.RoundsWon != 1 || bt.TR.Force.RoundsPlayed != 0 {
		t.Fatalf("bucket CT force inesperado: %+v", bt)
	}
	if bt.All.Eco.RoundsPlayed != 1 || bt.TR.Eco.Deaths != 1 || bt.CT.Eco.RoundsPlayed != 0 {
		t.Fatalf("bucket TR eco inesperado: %+v", bt)
	}
}

func TestIsValidEnemyKillRejectsTeamKillAndSuicide(t *testing.T) {
	ct1 := &common.Player{SteamID64: 1001, Team: common.TeamCounterTerrorists}
	ct2 := &common.Player{SteamID64: 1002, Team: common.TeamCounterTerrorists}
	tr1 := &common.Player{SteamID64: 2001, Team: common.TeamTerrorists}
	bot := &common.Player{SteamID64: 0, Team: common.TeamTerrorists, IsBot: true}

	if !IsValidEnemyKill(ct1, tr1) {
		t.Fatal("esperava abate inimigo válido CT -> TR")
	}
	if IsValidEnemyKill(ct1, ct2) {
		t.Fatal("team kill não deve contar como abate válido")
	}
	if IsValidEnemyKill(ct1, ct1) {
		t.Fatal("suicídio não deve contar como abate válido")
	}
	if IsValidEnemyKill(bot, ct1) {
		t.Fatal("bot não deve contar como abate válido")
	}
	if IsValidEnemyKill(nil, ct1) || IsValidEnemyKill(ct1, nil) {
		t.Fatal("killer ou victim nil não deve contar como abate válido")
	}
}
