# CS2 Evolution Coach

Aplicativo desktop Windows (`.exe`) 100% nativo em **Go + Wails + React/TypeScript/Vite/Tailwind CSS**, offline-first e focado em análise acionável de treinador pessoal de Counter-Strike 2.

## Arquitetura (raiz do repositório)
- **Ingestão nativa em Go (`internal/parser/`):**
  - `extract.go`: descompactação automática de `.dem`, `.dem.bz2` (Valve), `.dem.gz` (FACEIT) e `.zip` em pasta temporária.
  - `native.go`: parsing nativo com `github.com/markus-wa/demoinfocs-golang/v5`, extraindo mapa, placar, rounds, jogadores/SteamID, lado (CT/TR), K/D/A, dano, headshots, aberturas, compras básicas, Kit CT, utilitárias na morte, plants e mortes sem troca.
- **Armazenamento oficial (`internal/store/`):**
  - Usa exclusivamente `os.UserConfigDir()` → no Windows: **`%APPDATA%\CS2Evolution\`**.
  - Estrutura criada automaticamente na inicialização:
    - `parsed/<sha256>.json`: dados estruturados completos de cada demo importada.
    - `history.db`: índice SQLite (`modernc.org/sqlite`, puro Go) com deduplicação por `demo_sha256`.
  - A interface inclui botão **Abrir pasta de dados** direto no Explorador do Windows.
- **Frontend (`frontend/`):**
  - React + TypeScript + Vite + Tailwind CSS em tema carvão/grafite quente com acentos pontuais CT (azul-aço) e TR (âmbar/ouro), 100% offline.

## Onde encontrar suas demos
- **CS2 / Steam:** `Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\` (`.dem` / `.dem.bz2`).
- **FACEIT / Leetify:** arquivo compactado (`.dem.gz` ou `.zip`) na pasta `Downloads` após baixar pelo navegador oficial — basta clicar em **Importar para o histórico** sem descompactar.

## Pré-requisitos (Windows)
1. **Go 1.22+:** https://go.dev/dl/
2. **Node.js 20+ / npm**
3. **Microsoft Edge WebView2 Runtime** (já presente no Windows 11)
4. **Wails CLI v2:**
   ```powershell
   go install github.com/wailsapp/wails/v2/cmd/wails@latest
   ```

## Desenvolvimento e Testes
```powershell
# Baixar dependências Go (incluindo demoinfocs-golang/v5)
go mod tidy

# Testes Go
go test ./...

# Frontend
npm --prefix frontend install
npm --prefix frontend run build

# Desenvolvimento desktop com hot reload (regenera frontend/wailsjs/)
wails dev
```

## Build do executável Windows (`.exe`)
```powershell
wails build -platform windows/amd64
```
O executável será gerado em `build/bin/CS2Evolution.exe`.

## Documentação complementar
Veja os documentos de arquitetura e decisões em [`docs/`](docs/).
