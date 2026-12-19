package parser

import (
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"os"
	"path/filepath"
	"strings"
)

// MatchPayloadVersion mantém compatibilidade estrita com o schema_version 1.0.0 da v1 Python.
const MatchPayloadVersion = "1.0.0"

// MatchMeta espelha o bloco `meta` de MatchPayload (1.0.0).
type MatchMeta struct {
	DemoSHA256    string     `json:"demo_sha256"`
	Parser        ParserInfo `json:"parser"`
	GameBuild     int        `json:"game_build"`
	Source        string     `json:"source"`
	Map           string     `json:"map"`
	Tickrate      int        `json:"tickrate"`
	FocusSteamID  string     `json:"focus_steamid"`
	RoundsTotal   int        `json:"rounds_total"`
}

// ParserInfo identifica o motor que gerou o payload.
type ParserInfo struct {
	Name    string `json:"name"`
	Version string `json:"version"`
}

// MatchPayload espelha a raiz do contrato JSON 1.0.0 produzido na v1.
type MatchPayload struct {
	SchemaVersion string    `json:"schema_version"`
	Meta          MatchMeta `json:"meta"`
}

// ShortEvidence representa um card enxuto de treinador: 1 causa, impacto no round e 1 ação prática.
type ShortEvidence struct {
	RuleID     string `json:"ruleId"`
	Moment     string `json:"moment"`
	Cause      string `json:"cause"`
	Impact     string `json:"impact"`
	NextAction string `json:"nextAction"`
}

// DemoInspection sintetiza a checagem inicial de um arquivo .dem antes de acoplar demoinfocs-golang.
type DemoInspection struct {
	Path          string `json:"path"`
	FileName      string `json:"fileName"`
	SizeBytes     int64  `json:"sizeBytes"`
	SHA256        string `json:"sha256"`
	ParserBackend string `json:"parserBackend"`
	Ready         bool   `json:"ready"`
	Note          string `json:"note"`
}

// FormatMoment traduz tick técnico para formato de treinador: "Round X · frame Y".
func FormatMoment(roundNum int, tick int) string {
	return fmt.Sprintf("Round %d · frame %d", roundNum, tick)
}

// BuildShortEvidence converte uma ocorrência bruta em orientação curta sem ruído técnico.
func BuildShortEvidence(ruleID string, roundNum int, tick int, cause string, impact string, nextAction string) ShortEvidence {
	return ShortEvidence{
		RuleID:     strings.TrimSpace(ruleID),
		Moment:     FormatMoment(roundNum, tick),
		Cause:      strings.TrimSpace(cause),
		Impact:     strings.TrimSpace(impact),
		NextAction: strings.TrimSpace(nextAction),
	}
}

// InspectDemoFile valida existência, extensão .dem e calcula SHA-256 para deduplicação compatível com a v1.
// A extração completa de eventos será conectada via github.com/markus-wa/demoinfocs-golang/v4.
func InspectDemoFile(path string) (DemoInspection, error) {
	cleaned := strings.TrimSpace(path)
	if cleaned == "" {
		return DemoInspection{}, errors.New("informe o caminho de um arquivo .dem")
	}
	info, err := os.Stat(cleaned)
	if err != nil {
		return DemoInspection{}, fmt.Errorf("não foi possível acessar '%s': %w", cleaned, err)
	}
	if info.IsDir() {
		return DemoInspection{}, fmt.Errorf("'%s' é um diretório; selecione um arquivo .dem", cleaned)
	}
	if !strings.EqualFold(filepath.Ext(cleaned), ".dem") {
		return DemoInspection{}, fmt.Errorf("arquivo '%s' não possui extensão .dem", cleaned)
	}

	f, err := os.Open(cleaned)
	if err != nil {
		return DemoInspection{}, fmt.Errorf("erro ao abrir '%s': %w", cleaned, err)
	}
	defer f.Close()

	hasher := sha256.New()
	if _, err := io.Copy(hasher, f); err != nil {
		return DemoInspection{}, fmt.Errorf("erro ao calcular SHA-256 de '%s': %w", cleaned, err)
	}

	return DemoInspection{
		Path:          cleaned,
		FileName:      filepath.Base(cleaned),
		SizeBytes:     info.Size(),
		SHA256:        hex.EncodeToString(hasher.Sum(nil)),
		ParserBackend: "demoinfocs-golang (ponto de integração preparado)",
		Ready:         true,
		Note:          "Demo válida e identificada por SHA-256. Para extração completa nesta etapa, use 'cs2-agent db ingest' na v1 ou conecte demoinfocs-golang.",
	}, nil
}
