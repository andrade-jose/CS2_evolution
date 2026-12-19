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

func TestScanDemoDirectory(t *testing.T) {
	root := t.TempDir()
	nested := filepath.Join(root, "faceit")
	gitDir := filepath.Join(root, ".git")
	if err := os.MkdirAll(nested, 0o755); err != nil {
		t.Fatalf("erro criando subdir: %v", err)
	}
	if err := os.MkdirAll(gitDir, 0o755); err != nil {
		t.Fatalf("erro criando .git: %v", err)
	}

	_ = os.WriteFile(filepath.Join(root, "b_match.dem"), []byte("1234"), 0o600)
	_ = os.WriteFile(filepath.Join(nested, "a_match.DEM"), []byte("123456"), 0o600)
	_ = os.WriteFile(filepath.Join(root, "ignore.txt"), []byte("x"), 0o600)
	_ = os.WriteFile(filepath.Join(gitDir, "hidden.dem"), []byte("x"), 0o600)

	entries, err := ScanDemoDirectory(root, 3)
	if err != nil {
		t.Fatalf("erro inesperado: %v", err)
	}
	if len(entries) != 2 {
		t.Fatalf("esperava 2 demos encontradas, obtido %d: %+v", len(entries), entries)
	}
	if entries[0].FileName != "a_match.DEM" || entries[1].FileName != "b_match.dem" {
		t.Fatalf("ordenação determinística inesperada: %+v", entries)
	}
}
