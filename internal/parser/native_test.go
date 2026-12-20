package parser

import (
	"errors"
	"os"
	"path/filepath"
	"strings"
	"testing"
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
