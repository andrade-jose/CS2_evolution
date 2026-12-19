# CS2 Evolution Coach

Aplicativo desktop Windows (`.exe`) oficial da **v2**, construído com **Go + Wails + React/TypeScript/Vite/Tailwind CSS**, 100% offline e focado em análise acionável de treinador pessoal de Counter-Strike 2.

> **Versão anterior (v1 em Python):** o código da v1 (CLI, parser `demoparser2`, persistência SQLite, web stdlib e coach NiceGUI) está congelado e preservado no histórico do Git sob a tag [`v1.0.0-python`](https://github.com/andrade-jose/CS2_evolution/tree/v1.0.0-python). Para consultá-la:
> ```powershell
> git checkout v1.0.0-python
> ```

## Arquitetura (raiz do repositório)
- **Backend Go:**
  - `main.go` e `app.go`: inicialização Wails e bindings expostos ao frontend.
  - `internal/store/sqlite.go`: leitura SQLite (`modernc.org/sqlite`, puro Go) compatível com `.cs2_agent/history.db`.
  - `internal/parser/demo.go`: módulo de inspeção e ingestão de demos `.dem` (pronto para acoplar `demoinfocs-golang/v4`).
- **Frontend (`frontend/`):**
  - React + TypeScript + Vite + Tailwind CSS com HUD tático 100% offline (SVGs autorais, zero CDN, zero assets externos).
  - Tipagem espelhada em `frontend/src/types/coach.ts`.
- **Compatibilidade de contratos:** lê diretamente `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`) e `DiagnoseBundle` (`1.0.0`) já gravados em `history.db`.

## Resolução do banco SQLite (`history.db`)
Ao iniciar com caminho padrão vazio, o app tenta na ordem:
1. Variável de ambiente `CS2_AGENT_DB` (se definida).
2. `.cs2_agent/history.db` (raiz do projeto — padrão principal).
3. `../.cs2_agent/history.db` (fallback quando executado de subdiretório).

Se nenhum existir, a interface exibe os caminhos tentados com botão para tentar novamente e instrução para ingestão.

## Pré-requisitos (Windows)
1. **Go 1.22+:** https://go.dev/dl/
2. **Node.js 20+ / npm**
3. **Microsoft Edge WebView2 Runtime** (já presente no Windows 11)
4. **Wails CLI v2:**
   ```powershell
   go install github.com/wailsapp/wails/v2/cmd/wails@latest
   ```

## Testes e Desenvolvimento
```powershell
# Frontend (funciona apenas com Node.js)
npm --prefix frontend install
npm --prefix frontend run build

# Backend Go (requer Go instalado)
go mod tidy
go test ./...

# Desenvolvimento desktop com hot reload (requer Go + Wails)
wails dev
```

## Build do executável Windows (`.exe`)
```powershell
wails build -platform windows/amd64
```
O executável será gerado em `build/bin/CS2Evolution.exe`.

## Documentação complementar
Veja os documentos de arquitetura e decisões em [`docs/`](docs/).
