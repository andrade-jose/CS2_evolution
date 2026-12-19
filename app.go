package main

import (
	"context"
	"strings"

	"cs2evolution/internal/parser"
	"cs2evolution/internal/store"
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

// GetCoachOverview entrega o painel completo de treinador para o jogador/mapa escolhido.
func (a *App) GetCoachOverview(selectedSteamID string, mapName string) (store.CoachOverview, error) {
	return store.GetCoachOverview(a.dbPath, selectedSteamID, mapName)
}

// GetMatchDetail entrega o detalhe traduzido da partida + auditoria técnica isolada.
func (a *App) GetMatchDetail(demoSHA256 string, focusSteamID string, rulesetVersion string) (store.CoachMatchDetail, error) {
	return store.GetMatchDetail(a.dbPath, demoSHA256, focusSteamID, rulesetVersion)
}

// InspectDemoPath valida e calcula SHA-256 de uma demo .dem (ponto de entrada para demoinfocs-golang).
func (a *App) InspectDemoPath(path string) (parser.DemoInspection, error) {
	return parser.InspectDemoFile(path)
}
