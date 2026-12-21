<div align="center">

# CS2 Evolution Coach

**Aplicativo desktop *offline-first* para análise de demos, perfil tático e quadro tático 2D no Counter-Strike 2.**

<p>
  <img src="https://img.shields.io/badge/Go-1.26-00ADD8?style=flat-square&logo=go&logoColor=white" alt="Go" />
  <img src="https://img.shields.io/badge/Wails-v2-DF0000?style=flat-square" alt="Wails v2" />
  <img src="https://img.shields.io/badge/React_%2F_TypeScript-Vite-61DAFB?style=flat-square&logo=react&logoColor=111" alt="React / TypeScript" />
  <img src="https://img.shields.io/badge/SQLite-WAL-003B57?style=flat-square&logo=sqlite&logoColor=white" alt="SQLite (WAL)" />
  <img src="https://img.shields.io/badge/demoinfocs--golang-v5.3.0-c8a97e?style=flat-square" alt="demoinfocs-golang/v5.3.0" />
  <img src="https://img.shields.io/badge/Offline--First-100%25_Local-2ea043?style=flat-square" alt="Offline-First" />
</p>

</div>

---

## Funcionalidades

| Módulo | O que entrega na prática |
| :--- | :--- |
| **Combate & Mira** | Mapa corporal `HitGroup` com silhueta SVG (`head`, `chest`, `stomach`, `arms`, `legs` — apenas armas de fogo), alerta de mira baixa e **Fases do Round** (`Início` `1:55–1:35`, `Meio` `1:35–0:50`, `Fim` `0:50–0:00`). |
| **Economia & Granadas** | Disciplina de compra e Kit CT unificados, **Flash & Utilitárias** (`enemiesFlashed`, `teamFlashed`, `flashAssists`) e utilitárias sobrando na morte. |
| **Perfil em 2 Dimensões** | Afinidade automática (`AWPer / Rifler / Suporte`, soma 100%) recalculada por lado (`Geral \| CT \| TR`) + toggle manual opcional de **`IGL / Capitão`** persistido no SQLite, integrado às trilhas do **Plano de Treino**. |
| **Playbook de Táticas** | CRUD 100% offline no SQLite com *seed* inicial nos 5 mapas ativos (`de_mirage`, `de_inferno`, `de_dust2`, `de_nuke`, `de_ancient`), filtrado por mapa, lado (`CT / TR`) e categoria. |
| **Quadro Tático 2D** | Radares locais em `frontend/public/radars/` com fallback SVG automático, tokens `1–5` arrastáveis com função editável, utilitárias (`Smoke`, `Flash`, `Molotov`), *keyframes* salvos em `board_json` e animação `Play/Pause`. |
| **Gestão de Demos** | Importação nativa individual ou em lote de pastas (`.dem`, `.bz2`, `.gz`, `.zip`) com isolamento de falhas por arquivo e `ClearMatchHistory` (confirmação em 2 cliques) preservando preferências e táticas. |

---

## Arquitetura

```mermaid
flowchart LR
    Demos["Demos Locais (.dem, .bz2, .gz, .zip)"] --> Parser["demoinfocs-golang/v5 (internal/parser/)"]
    Parser --> Cache["Cache JSON (parsed/<sha256>.json)"]
    Parser --> DB["SQLite WAL (%APPDATA%\\CS2Evolution\\history.db)"]
    Cache --> Backend["Backend Go / Wails (app.go, internal/store/)"]
    DB --> Backend
    Backend --> UI["Frontend React / TypeScript (paleta carvão/bronze)"]
```

- **Zero dependência externa em runtime:** o app cria automaticamente `%APPDATA%\CS2Evolution\` no Windows (`os.UserConfigDir()`), com deduplicação por `demo_sha256`, `PRAGMA busy_timeout = 5000`, `journal_mode = WAL` e botão **Abrir pasta de dados** na interface.
- **Compatibilidade segura:** JSONs antigos sem os campos mais recentes (`body_hitgroups`, `flash_impact`, `round_phases` ou `board_json`) continuam abrindo sem erro com fallback seguro.

> [!TIP]
> Coloque ou substitua os PNGs dos radares em `frontend/public/radars/<map>.png` (ex.: `de_mirage.png`, `de_inferno.png`, `de_dust2.png`, `de_nuke.png`, `de_ancient.png`). O **Quadro Tático** usa `object-contain` preservando a proporção exata da imagem e aplica **fallback SVG esquemático automaticamente** caso algum arquivo não exista.

---

## Screenshots

<!-- Substitua os caminhos abaixo pelos seus prints reais (ex.: docs/assets/quadro-tatico.png e docs/assets/combate-mira.png) -->

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Quadro Tático 2D</strong><br />
      <em>Adicione seu print em <code>docs/assets/quadro-tatico.png</code></em>
    </td>
    <td align="center" width="50%">
      <strong>Combate &amp; Mira</strong><br />
      <em>Adicione seu print em <code>docs/assets/combate-mira.png</code></em>
    </td>
  </tr>
</table>

---

## Como rodar localmente (Windows / PowerShell)

Pré-requisitos: **Go 1.26+**, **Node.js 20+**, **WebView2 Runtime** (padrão no Windows 11) e **Wails CLI v2** (`go install github.com/wailsapp/wails/v2/cmd/wails@latest`).

```powershell
# Instalar dependências do frontend
npm --prefix frontend install

# Rodar o aplicativo desktop com hot reload (regenera frontend/wailsjs/)
wails dev
```

<details>
<summary><strong>Testes e Build (.exe)</strong></summary>

```powershell
# Executar todos os testes Go (parser, SQLite, concorrência, perfil e táticas)
go test -v ./...

# Validar TypeScript e gerar bundle do frontend
npm --prefix frontend run build

# Gerar executável Windows nativo em build/bin/CS2Evolution.exe
wails build -platform windows/amd64
```

</details>

<details>
<summary><strong>Estrutura resumida do projeto</strong></summary>

```text
CS2_evolution/
├── app.go                              # Bindings Wails expostos ao frontend
├── internal/
│   ├── parser/                         # Descompactação (.dem/.bz2/.gz/.zip) e parser demoinfocs-golang/v5
│   └── store/                          # SQLite WAL, ingestão em lote, perfil 2D, playbook e board_json
├── frontend/
│   ├── public/radars/                  # PNGs locais dos radares dos mapas
│   └── src/components/                 # TacticalBoard, TacticsView, HitGroupBodyCard, RoundPhasesCard, RoleProfileCard, Sidebar
└── docs/
    └── log-decisoes.md                 # Histórico completo de decisões arquiteturais (DEC-001+)
```

</details>

---

## Documentação e Histórico

- Decisões técnicas e evolução da arquitetura: [`docs/log-decisoes.md`](docs/log-decisoes.md) e [`docs/02-arquitetura-e-contrato.md`](docs/02-arquitetura-e-contrato.md).
- A versão inicial em Python permanece congelada no histórico do Git sob a tag `v1.0.0-python`.
- **Onde encontrar suas demos:**
  - **CS2 / Steam:** `...\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\` (`.dem` / `.dem.bz2`).
  - **FACEIT / Leetify:** pasta `Downloads` (`.dem.gz` / `.zip` — importe direto sem descompactar).
