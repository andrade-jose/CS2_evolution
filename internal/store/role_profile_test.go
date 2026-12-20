package store

import (
	"path/filepath"
	"strings"
	"testing"
)

func assertValidRoleAffinity(t *testing.T, r RoleAffinity, wantClosest string) {
	t.Helper()
	sum := r.AWPerPct + r.RiflerPct + r.SupportPct
	if sum != 100 {
		t.Fatalf("esperava soma 100%%, obtido %d (%+v)", sum, r)
	}
	if r.ClosestRole != wantClosest {
		t.Fatalf("esperava closestRole=%q, obtido %q (%+v)", wantClosest, r.ClosestRole, r)
	}
	if strings.TrimSpace(r.Summary) == "" {
		t.Fatalf("esperava summary não vazia (%+v)", r)
	}
	switch r.ClosestRole {
	case "AWPer":
		if r.AWPerPct < r.RiflerPct || r.AWPerPct < r.SupportPct {
			t.Fatalf("AWPer deveria ter o maior percentual: %+v", r)
		}
	case "Rifler":
		if r.RiflerPct < r.AWPerPct || r.RiflerPct < r.SupportPct {
			t.Fatalf("Rifler deveria ter o maior percentual: %+v", r)
		}
	case "Suporte":
		if r.SupportPct < r.AWPerPct || r.SupportPct < r.RiflerPct {
			t.Fatalf("Suporte deveria ter o maior percentual: %+v", r)
		}
	default:
		t.Fatalf("closestRole inválido: %q", r.ClosestRole)
	}
}

func TestComputeRoleAffinityProfiles(t *testing.T) {
	// Fallback seguro sem dados
	empty := ComputeRoleAffinity(RoleAffinityInput{Side: "all"})
	if empty.HasData {
		t.Fatalf("esperava HasData=false sem rounds: %+v", empty)
	}
	assertValidRoleAffinity(t, empty, "Rifler")

	// Perfil AWPer claro (alta sobrevivência, K/D alto, aberturas vencidas, HS% menor)
	awper := ComputeRoleAffinity(RoleAffinityInput{
		Side:          "ct",
		Rounds:        24,
		Kills:         22,
		Deaths:        9,
		Assists:       2,
		OpeningKills:  5,
		OpeningDeaths: 1,
		AvgADR:        78,
		HasADR:        true,
		HeadRate:      0.18,
		HasHeadRate:   true,
	})
	if !awper.HasData || awper.Side != "ct" {
		t.Fatalf("esperava HasData=true e Side='ct': %+v", awper)
	}
	assertValidRoleAffinity(t, awper, "AWPer")

	// Perfil Rifler claro (alto volume de abates/round, ADR alto, HS% alto, duelos ativos)
	rifler := ComputeRoleAffinity(RoleAffinityInput{
		Side:          "tr",
		Rounds:        24,
		Kills:         25,
		Deaths:        17,
		Assists:       2,
		OpeningKills:  4,
		OpeningDeaths: 4,
		AvgADR:        98,
		HasADR:        true,
		HeadRate:      0.56,
		HasHeadRate:   true,
	})
	if !rifler.HasData || rifler.Side != "tr" {
		t.Fatalf("esperava HasData=true e Side='tr': %+v", rifler)
	}
	assertValidRoleAffinity(t, rifler, "Rifler")

	// Perfil Suporte claro (muitas assistências, uso de utilitárias, kit CT e economia alinhada)
	support := ComputeRoleAffinity(RoleAffinityInput{
		Side:          "all",
		Rounds:        24,
		Kills:         11,
		Deaths:        15,
		Assists:       10,
		OpeningKills:  1,
		OpeningDeaths: 1,
		AvgADR:        58,
		HasADR:        true,
		HeadRate:      0.34,
		HasHeadRate:   true,
		KitRate:       0.92,
		HasKitRate:    true,
		EconAlignRate: 0.95,
		HasEconRate:   true,
		UtilUseRate:   0.88,
		HasUtilRate:   true,
	})
	if !support.HasData {
		t.Fatalf("esperava HasData=true: %+v", support)
	}
	assertValidRoleAffinity(t, support, "Suporte")

	// Fallback para demo legada sem sinais auxiliares (HasADR/HasHeadRate/HasKitRate/HasEconRate/HasUtilRate=false)
	legacy := ComputeRoleAffinity(RoleAffinityInput{
		Side:          "all",
		Rounds:        20,
		Kills:         18,
		Deaths:        12,
		Assists:       4,
		OpeningKills:  2,
		OpeningDeaths: 1,
	})
	if !legacy.HasData || legacy.AWPerPct+legacy.RiflerPct+legacy.SupportPct != 100 {
		t.Fatalf("fallback legado inesperado: %+v", legacy)
	}
}

func TestRoleAffinityInCoachOverviewBySide(t *testing.T) {
	dbPath := createTestDB(t)

	for _, side := range []string{"all", "ct", "tr"} {
		ov, err := GetCoachOverview(dbPath, "76561198000000001", "", side)
		if err != nil {
			t.Fatalf("erro em GetCoachOverview(%s): %v", side, err)
		}
		if ov.RoleProfile == nil {
			t.Fatalf("esperava RoleProfile preenchido no recorte %s", side)
		}
		if ov.RoleProfile.Side != side {
			t.Fatalf("esperava RoleProfile.Side=%q, obtido %q", side, ov.RoleProfile.Side)
		}
		if sum := ov.RoleProfile.AWPerPct + ov.RoleProfile.RiflerPct + ov.RoleProfile.SupportPct; sum != 100 {
			t.Fatalf("soma dos percentuais no recorte %s deveria ser 100, obtido %d (%+v)", side, sum, ov.RoleProfile)
		}
	}
}

func TestIsIGLPersistence(t *testing.T) {
	dbPath := filepath.Join(t.TempDir(), DBFileName)
	sidA := "76561198000000001"
	sidB := "76561198000000002"

	if err := SetPreferredPlayer(dbPath, sidA, "PlayerA"); err != nil {
		t.Fatalf("erro salvando preferred player: %v", err)
	}
	prefsDefault, err := GetPlayerRolePrefs(dbPath, sidA)
	if err != nil || prefsDefault.IsIGL {
		t.Fatalf("esperava is_igl=false por padrão: %+v (err=%v)", prefsDefault, err)
	}

	if err := SetIsIGL(dbPath, sidA, true); err != nil {
		t.Fatalf("erro gravando is_igl=true: %v", err)
	}
	prefsA, err := GetPlayerRolePrefs(dbPath, sidA)
	if err != nil || !prefsA.IsIGL {
		t.Fatalf("esperava is_igl=true para sidA: %+v (err=%v)", prefsA, err)
	}
	pref, err := GetPreferredPlayer(dbPath)
	if err != nil || !pref.IsIGL {
		t.Fatalf("esperava PreferredPlayer.IsIGL=true: %+v (err=%v)", pref, err)
	}

	// Outro jogador não deve herdar automaticamente a flag do sidA
	prefsB, err := GetPlayerRolePrefs(dbPath, sidB)
	if err != nil || prefsB.IsIGL {
		t.Fatalf("esperava is_igl=false para sidB isolado: %+v (err=%v)", prefsB, err)
	}

	if err := SetIsIGL(dbPath, sidA, false); err != nil {
		t.Fatalf("erro gravando is_igl=false: %v", err)
	}
	prefsAAfter, err := GetPlayerRolePrefs(dbPath, sidA)
	if err != nil || prefsAAfter.IsIGL {
		t.Fatalf("esperava is_igl=false após desligar: %+v (err=%v)", prefsAAfter, err)
	}

	// Verifica também propagação para CoachOverview
	dbPathWithMatch := createTestDB(t)
	if err := SetIsIGL(dbPathWithMatch, sidA, true); err != nil {
		t.Fatalf("erro gravando is_igl no banco com partida: %v", err)
	}
	ovA, err := GetCoachOverview(dbPathWithMatch, sidA, "", "all")
	if err != nil || !ovA.IsIGL {
		t.Fatalf("esperava ovA.IsIGL=true: %+v (err=%v)", ovA.IsIGL, err)
	}
	ovB, err := GetCoachOverview(dbPathWithMatch, sidB, "", "all")
	if err != nil || ovB.IsIGL {
		t.Fatalf("esperava ovB.IsIGL=false: %+v (err=%v)", ovB.IsIGL, err)
	}
}
