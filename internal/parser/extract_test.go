package parser

import (
	"archive/zip"
	"compress/gzip"
	"os"
	"path/filepath"
	"testing"
)

func TestExtractDemoToTemp(t *testing.T) {
	dir := t.TempDir()
	raw := []byte("CS2-NATIVE-DEMO-CONTENT")

	// 1. Passthrough de .dem
	demPath := filepath.Join(dir, "match.dem")
	if err := os.WriteFile(demPath, raw, 0o600); err != nil {
		t.Fatalf("erro criando .dem: %v", err)
	}
	got, cleanup, err := ExtractDemoToTemp(demPath)
	if err != nil {
		t.Fatalf("erro inesperado em .dem: %v", err)
	}
	defer cleanup()
	if got != demPath {
		t.Fatalf("esperava passthrough %s, obtido %s", demPath, got)
	}

	// 2. Descompactação de .gz (padrão FACEIT .dem.gz)
	gzPath := filepath.Join(dir, "faceit_match.dem.gz")
	gzFile, err := os.Create(gzPath)
	if err != nil {
		t.Fatalf("erro criando .gz: %v", err)
	}
	gw := gzip.NewWriter(gzFile)
	if _, err := gw.Write(raw); err != nil {
		t.Fatalf("erro escrevendo gzip: %v", err)
	}
	_ = gw.Close()
	_ = gzFile.Close()

	gzOut, gzCleanup, err := ExtractDemoToTemp(gzPath)
	if err != nil {
		t.Fatalf("erro descompactando .gz: %v", err)
	}
	defer gzCleanup()
	gzBytes, err := os.ReadFile(gzOut)
	if err != nil || string(gzBytes) != string(raw) {
		t.Fatalf("conteúdo extraído do .gz inválido: %q (err=%v)", string(gzBytes), err)
	}

	// 3. Extração de .zip contendo .dem
	zipPath := filepath.Join(dir, "bundle.zip")
	zipFile, err := os.Create(zipPath)
	if err != nil {
		t.Fatalf("erro criando .zip: %v", err)
	}
	zw := zip.NewWriter(zipFile)
	w, err := zw.Create("nested/inner.dem")
	if err != nil {
		t.Fatalf("erro adicionando item ao zip: %v", err)
	}
	_, _ = w.Write(raw)
	_ = zw.Close()
	_ = zipFile.Close()

	zipOut, zipCleanup, err := ExtractDemoToTemp(zipPath)
	if err != nil {
		t.Fatalf("erro extraindo .zip: %v", err)
	}
	defer zipCleanup()
	zipBytes, err := os.ReadFile(zipOut)
	if err != nil || string(zipBytes) != string(raw) {
		t.Fatalf("conteúdo extraído do .zip inválido: %q (err=%v)", string(zipBytes), err)
	}

	// 4. .zip sem .dem deve retornar erro claro
	emptyZipPath := filepath.Join(dir, "no_demo.zip")
	ezFile, err := os.Create(emptyZipPath)
	if err != nil {
		t.Fatalf("erro criando zip sem demo: %v", err)
	}
	ezw := zip.NewWriter(ezFile)
	ew, _ := ezw.Create("readme.txt")
	_, _ = ew.Write([]byte("hello"))
	_ = ezw.Close()
	_ = ezFile.Close()

	if _, _, err := ExtractDemoToTemp(emptyZipPath); err == nil {
		t.Fatal("esperava erro para .zip sem arquivo .dem")
	}
}
