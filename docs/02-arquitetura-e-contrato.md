# Arquitetura e Contrato de Dados — Sprints 1 a 5 (Camadas L0–L6, Sinais Diretos e Enriquecimento Steam)

> **Status:** Sprints 1–5, Resumo Multi-Partida e Sinais Diretos da `.dem` implementados (`MatchPayload` `1.0.0`, `DiagnosticReport` `1.0.0`, catálogo `v0.2.0`, `RecommendationReport` `1.0.0`, `MultiMatchSummary` `1.0.0`, `ContextualInsightsReport` `1.0.0`, `DemoSignalsReport` `1.0.0`, `CombatSignalsReport` `1.0.0`, `EconomySignalsReport` `1.0.0`, `SteamPlayerContext` `1.0.0`). A Sprint 6 (persistência local em SQLite, `DEC-027`) está **implementada** (`storage.py`, `cs2-agent db ingest|list|summary`); a Sprint 7 (interface web local, `DEC-028`) está **implementada** (`web.py`, `cs2-agent web`).

## Visão Geral (Local-First)
O pipeline separa a leitura pesada do arquivo `.dem` (na máquina do usuário) das etapas posteriores de interpretação:
- **L0 — Ingestão (`src/cs2_agent/parser.py`):** lê o `.dem` localmente via `demoparser2` (`0.42.2`), calcula `demo_sha256`, captura versão do parser, `game_build` e `source` (`valve | faceit | other`), executa checagens de integridade (arquivo ausente/vazio/truncado ou sem rounds válidos) e extrai apenas os eventos e ticks mínimos necessários.
- **L1 — Normalização (`src/cs2_agent/normalizer.py`):** função pura e determinística desacoplada do parser (`RawDemoData -> MatchPayload`). Aplica ordenação estável intra-tick, descarte de pré-partida, resolução de identidade/lados, cálculos físicos em ticks e validação estrita.
- **Armas e Velocidades (`src/cs2_agent/weapons.py`):** normaliza identificadores de armas, filtra não-armas de fogo em `shots` e fornece velocidades máximas considerando estado `scoped` (`awp`: `200/100`, `ssg08`: `230/230`, `aug`: `220/150`, `sg553`: `210/150`, `scar20`/`g3sg1`: `215/120`).
- **Contrato Estrito (`src/cs2_agent/schema.py`):** modelos Pydantic v2 com `extra="forbid"` (`additionalProperties: false` no JSON Schema exportado) e validação de invariantes globais.
- **Reconciliação e CLI (`src/cs2_agent/reconcile.py`, `src/cs2_agent/cli.py`):** relatório de K/D/A, FA, HS% e placar por round para conferência manual contra o jogo, além dos subcomandos `parse`, `reconcile`, `validate`, `diagnose`, `recommend`, `summary` e `schema` (sem banco de dados ou interface web).

## Contratos JSON Estritos (`extra="forbid"`)
Todos os contratos públicos utilizam `StrictModel` (`ConfigDict(extra="forbid")`, gerando `additionalProperties: false` nos JSON Schemas). A evolução das camadas complementares **não** altera os contratos `MatchPayload` (`1.0.0`) nem `DiagnosticReport` (`1.0.0`):

| Contrato | Módulo | Campo de Versão / Valor | Papel no Pipeline | Status |
| :--- | :--- | :--- | :--- | :--- |
| `MatchPayload` | `schema.py` | `schema_version: "1.0.0"` | Observações normalizadas L0/L1 extraídas da `.dem` | Implementado (imutável) |
| `DiagnosticReport` | `diagnostic_schema.py` | `diagnostic_schema_version: "1.0.0"` | Saída L2–L6 com agregações, achados, prioridades e auditoria | Implementado (imutável) |
| `CuratedCatalog` | `catalog.py` | `catalog_schema_version: "1.0.0"` (`catalog_version: "0.2.0"`) | Catálogo local versionado (27 entradas: 16 vídeos + 11 rotinas/guias) | Implementado |
| `RecommendationReport` | `recommendations.py` | `recommendation_schema_version: "1.0.0"` | Recomendações curadas vinculadas às prioridades L6 | Implementado |
| `DiagnoseBundle` | `recommendations.py` | `bundle_schema_version: "1.0.0"` | Pacote opcional combinando `DiagnosticReport`, recomendações, contexto e sinais | Implementado |
| `MultiMatchSummary` | `summary.py` | `summary_schema_version: "1.0.0"` | Consolidação determinística multi-partida com deduplicação e sinais auxiliares opcionais | Implementado |
| `ContextualInsightsReport` | `insights.py` | `insights_schema_version: "1.0.0"` | Leitura contextual (lado, economia/pós-pistol, zonas) | Implementado |
| `DemoSignalsReport` | `demo_signals.py` | `demo_signals_schema_version: "1.0.0"` | Utilitárias perdidas na morte e mortes durante recarga | Implementado |
| `CombatSignalsReport` | `combat_signals.py` | `combat_signals_schema_version: "1.0.0"` | ADR efetivo, distribuição por `hitgroup` e faixas de distância | Implementado |
| `EconomySignalsReport` | `economy_signals.py` | `economy_signals_schema_version: "1.0.0"` | Economia individual, *loss bonus* e gestão de kit de defuse (CT) | Implementado |
| `SteamPlayerContext` | `steam.py` | `steam_schema_version: "1.0.0"` | Enriquecimento opcional de perfil, horas no CS2 e status de banimentos | Implementado |

## Regras de Normalização da Camada L1
- **Descarte de pré-partida (warmup e knife round):** eventos com `is_warmup_period` verdadeiro são ignorados; o início real da partida é ancorado no último marcador `round_announce_match_start` / `begin_new_match` anterior aos rounds válidos (ou no último reset `total_rounds_played == 0` quando ausente).
- **Ordenação estável intra-tick (`sort_tick_events`):** eventos no mesmo tick são ordenados por prioridade canônica (`round_start < round_freeze_end < weapon_fire < player_blind < player_hurt < player_death < bomb_planted < utility_detonate < round_end < round_officially_ended < player_disconnect`), garantindo `player_hurt` estritamente antes de `player_death` e preservando a ordem relativa de empate.
- **Identidade, bots, troca de lado e desconexão:** jogadores são identificados por SteamID64 normalizado; bots recebem ID determinístico `bot:<nome>` e `bot=true`; `focus_side` é lido em `freeze_end` (suportando troca de lado e qualquer formato de overtime, com fallback MR12/OT MR3); `focus_disconnected` sinaliza ausência em `freeze_end` ou evento `player_disconnect` durante o round.
- **Abates e placar:** `kills` considera o intervalo `[freeze_end, next_round.start)` para incluir abates pós-`round_end` que contam no K/D oficial do placar, separando assistência de dano (`ast`) e assistência de flash (`flash_ast`).
- **Sub-tick e `enemy_in_fov`:** `shots` e `engagements` são emitidos apenas para o `focus_steamid`. A velocidade mínima `spd_min` usa `min(v(t-1), v(t))` na janela `[t-1, t]`. A flag `enemy_in_fov` usa aproximação geométrica angular (`pitch`/`yaw` e posição 3D com cone de `90°` unscoped e `40°` scoped), documentada como aproximação sem oclusão de mapa na etapa L1.

## Contrato JSON (`schema_version: "1.0.0"`)
Blocos raiz do `MatchPayload`:
- `schema_version`: `"1.0.0"`
- `meta`: `demo_sha256`, `parser` (`name`, `version`), `game_build`, `source`, `map`, `tickrate`, `focus_steamid`, `rounds_total`
- `players`: `[{sid, name, start_side, bot}]`
- `rounds`: `[{n, start, freeze_end, end, winner, reason, eq: {CT, T}, bomb: {plant_tick, site}, focus_side, focus_disconnected}]`
- `kills`: `[{t, r, att, vic, ast, flash_ast, wpn, hs, pen, smoke, att_blind, alive: {CT, T}, att_pos, vic_pos, att_zone, vic_zone}]`
- `engagements`: `[{r, opp, first_visible_t, first_dmg_t, first_dmg_by, outcome, zone}]`
- `shots`: `[{t, r, wpn, spd_min, spd_max_wpn, duck, air, scoped, enemy_in_fov, hit}]`
- `utility`: `[{t, r, by, type, det_t, det_pos, enemies_blind_s, team_blind_s, dmg}]`

### Invariantes Validadas pelo Contrato
1. `meta.rounds_total == len(rounds)` com `n` sequencial `1..N` e `rounds[i].start >= rounds[i-1].end`.
2. Unicidade de `sid` em `players` e presença obrigatória de `meta.focus_steamid` quando `players` não está vazio.
3. Ticks monotônicos (não-decrescentes) em `kills`, `shots`, `utility` e `engagements`, sempre referenciando rounds válidos.
4. No máximo 10 mortes por round em `kills`.
5. Contagem `alive` coerente por round (`CT <= 5`, `T <= 5`, `CT + T >= 1`, e total estritamente decrescente entre mortes consecutivas do mesmo round).

## Uso via Linha de Comando
```bash
# Descoberta e seleção de jogadores (SteamID64, nick, K/D/A e rounds)
cs2-agent players samples/partida.dem
cs2-agent players out.json --json

# Sprint 1: extração local (L0/L1), validação e reconciliação
cs2-agent parse samples/partida.dem --focus-steamid 76561198000000001 -o out.json --reconcile
cs2-agent parse samples/partida.dem --player mono_kawai -o out.json
cs2-agent reconcile out.json
cs2-agent validate out.json

# Sprint 2 e 3: diagnóstico conservador (L2–L6) e recomendações curadas
cs2-agent diagnose out.json -o diag.json
cs2-agent diagnose out.json --with-recommendations -o bundle.json
cs2-agent diagnose samples/partida.dem --player mono_kawai
cs2-agent diagnose samples/partida.dem --select-player
cs2-agent recommend diag.json -o recommendations.json

# Sinais diretos da .dem (utilitárias na morte, recarga, ADR, hitgroup, distância, economia e kit)
cs2-agent signals samples/partida.dem --player mono_kawai -o signals.json
cs2-agent combat samples/partida.dem --player mono_kawai -o combat.json
cs2-agent economy samples/partida.dem --player mono_kawai -o economy.json
cs2-agent diagnose out.json --demo samples/partida.dem

# Resumo multi-partida com deduplicação por (demo_sha256, focus_steamid)
cs2-agent summary samples/ --focus-steamid 76561198000000001 -o summary.json

# Exportação de JSON Schemas estritos (additionalProperties: false)
cs2-agent schema --target match -o match_schema.json
cs2-agent schema --target diagnostic -o diagnostic_schema.json
cs2-agent schema --target catalog -o catalog_schema.json
cs2-agent schema --target recommendation -o recommendation_schema.json
cs2-agent schema --target bundle -o bundle_schema.json
cs2-agent schema --target summary -o summary_schema.json
cs2-agent schema --target insights -o insights_schema.json
cs2-agent schema --target signals -o signals_schema.json
cs2-agent schema --target combat -o combat_schema.json
cs2-agent schema --target economy -o economy_schema.json

# Sprint 5: enriquecimento opcional via Steam Web API (offline-first)
cs2-agent diagnose out.json --steam-api-key <KEY>   # ou env STEAM_API_KEY
cs2-agent steam 76561198000000001
cs2-agent schema --target steam -o steam_schema.json
```

### Formatação Textual no Terminal (`engine.py`, `recommendations.py`, `summary.py`)
- **`diagnose`:** cabeçalho exibe `Placar foco: <V>V-<D>D` e `Rounds válidos`; `=== Resumo por Lado (Time do Jogador Foco) ===` usa coluna unificada `Vál/Tot` com `Vit`, `Der`, `WR%` e linha `Total` (mesma padronização de totais e `WR%` em `=== Resumo por Economia ===`); severidades em português (`BAIXA`, `MÉDIA`, `ALTA`) e `=== Auditoria de Regras (L5) ===` em tabela alinhada (`Regra`, `Status`, `Amostra`, `Mín`, `Motivo`).
- **`recommend` vs embutido no `diagnose`:** `format_recommendations(..., include_header=...)` exibe metadados (`Mapa`, `Jogador foco`, `Ruleset`) no comando `recommend` (`include_header=True`) e os omite quando anexado ao final de `diagnose` (`include_header=False`), evitando duplicação visual no terminal.
- **`summary`:** exibe totais acumulados, `=== Gargalos Recorrentes ===`, `=== Frequência e Taxas por Regra ===`, `=== Partidas Consolidadas ===` com `Vál/Tot` e deduplicação automática, além de `=== Consolidação de Sinais Auxiliares ===` quando ao menos uma partida traz blocos auxiliares no `DiagnoseBundle`.

---

## Sprint 2: Motor Determinístico de Diagnóstico (Camadas L2–L6)
As camadas L2–L6 consomem um `MatchPayload` (`1.0.0`) validado como entrada imutável e geram um `DiagnosticReport` (`diagnostic_schema_version: "1.0.0"`) também com validação estrita (`extra="forbid"` / `additionalProperties: false`).

- **L2 — Contexto (`src/cs2_agent/context.py`):** classifica cada round por faixa econômica (`pistol`, `eco`, `force`, `full_buy`, `anti_eco`), marca rounds inválidos (`focus_disconnected`), identifica situações de clutch `1vX`, calcula Win Probability tabular antes/depois de cada abate e marca `round_decided` (`WP <= 0.05`, `WP >= 0.95` ou pós-round).
- **L3 & L4 — Observações e Agregações (`src/cs2_agent/observations.py`):** extrai observações atômicas com flags explícitas de elegibilidade (`MovementShotObs`, `DeathTradeObs`, `OpeningDuelObs`, `FlashObs`, `EcoDisciplineObs`), agrega estatísticas por lado (`CT`, `T`) e por bucket econômico, e calcula intervalo de Wilson (95%) e taxa com encolhimento Beta-Binomial.
- **L5 — Motor de Regras Conservador (`src/cs2_agent/rules.py`):** aplica 4 portões simultâneos (`eligible >= min_samples`, `ci_low > reference_rate`, `shrunk_rate - reference_rate >= min_effect_size`, e `len(evidence) >= 1`) com parâmetros configuráveis via `RulesetConfig`, emitindo `severity` e `confidence` separados.
- **L6 — Ranqueamento e Saída (`src/cs2_agent/engine.py`, `src/cs2_agent/diagnostic_schema.py`):** ordena achados confirmados por `impact_score`, seleciona até 3 focos acionáveis em `priorities`, lista regras em `insufficient_data_rules` e garante auditoria completa em `evaluations`.

### Contrato de Saída `DiagnosticReport` (`1.0.0`)
Blocos raiz:
- `diagnostic_schema_version`: `"1.0.0"`
- `meta`: `demo_sha256`, `map`, `source`, `focus_steamid`, `input_schema_version`, `ruleset_version`
- `aggregations`: `rounds_total`, `rounds_valid`, `rounds_excluded`, `by_side`, `by_economy`, contagens de elegíveis
- `findings`: lista de `DiagnosticFinding` (`rule_id`, `title`, `fundamental`, `severity`, `confidence`, `impact_score`, `mean_wp_swing_lost`, `metric_name`, `metric`, `reference_rate`, `summary`, `evidence` com `round`, `tick`, `context`, `wp_swing`)
- `priorities`: até 3 `TrainingPriority` (`rank` 1..3, `recommended_focus`, `evidence_sample`)
- `insufficient_data_rules`: IDs das regras que não atingiram `min_samples`
- `evaluations`: auditoria de todas as regras avaliadas (`triggered`, `ok`, `insufficient_data`)
- `status_note`: resumo executivo da execução (incluindo aviso explícito quando houver insuficiência de amostra)

---

## Sprint 3: Curadoria de Conteúdos e Recomendações (`catalog.py`, `recommendations.py`)
A camada de recomendações consome um `DiagnosticReport` (`1.0.0`) imutável e o associa deterministicamente a um catálogo local versionado (`src/cs2_agent/data/curated_catalog.json`, atualmente na versão `0.2.0` com 27 entradas: 16 vídeos reais do YouTube e 11 rotinas/guias base), sem alterar os contratos `MatchPayload` (`1.0.0`) ou `DiagnosticReport` (`1.0.0`).

- **Catálogo Estrito (`src/cs2_agent/catalog.py`):** modelos `CuratedCatalog` e `CatalogEntry` (`catalog_schema_version: "1.0.0"`, `extra="forbid"`), validando URLs reais para `kind="video"`, timestamps coerentes (`end_sec > start_sec`) e bloqueio de placeholders.
- **Recomendações e Pacote (`src/cs2_agent/recommendations.py`):**
  - `RecommendationReport` (`recommendation_schema_version: "1.0.0"`, `extra="forbid"`): agrupa itens recomendados por `PriorityRecommendationGroup` (`rank` 1..3), ou retorna `groups=[]` quando `status` for `no_bottlenecks` ou `insufficient_data`.
  - `DiagnoseBundle` (`bundle_schema_version: "1.0.0"`, `extra="forbid"`): combina `diagnostic: DiagnosticReport` e `recommendations: RecommendationReport` para uso opcional via `--with-recommendations`.
- **CLI:** subcomando dedicado `cs2-agent recommend` (aceitando `DiagnosticReport` `.json`, `MatchPayload` `.json` ou `.dem`), extensão de `cs2-agent diagnose` (`--catalog`, `--no-recommendations`, `--with-recommendations`) e `cs2-agent schema --target catalog|recommendation|bundle`.

---

## Resumo Multi-Partida (`summary.py`)
Consolida múltiplos arquivos `DiagnosticReport` (`1.0.0`) ou `DiagnoseBundle` (`1.0.0`) — via lista de arquivos, diretórios ou globs — em um `MultiMatchSummary` (`summary_schema_version: "1.0.0"`, `extra="forbid"`), mantendo `MatchPayload` e `DiagnosticReport` inalterados.

- **Deduplicação com precedência de riqueza e independência de ordem:** ordena canonicamente as partidas por `(demo_sha256, focus_steamid, map, ruleset_version, source)` com desempate pela quantidade/qualidade de camadas auxiliares (`_auxiliary_richness_key`) e serialização canônica; ao deduplicar por `(demo_sha256, focus_steamid)` (desativável via `--no-dedupe`), retém sempre o `DiagnoseBundle` mais completo quando um diretório mistura `*_diag.json` e `*_bundle.json` da mesma partida.
- **Consolidação:** agrega partidas, rounds válidos, win rate, K/D/A acumulado, tendências por regra (`RuleTrendSummary`) e gargalos recorrentes (`RecurrentBottleneck`, padrão `>= 2` partidas disparadas).
- **Consolidação auxiliar opcional (`auxiliary_signals`):** quando ao menos uma partida inclui `insights`, `demo_signals`, `combat_signals`, `economy_signals` ou `steam_context`, agrega métricas com portões conservadores de amostra mínima (ex.: `CT`/`T >= 10` rounds válidos, `eligible_deaths >= 10`, `eligible_reloads >= 8`, `ADR >= 10` rounds, `directed_hits >= 25`, `distance >= 10` acertos na faixa, `non_pistol >= 10` rounds, `ct_kit_eligible >= 8` rounds) e deduplica `steam_profiles` por `steamid` (`ok > partial > private_profile > missing_key > unavailable`). Para entradas sem blocos auxiliares, `auxiliary_signals` permanece `None` (100% retrocompatível).
- **CLI:** `cs2-agent summary <inputs...> [--focus-steamid <sid>] [--min-recurrence <n>] [--no-dedupe] [-o <out.json>] [--json]` e `cs2-agent schema --target summary`.

---

## Sprint 4: Leitura Contextual (`insights.py`)
Camada pura e determinística que cruza o `MatchPayload` (`1.0.0`) com o `DiagnosticReport` (`1.0.0`) para produzir leituras contextuais acionáveis em `ContextualInsightsReport` (`insights_schema_version: "1.0.0"`, `extra="forbid"`), preservando integralmente os contratos `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`).

### Dimensões de Leitura Contextual
1. **Assimetria por lado (`CT` vs `T`):**
   - Compara `rounds_valid`, `win_rate`, `kd_ratio` e saldo de duelos de abertura (`opening_kills - opening_deaths`) entre `CT` e `T`.
   - Só destaca assimetria quando ambos os lados atingem amostra mínima conservadora (padrão `>= 6` rounds válidos por lado) e há diferença relevante de desempenho.
2. **Desempenho por faixa econômica e conversão pós-pistol (rounds 2 e 14):**
   - Consolida desempenho por faixa (`pistol`, `eco`, `force`, `full_buy`, `anti_eco`) cruzando rounds válidos, `win_rate` e `K/D`.
   - Avalia especificamente os rounds pós-pistol (`R2` após `R1` e `R14` após `R13` no formato MR12), separando conversão após vitória no pistol da resposta após derrota, sempre reportando o número de ocorrências elegíveis.
3. **Concentração de falhas e eventos por região/zona (`place` / `site`):**
   - Cruza `vic_zone` (zonas de mortes, mortes sem troca e aberturas perdidas) e `bomb.site` (`A` / `B`) nos rounds válidos.
   - Isola zonas vazias ou desconhecidas e aplica filtro conservador de amostra mínima (padrão `>= 3` ocorrências elegíveis na mesma região) acompanhado de evidências pontuais `(round, tick)` para evitar ruído estatístico.

### Estrutura (`ContextualInsightsReport` `1.0.0`, `extra="forbid"`)
- `insights_schema_version`: `"1.0.0"`
- `meta`: `demo_sha256`, `map`, `source`, `focus_steamid`, `ruleset_version`
- `side_asymmetry`: métricas comparativas `CT` vs `T`, flag de suficiência amostral e delta de `win_rate`/`kd_ratio`
- `economy_profile`: resumo por faixa econômica + `post_pistol_conversion` (rounds 2 e 14 com desfecho do pistol anterior e resultado do round seguinte)
- `zone_hotspots`: lista determinística de concentrações por `place` / `site` que atingiram amostra mínima, com evidências `(round, tick)`
- `highlights`: lista curta e ordenada deterministicamente dos destaques contextuais confirmados
- `insufficient_data_notes`: explicitação das dimensões omitidas por baixa amostra

### Integração na CLI e `DiagnoseBundle`
- **Saída textual do `cs2-agent diagnose`:** exibição da seção `=== Leitura Contextual (Lado, Economia e Regiões) ===` ao final do diagnóstico (com opção `--no-context` / `--no-insights` para suprimi-la).
- **Saída JSON:** `cs2-agent diagnose -o` / `--json` continua emitindo `DiagnosticReport` (`1.0.0`) puro por padrão; `DiagnoseBundle` inclui campos opcionais retrocompatíveis (`insights`, `demo_signals`, `combat_signals`, `economy_signals`) quando `--with-recommendations` é utilizada.
- **Schema CLI:** `cs2-agent schema --target insights` exporta o JSON Schema estrito (`additionalProperties: false`).

---

## Sprint 5: Enriquecimento Opcional via Steam Web API (`steam.py`)
Camada **estritamente opcional e offline-first** que complementa o relatório com contexto público de conta Steam do jogador foco em `SteamPlayerContext` (`steam_schema_version: "1.0.0"`, `extra="forbid"`), sem alterar `MatchPayload` (`1.0.0`) nem `DiagnosticReport` (`1.0.0`), e sem depender de banco de dados ou interface web.

### Estrutura (`SteamPlayerContext` `1.0.0`, `extra="forbid"`)
- `steam_schema_version`: `"1.0.0"`
- `steamid`: SteamID64 normalizado do jogador foco (`str`, `min_length=1`)
- `persona_name`: `str | None = None` — apelido público na Steam (`ISteamUser/GetPlayerSummaries`)
- `avatar_full`: `str | None = None` — URL HTTPS opcional do avatar completo
- `profile_url`: `str | None = None` — URL HTTPS opcional do perfil na Steam Community
- `visibility_state`: `int | None = None` — `communityvisibilitystate` (`1` privado, `3` público)
- `playtime_forever_hours`: `float | None = None` — horas totais em CS2 (`appid=730` via `IPlayerService/GetOwnedGames`, quando público)
- `playtime_2weeks_hours`: `float | None = None` — horas recentes (últimas 2 semanas no CS2, quando disponível)
- `vac_banned`: `bool | None = None` — status VAC (`ISteamUser/GetPlayerBans`)
- `game_bans`: `int | None = None` — quantidade de banimentos de jogo (`NumberOfGameBans`)
- `days_since_last_ban`: `int | None = None` — dias desde o último banimento (`DaysSinceLastBan`)
- `status`: `Literal["ok", "partial", "missing_key", "private_profile", "unavailable"]` — estado explícito da consulta
- `note`: `str` — explicação clara do resultado, privacidade ou motivo da indisponibilidade

### Resiliência, Fallback e Integração Prevista
1. **Ativação opcional (offline-first):** o diagnóstico local funciona normalmente sem internet ou chave. A consulta só tenta comunicação externa quando o usuário fornece `--steam-api-key <KEY>` ou define a variável de ambiente `STEAM_API_KEY` (com opção `--no-steam` para desabilitar explicitamente mesmo com `STEAM_API_KEY` definida).
2. **Degradação graciosa sem falha fatal:**
   - **Sem chave configurada (`missing_key`):** retorna `SteamPlayerContext` válido com `status="missing_key"` e campos de perfil nulos, sem requisição HTTP nem erro no fluxo local.
   - **Perfil ou biblioteca privada (`private_profile` / `partial`):** quando `communityvisibilitystate != 3` ou `GetOwnedGames` omitir detalhes do CS2 (`appid=730`), preenche apenas os dados públicos disponíveis (ou `private_profile`) sem abortar e sem inventar horas.
   - **Erro de rede, timeout ou HTTP 4xx/5xx (`unavailable`):** usa timeout curto determinístico e captura falhas de transporte/JSON retornando `status="unavailable"` com mensagem segura em `note` (nunca expondo a chave da API em logs, erros ou JSON).
3. **Contratos e CLI:**
   - `DiagnoseBundle` receberá campo opcional retrocompatível `steam_context: SteamPlayerContext | None = None` quando `--with-recommendations` for usado (e saída textual opcional `=== Contexto Steam (Opcional) ===` quando solicitado ou chave presente).
   - `cs2-agent diagnose -o` / `--json` sem `--with-recommendations` continuará emitindo `DiagnosticReport` (`1.0.0`) puro e imutável.
   - `cs2-agent schema --target steam` exportará o JSON Schema estrito (`additionalProperties: false`) de `SteamPlayerContext`.






---

## Sprint 6: Persistência Local em SQLite (`storage.py`) — Implementada
Camada **local, offline-first e sem dependências externas** (apenas `sqlite3` da biblioteca padrão) que armazena diagnósticos já gerados para formar um histórico de partidas e servir de base estruturada para uma futura interface web local (fora do escopo desta sprint). **Nenhum contrato JSON existente é alterado:** `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `DiagnoseBundle` (`1.0.0`) e `MultiMatchSummary` (`1.0.0`) permanecem intactos; o banco apenas guarda esses JSONs serializados.

### Localização do banco
- Caminho padrão: `.cs2_agent/history.db` (relativo ao diretório de trabalho; já coberto por ignorar no git quando aplicável).
- Sobrescrita via `--db <caminho>` em todos os subcomandos `db`. O diretório pai é criado sob demanda; arquivo inexistente é criado no primeiro `ingest`.

### Modelo relacional (tabela `matches`)
Chave única de idempotência: `UNIQUE (demo_sha256, focus_steamid, ruleset_version)`.

| Coluna | Tipo | Observação |
| :--- | :--- | :--- |
| `id` | `INTEGER PRIMARY KEY` | Apenas identificador interno; não usado em regras de negócio |
| `demo_sha256` | `TEXT NOT NULL` | Indexada; parte da chave única |
| `focus_steamid` | `TEXT NOT NULL` | Indexada; parte da chave única |
| `ruleset_version` | `TEXT NOT NULL` | Indexada; parte da chave única |
| `player_name` | `TEXT NULL` | Nick quando disponível (bundle/consulta ao payload); `NULL` caso contrário |
| `map` | `TEXT NOT NULL` | Indexada |
| `source` | `TEXT NOT NULL` | `valve \| faceit \| other`; indexada |
| `rounds_total`, `rounds_valid`, `rounds_won`, `rounds_lost` | `INTEGER NOT NULL` | Derivados de `DiagnosticReport.aggregations` |
| `kills`, `deaths`, `assists` | `INTEGER NOT NULL` | Somatório CT + T do foco |
| `triggered_rules_json` | `TEXT NOT NULL` | Lista JSON ordenada dos `rule_id` disparados |
| `has_auxiliary_signals` | `INTEGER NOT NULL` | `0/1`; `1` quando há ao menos um bloco (`insights`, `demo_signals`, `combat_signals`, `economy_signals`, `steam_context`) |
| `payload_kind` | `TEXT NOT NULL` | `diagnostic_report` ou `diagnose_bundle` |
| `payload_json` | `TEXT NOT NULL` | JSON serializado de `DiagnoseBundle` ou `DiagnosticReport` |

Índices auxiliares: `(focus_steamid)`, `(demo_sha256)`, `(map)`, `(source)`, `(ruleset_version)`. Uma coluna `ingested_at` pode existir apenas como metadado informativo; **nunca** participa de ordenação de regras, deduplicação ou agregações.

### Política de upsert (precedência de riqueza)
- Ingestão idempotente: reingerir o mesmo `(demo_sha256, focus_steamid, ruleset_version)` não duplica linhas.
- Um `DiagnoseBundle` enriquecido **substitui** um `DiagnosticReport` simples já armazenado; um `DiagnosticReport` simples **nunca** sobrescreve um bundle existente (sem perda de camadas auxiliares).
- Entre dois bundles, prevalece o de maior riqueza usando a mesma chave determinística do `summary` (`_auxiliary_richness_key`: número de camadas presentes, qualidade do `steam_context`, depois serialização canônica como desempate), tornando o resultado independente da ordem de ingestão.

### Consultas e determinismo
- Ordenação canônica fixa: `(map, demo_sha256, focus_steamid, ruleset_version)`; filtros opcionais por `focus_steamid`, `map` e `ruleset_version`.
- Nenhuma regra de negócio depende de timestamps dinâmicos; a mesma base produz a mesma saída byte-a-byte.
- O `summary` histórico reutiliza `summarize_diagnostics()` sobre os payloads carregados do banco, sem recalcular regras.

### Subcomandos CLI
```bash
# Ingerir .dem (exige --player/--focus-steamid/--select-player), DiagnosticReport/DiagnoseBundle .json, diretórios; idempotente
# Saída: "N inserido(s), N atualizado(s), N ignorado(s)"; arquivos .json que não sejam diagnóstico/bundle são ignorados com aviso
cs2-agent db ingest tmp_bundles\ samples\partida.dem --player mono_kawai [--db .cs2_agent/history.db] [--steam-api-key <KEY> | --no-steam]

# Listar partidas armazenadas (ordem canônica), com filtros opcionais e --json (sem payload nem ingested_at)
cs2-agent db list [--db <caminho>] [--focus-steamid <sid>] [--map <mapa>] [--ruleset-version <v>] [--json]

# Resumo multi-partida histórico a partir do banco (mesmo MultiMatchSummary 1.0.0)
cs2-agent db summary [--db <caminho>] [--focus-steamid <sid>] [--map <mapa>] [--recurrence-min-matches <n>] [--json] [-o <out.json>]
```
`.dem` ingeridos são gravados como `DiagnoseBundle` completo (com camadas auxiliares) e preenchem `player_name`; JSONs não trazem nick e mantêm o nome já conhecido. `list`/`summary` não criam o banco: banco inexistente gera erro legível. `.cs2_agent/` está no `.gitignore`.
Erros esperados e legíveis: banco inexistente em `list`/`summary`, entrada que não seja `DiagnosticReport`/`DiagnoseBundle` (mesmas orientações de `--bundle` do `summary`) e `-o` apontando para diretório.

### Papel e limites
- O banco é a fonte de verdade local para o histórico e para o `summary` histórico, e a futura interface web local lerá dele; os arquivos JSON continuam sendo os contratos de interoperabilidade.
- Fora do escopo: servidor/interface web, sincronização remota e migrações complexas (versão de esquema simples via `PRAGMA user_version`).

---

## Sprint 7: Interface Web Local (`web.py`) — Implementada
Camada de visualização **somente leitura, local e offline-first** sobre o `LocalMatchStore` (Sprint 6). Nenhum contrato JSON existente muda: `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `DiagnoseBundle` (`1.0.0`) e `MultiMatchSummary` (`1.0.0`) são apenas servidos como estão.

### Servidor e comando
- `src/cs2_agent/web.py` usa apenas `http.server` / `ThreadingHTTPServer` da biblioteca padrão (zero dependências novas).
- Bind padrão em `127.0.0.1:8765`; o servidor não escuta em interfaces externas por padrão e não há autenticação, nem escrita no banco.
- Comando: `cs2-agent web [--db <caminho>] [--host 127.0.0.1] [--port 8765] [--no-open]`. Sem `--no-open`, abre o navegador padrão na URL local. O banco deve existir (mesma regra de `db list`/`db summary`); caso contrário, erro legível orientando `cs2-agent db ingest`.

### Endpoints JSON locais (somente `GET`)
| Endpoint | Resposta |
| :--- | :--- |
| `GET /api/matches` | Lista de `StoredMatchRecord` na ordem canônica `(map, demo_sha256, focus_steamid, ruleset_version)`; filtros por query string `focus_steamid`, `map`, `ruleset_version` |
| `GET /api/matches/<demo_sha256>/<focus_steamid>` | Payload completo (`DiagnoseBundle` ou `DiagnosticReport`) da partida; `404` JSON se inexistente; `ruleset_version` opcional via query string quando houver mais de uma |
| `GET /api/summary` | `MultiMatchSummary` (`1.0.0`) gerado por `summarize_diagnostics()` sobre os registros filtrados (mesmos filtros e `recurrence_min_matches`) |

Respostas em UTF-8, serialização determinística (mesmos dados, mesmos bytes), sem timestamps dinâmicos. Erros retornam JSON `{"error": "..."}` com códigos `400`/`404`/`405`; métodos diferentes de `GET` retornam `405`.

### Princípios
- **Lógica estatística só no backend:** toda agregação e regra permanece em Python (`LocalMatchStore` + `summarize_diagnostics`); o front-end apenas renderiza o JSON recebido, sem recalcular nem duplicar regras.
- **100% offline e autocontida:** HTML, CSS e JS vanilla servidos pelo próprio `web.py` (embutidos no pacote), sem CDN, fontes ou scripts externos e sem chamadas de rede do navegador além de `127.0.0.1`.
- **Dados externos tratados como texto:** nicks, zonas e notas são escapados na renderização (sem `innerHTML` com dados não confiáveis).
- **UX acessível para iniciantes:** linguagem direta em português com siglas técnicas discretas, tooltips curtos acessíveis por hover/teclado (`tabindex="0"`) e glossário recolhível **"Entenda as métricas"** apenas como apoio complementar, divulgação progressiva priorizando exceções e próximo passo, sinalização de estado sem depender só de cor (cor + símbolo + texto) e agrupamento conceitual por perguntas.

### Visões da interface
Redesenho visual em dashboard escuro autocontido com sidebar sticky no desktop (acompanha toda a rolagem, responsiva em telas estreitas preservando glossário e rodapé de status) contendo navegação entre **Visão Geral** e **Partidas**, filtros dinâmicos por jogador (`focus_steamid` / nick) e mapa, e painel recolhível **"Entenda as métricas"**, utilizando cards e gráficos SVG nativos (`createElementNS`, zero CDN):
1. **Visão Geral (consolidada multi-partida):** banner **"Foco do Treino"** destacando o principal gargalo recorrente (ou, em recorte de 1 partida com regras disparadas, destacando os achados dessa partida com aviso de que recorrência exige `2+` partidas) com ação prática e atalho direto para a partida/recomendações; aviso acionável quando há múltiplos `focus_steamid` consolidados com atalho para filtrar; agrupamento por perguntas (**"Como estou no geral?"**, **"Onde estão os pontos de atenção?"**, **"Combate e sobrevivência"**, **"Economia e utilitárias"**) reunindo KPIs, donuts SVG de **Win Rate** e **posse de kit CT** (status/cor alinhados com o bloco econômico), comparativos **CT vs T** e **ADR causado vs sofrido**, gargalos recorrentes e barras proporcionais de todas as regras (`pooled_raw_rate` vs referência do ruleset), hitgroups, distância, faixas econômicas, utilitárias perdidas na morte, hotspots em grid equilibrado e cards clicáveis de partidas.
2. **Partidas:** grade de cards clicáveis com resumo rápido de mapa, jogador, ruleset, tipo de payload (`Bundle`/`Diag`), placar, K/D/A e chips de gargalos, além de estado vazio guiado (limpar filtros + instrução `cs2-agent db ingest`).
3. **Visão detalhada por partida** (abas/seções): hero card + abas iniciando em **Resumo & Recomendações** (prioridades e próximo passo prático), seguido de **Diagnóstico (L5)** (gráficos, achados com chips `R# @ tick` e auditoria L5 com `IC95%`), **Contexto**, **Sinais da demo**, **Combate**, **Economia e kit** e **Steam**, com links curados (`?t=<start_sec>s`) e tratamento seguro para camadas ausentes.

### Fora do escopo
Escrita/ingestão pela interface, autenticação, acesso remoto e frameworks de front-end JS/bundlers.

---

## Interface Web v1 em NiceGUI (`coach_view.py`, `nicegui_app.py`) — `DEC-029`
Alternativa moderna em Python puro ao protótipo `web.py` (mantido intacto como servidor leve e API JSON `/api/*`), instalada via dependência opcional `pip install ".[web]"` (`nicegui>=2.0`). Consome diretamente `LocalMatchStore` e `summarize_diagnostics()` sem alterar `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `storage.py`, `summary.py` ou os subcomandos `db`.

- **Acionamento CLI:** `cs2-agent coach [--db <caminho>] [--host 127.0.0.1] [--port 8765] [--no-open]` (ou `cs2-agent web --ui nicegui`, mantendo `--ui stdlib` como padrão retrocompatível).
- **Camada pura (`src/cs2_agent/coach_view.py`):** gera `CoachWorkspaceState` (testável via `pytest` sem servidor), impondo seleção obrigatória de identidade (**"Quem sou eu"**) quando há `> 1` jogador no banco para impedir mistura silenciosa nos KPIs principais (auto-seleciona quando há apenas `1` jogador).
- **Navegação de treinador (6 seções na sidebar):** **Início do Coach**, **Plano de Treino**, **Combate & Mira**, **Economia & Granadas** (unificando Kit CT, compras e utilitárias), **Partidas** e **Leitura de Mapa / Rotação** (separando eventos coletivos de zonas individuais de morte).
- **Linguagem humana e auditoria isolada:** prioriza impacto individual (trocas, aberturas, dano por round, economia) e rebaixa Win Rate a contexto de equipe; remove jargão cru (`Achados`, `Diagnóstico L5`, `Sinais da demo`, `Ruleset`) das telas principais e isola detalhes técnicos/IC95%/SHA/ruleset em toggle discreto **"Dados brutos / auditoria"**.

---

## v2 (raiz do repositório): App Desktop Nativo Go + Wails + React/TypeScript/Vite (`DEC-030` a `DEC-044`)
A **v2** foi promovida para a raiz do repositório (`DEC-031`), operando de forma 100% nativa e offline-first, sem dependência de Python ou `.cs2_agent/history.db` (`DEC-033`). A versão anterior em Python permanece congelada no histórico do Git sob a tag `v1.0.0-python` (`52e668f`).

```text
React/TS/Vite (frontend/src/)
├── App.tsx                       ──► Shell/orquestrador (727 linhas)
├── components/views/             ──► OverviewSection, CombatSection, EconomySection,
│                                     TrainingSection, MatchesSection, MatchDetailView, shared
├── components/                   ──► TacticalBoard, TacticsView, MovementHeatmapView,
│                                     WeaponUsageCard, PositiveSignalsCard, EconomyUtilityCard,
│                                     HitGroupBodyCard, RoundPhasesCard, RoleProfileCard, Sidebar
└── lib/bridge.ts + types/coach.ts
        │  Wails v2 bindings (window.go.main.App)
        ▼
Go App (app.go / main.go — OnStartup / OnShutdown + resolveDBPath)
├── internal/parser/
│   ├── extract.go                ──► Descompactação (.dem, .bz2, .gz, .zip) em dir temporário
│   ├── demo.go                   ──► Varredura determinística de pastas e formatação auxiliar
│   └── native.go                 ──► demoinfocs-golang/v5 (v5.3.0): armas, hitgroups, fases e buy_tiers
└── internal/store/
    ├── types.go                  ──► DTOs públicos, structs JSON internos e helpers puros
    ├── db.go                     ──► Pool *sql.DB (getSharedDB/CloseAllDBs), schema, índices e settings
    ├── overview.go               ──► GetCoachOverview (sem dupla leitura de payload_json)
    ├── match_detail.go           ──► GetMatchDetail (busca direta por demo_sha256 + focus_steamid)
    ├── role_profile.go           ──► ComputeRoleAffinity (AWPer/Rifler/Suporte) e vídeos curados
    ├── weapons_report.go         ──► HitGroup, Flash, Fases, WeaponStats (by_weapon) e BestByMap
    ├── metrics_signals.go        ──► PositiveSignals, EconomyUtilitySummary e diversificação
    ├── map_overviews.go          ──► WorldToRadar (1024×1024) + cache por mtime/size
    ├── ingest.go                 ──► Bundle nativo, JSON em parsed/ e importação em lote
    └── tactics.go                ──► Playbook offline, seed idempotente, CRUD e board_json
```

### Pipeline do parser nativo (`demoinfocs-golang/v5` `v5.3.0`)
- **Descompactação automática (`internal/parser/extract.go`):** suporta `.dem`, `.bz2` (`.dem.bz2` da Valve), `.gz` (`.dem.gz` da FACEIT) e `.zip` (com proteção contra *zip-slip* via `filepath.Base`), extraindo para pasta temporária removida via `defer cleanup()`.
- **Leitura de mapa na `v5` (`internal/parser/native.go`):** o nome do mapa é capturado via `RegisterNetMessageHandler` para `*msg.CDemoFileHeader` e `*msg.CSVCMsg_ServerInfo` (`m.GetMapName()`).
- **Eventos extraídos (ignorando `IsWarmupPeriod()`):** `RoundFreezetimeEnd` (lado CT/TR, equipamento, `buy_tiers`, gastos, Kit CT, arma primária e spawns), `WeaponFire` (disparos por classe/arma), `PlayerHurt` (dano causado/sofrido, `body_hitgroups` apenas armas de fogo e dano por `buy_tier`), `PlayerFlashed` (`enemies_flashed`/`team_flashed`), `Kill` (K/D/A, `by_weapon`, `flash_assists`, fases `early`/`mid`/`late`, aberturas `FK/FD`, utilitárias na morte, zonas, coordenadas com `steamid64` e janela de troca de `4s`), `BombPlanted` (`A`/`B` + coordenadas) e `RoundEnd` (placar e vitórias por lado e por `buy_tier`).
- **Tratamento limpo de falhas e isolamento em lote:** `defer recover()` em `ParseDemoFile` grava o stacktrace apenas em `log.Printf` e devolve erro curto sanitizado (`sanitizeParseError`). Em `IngestDemoDirectory`, cada arquivo roda via `safeIngestDemoFile`, isolando falhas sem abortar o restante do lote.

### Armazenamento oficial (`%APPDATA%\CS2Evolution\`) e pool SQLite (`DEC-043` / `DEC-044`)
Obtido via `os.UserConfigDir()` (`EnsureDataLayout` / `resolveDBLayout`), criado e inicializado automaticamente — **sem compatibilidade retroativa com `.cs2_agent/history.db` ou `CS2_AGENT_DB`**:
- **Pool persistente (`internal/store/db.go`):** `getSharedDB` mantém um `*sql.DB` reutilizável por caminho absoluto (`sync.Mutex`, `SetMaxOpenConns(1)`, `PRAGMA busy_timeout = 5000`, `PRAGMA journal_mode = WAL`), encerrado no `OnShutdown` do Wails via `CloseAllDBs()`. `OpenAndInitDB` permanece disponível para aberturas independentes.
- **`parsed/<sha256>.json`:** payload JSON estruturado completo (`schema_version: "2.0.0-native"`) por demo. A leitura posicional (`map_overviews.go`) usa `parsedPositionsOnly` (ignora `players`) com cache em memória invalidado por `modTimeNano` e `size`.
- **`history.db` (SQLite via `modernc.org/sqlite`, puro Go):**
  - Tabela **`matches`:** deduplicada por `UNIQUE(demo_sha256, focus_steamid, ruleset_version)` com metadados, placar, rounds, K/D/A, `triggered_rules_json`, `has_auxiliary_signals`, `payload_kind`, `payload_json` e `ingested_at`.
  - **Índices secundários em `matches` (sem alteração de colunas):**
    - `idx_matches_player_map ON matches(focus_steamid, map)`
    - `idx_matches_map_lower ON matches(LOWER(map))`
  - Tabela **`app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)`:** persiste `preferred_focus_steamid`, `preferred_player_name`, `is_igl` (global e por `steamId`) e controle de seed.
  - Tabela **`tactics`:** playbook offline por mapa/lado/categoria (`Default`, `Spawn`, `Execute`, `Rush`, `Retake`, `Eco/Force`), `is_custom` e `board_json` (keyframes do Quadro Tático 2D).

### Bindings Wails (`app.go`)
Todos os métodos de acesso a dados utilizam o helper único `resolveDBPath()`:
- **Estado e preferências:** `GetDatabaseStatus`, `SetDatabasePath`, `GetPreferredPlayer`, `SetPreferredPlayer`, `GetPlayerRolePrefs`, `SetIsIGL`.
- **Consultas de análise:** `GetCoachOverview(selectedSteamID, mapName, sideFilter)` e `GetMatchDetail(demoSHA256, focusSteamID, rulesetVersion, sideFilter)`.
- **Ingestão e arquivos:** `SelectDemoFile` (`*.dem;*.bz2;*.gz;*.zip`), `SelectDemoDirectory`, `ScanDemosInDirectory`, `ImportDemoFile`, `ImportDemoDirectory`, `ClearMatchHistory(keepPreferences)` e `OpenDataDir`.
- **Táticas e radar real:** `ListTactics`, `SaveTactic`, `DeleteTactic` e `GetMapMovementPoints(mapName, demoSHA256)`.
- **Links externos:** `OpenExternalURL` (`runtime.BrowserOpenURL`, restrito a `http://` / `https://`).

### Contratos principais (Go ↔ TypeScript)
- **`CoachOverview` (`internal/store/types.go` / `frontend/src/types/coach.ts`):**
  - Identidade/escopo: `players`, `availableMaps`, `selectedSteamId`, `selectedPlayerLabel`, `selectedMap`, `selectedSide`, `needsPlayerSelection`, `hasMatches`.
  - Perfil e resumos: `roleProfile` (`AWPer`/`Rifler`/`Suporte`), `isIgl`, `headline`, `hudSummary`, `combatSummary`, `primaryKpis`, `teamContext`.
  - Combate e sinais: `hitgroupStats` (`5` regiões corporais), `flashSummary` (`flashAssistsPerRound`, `utilLostDeathRate`), `roundPhases` (`early`/`mid`/`late`), **`weaponStats`** (`categories[]` com `weapons[]` para `by_weapon` + `bestByMap[]` no modo *Todos os mapas*), **`positiveSignals`** (`MetricSignal[]` com `sample`, `minSample`, `lowSample`) e **`economyUtility`** (`EconomyUtilitySummary` com `utilLostDeathRate`, `flashAssistsPerRound`, `ctKitRate`, `zeroTeamKitRounds`, `buyTiers[]`).
  - Planos e evidências: `trainingPlan`, `trainingVideos`, `combatHighlights`, `combatBars`, `economyHighlights`, `economyBars`, `utilityBars`, `matches`, `technicalAudit`.
- **`CombatMoment`:** inclui `ruleId` e `category` para diversificação round-robin dos padrões recorrentes (`DiversifyCombatMoments`).
- **`RadarValidationOverlay` (`internal/store/map_overviews.go`):** inclui `mapName`, `demoSha256`, `sourceFile`, `totalFound`, **`legacyDemosWithoutSteamId`**, `points[]` (`u`, `v`, `floor`, `type`, `side`, `steamId`, `label`, `round`), `availableDemos[]` (com **`hasSteamId`**) e `note`.
- **Prevenção de `null` e resiliência:** todas as slices retornadas pelo backend são inicializadas como `[]T{}` (nunca `nil`/`null` em JSON). O frontend aplica guards (`Array.isArray`, `Number.isFinite`), mantém `ErrorBoundary` na view principal e no detalhe da partida e carrega `fetchDatabaseStatus()` apenas no boot, após importação/limpeza ou retry manual.

### Separação de visões 2D
- **Quadro Tático (`TacticalBoard.tsx`):** sub-aba de **Táticas** dedicada exclusivamente ao planejamento manual offline (tokens `1–5`, utilitárias, *keyframes* em `board_json` e `Play/Pause`).
- **Pontos de Morte (`MovementHeatmapView.tsx`):** chave interna `"movimentacao"`, dedicada à análise espacial real das demos via `WorldToRadar`, filtro estrito **Só minhas** por `steamId`, clusters com recorte `CT`/`TR` e andares `Lower`/`Upper` no `de_nuke`.
