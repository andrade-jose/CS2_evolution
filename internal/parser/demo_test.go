package parser

import (
	"os"
	"path/filepath"
	"testing"
)

func TestFormatMomentAndShortEvidence(t *testing.T) {
	got := FormatMoment(13, 90209)
	if got != "Round 13 · frame 90209" {
		t.Fatalf("esperado 'Round 13 · frame 90209', obtido %q", got)
	}
	ev := BuildShortEvidence("RULE-TRD-001", 13, 90209, "Avanço isolado", "Time perdeu 1 jogador sem troca", "Aguarde um aliado para entrar junto")
	if ev.Moment != "Round 13 · frame 90209" {
		t.Fatalf("momento inesperado: %q", ev.Moment)
	}
	if ev.Cause == "" || ev.Impact == "" || ev.NextAction == "" {
		t.Fatal("evidência curta deve conter causa, impacto e ação prática")
	}
}

func TestInspectDemoFile(t *testing.T) {
	dir := t.TempDir()
	demPath := filepath.Join(dir, "sample.dem")
	if err := os.WriteFile(demPath, []byte("CS2DEMO"), 0o600); err != nil {
		t.Fatalf("erro criando demo temporária: %v", err)
	}

	res, err := InspectDemoFile(demPath)
	if err != nil {
		t.Fatalf("erro inesperado: %v", err)
	}
	if !res.Ready || len(res.SHA256) != 64 {
		t.Fatalf("inspeção inválida: %+v", res)
	}

	txtPath := filepath.Join(dir, "not_demo.txt")
	_ = os.WriteFile(txtPath, []byte("x"), 0o600)
	if _, err := InspectDemoFile(txtPath); err == nil {
		t.Fatal("esperava erro para extensão diferente de .dem")
	}
}
