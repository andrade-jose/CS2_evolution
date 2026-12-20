package parser

import (
	"archive/zip"
	"compress/bzip2"
	"compress/gzip"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

// IsSupportedDemoFile verifica se o arquivo é uma demo suportada (.dem, .bz2, .gz ou .zip).
func IsSupportedDemoFile(name string) bool {
	ext := strings.ToLower(filepath.Ext(strings.TrimSpace(name)))
	switch ext {
	case ".dem", ".bz2", ".gz", ".zip":
		return true
	default:
		return false
	}
}

// ExtractDemoToTemp descompacta .bz2, .gz ou .zip para uma pasta temporária.
// Para arquivos .dem já descompactados, retorna o próprio caminho com cleanup no-op.
func ExtractDemoToTemp(srcPath string) (string, func(), error) {
	noop := func() {}
	cleaned := strings.TrimSpace(srcPath)
	if cleaned == "" {
		return "", noop, errors.New("informe o caminho de um arquivo de demo")
	}
	info, err := os.Stat(cleaned)
	if err != nil {
		return "", noop, fmt.Errorf("não foi possível acessar '%s': %w", cleaned, err)
	}
	if info.IsDir() {
		return "", noop, fmt.Errorf("'%s' é um diretório; selecione um arquivo de demo", cleaned)
	}

	ext := strings.ToLower(filepath.Ext(cleaned))
	switch ext {
	case ".dem":
		return cleaned, noop, nil
	case ".bz2":
		return extractStreamToTemp(cleaned, ".bz2", func(r io.Reader) (io.Reader, func() error, error) {
			return bzip2.NewReader(r), func() error { return nil }, nil
		})
	case ".gz":
		return extractStreamToTemp(cleaned, ".gz", func(r io.Reader) (io.Reader, func() error, error) {
			gz, gzErr := gzip.NewReader(r)
			if gzErr != nil {
				return nil, nil, gzErr
			}
			return gz, gz.Close, nil
		})
	case ".zip":
		return extractZipToTemp(cleaned)
	default:
		return "", noop, fmt.Errorf("formato não suportado: '%s' (aceitos: .dem, .bz2, .gz, .zip)", ext)
	}
}

func extractStreamToTemp(srcPath string, suffix string, openReader func(io.Reader) (io.Reader, func() error, error)) (string, func(), error) {
	noop := func() {}
	in, err := os.Open(srcPath)
	if err != nil {
		return "", noop, fmt.Errorf("erro ao abrir '%s': %w", srcPath, err)
	}
	defer in.Close()

	reader, closeReader, err := openReader(in)
	if err != nil {
		return "", noop, fmt.Errorf("erro ao descompactar '%s': %w", srcPath, err)
	}
	defer func() { _ = closeReader() }()

	tmpDir, err := os.MkdirTemp("", "cs2evo-dem-*")
	if err != nil {
		return "", noop, fmt.Errorf("erro ao criar pasta temporária: %w", err)
	}
	cleanup := func() { _ = os.RemoveAll(tmpDir) }

	base := filepath.Base(srcPath)
	lowerBase := strings.ToLower(base)
	if strings.HasSuffix(lowerBase, suffix) {
		base = base[:len(base)-len(suffix)]
	}
	if !strings.EqualFold(filepath.Ext(base), ".dem") {
		base += ".dem"
	}
	outPath := filepath.Join(tmpDir, filepath.Base(base))

	out, err := os.Create(outPath)
	if err != nil {
		cleanup()
		return "", noop, fmt.Errorf("erro ao criar arquivo descompactado: %w", err)
	}
	if _, err := io.Copy(out, reader); err != nil {
		_ = out.Close()
		cleanup()
		return "", noop, fmt.Errorf("erro ao extrair '%s': %w", srcPath, err)
	}
	if err := out.Close(); err != nil {
		cleanup()
		return "", noop, fmt.Errorf("erro ao finalizar '%s': %w", outPath, err)
	}
	return outPath, cleanup, nil
}

func extractZipToTemp(srcPath string) (string, func(), error) {
	noop := func() {}
	zr, err := zip.OpenReader(srcPath)
	if err != nil {
		return "", noop, fmt.Errorf("erro ao abrir arquivo ZIP '%s': %w", srcPath, err)
	}
	defer zr.Close()

	var target *zip.File
	for _, f := range zr.File {
		if f.FileInfo().IsDir() {
			continue
		}
		if strings.EqualFold(filepath.Ext(f.Name), ".dem") {
			target = f
			break
		}
	}
	if target == nil {
		return "", noop, fmt.Errorf("nenhum arquivo .dem encontrado dentro de '%s'", filepath.Base(srcPath))
	}

	rc, err := target.Open()
	if err != nil {
		return "", noop, fmt.Errorf("erro ao ler '%s' dentro do ZIP: %w", target.Name, err)
	}
	defer rc.Close()

	tmpDir, err := os.MkdirTemp("", "cs2evo-dem-*")
	if err != nil {
		return "", noop, fmt.Errorf("erro ao criar pasta temporária: %w", err)
	}
	cleanup := func() { _ = os.RemoveAll(tmpDir) }

	// Usa apenas filepath.Base para evitar zip-slip.
	outPath := filepath.Join(tmpDir, filepath.Base(target.Name))
	out, err := os.Create(outPath)
	if err != nil {
		cleanup()
		return "", noop, fmt.Errorf("erro ao criar demo extraída: %w", err)
	}
	if _, err := io.Copy(out, rc); err != nil {
		_ = out.Close()
		cleanup()
		return "", noop, fmt.Errorf("erro ao extrair demo do ZIP: %w", err)
	}
	if err := out.Close(); err != nil {
		cleanup()
		return "", noop, fmt.Errorf("erro ao finalizar demo extraída: %w", err)
	}
	return outPath, cleanup, nil
}
