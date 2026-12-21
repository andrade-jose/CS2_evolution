package main

import (
	"context"
	"fmt"
	"os/exec"
	"path/filepath"
	"runtime"
	"strings"

	"cs2evolution/internal/parser"
	"cs2evolution/internal/store"

	wailsRuntime "github.com/wailsapp/wails/v2/pkg/runtime"
)

// App expõe os bindings Wails para o frontend React/TypeScript.
type App struct {
	ctx     context.Context
	dataDir string
	dbPath  string
}

func NewApp() *App {
	return &App{}
}

func (a *App) startup(ctx context.Context) {
	a.ctx = ctx
	// Inicializa automaticamente %APPDATA%\CS2Evolution\parsed\ e history.db.
	_, _, _, _ = store.EnsureDataLayout(a.dataDir)
}

// GetDatabaseStatus inicializa (se necessário) e retorna o status do SQLite oficial.
func (a *App) GetDatabaseStatus() store.DatabaseStatus {
	return store.GetDatabaseStatus(a.dbPath)
}

// SetDatabasePath permite apontar para outro arquivo history.db (vazio usa o diretório oficial).
func (a *App) SetDatabasePath(path string) store.DatabaseStatus {
	a.dbPath = strings.TrimSpace(path)
	return store.GetDatabaseStatus(a.dbPath)
}

// GetPreferredPlayer lê o jogador preferido persistido no SQLite (app_settings).
func (a *App) GetPreferredPlayer() (store.PreferredPlayer, error) {
	return store.GetPreferredPlayer(a.dbPath)
}

// SetPreferredPlayer salva ou limpa o jogador preferido no SQLite (app_settings).
func (a *App) SetPreferredPlayer(steamID string, displayName string) error {
	return store.SetPreferredPlayer(a.dbPath, steamID, displayName)
}

// GetPlayerRolePrefs lê as preferências manuais complementares (ex.: IGL / Capitão).
func (a *App) GetPlayerRolePrefs(steamID string) (store.PlayerRolePrefs, error) {
	return store.GetPlayerRolePrefs(a.dbPath, steamID)
}

// SetIsIGL persiste a flag complementar de IGL / Capitão para o jogador informado.
func (a *App) SetIsIGL(steamID string, isIGL bool) error {
	return store.SetIsIGL(a.dbPath, steamID, isIGL)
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

// OpenDataDir abre a pasta oficial de dados (%APPDATA%\CS2Evolution\) no explorador do sistema.
func (a *App) OpenDataDir() error {
	dataDir, _, _, err := store.EnsureDataLayout(a.dataDir)
	if err != nil {
		return err
	}
	var cmd *exec.Cmd
	switch runtime.GOOS {
	case "windows":
		cmd = exec.Command("explorer", dataDir)
	case "darwin":
		cmd = exec.Command("open", dataDir)
	default:
		cmd = exec.Command("xdg-open", dataDir)
	}
	return cmd.Start()
}

// InspectDemoPath valida e calcula SHA-256 de uma demo (.dem, .bz2, .gz, .zip).
func (a *App) InspectDemoPath(path string) (parser.DemoInspection, error) {
	return parser.InspectDemoFile(path)
}

// ImportDemoFile descompacta (se necessário), faz o parse nativo em Go e indexa no histórico oficial.
func (a *App) ImportDemoFile(path string) (store.IngestResult, error) {
	return store.IngestDemoFile(a.dataDir, path)
}

// ImportDemoDirectory importa todos os arquivos .dem/.bz2/.gz/.zip encontrados em uma pasta local.
func (a *App) ImportDemoDirectory(dirPath string) (store.BatchIngestResult, error) {
	return store.IngestDemoDirectory(a.dataDir, dirPath)
}

// ClearMatchHistory remove partidas do SQLite e JSONs em parsed/, preservando táticas e preferências quando keepPreferences=true.
func (a *App) ClearMatchHistory(keepPreferences bool) (store.ClearHistoryResult, error) {
	targetDB := strings.TrimSpace(a.dbPath)
	if targetDB == "" && strings.TrimSpace(a.dataDir) != "" {
		targetDB = filepath.Join(strings.TrimSpace(a.dataDir), store.DBFileName)
	}
	return store.ClearMatchHistory(targetDB, keepPreferences)
}

// SelectDemoFile abre o diálogo nativo do sistema para escolher uma demo (.dem, .bz2, .gz, .zip).
func (a *App) SelectDemoFile() (string, error) {
	if a.ctx == nil {
		return "", fmt.Errorf("contexto Wails indisponível")
	}
	return wailsRuntime.OpenFileDialog(a.ctx, wailsRuntime.OpenDialogOptions{
		Title: "Selecionar demo de CS2",
		Filters: []wailsRuntime.FileFilter{
			{DisplayName: "Demos de CS2 (*.dem, *.bz2, *.gz, *.zip)", Pattern: "*.dem;*.bz2;*.gz;*.zip"},
		},
	})
}

// SelectDemoDirectory abre o diálogo nativo para escolher uma pasta com demos de CS2.
func (a *App) SelectDemoDirectory() (string, error) {
	if a.ctx == nil {
		return "", fmt.Errorf("contexto Wails indisponível")
	}
	return wailsRuntime.OpenDirectoryDialog(a.ctx, wailsRuntime.OpenDialogOptions{
		Title: "Selecionar pasta com demos de CS2",
	})
}

// ScanDemosInDirectory varre uma pasta local e retorna os arquivos de demo suportados encontrados.
func (a *App) ScanDemosInDirectory(dirPath string) ([]parser.DemoFileEntry, error) {
	return parser.ScanDemoDirectory(dirPath, 3)
}

// ListTactics retorna o playbook de táticas filtrado por mapa, lado e categoria.
func (a *App) ListTactics(mapFilter string, sideFilter string, categoryFilter string) ([]store.Tactic, error) {
	return store.ListTactics(a.dbPath, mapFilter, sideFilter, categoryFilter)
}

// SaveTactic cria ou atualiza uma tática no playbook offline (marcando is_custom = 1).
func (a *App) SaveTactic(input store.TacticInput) (store.Tactic, error) {
	return store.SaveTactic(a.dbPath, input)
}

// DeleteTactic exclui uma tática do playbook offline pelo ID.
func (a *App) DeleteTactic(id int64) error {
	return store.DeleteTactic(a.dbPath, id)
}

// GetMapRadarPoints retorna eventos posicionais reais consolidados do mapa,
// já convertidos via WorldToRadar.
func (a *App) GetMapRadarPoints(mapName string) (store.RadarValidationOverlay, error) {
	targetDB := strings.TrimSpace(a.dbPath)
	if targetDB == "" && strings.TrimSpace(a.dataDir) != "" {
		targetDB = filepath.Join(strings.TrimSpace(a.dataDir), store.DBFileName)
	}
	return store.GetMapRadarPoints(targetDB, mapName)
}

// GetMapMovementPoints retorna eventos posicionais reais (spawns, plants, mortes)
// do mapa informado, opcionalmente filtrados por demoSHA256.
func (a *App) GetMapMovementPoints(mapName string, demoSHA256 string) (store.RadarValidationOverlay, error) {
	targetDB := strings.TrimSpace(a.dbPath)
	if targetDB == "" && strings.TrimSpace(a.dataDir) != "" {
		targetDB = filepath.Join(strings.TrimSpace(a.dataDir), store.DBFileName)
	}
	return store.GetMapMovementPoints(targetDB, mapName, demoSHA256)
}
