package main

import (
	"context"
	"fmt"
	"strings"

	"cs2evolution/internal/parser"
	"cs2evolution/internal/store"

	wailsRuntime "github.com/wailsapp/wails/v2/pkg/runtime"
)

// App expõe os bindings Wails para o frontend React/TypeScript.
type App struct {
	ctx    context.Context
	dbPath string
}

func NewApp() *App {
	return &App{dbPath: ""}
}

func (a *App) startup(ctx context.Context) {
	a.ctx = ctx
}

// GetDatabaseStatus retorna o status do SQLite local (history.db).
func (a *App) GetDatabaseStatus() store.DatabaseStatus {
	return store.GetDatabaseStatus(a.dbPath)
}

// SetDatabasePath permite apontar para outro arquivo history.db (vazio volta para resolução automática).
func (a *App) SetDatabasePath(path string) store.DatabaseStatus {
	a.dbPath = strings.TrimSpace(path)
	return store.GetDatabaseStatus(a.dbPath)
}

// GetCoachOverview entrega o painel completo de treinador para o jogador/mapa/lado escolhido.
func (a *App) GetCoachOverview(selectedSteamID string, mapName string, sideFilter string) (store.CoachOverview, error) {
	return store.GetCoachOverview(a.dbPath, selectedSteamID, mapName, sideFilter)
}

// GetMatchDetail entrega o detalhe traduzido da partida + auditoria técnica isolada.
func (a *App) GetMatchDetail(demoSHA256 string, focusSteamID string, rulesetVersion string, sideFilter string) (store.CoachMatchDetail, error) {
	return store.GetMatchDetail(a.dbPath, demoSHA256, focusSteamID, rulesetVersion, sideFilter)
}

// OpenExternalURL abre um link HTTP/HTTPS seguro (ex.: YouTube curado) no navegador padrão.
func (a *App) OpenExternalURL(rawURL string) error {
	trimmed := strings.TrimSpace(rawURL)
	if !strings.HasPrefix(trimmed, "https://") && !strings.HasPrefix(trimmed, "http://") {
		return fmt.Errorf("URL inválida ou protocolo não suportado")
	}
	if a.ctx == nil {
		return fmt.Errorf("contexto Wails indisponível")
	}
	wailsRuntime.BrowserOpenURL(a.ctx, trimmed)
	return nil
}

// InspectDemoPath valida e calcula SHA-256 de uma demo .dem (ponto de entrada para demoinfocs-golang).
func (a *App) InspectDemoPath(path string) (parser.DemoInspection, error) {
	return parser.InspectDemoFile(path)
}

// SelectDemoFile abre o diálogo nativo do sistema para escolher um arquivo .dem.
func (a *App) SelectDemoFile() (string, error) {
	if a.ctx == nil {
		return "", fmt.Errorf("contexto Wails indisponível")
	}
	return wailsRuntime.OpenFileDialog(a.ctx, wailsRuntime.OpenDialogOptions{
		Title: "Selecionar demo de CS2 (.dem)",
		Filters: []wailsRuntime.FileFilter{
			{DisplayName: "Demos de CS2 (*.dem)", Pattern: "*.dem"},
		},
	})
}

// SelectDemoDirectory abre o diálogo nativo para escolher uma pasta com demos .dem.
func (a *App) SelectDemoDirectory() (string, error) {
	if a.ctx == nil {
		return "", fmt.Errorf("contexto Wails indisponível")
	}
	return wailsRuntime.OpenDirectoryDialog(a.ctx, wailsRuntime.OpenDialogOptions{
		Title: "Selecionar pasta com demos de CS2",
	})
}

// ScanDemosInDirectory varre uma pasta local e retorna os arquivos .dem encontrados.
func (a *App) ScanDemosInDirectory(dirPath string) ([]parser.DemoFileEntry, error) {
	return parser.ScanDemoDirectory(dirPath, 3)
}
