<div align="center">

# CS2 Evolution Coach

**Aplicativo desktop *offline-first* para análise de demos, perfil tático, pontos de morte e quadro tático 2D no Counter-Strike 2.**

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
| **Combate & Mira** | Organizado em 3 sub-abas (**Visão & Mira**, **Armas & Dano**, **Posicionamento de Mira**) com `ScopeBadge` global. Inclui **Pontos Positivos** (`positiveSignals` com trava de amostra mínima), padrões recorrentes diversificados por categoria (`ruleId`/`category`), **Fases do Round** (`Início`, `Meio`, `Fim`), relatório por classe + arma específica (`by_weapon`), **Melhor Arma por Mapa** (no modo *Todos os mapas*) e silhueta corporal `HitGroup` em SVG (`head`, `chest`, `stomach`, `arms`, `legs` — apenas armas de fogo). |
| **Economia & Granadas** | Disciplina de compra e Kit CT unificados (`economyUtility`): taxa de morte com utilitária sobrando (`utilLostDeathRate`), *flash assists* por round (`flashAssistsPerRound`), posse de `defuse kit` no CT (`ctKitRate` / `zeroTeamKitRounds`), desempenho por faixa econômica (`buy_tiers`: `Eco`, `Forçado`, `Compra Cheia` com flag `lowSample`) e bloco **Flash & Utilitárias**. |
| **Pontos de Morte** | Análise espacial real (`MovementHeatmapView.tsx`) projetada via `WorldToRadar` (`1024×1024`) sobre os PNGs locais. Filtro estrito **Só minhas** por `steamId` (ativo por padrão quando disponível, sinalizando demos legadas sem `steamId`), clusters com recorte `CT`/`TR` e suporte aos andares `Lower`/`Upper` no `de_nuke`, alternando entre **Pontos** e **Calor**. |
| **Perfil em 2 Dimensões & Plano de Treino** | Afinidade automática (`AWPer / Rifler / Suporte`, soma 100%) por lado (`Geral \| CT \| TR`) + toggle manual de **`IGL / Capitão`** persistido no SQLite. Na aba **Plano de Treino**, combina **Plano Geral** (fundamentos de qualquer função), trilhas por perfil e vídeos curados do YouTube. |
| **Playbook de Táticas & Quadro Tático 2D** | CRUD 100% offline no SQLite com *seed* inicial nos 5 mapas ativos (`de_mirage`, `de_inferno`, `de_dust2`, `de_nuke`, `de_ancient`). O **Quadro Tático** (`TacticalBoard.tsx`) opera separado de **Pontos de Morte**, com tokens `1–5` arrastáveis, utilitárias (`Smoke`, `Flash`, `Molotov`), *keyframes* salvos em `board_json` e reprodução `Play/Pause`. |
| **Gestão de Demos** | Importação nativa individual ou em lote de pastas (`.dem`, `.bz2`, `.gz`, `.zip`) com isolamento de falhas por arquivo, comparação lado a lado e `ClearMatchHistory` (confirmação em 2 cliques) preservando preferências e táticas. |

---

## Arquitetura (pós-Onda 2)

```mermaid
flowchart LR
    Demos["Demos Locais (.dem, .bz2, .gz, .zip)"] --> Parser["demoinfocs-golang/v5 (internal/parser/)"]
    Parser --> Cache["Cache JSON (parsed/<sha256>.json)"]
    Parser --> DB["SQLite WAL (%APPDATA%\\CS2Evolution\\history.db)"]
    Cache --> Store["internal/store/ (pool *sql.DB + módulos)"]
    DB --> Store
    Store --> App["app.go / main.go (bindings Wails + OnShutdown)"]
    App --> UI["frontend/src/App.tsx + components/views/"]
```

- **Pool `*sql.DB` persistente:** `internal/store/db.go` mantém um handle reutilizável por caminho absoluto (`getSharedDB` / `CloseDB` / `CloseAllDBs`), executando `PRAGMA busy_timeout = 5000`, `journal_mode = WAL`, índices secundários, migrações e *seed* apenas uma vez. Todos os handles são fechados no `OnShutdown` do Wails.
- **Zero dependência externa em runtime:** o app cria automaticamente `%APPDATA%\CS2Evolution\` no Windows (`os.UserConfigDir()`), com deduplicação por `demo_sha256` e botão **Abrir pasta de dados** na interface.
- **Retrocompatibilidade sem migração de colunas:** JSONs antigos sem `body_hitgroups`, `flash_impact`, `round_phases`, `weapon_stats`/`by_weapon`, `buy_tiers`, `trade_summary` ou `steamid64` posicional abrem sem erro com fallback seguro e slices sempre inicializadas (`[]`).

> [!TIP]
> Coloque ou substitua os PNGs dos radares em `frontend/public/radars/<map>.png` (`de_mirage.png`, `de_inferno.png`, `de_dust2.png`, `de_nuke.png`, `de_ancient.png`). O **Quadro Tático** e **Pontos de Morte** usam `object-contain` preservando a proporção da imagem e aplicam fallback SVG esquemático automaticamente se algum arquivo não existir.

---

## Screenshots

<table>
  <tr>
    <td align="center" width="50%">
      <strong>Quadro Tático 2D</strong><br /><br />
      <img src="./docs/assets/quadro-tatico.png" alt="Quadro Tático 2D do CS2 Evolution Coach" width="100%" />
    </td>
    <td align="center" width="50%">
      <strong>Combate &amp; Mira</strong><br /><br />
      <img src="./docs/assets/combate-mira.png" alt="Painel Combate & Mira do CS2 Evolution Coach" width="100%" />
    </td>
  </tr>
</table>

---

## Como instalar e testar (Windows)

1. **Baixe o executável:** acesse a aba [Releases](https://github.com/andrade-jose/CS2_evolution/releases) no GitHub e baixe o arquivo `CS2Evolution.exe` mais recente. Ele é portátil e não exige instalador.
2. **Aviso do Windows SmartScreen:** por ainda não possuir certificado digital pago de assinatura de código, o Windows pode exibir o alerta *"O Windows protegeu o computador"*. Para abrir o app, clique em **Mais informações** → **Executar assim mesmo**.
3. **Importe suas demos de CS2:** o app aceita arquivos **`.dem`**, **`.bz2`** (`.dem.bz2`), **`.gz`** e **`.zip`**, podendo ser importados individualmente ou em lote selecionando uma pasta. Os dados processados ficam salvos localmente em `%APPDATA%\CS2Evolution\`.

---

## Como rodar localmente (Windows / PowerShell)

Pré-requisitos: **Go 1.26+**, **Node.js 20+**, **WebView2 Runtime** (padrão no Windows 11) e **Wails CLI v2** (`go install github.com/wailsapp/wails/v2/cmd/wails@latest`).

```powershell
# Instalar dependências do frontend
npm --prefix frontend install

# Rodar o aplicativo desktop com hot reload (regenera frontend/wailsjs/)
wails dev

# Gerar executável Windows nativo em build/bin/CS2Evolution.exe
wails build -platform windows/amd64
```

---

## Testes e Benchmarks

```powershell
# Executar todos os testes Go (parser, SQLite, pool, sinais, economia, perfil e táticas)
go test -v ./...

# Verificação estática Go
go vet ./...

# Benchmark da visão geral do coach (15 demos × 5 jogadores = 75 linhas)
go test -run=^$ -bench=BenchmarkGetCoachOverview -benchmem ./internal/store

# Validar TypeScript e gerar bundle de produção do frontend
npm --prefix frontend run build
```

Evolução real medida no `BenchmarkGetCoachOverview` (Intel Core i3-10100, Windows):

| Etapa | Tempo / op | Memória / op | Alocações / op |
| :--- | ---: | ---: | ---: |
| Linha de base (pré-Onda 1) | 8,26 ms (`8.263.510 ns`) | 1,90 MB (`1.895.954 B`) | 4.436 |
| Após Onda 1 (índices + queries leves + cache) | 6,65 ms (`6.652.026 ns`) | 0,59 MB (`590.288 B`) | 2.887 |
| **Após Onda 2 (pool `*sql.DB` + fatiamento)** | **2,22 ms (`2.220.931 ns`)** | **0,58 MB (`583.976 B`)** | **2.657** |

Resultado acumulado: **3,7× mais rápido (−73,1%)**, **−69,2% de memória alocada** e **−40,1% de alocações** por chamada.

---

## Estrutura do projeto

```text
CS2_evolution/
├── main.go                                 # Bootstrap Wails (OnStartup / OnShutdown)
├── app.go                                  # Bindings Wails e helper único resolveDBPath()
├── internal/
│   ├── parser/
│   │   ├── extract.go                      # Descompactação (.dem/.bz2/.gz/.zip) em dir temporário
│   │   ├── demo.go                         # Varredura de pastas e formatação auxiliar
│   │   └── native.go                       # Parser demoinfocs-golang/v5, armas, hitgroups, fases e buy_tiers
│   └── store/
│       ├── types.go                        # DTOs públicos, structs JSON internos e helpers puros
│       ├── db.go                           # Pool *sql.DB (getSharedDB/CloseAllDBs), schema, índices e settings
│       ├── overview.go                     # GetCoachOverview
│       ├── match_detail.go                 # GetMatchDetail (busca direta por SHA + SteamID)
│       ├── role_profile.go                 # ComputeRoleAffinity (AWPer/Rifler/Suporte) e vídeos curados
│       ├── weapons_report.go               # HitGroup, Flash, Fases, WeaponStats (by_weapon) e BestByMap
│       ├── metrics_signals.go              # PositiveSignals, EconomyUtilitySummary e diversificação
│       ├── map_overviews.go                # WorldToRadar (1024×1024) + cache por mtime/size
│       ├── ingest.go                       # Bundle nativo, JSON em parsed/ e importação em lote
│       └── tactics.go                      # Playbook offline, seed idempotente, CRUD e board_json
├── frontend/
│   ├── public/radars/                      # PNGs locais dos 5 mapas ativos
│   └── src/
│       ├── App.tsx                         # Shell/orquestrador enxuto (727 linhas)
│       ├── lib/bridge.ts                   # Adaptador tipado para bindings Wails
│       ├── types/coach.ts                  # Contratos TypeScript espelhados do Go
│       └── components/
│           ├── views/
│           │   ├── OverviewSection.tsx     # Aba Início do Coach
│           │   ├── CombatSection.tsx       # Aba Combate & Mira (3 sub-abas)
│           │   ├── EconomySection.tsx      # Aba Economia & Granadas
│           │   ├── TrainingSection.tsx     # Aba Plano de Treino (Geral + Trilhas por Perfil)
│           │   ├── MatchesSection.tsx      # Aba Partidas & comparação lado a lado
│           │   ├── MatchDetailView.tsx     # Detalhe isolado de 1 partida
│           │   └── shared.tsx              # ScopeBadge, WhereToFindDemos e helpers de UI
│           ├── TacticalBoard.tsx           # Quadro Tático 2D (planejamento manual)
│           ├── TacticsView.tsx             # Playbook CRUD + alternância para Quadro Tático
│           ├── MovementHeatmapView.tsx     # Pontos de Morte (dados reais das demos)
│           ├── WeaponUsageCard.tsx         # Classes + detalhamento by_weapon + Melhor Arma por Mapa
│           ├── PositiveSignalsCard.tsx     # Pontos Positivos com trava de amostra mínima
│           ├── EconomyUtilityCard.tsx      # Sobras na morte, flash assists/rd, Kit CT e BuyTiers
│           ├── HitGroupBodyCard.tsx        # Silhueta SVG de dano por região corporal
│           ├── RoundPhasesCard.tsx         # Saldo por fase do round (Início/Meio/Fim)
│           ├── RoleProfileCard.tsx         # Perfil 2D (afinidade + toggle IGL/Capitão)
│           ├── CoachCards.tsx              # Cards base e TechnicalAuditDrawer
│           ├── Sidebar.tsx                 # Navegação lateral e filtros globais
│           ├── ErrorBoundary.tsx           # Isolamento de falhas de renderização
│           └── TacticalIcons.tsx           # Ícones SVG autorais offline
└── docs/
    ├── 02-arquitetura-e-contrato.md        # Arquitetura, índices SQLite e contratos JSON
    └── log-decisoes.md                     # Histórico completo de decisões (DEC-001+)
```

---

## Documentação e Dicas

- Decisões técnicas e evolução da arquitetura: [`docs/log-decisoes.md`](docs/log-decisoes.md) e [`docs/02-arquitetura-e-contrato.md`](docs/02-arquitetura-e-contrato.md).
- **Onde encontrar suas demos:**
  - **CS2 / Steam:** `...\Steam\steamapps\common\Counter-Strike Global Offensive\game\csgo\replays\` (`.dem` / `.dem.bz2`).
  - **FACEIT / Leetify:** pasta `Downloads` (`.dem.gz` / `.zip` — importe direto sem descompactar).
