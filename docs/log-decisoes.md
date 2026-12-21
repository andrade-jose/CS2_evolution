# Log de Decisões Arquiteturais (ADR)

Registro enxuto das principais decisões técnicas e de produto do projeto.

---

## DEC-001: Parser local com `demoparser2` e envio apenas de JSON enxuto
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Arquivos `.dem` do CS2 são grandes e custosos para enviar, processar e armazenar em servidor no início do projeto.
- **Decisão:** Executar a leitura de `.dem` localmente na máquina do usuário usando `demoparser2`, produzindo apenas um JSON enxuto com observações tipadas.
- **Consequências:** Reduz drasticamente custo de infraestrutura e latência percebida de upload; exige empacotamento e compatibilidade do extrator local no ambiente do usuário.

---

## DEC-002: Motor de regras determinísticas conservadoras antes de ML
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Modelos de Machine Learning exigem grande volume de dados rotulados e podem gerar diagnósticos opacos ou falsos positivos.
- **Decisão:** Iniciar o MVP com regras determinísticas conservadoras, filtros de elegibilidade por round/economia e evidências explícitas (`round`, `tick`).
- **Consequências:** Diagnósticos auditáveis e previsíveis desde o início; menor cobertura inicial de padrões complexos até que haja validação com usuários reais.

---

## DEC-003: Curadoria manual assistida de vídeos do YouTube com timestamps
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Recomendações genéricas não ajudam o jogador a corrigir um erro específico; gerar conteúdo próprio em vídeo para todos os fundamentos não escala no MVP.
- **Decisão:** Catalogar manualmente vídeos de criadores/coaches com apoio do Gemini no YouTube para extrair tópicos, tags e timestamps precisos.
- **Consequências:** Alta relevância pedagógica logo no início; exige processo contínuo de revisão e manutenção de links/timestamps.

---

## DEC-004: Estrutura Python com layout `src/cs2_agent/` e testes com `pytest`
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** O projeto precisa de uma base limpa para evoluir módulos de observações, regras e curadoria de forma testável.
- **Decisão:** Adotar layout `src/` (`src/cs2_agent/`), empacotamento mínimo via `pyproject.toml` e suíte de testes com `pytest` em `tests/`.
- **Consequências:** Evita importações acidentais a partir da raiz sem instalação e mantém separação clara entre código-fonte, documentação, testes e demos de exemplo (`samples/`).

---

## DEC-005: Fixação de `demoparser2==0.42.2` e separação pura entre L0 e L1
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Atualizações do CS2 alteram nomes de propriedades no parser; além disso, testar a camada de normalização diretamente sobre `.dem` binários tornaria a suíte lenta e frágil.
- **Decisão:** Fixar `demoparser2==0.42.2` no `pyproject.toml`, encapsular a leitura e extração mínima de ticks na camada L0 (`parser.py`) com fallback para propriedades opcionais e implementar a camada L1 (`normalizer.py`) como função pura sobre `RawDemoData`.
- **Consequências:** Facilita testes determinísticos byte-a-byte sem replay binário e concentra eventuais adaptações de patch apenas na camada L0.

---

## DEC-006: Contrato JSON `1.0.0` com Pydantic v2 (`extra="forbid"`) e invariantes globais
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** O payload enviado pelo cliente local precisa impedir campos inesperados, ticks invertidos ou contagens inconsistentes antes de chegar às camadas L2–L6.
- **Decisão:** Adotar modelos Pydantic v2 herdando de `StrictModel` (`ConfigDict(extra="forbid")`), gerando `additionalProperties: false` no JSON Schema, somado a validadores de invariantes (`rounds_total`, monotonicidade de ticks, máximo de 10 mortes/round e consistência decrescente de `alive`).
- **Consequências:** Rejeição imediata de payloads inválidos na fronteira L1; futuras evoluções deverão respeitar SemVer em `schema_version`.

---

## DEC-007: Ordenação intra-tick (`hurt` antes de `death`) e janela pós-`round_end` para `kills`
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Eventos no mesmo tick podem chegar fora de ordem no stream da demo, e abates ocorridos após `round_end` (antes do `round_start` seguinte) contam no placar K/D oficial do CS2.
- **Decisão:** Ordenar eventos com prioridade canônica por `(tick, priority, seq_index)` garantindo `player_hurt` antes de `player_death`, e associar `kills` ao intervalo `[freeze_end, next_round.start)` mantendo `shots`, `engagements` e `utility` estritamente em `[freeze_end, end]`.
- **Consequências:** Reconciliação exata de K/D/A com o placar do jogo sem contaminar métricas de engajamento/mira com eventos de pós-round.

---

## DEC-008: Velocidade mínima em `[t-1, t]` e tabela explícita de velocidades com `scoped`
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** A 64 ticks com sub-tick, a velocidade registrada exatamente no tick `t` pode não refletir o instante exato do disparo; além disso, armas com mira telescópica reduzem a velocidade máxima.
- **Decisão:** Calcular `spd_min = min(v(t-1), v(t))` na janela `[t-1, t]` e manter tabela explícita em `weapons.py` considerando `scoped` (`awp`: 100, `ssg08`: 230, `aug`: 150, `sg553`: 150, `scar20`/`g3sg1`: 120).
- **Consequências:** Mitiga falsos negativos/positivos de movimento no sub-tick e garante referência correta para armas com zoom.

---

## DEC-009: Aproximação geométrica de `enemy_in_fov` na camada L1 sem navmesh/oclusão
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** O design técnico exige que o cliente permaneça leve (sem assets pesados de mapa como no `awpy`) enquanto produz `enemy_in_fov` e `first_visible_t` para filtragem inicial.
- **Decisão:** Calcular `enemy_in_fov` localmente usando ângulos Euler (`pitch`/`yaw`) e vetores 3D dos jogadores vivos com cone de `90°` unscoped e `40°` scoped, deixando validação cruzada contra linha de visão do `awpy` para a etapa de validação offline.
- **Consequências:** Baixo custo no cliente e payload enxuto; casos através de paredes/fumaça sem linha de visão real podem marcar `enemy_in_fov=true` até a etapa de validação offline com `awpy`.

---

## DEC-010: Eventos sintéticos do `demoparser2`, descarte de pré-partida por `round.end` e velocidade em ticks esparsos
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na validação real contra `samples/demo1.dem` (Valve / SourceTV, `de_cache`, `patch_version: 14201`, `valve_demo_2`), o parser falhou reportando zero rounds válidos. A inspeção via `demoparser2==0.42.2` mostrou que: (1) `list_game_events()` não inclui `round_start` e `round_end` por serem eventos sintéticos do parser; (2) `round_start` do Round 1 ocorre no tick `65`, `begin_new_match` no tick `66` e `round_announce_match_start` apenas no tick `1761` (junto ao `round_freeze_end`), de modo que descartar eventos anteriores a `match_start_tick` eliminava o `round_start` do Round 1; e (3) consultas esparsas de `parse_ticks` podem retornar `NaN` em `velocity_X`/`velocity_Y` para `t-1`.
- **Decisão:**
  1. Em `parser.py` (L0), forçar a extração dos eventos sintéticos `round_start` e `round_end` mesmo quando ausentes de `list_game_events()`, e incluir `t-2` nos ticks coletados para `weapon_fire` do jogador foco.
  2. Em `normalizer.py` (L1), construir primeiro todos os rounds completos não-warmup e filtrar depois mantendo aqueles com `round.end > match_start_tick` (quando `match_start_tick > 0`), preservando o Round 1 e descartando warmup/knife anteriores.
  3. Tratar `NaN` em `velocity_X`/`velocity_Y` sem convertê-lo em `0.0`, derivando a velocidade horizontal por `(X, Y)` entre `t-2` e `t-1` quando disponível.
- **Consequências:** Demos oficiais da Valve passam a extrair todos os rounds corretamente desde o Round 1 sem sacrificar o descarte de warmup/knife rounds nem gerar `spd_min=0.0` falso em ticks esparsos.

---

## DEC-011: Interpretação de `PlayerConnectedState` (`is_connected=0`) e resolução de `bomb.site` numérico
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na análise completa de `samples/demo1.dem` (`de_cache`, `demoparser2==0.42.2`), observaram-se dois falsos negativos/positivos na normalização L1: (1) `is_connected` retornou `uint32(0)` para todos os 10 jogadores conectados (enum `PlayerConnected` do Source 2), fazendo `_to_bool(0)` marcar `focus_disconnected=True` em todos os 30 rounds; e (2) `bomb_planted.site` trouxe índices numéricos de entidade (`337`, `336`), deixando `bomb.site=None` mesmo em rounds com `bomb_exploded` / `bomb_defused`.
- **Decisão:**
  1. Criar `_is_player_connected` em `normalizer.py` tratando booleanos Python normalmente (`True` conectado / `False` desconectado) e tratando valores numéricos segundo o enum `PlayerConnectedState` do Source 2 (`0` conectado, `!= 0` desconectado).
  2. Em `parser.py`, anexar `player=["last_place_name"]` em `bomb_planted` (com fallback seguro) e incluir o tick de `bomb_planted` nos ticks coletados.
  3. Em `normalizer.py`, restringir `_normalize_site` a tokens exatos de bombsite (`"A"`, `"BombsiteA"`, etc., evitando falsos positivos como `"Banana"`) e resolver `bomb.site` na ordem: texto explícito de `site` -> `user_last_place_name` -> `last_place_name` do plantador no snapshot de tick -> mapa `site_id -> "A" | "B"` aprendido nos demais plants da mesma partida -> fallback `None`.
- **Consequências:** `focus_disconnected` reflete desconexões reais sem perder compatibilidade com testes booleanos, e `bomb.site` resolve `"A"`/`"B"` em demos Source 2 sem alterar o contrato JSON `1.0.0`.

---

## DEC-012: Arquitetura pura L2–L6 e contrato tipado `DiagnosticReport` (`1.0.0`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na Sprint 2, o motor determinístico precisa consumir o `MatchPayload` (`1.0.0`) sem alterá-lo e produzir diagnósticos auditáveis, testáveis e livres de campos ad-hoc antes de introduzir banco de dados ou UI.
- **Decisão:** Separar o pipeline em módulos puros (`context.py` L2, `observations.py` L3/L4, `rules.py` L5, `engine.py` L6) e definir `DiagnosticReport` (`diagnostic_schema.py`, versão `"1.0.0"`) usando `StrictModel` (`extra="forbid"`, `additionalProperties: false`) e exigência de `min_length=1` em `evidence` de qualquer `DiagnosticFinding`.
- **Consequências:** Garante determinismo byte-a-byte, impede diagnósticos sem evidência `(round, tick)` e mantém fronteira contratual rígida entre extração, diagnóstico e futuras camadas de apresentação.

---

## DEC-013: Portões conservadores simultâneos (`min_samples` + Wilson 95% + Beta-Binomial)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Partidas curtas ou com poucos eventos elegíveis geram taxas extremas enganosas (ex.: 1 de 2 flashes cegando aliado = 50%), o que quebraria a confiança do jogador.
- **Decisão:** Exigir aprovação simultânea em 4 portões para disparar qualquer regra: `eligible >= min_samples`, `ci_low (Wilson 95%) > reference_rate`, `(shrunk_rate - reference_rate) >= min_effect_size` (encolhimento Beta-Binomial com `prior_strength=10.0`) e presença de evidência pontual. Regras abaixo de `min_samples` são reportadas explicitamente em `insufficient_data_rules` e `evaluations`.
- **Consequências:** Reduz drasticamente falsos positivos em amostras pequenas; em uma única partida, regras com poucos eventos (como eco/force ou flashes) podem permanecer conservadoramente em `insufficient_data`.

---

## DEC-014: Win Probability tabular analítica inicial e priorização L6 em até 3 focos
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Sem corpus próprio rotulado para estimar uma tabela empírica por mapa, o motor já precisa filtrar `round_decided` e ranquear erros pelo impacto na chance de vitória.
- **Decisão:** Utilizar em `context.py` uma tabela determinística por `(focus_alive, opp_alive)` em `[0..5] x [0..5]` ajustada por bomba plantada (`±0.10`) e vantagem econômica (`±0.10`), definir `round_decided` para `WP <= 0.05`, `WP >= 0.95` ou pós-round, e limitar `priorities` aos Top 3 gargalos ordenados por `impact_score`.
- **Consequências:** Elimina distorções de saves/exit frags e clutches `1vX` desde a primeira versão do motor, permitindo recalibrar a tabela e os pesos futuramente via `ruleset_version` sem alterar o `MatchPayload`.

---

## DEC-015: Salvaguarda L2 para payloads JSON legados com `focus_disconnected=true` em 100% dos rounds
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Ao executar `cs2-agent diagnose samples/demo1.json` (um payload gerado antes da `DEC-011`), todos os 30 rounds continham `"focus_disconnected": true` apesar de o jogador foco ter participado ativamente dos 30 rounds. Como `context.py` usava `is_valid = not rnd.focus_disconnected`, 30/30 rounds foram excluídos e todas as 5 regras ficaram em `insufficient_data` (`0/0`).
- **Decisão:** Em `context.py`, adicionar detecção conservadora `_is_disconnect_flag_unreliable(payload)`: somente quando `len(rounds) >= 2`, `all(rnd.focus_disconnected)` for verdadeiro **e** o jogador foco possuir ações ativas (`shots`, `att`/`ast`/`flash_ast` em `kills`, `utility.by`, ou `first_dmg_by == "focus"`/`outcome == "win"` em `engagements`) em pelo menos `max(2, ceil(len(rounds) * 0.5))` rounds, os rounds são tratados como válidos e `engine.py` anexa um aviso explícito no `status_note` recomendando regerar o JSON a partir da `.dem`.
- **Consequências:** Payloads legados não zeram mais a análise L2–L6, desconexões parciais reais continuam sendo excluídas normalmente e jogadores genuinamente AFK sem ações ativas permanecem excluídos.

---

## DEC-016: Catálogo curado local versionado (`curated_catalog.json`) sem links inventados
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na Sprint 3, o sistema precisa associar diagnósticos a conteúdos curados do YouTube com timestamps e rotinas práticas, sem inventar URLs fictícias nem depender de banco de dados.
- **Decisão:** Armazenar o catálogo base em `src/cs2_agent/data/curated_catalog.json` validado por `CuratedCatalog` (`catalog_schema_version: "1.0.0"`, `extra="forbid"`), exigindo `url` válida (sem placeholders como `example.com` ou `dQw4w9WgXcQ`) apenas quando `kind == "video"`, iniciando a versão `0.1.0` com 11 rotinas/guias reais (`drill`/`guide`, `url: null`) e evoluindo na versão `0.2.0` com a inclusão de 16 vídeos reais curados do YouTube (total de 27 entradas).
- **Consequências:** Catálogo auditável em Git, editável sem alterar código e livre de links quebrados ou inventados.

---

## DEC-017: Separação entre `DiagnosticReport` (`1.0.0`) e `RecommendationReport` / `DiagnoseBundle`
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** O contrato `DiagnosticReport` (`1.0.0`) já possui validação estrita (`extra="forbid"`) e testes dedicados; embutir campos de recomendação diretamente nele quebraria a versão `"1.0.0"`.
- **Decisão:** Manter `DiagnosticReport` (`1.0.0`) intacto como saída padrão de `cs2-agent diagnose -o/--json`, criar `RecommendationReport` (`1.0.0`) e `DiagnoseBundle` (`1.0.0`) em `recommendations.py`, e expor tanto `--with-recommendations` em `diagnose` quanto o subcomando dedicado `cs2-agent recommend`.
- **Consequências:** Retrocompatibilidade total com consumidores de `MatchPayload` e `DiagnosticReport`, mantendo uma fronteira limpa e determinística entre diagnóstico e curadoria pedagógica.

---

## DEC-018: Padronização e desambiguação da saída textual da CLI (`diagnose` e `recommend`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na revisão visual da saída de `cs2-agent diagnose` e `cs2-agent recommend`, as colunas separadas `Rounds` e `Válidos` exibiam valores lado a lado (ex.: `15      15`) que podiam parecer duplicados, faltavam totais e taxa de vitória (`WR%`), a auditoria L5 não estava em formato tabular alinhado e a seção de recomendações embutida não tinha controle explícito de cabeçalho.
- **Decisão:** Sem alterar nenhum campo dos contratos JSON `1.0.0`, refinar `format_diagnostic_report` (`engine.py`), `format_recommendations` (`recommendations.py`) e `cli.py`:
  1. Exibir `Placar foco: <V>V-<D>D` no cabeçalho e renomear a seção para `=== Resumo por Lado (Time do Jogador Foco) ===` com coluna unificada `Vál/Tot`, colunas `Vit`, `Der`, `WR%` e linha `Total`.
  2. Alinhar `=== Resumo por Economia ===` (`Faixa`, `Rounds`, `Vit`, `Der`, `WR%`, `K`, `D` + `Total`) e `=== Auditoria de Regras (L5) ===` (`Regra`, `Status`, `Amostra`, `Mín`, `Motivo`).
  3. Padronizar severidades (`BAIXA`, `MÉDIA`, `ALTA`), indentação de evidências e adicionar `include_header` em `format_recommendations` (`False` quando embutido no `diagnose`, `True` no `recommend`).
- **Consequências:** Leitura mais clara e sem ambiguidades visuais no terminal mantendo 100% intactos os schemas e payloads JSON `1.0.0`.

---

## DEC-019: Resumo determinístico multi-partida (`MultiMatchSummary` `1.0.0`) com deduplicação por `(demo_sha256, focus_steamid)`
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Ao evoluir o fluxo de uso local para múltiplas demos, o usuário precisa consolidar K/D/A, win rate e recorrência de gargalos entre partidas sem depender de banco de dados e sem alterar os contratos `MatchPayload` (`1.0.0`) ou `DiagnosticReport` (`1.0.0`).
- **Decisão:** Implementar `src/cs2_agent/summary.py` e o subcomando `cs2-agent summary` aceitando arquivos JSON (`DiagnosticReport` ou `DiagnoseBundle`), diretórios (ignorando JSONs não-diagnósticos como `MatchPayload`) e padrões glob; ordenar canonicamente e deduplicar por `(demo_sha256, focus_steamid)` antes da agregação; e marcar como recorrentes apenas regras disparadas em `>= 2` partidas (`--min-recurrence`), expondo `MultiMatchSummary` (`summary_schema_version: "1.0.0"`, `extra="forbid"`).
- **Consequências:** Saída determinística byte-a-byte independente da ordem dos arquivos de entrada, segura contra dupla contagem de `*_diag.json` + `*_bundle.json` no mesmo diretório e pronta para alimentar futuras camadas de histórico.

---

## DEC-020: Planejamento da Sprint 4 — Camada de Leitura Contextual (`insights.py`, `ContextualInsightsReport` `1.0.0`)
- **Data:** 2026-12-12
- **Status:** Proposta / Planejada
- **Contexto:** Os diagnósticos globais (`DiagnosticReport`) e recomendações (`RecommendationReport`) já apontam o *que* melhorar e *como* treinar, mas ainda falta explicar *onde* e *em qual contexto situacional* da partida as falhas ou forças se concentram (lado `CT` vs `T`, economia + conversão pós-pistol nos rounds 2 e 14, e regiões `place`/`site`), sem introduzir banco de dados nem quebrar os contratos `1.0.0` vigentes.
- **Decisão:**
  1. Projetar `src/cs2_agent/insights.py` como função pura e determinística consumindo `MatchPayload` (`1.0.0`) + `DiagnosticReport` (`1.0.0`) e emitindo `ContextualInsightsReport` (`insights_schema_version: "1.0.0"`, `extra="forbid"`).
  2. Estruturar três dimensões contextuais com portões conservadores de amostra mínima: assimetria `CT` vs `T` (`>= 6` rounds válidos por lado), perfil econômico incluindo conversão pós-pistol (`R2` e `R14`), e hotspots por `last_place_name`/`bomb.site` (`>= 3` ocorrências elegíveis com evidências `(round, tick)` e exclusão de zonas vazias).
  3. Integrar de forma opcional na saída textual do `cs2-agent diagnose`, no `DiagnoseBundle` (campo opcional `insights: ContextualInsightsReport | None = None`) e em `cs2-agent schema --target insights`, mantendo `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`) rigorosamente intocados.
- **Consequências:** Acrescenta leitura tática/situacional auditável e reproduzível byte-a-byte sem gerar interpretações enganosas em amostras pequenas e com 100% de retrocompatibilidade nos contratos JSON existentes.

---

## DEC-021: Seletor determinístico por nickname/alias e validação de jogadores na demo (`players.py`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Informar `steamid64` manualmente a cada replay `.dem` gera atrito operacional e risco de erro silencioso (analisar ID inválido ou trocado). Era necessário suportar seleção amigável por nickname, alias local e escolha numerada antes do diagnóstico, sem banco de dados e sem alterar `MatchPayload` (`1.0.0`) ou `DiagnosticReport` (`1.0.0`).
- **Decisão:**
  1. Criar `src/cs2_agent/players.py` com `PlayerRosterEntry` (`extra="forbid"`), `PlayerResolutionError` (sempre anexando a tabela de jogadores da demo), `extract_players_from_payload`, `load_player_aliases` (JSON opcional via `--aliases` ou `CS2_AGENT_ALIASES`) e `resolve_player`.
  2. Adicionar `extract_players_from_demo` em `src/cs2_agent/parser.py` para extrair SteamID64, nick, lado inicial, K/D/A e rounds participados diretamente de `.dem` usando eventos de round/abates e apenas os ticks de `freeze_end`.
  3. Integrar `--player`, `--select-player`, `--aliases` e o subcomando `cs2-agent players` na CLI, seguindo precedência determinística: alias local (quando informado) → SteamID64 exato → nick exato (case-insensitive) → substring única (case-insensitive).
  4. Em caso de ambiguidade em modo interativo (`TTY`), exibir menu numerado no terminal; em modo não-interativo, ID inexistente ou ausência de match, falhar explicitamente listando os jogadores disponíveis na partida (nunca selecionando outro jogador por aproximação). Em `MatchPayload` `.json`, validar também se o jogador resolvido coincide com `meta.focus_steamid`.
- **Consequências:** Fluxo de entrada mais ergonômico pela CLI com validação antecipada contra demos reais, zero alteração nos contratos JSON `1.0.0` e sem necessidade de banco de dados ou interface web.

---

## DEC-022: Sinais diretos da `.dem` — utilitárias perdidas na morte e mortes durante recarga (`demo_signals.py`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Na inspeção das demos `.dem` reais (`de_cache` e `de_nuke`), identificou-se que o `MatchPayload` (`1.0.0`) não armazena o inventário de granadas no instante da morte nem eventos de `weapon_reload`/`item_equip`. Além disso, no Source 2/CS2, a propriedade `inventory` já é esvaziada no tick exato de `player_death` (`t`), preservando os itens no tick imediatamente anterior (`t - 1`).
- **Decisão:**
  1. Criar `src/cs2_agent/demo_signals.py` com extração leve direta do `.dem` (`extract_raw_demo_signals`) e análise pura/determinística (`analyze_demo_signals`), emitindo `DemoSignalsReport` (`demo_signals_schema_version: "1.0.0"`, `extra="forbid"`).
  2. **Utilitárias perdidas na morte:** ler `inventory` em `death_tick - 1` (fallback `death_tick`), contabilizar apenas utilitárias de combate (`flash`, `smoke`, `molotov`/`incendiary`, `he`; excluindo `decoy`, C4 e armas) em mortes válidas não pós-round, com portão conservador (`min_deaths_for_utility=8`, `utility_death_rate_threshold=0.45`, `min_utility_deaths_for_notable=4`).
  3. **Mortes durante recarga:** cruzar `weapon_reload` com `player_death` no mesmo round dentro da janela padrão `reload_window_s=2.2s`, invalidando quando houver `weapon_fire` (arma de fogo) ou `item_equip` intermediário (conclusão/cancelamento), com portão conservador (`min_reloads_for_signal=5`, `min_reload_deaths_for_notable=2`, `reload_death_rate_threshold=0.15`).
  4. Expor no subcomando `cs2-agent signals`, no `cs2-agent schema --target signals`, na saída textual do `cs2-agent diagnose` (quando entrada for `.dem` ou `--demo <arquivo.dem>` com SHA-256 compatível, respeitando `--no-context`) e como campo opcional retrocompatível `demo_signals` em `DiagnoseBundle`, preservando `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`) intactos.
- **Consequências:** Adiciona diagnóstico tático preciso sobre desperdício de utilitárias e exposição em recargas direto das demos reais sem quebrar contratos `1.0.0` nem introduzir banco de dados ou interface web.

---

## DEC-023: Sinais de dano e combate da `.dem` — ADR efetivo, hitgroups e faixas de distância (`combat_signals.py`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** `MatchPayload` (`1.0.0`) não armazena eventos individuais de `player_hurt` (dano em saúde/armadura, `hitgroup`) nem distâncias de `bullet_damage`, impedindo calcular ADR real, perfil de região corporal acertada e desempenho por distância sem quebrar o contrato `1.0.0`.
- **Decisão:**
  1. Criar `src/cs2_agent/combat_signals.py` com extração leve direta da `.dem` (`extract_raw_combat_signals`) e análise pura/determinística (`analyze_combat_signals`), emitindo `CombatSignalsReport` (`combat_signals_schema_version: "1.0.0"`, `extra="forbid"`).
  2. **ADR efetivo e troca de dano:** rastrear o HP restante por `(round, victim_sid)` no round para limitar o dano ao HP disponível (`dmg_health_effective`), evitando inflação por overkill (AWP/headshot), separando fogo amigo (`team_damage_dealt`) e calculando `adr`, `adr_taken` e `damage_diff_per_round` sobre rounds válidos (`min_rounds_for_adr=8`).
  3. **Distribuição por `hitgroup` e faixas de distância:** classificar regiões (`head`/`neck` → `head`, `chest`, `stomach`, `arms`, `legs`, `other`/`generic`), avaliar `head_hit_rate` e `legs_hit_rate` apenas sobre hits direcionados (`min_hits_for_hitgroup=15`) e cruzar com `bullet_damage.distance * 0.0254` nas faixas `<10m`, `10-25m` e `>25m` (`min_hits_per_distance_bucket=8`).
  4. Expor no subcomando `cs2-agent combat`, em `cs2-agent schema --target combat`, na saída textual do `cs2-agent diagnose` (`.dem` ou `--demo`, respeitando `--no-context`) e no campo opcional `combat_signals` de `DiagnoseBundle`.
- **Consequências:** Entrega métricas confiáveis de volume de dano, colocação/controle de mira e alcance de duelos mantendo `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`) 100% intocados, sem banco de dados ou interface web.

---

## DEC-024: Sinais econômicos individuais e gestão de kit de defuse da `.dem` (`economy_signals.py`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** O `MatchPayload` (`1.0.0`) agrega apenas `eq: {CT, T}` em `freeze_end`, sem capturar `balance` restante, `cash_spent_this_round`, sequência de derrotas (*loss bonus*), equipamento individual dos companheiros ao fim da janela de compra (`buytime_ended`) nem posse/tentativas de defuse kit (`has_defuser` / `bomb_begindefuse.haskit`).
- **Decisão:**
  1. Criar `src/cs2_agent/economy_signals.py` com extração leve direta da `.dem` (`extract_raw_economy_signals`) e análise pura/determinística (`analyze_economy_signals`), emitindo `EconomySignalsReport` (`economy_signals_schema_version: "1.0.0"`, `extra="forbid"`).
  2. **Economia individual e alinhamento:** avaliar o snapshot de `buytime_ended` (fallback `freeze_end`), calcular *loss bonus* via `CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveCTLoses`/`TerroristLoses` (`1400 + 500 * min(4, streak)`), e detectar `solo_force`, `underbuy_with_cash` e `unspent_half_end` sobre rounds válidos não-pistol (`min_non_pistol_rounds=8`, `misaligned_rate_threshold=0.15`, `min_misaligned_rounds_for_notable=2`).
  3. **Kit de defuse (CT):** medir posse de kit pelo foco e pelo time em compras CT elegíveis (`team_equip_total >= 12000` e foco com kit ou `balance >= 400`, `min_ct_buy_rounds_for_kit=6`), contabilizar rounds armados com `0` kits no time e deduplicar `bomb_begindefuse` no mesmo round por jogador para não inflar fake-defuses.
  4. Expor no subcomando `cs2-agent economy`, em `cs2-agent schema --target economy`, na saída textual do `cs2-agent diagnose` (`.dem` ou `--demo`, respeitando `--no-context`) e no campo opcional retrocompatível `economy_signals` de `DiagnoseBundle`.
- **Consequências:** Diagnóstico econômico individual e disciplinar de kit auditável direto das demos reais, com `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`) intactos, sem banco de dados ou interface web.

---

## DEC-025: Planejamento da Sprint 5 — Enriquecimento Complementar Opcional via Steam Web API (`SteamPlayerContext` `1.0.0`)
- **Data:** 2026-12-12
- **Status:** Aceita (implementada em `src/cs2_agent/steam.py`)
- **Contexto:** Os diagnósticos locais (`MatchPayload` + `DiagnosticReport` + módulos auxiliares da `.dem`) são totalmente autônomos offline, mas em análises assistidas o usuário pode desejar contextualizar o perfil público da conta Steam (apelido público, visibilidade, horas totais/recentes no CS2 e histórico público de banimentos VAC/Game Bans), sem depender da rede para rodar o sistema, sem persistência em banco de dados, sem interface web e sem alterar os contratos `1.0.0` existentes.
- **Decisão:**
  1. Projetar `src/cs2_agent/steam.py` (`SteamPlayerContext`, `steam_schema_version: "1.0.0"`, `extra="forbid"`), contendo: `steamid`, `persona_name`, `avatar_full`, `profile_url`, `visibility_state`, `playtime_forever_hours`, `playtime_2weeks_hours`, `vac_banned`, `game_bans`, `days_since_last_ban`, `status` (`"ok" | "partial" | "missing_key" | "private_profile" | "unavailable"`) e `note`.
  2. **Política offline-first e degradação graciosa:**
     - Somente realizar chamadas HTTP somente-leitura aos endpoints oficiais da Steam Web API (`ISteamUser/GetPlayerSummaries`, `IPlayerService/GetOwnedGames` para `appid=730` e `ISteamUser/GetPlayerBans`) quando houver chave explicitamente via `--steam-api-key` ou env `STEAM_API_KEY` (com opção `--no-steam` para suprimir mesmo se a env estiver definida).
     - Em ausência de chave (`missing_key`), perfil/jogos privados na Steam (`private_profile` / `partial`) ou timeout/erro HTTP/rede (`unavailable`), nunca abortar o diagnóstico local nem lançar exceção fatal — devolver sempre um `SteamPlayerContext` válido com `status` e `note` explicativos, omitindo/mascarando a chave da API de qualquer log, mensagem ou payload.
  3. **Determinismo na serialização e preservação dos contratos `1.0.0`:**
     - Sem timestamps dinâmicos (`fetched_at`) no schema estrito, arredondamento estável de horas (`round(minutes / 60.0, 1)`), URLs/strings normalizadas com `None` quando vazias e validação estrita `extra="forbid"`.
     - Manter `MatchPayload` (`1.0.0`) e `DiagnosticReport` (`1.0.0`) rigorosamente intocados; expor opcionalmente em `DiagnoseBundle` (`steam_context: SteamPlayerContext | None = None`) e no alvo `cs2-agent schema --target steam`.
- **Consequências:** Adiciona contexto complementar útil de conta quando autorizado e online, mantendo 100% de operação offline-first, segurança contra falhas externas/privacidade na Steam e retrocompatibilidade total com todos os contratos `1.0.0`.

---

## DEC-026: Consolidação multi-partida de sinais auxiliares no `summary` (`summary.py`)
- **Data:** 2026-12-12
- **Status:** Aceita
- **Contexto:** Após a adição das camadas auxiliares opcionais em `DiagnoseBundle` (`insights`, `demo_signals`, `combat_signals`, `economy_signals` e `steam_context`), o subcomando `cs2-agent summary` lia apenas `DiagnosticReport` (`load_diagnostic_reports`), descartando esses sinais complementares e podendo escolher arbitrariamente `*_diag.json` em vez de `*_bundle.json` quando ambos existissem para a mesma partida no mesmo diretório.
- **Decisão:**
  1. Preservar `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`) e `MultiMatchSummary` (`summary_schema_version: "1.0.0"`) totalmente retrocompatíveis, adicionando apenas o campo opcional `auxiliary_signals: AuxiliaryMultiMatchSummary | None = None` (`StrictModel`, `extra="forbid"`), que permanece `None` quando nenhuma partida traz camadas auxiliares.
  2. Adicionar `load_summary_input` / `load_summary_inputs` mantendo `load_diagnostic_report` / `load_diagnostic_reports` intactos; na ordenação canônica pré-deduplicação em `summarize_diagnostics`, ordenar também pela riqueza de camadas auxiliares e serialização canônica para que o `DiagnoseBundle` mais completo vença deterministicamente sobre um `DiagnosticReport` simples para o mesmo `(demo_sha256, focus_steamid)`, independentemente da ordem de entrada.
  3. Consolidar as camadas presentes com portões conservadores agregados (`CT`/`T >= 10` rounds válidos por lado, `hotspots >= 3` ocorrências, `eligible_deaths >= 10`, `eligible_reloads >= 8`, `ADR >= 10` rounds, `directed_hits >= 25`, `distance >= 10` acertos na faixa, `non_pistol >= 10` rounds, `ct_kit_eligible >= 8` rounds), explicitar dimensões abaixo do mínimo em `insufficient_data_notes`, e deduplicar `steam_profiles` por `steamid` preferindo `ok > partial > private_profile > missing_key > unavailable` sem timestamps dinâmicos.
  4. Expor a nova seção `=== Consolidação de Sinais Auxiliares ===` no `format_multi_match_summary()` (e no CLI `cs2-agent summary`) apenas quando `auxiliary_signals` existir, mantendo `--json` / `-o` limpos e determinísticos e atualizando `cs2-agent schema --target summary`.
- **Consequências:** Consolida tendências de contexto, utilitárias perdidas na morte, recarga, ADR efetivo/hitgroups/distância, economia individual/kit CT e contexto Steam em múltiplas partidas de forma determinística e retrocompatível, sem banco de dados ou interface web.







---

## DEC-027: Camada de persistência local em SQLite (`storage.py`, Sprint 6)
- **Data:** 2026-12-12
- **Status:** Aceita (implementada em `src/cs2_agent/storage.py`, Sprint 6)
- **Contexto:** O `summary` consolida arquivos JSON soltos em disco, o que dificulta histórico, filtros por jogador/mapa e uma futura interface web local. É necessário um armazenamento estruturado, local e sem dependências externas, sem alterar os contratos existentes.
- **Decisão:**
  1. Usar `sqlite3` da biblioteca padrão (zero dependências novas, offline-first) em `src/cs2_agent/storage.py`, com caminho padrão `.cs2_agent/history.db` e sobrescrita via `--db <caminho>`.
  2. Chave de idempotência/unicidade `(demo_sha256, focus_steamid, ruleset_version)`; colunas indexadas para consulta (`demo_sha256`, `focus_steamid`, `player_name`, `map`, `source`, `ruleset_version`, métricas de rounds e K/D/A, `triggered_rules_json`, `has_auxiliary_signals`) mais o payload JSON serializado (`DiagnoseBundle` ou `DiagnosticReport`).
  3. Upsert com precedência de riqueza: um `DiagnoseBundle` enriquecido atualiza um `DiagnosticReport` simples e nunca é rebaixado por ele, reutilizando o critério determinístico da `DEC-026`; resultado independente da ordem de ingestão.
  4. Consultas com ordenação canônica determinística; timestamps (se existirem) são apenas informativos e não influenciam regras de negócio, deduplicação ou agregações.
  5. Subcomandos planejados: `cs2-agent db ingest`, `cs2-agent db list` e `cs2-agent db summary` (este último reutiliza `summarize_diagnostics()` e emite o mesmo `MultiMatchSummary` `1.0.0`).
  6. Preservar integralmente `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `DiagnoseBundle` (`1.0.0`), `MultiMatchSummary` (`1.0.0`) e demais contratos; o banco apenas armazena JSONs já validados.
- **Consequências:** O banco passa a ser a fonte de verdade local para o histórico e para o `summary` histórico, e a base de leitura da futura interface web local. Esta decisão está implementada (`LocalMatchStore`, `cs2-agent db ingest|list|summary`, `tests/test_storage.py`); a ordem de comparação do upsert é `(riqueza, bundle antes de report, payload JSON canônico)`, `player_name` nunca regride para `None` e `ingested_at` é apenas informativo. A interface web continua fora do escopo.

---

## DEC-028: Interface web local sobre o SQLite (`web.py`, Sprint 7)
- **Data:** 2026-12-12
- **Status:** Aceita (implementada em `src/cs2_agent/web.py`, Sprint 7)
- **Contexto:** Com o histórico em SQLite (`DEC-027`), a leitura dos diagnósticos ainda depende de texto no terminal. Uma interface visual local facilita comparar partidas, filtrar por jogador/mapa e inspecionar evidências, sem abrir mão do princípio offline-first.
- **Decisão:**
  1. Servidor HTTP local com `http.server` / `ThreadingHTTPServer` da biblioteca padrão (zero dependências novas), bind padrão em `127.0.0.1:8765`, acionado por `cs2-agent web [--db ...] [--host 127.0.0.1] [--port 8765] [--no-open]`. Somente leitura: sem autenticação, sem escrita e sem acesso externo por padrão.
  2. Endpoints JSON `GET /api/matches`, `GET /api/matches/<demo_sha256>/<focus_steamid>` e `GET /api/summary`, lendo diretamente do `LocalMatchStore` e reutilizando `summarize_diagnostics()`; toda lógica estatística permanece no backend Python e o front-end apenas renderiza.
  3. Interface autocontida (HTML/CSS/JS vanilla embutidos), 100% offline e sem CDN externo; dados não confiáveis (nicks, zonas, notas) são escapados na renderização. Visão consolidada multi-partida com filtros e visão detalhada por partida (diagnóstico, contexto, sinais da demo, combate, economia/kit CT, recomendações e perfil Steam opcional).
  4. Preservar integralmente `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `DiagnoseBundle` (`1.0.0`), `MultiMatchSummary` (`1.0.0`) e os demais contratos `1.0.0`; respostas determinísticas, sem timestamps dinâmicos.
- **Consequências:** Visualização rica e local sem expor dados na rede nem depender de internet. Esta decisão está implementada (`WebDashboardServer`, `create_web_server`, `handle_api_request`, `cs2-agent web`, `tests/test_web.py`), com cabeçalho `Content-Security-Policy` restritivo (`default-src 'none'; connect-src 'self'`), zero URLs/CDNs externos e escape seguro via DOM (`textContent`/`createElement`).
- **Nota complementar (redesenho visual do front-end):** O HTML/CSS/JS embutido em `src/cs2_agent/web.py` é redesenhado de tabelas densas para um dashboard CS2 em tema escuro com sidebar de navegação/filtros, cards clicáveis e gráficos SVG nativos (`createElementNS` sobre o namespace padrão `http://www.w3.org/2000/svg`, sem bibliotecas ou CDNs externos). Endpoints `/api/*`, `storage.py`, `summary.py`, contratos JSON `1.0.0`, CSP restritivo e ausência de `innerHTML` permanecem integralmente preservados.
- **Nota complementar (padrões de UX para iniciantes):** Adoção de linguagem simples em português (mantendo siglas técnicas discretas em badges), tooltips curtos acessíveis por hover e teclado (`tabindex="0"`, `role="tooltip"`) e painel recolhível **"Entenda as métricas"** como apoio complementar, divulgação progressiva (banner **"Foco do Treino"** no topo da Visão Geral e aba inicial **"Resumo & Recomendações"** no detalhe da partida), estados acessíveis que combinam cor + símbolo + texto (nunca só cor), aviso acionável para múltiplos jogadores consolidados e agrupamento conceitual por perguntas com estados vazios guiados.
- **Nota complementar (consistência visual do dashboard):** Correção da escala de `svgRuleBar` na Visão Geral para usar a taxa observada real (`pooled_raw_rate`) contra a referência do ruleset (corrigindo barras em 100% fixo ou vazias em regras `OK` como `RULE-ECO-001` e `RULE-OPN-001`); banner **"Foco do Treino"** adaptativo quando há apenas 1 partida filtrada com gargalos disparados (aviso explícito de que recorrência exige `>= 2` partidas); glossário recolhido por padrão e grades equilibradas (`.grid-2` sem espaço vazio em card ímpar + lista de hotspots em 2 colunas); e alinhamento de cor/badge de status do Kit CT entre o KPI do topo e o bloco de Economia e utilitárias. Sem alterações em `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `storage.py`, `summary.py`, CSP ou ausência de `innerHTML`.
- **Nota complementar (sidebar sticky no desktop):** Remoção de `height: 100%` em `html,body` e ajuste da `.sidebar` para `position: sticky; top: 0; align-self: start; min-height: 100vh; max-height: 100vh; overflow-y: auto;`, garantindo que a sidebar acompanhe toda a rolagem no desktop sem alterar contratos `1.0.0`, `storage.py`, `summary.py`, CSP ou ausência de `innerHTML`. Em telas estreitas (`<= 900px`), a sidebar retorna ao fluxo normal preservando **"Entenda as métricas"** e o rodapé de status.

---

## DEC-029: Interface Web v1 em Python com NiceGUI (foco em Treinador Pessoal)
- **Data:** 2026-12-19
- **Status:** Aceita (implementada em `src/cs2_agent/coach_view.py` e `src/cs2_agent/nicegui_app.py`)
- **Contexto:** Embora o protótipo em `web.py` (HTML/CSS/JS vanilla embutido, `DEC-028`) seja útil como servidor leve e API JSON local, evoluir uma experiência rica de **treinador pessoal** (com gráficos interativos, drawer, abas, filtros reativos e estados vazios guiados) em JS/HTML concatenado dentro de uma string Python eleva o custo de manutenção. Uma stack JS separada (ex.: Next.js) adicionaria segundo runtime/toolchain (`node_modules`, build, proxy) desnecessário para a v1 local.
- **Decisão:**
  1. Adotar **NiceGUI** (`web = ["nicegui>=2.0"]` como dependência opcional em `pyproject.toml`) para a interface web da v1 em Python: comunidade ativa, componentes modernos (Quasar/Tailwind/ECharts embutidos) e manutenção integral dentro do próprio ecossistema Python, sem exigir toolchain Node.js. O núcleo offline-first do CLI (`parse`, `diagnose`, `summary`, `db`) continua funcionando sem NiceGUI.
  2. Separar a lógica de apresentação em `src/cs2_agent/coach_view.py` (módulo puro, testável sem subir servidor) e a camada UI em `src/cs2_agent/nicegui_app.py`, consumindo diretamente `LocalMatchStore` e `summarize_diagnostics()`. O servidor stdlib `web.py` (`DEC-028`) permanece preservado como fallback leve e API JSON (`/api/*`).
  3. **Diretrizes de produto (treinador pessoal, não relatório técnico):**
     - **Identidade obrigatória ("Quem sou eu"):** bloquear mistura silenciosa de múltiplos `focus_steamid` nos KPIs principais; quando houver `2+` jogadores no banco sem seleção explícita, exigir a escolha antes de exibir métricas individuais.
     - **Impacto individual em primeiro plano:** rebaixar taxa de vitórias (Win Rate) para contexto secundário de equipe e destacar trocas, duelos de abertura, dano por round (`ADR`) e economia.
     - **Navegação por sidebar com 6 seções de coach:** *Início do Coach*, *Plano de Treino*, *Combate & Mira*, *Economia & Granadas*, *Partidas* e *Leitura de Mapa / Rotação*.
     - **Copy humana e sem jargão de sistema:** substituir frases de log e rótulos crus (`Achados`, `Diagnóstico L5`, `Sinais da demo`, `Ruleset`) por diagnósticos curtos de treinador + ação prática para o próximo jogo; explicar `tick` claramente (round em destaque + frame/tick do replay); unificar Kit CT em Economia; e isolar metadados/auditoria L5 atrás de toggle discreto *"Dados brutos / auditoria"*.
  4. **Preservação integral dos contratos:** `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`), `DiagnoseBundle` (`1.0.0`), `MultiMatchSummary` (`1.0.0`), `storage.py`, `summary.py` e comandos `db` permanecem rigorosamente intactos.
- **Consequências:** Experiência moderna de treinador pessoal em Python puro, com menor atrito de manutenção na v1 e sem quebrar o funcionamento offline-first nem os contratos existentes.

---

## DEC-030: Arquitetura da v2 em Go + Wails + React/TypeScript/Vite (executável Windows `.exe`)
- **Data:** 2026-12-19
- **Status:** Aceita (superada pela promoção para a raiz na `DEC-031`)
- **Contexto:** A `v1.0.0-python` (`src/cs2_agent/`) entrega pipeline L0–L6 completo, persistência SQLite (`history.db`), API JSON local e interface NiceGUI, mas exige ambiente Python/venv instalado na máquina do usuário final. Para a **v2**, o objetivo é distribuir um executável Windows nativo (`.exe`) leve e autocontido, aproveitando o ecossistema maduro de Go para parsing de demos CS2 (`demoinfocs-golang`).
- **Decisão:**
  1. Isolar toda a **v2** na pasta `v2/`, mantendo `src/cs2_agent/` congelado na `v1.0.0-python` (nenhuma regra ou contrato `1.0.0` é quebrado).
  2. **Backend desktop em Go + Wails v2:** bindings nativos via `App`, leitura direta do SQLite `history.db` (tabela `matches` da `DEC-027`) usando driver puro em Go (`modernc.org/sqlite`, sem CGO) e módulo dedicado de ingestão/parser de demos CS2 (`v2/internal/parser`) orientado ao contrato `MatchPayload` (`1.0.0`).
  3. **Frontend em React + TypeScript + Vite + Tailwind CSS (`v2/frontend/`):** tipagem estrita espelhando os structs Go (`src/types/coach.ts`), sidebar colapsável, seletor obrigatório **"Quem sou eu"** (quando houver `2+` perfis), filtro de mapa e estados vazios acionáveis.
  4. **UX de coach sem ruído:** manter cada recomendação em formato curto (**1 causa**, **impacto no round** e **1 ação prática**), traduzir `tick` como `Round X · frame Y`, unificar Kit CT em Economia e esconder `IC95%`, auditoria L5 e JSON bruto atrás de drawers/accordions discretos.
  5. **Compatibilidade de contratos:** a v2 lê diretamente `MatchPayload` (`1.0.0`), `DiagnosticReport` (`1.0.0`) e `DiagnoseBundle` (`1.0.0`) já armazenados em `history.db`.
- **Consequências:** Permite evoluir um app desktop Windows (`.exe`) rápido e profissional em paralelo, mantendo a `v1.0.0-python` funcional e estável como referência.

---

## DEC-031: Promoção da v2 para a raiz do repositório e HUD tático em carvão/grafite quente
- **Data:** 2026-12-19
- **Status:** Aceita (implementada na raiz do repositório)
- **Contexto:** Com a `v1.0.0-python` congelada e preservada no histórico do Git (commit `52e668f`, tag `v1.0.0-python`), manter a v2 em subpasta (`v2/`) duplicava caminhos de build, Wails e documentação. Além disso, a interface inicial ainda tinha visual azulado predominante e expunha referências de `frame` nas visões principais.
- **Decisão:**
  1. Remover `src/`, `tests/` e `pyproject.toml` da árvore ativa e promover todo o conteúdo de `v2/` para a raiz (`main.go`, `app.go`, `go.mod`, `go.sum`, `wails.json`, `internal/`, `frontend/`, `build/`), atualizando `.gitignore` e `README.md`.
  2. **Paleta tática CS2 (100% offline/SVG):** adotar base carvão/grafite quente (`#121110`) com vinheta escura, névoa sutil e bordas em bronze/chumbo (`#c8a97e`), restringindo o azul-aço (`#5ea8e6`) exclusivamente a indicadores de **CT** e o âmbar/ouro (`#e5a93c`) a indicadores de **TR** e alertas de atenção.
  3. **Filtro de lado (`Geral | CT | TR`):** suportado no cabeçalho, no estado do frontend e nos métodos Go (`GetCoachOverview` / `GetMatchDetail`).
  4. **Situação + frequência no lugar de `frame` exposto:** em **Combate & Mira** e **Partidas**, agrupar ocorrências por `(regra, contexto)` exibindo frequência por round (ex.: `2x na partida · 0.08/round`) e lista de rounds (`R13, R18`). As referências brutas `Round X · frame Y` ficam recolhidas em `TechnicalAuditDrawer.rawMoments`.
  5. **Leitura de Mapa comparativa e Plano de Treino:** adicionar diagrama esquemático offline (`MapSchematic.tsx`) e cards comparativos entre múltiplas partidas por mapa, mantendo **Economia & Granadas** unificada e os links curados do YouTube abrindo externamente via `BrowserOpenURL`.
- **Consequências:** A raiz do repositório representa exclusivamente o aplicativo desktop oficial em Go + Wails + React, enquanto a v1 em Python continua acessível via `git checkout v1.0.0-python`.

---

## DEC-032: Ingestão nativa em Go com `demoinfocs-golang/v5` (`v5.3.0`), descompactação automática e tratamento limpo de falhas
- **Data:** 2026-12-20
- **Status:** Aceita (implementada em `internal/parser/` e `internal/store/ingest.go`)
- **Contexto:** A primeira tentativa de parser nativo com `demoinfocs-golang/v4` falhava com `insufficient buffer` em `sendtables2` nas demos mais recentes do CS2. Além disso, arquivos baixados da Valve e da FACEIT chegam compactados (`.dem.bz2`, `.dem.gz`, `.zip`), e panics internos do decoder não podem vazar stacktrace para a interface nem abortar a importação em lote.
- **Decisão:**
  1. Migrar o parser nativo para **`github.com/markus-wa/demoinfocs-golang/v5` (`v5.3.0`)** e remover completamente a dependência `v4` via `go mod tidy`.
  2. **Adaptação de API da `v5`:** substituir as chamadas removidas `Parser.ParseHeader()` e `Parser.Header()` por `RegisterNetMessageHandler` escutando `*msg.CDemoFileHeader` e `*msg.CSVCMsg_ServerInfo` (`m.GetMapName()`). Demais eventos (`RoundFreezetimeEnd`, `PlayerHurt`, `Kill`, `BombPlanted`, `RoundEnd`, `HitGroup`) e métodos de `common.Player` permanecem inalterados.
  3. **Descompactação automática (`internal/parser/extract.go`):** aceitar `.dem`, `.bz2` (`.dem.bz2` da Valve), `.gz` (`.dem.gz` da FACEIT) e `.zip` (com proteção contra *zip-slip* via `filepath.Base`), extraindo para pasta temporária com limpeza automática antes do parsing.
  4. **Sanitização de erros e isolamento em lote:** capturar panics em `ParseDemoFile` (`defer recover()`) registrando o stacktrace (`debug.Stack()`) apenas via `log.Printf` no backend e retornando mensagem curta legível para a UI via `sanitizeParseError`. Em `ImportDemoDirectory` (`IngestDemoDirectory`), isolar cada arquivo via `safeIngestDemoFile` para que falhas individuais sejam registradas em `IngestResult.Error` / `BatchIngestResult.Errors` sem interromper o restante da pasta.
- **Consequências:** Parsing nativo compatível com demos atuais do CS2, importação direta de arquivos compactados sem passos manuais externos e falhas isoladas sem stacktrace exposto ao usuário.

---

## DEC-033: Armazenamento nativo em `%APPDATA%\CS2Evolution\` (sem compatibilidade retroativa com Python / `.cs2_agent`)
- **Data:** 2026-12-20
- **Status:** Aceita (implementada em `internal/store/sqlite.go`, `internal/store/ingest.go`, `app.go` e `frontend/`)
- **Contexto:** Com o parser nativo em Go ativo, manter fallback para `.cs2_agent/history.db`, variável `CS2_AGENT_DB` e instruções de `cs2-agent db ingest` gerava acoplamento desnecessário com o legado Python e confusão sobre qual banco o app estava usando.
- **Decisão:**
  1. Remover a pasta local `.cs2_agent/` e eliminar qualquer referência a `.cs2_agent/history.db`, `CS2_AGENT_DB` e `cs2-agent db ingest` do código e da interface.
  2. Usar exclusivamente a pasta oficial do sistema operacional via `os.UserConfigDir()` (**`%APPDATA%\CS2Evolution\`** no Windows), criada automaticamente na inicialização por `EnsureDataLayout` / `OpenAndInitDB`.
  3. Salvar o resultado estruturado completo de cada demo como JSON em **`parsed/<sha256>.json`** e manter o índice SQLite em **`history.db`** na mesma pasta, com deduplicação por `demo_sha256`.
  4. Expor o binding `OpenDataDir` (abrindo a pasta oficial via `explorer` no Windows) e o fluxo nativo de UI (**Importar para o histórico**, **Importar pasta** e accordion **Onde encontrar suas demos?**).
- **Consequências:** Instalação limpa e autocontida, sem dependência do ambiente Python ou de caminhos relativos ao diretório de execução.

---

## DEC-034: Correção de crash em `Partidas → Detalhes`, persistência de jogador em `app_settings` e `ScopeBadge`
- **Data:** 2026-12-20
- **Status:** Aceita (implementada em `internal/store/sqlite.go`, `app.go` e `frontend/src/`)
- **Contexto:** Ao abrir **Partidas → Detalhes** em partidas importadas nativamente sem bloco de recomendações ou notas auxiliares, a tela ficava escura (desmontando o `#root`). Além disso, o usuário precisava reselecionar sua identidade (`focus_steamid`) ao reabrir o app e não havia indicador explícito do recorte ativo nas visões principais.
- **Decisão:**
  1. **Correção do crash de renderização (`null` → `[]`):** a causa raiz era a declaração de slices `nil` (`var ... []T`) em `GetMatchDetail` (`recs`, `combatNotes`, `economyNotes`, `mapNotes`, `sideBars`), serializadas pelo Go como JSON `null`, o que causava `TypeError` em `.length` / spread `[...]` no React. Todas as slices de `GetMatchDetail` e `GetCoachOverview` passaram a ser inicializadas como `[]T{}`.
  2. **Resiliência no frontend:** adicionado `ErrorBoundary` (`frontend/src/components/ErrorBoundary.tsx`) envolvendo a view principal e o detalhe de partida (exibindo erro e botão **Voltar para Partidas** em vez de desmontar o `#root`), além de proteções defensivas (`Array.isArray`, fallback de `tone`, `Number.isFinite`) em `App.tsx`, `CoachCards.tsx` e `MapSchematic.tsx`.
  3. **Persistência do jogador selecionado:** criada a tabela `app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)` em `OpenAndInitDB`, com helpers `GetPreferredPlayer` / `SetPreferredPlayer` no Go e bindings correspondentes em `app.go`. O frontend restaura automaticamente o `focus_steamid` salvo ao abrir (limpando caso não exista mais nas partidas) e atualiza a preferência a cada troca.
  4. **Clareza de escopo (`ScopeBadge`):** adicionado selo explícito no topo de **Visão Geral**, **Combate & Mira** e **Economia & Granadas** exibindo `Escopo: X partida(s) · Lado: Geral|CT|TR · Mapa: Todos|<mapa>`.
- **Consequências:** Navegação estável no detalhe de partidas, continuidade da identidade do jogador entre sessões e leitura inequívoca do recorte estatístico ativo.

---

## DEC-035: Aba de Táticas (Playbook independente com seed + CRUD no SQLite)
- **Data:** 2026-12-20
- **Status:** Aprovada / Planejada
- **Contexto:** Além da revisão retrospectiva de partidas, jogadores evoluem mais rápido quando consultam e mantêm um playbook tático organizado por mapa e situação sem depender de conexão externa ou de importar novas demos.
- **Decisão:**
  1. Criar um módulo offline independente de **Táticas (Playbook)** apoiado em nova tabela **`tactics`** no SQLite oficial (`%APPDATA%\CS2Evolution\history.db`).
  2. Popular dados base (*seed*) organizados por **mapa**, **lado** (`CT` / `TR`) e **categoria** (`Default`, `Spawn`, `Execute`, `Rush`, `Retake`, `Eco/Force`).
  3. Disponibilizar **CRUD completo** na interface para o usuário criar, editar e excluir suas próprias táticas personalizadas (preservando o funcionamento 100% offline e sem acoplar à ingestão de `.dem`).
- **Consequências:** O app deixa de ser apenas reativo pós-jogo e passa a funcionar também como caderno tático vivo antes das partidas.

---

## DEC-036: Perfil de jogador em 2 dimensões (afinidade automática + flag manual `IGL/Capitão`)
- **Data:** 2026-12-20
- **Status:** Aprovada / Planejada
- **Contexto:** Classificações rígidas de papel costumam errar em partidas de matchmaking/FACEIT e o papel de `IGL/Capitão` não é excludente nem detectável com segurança apenas por eventos de `.dem` (exige contexto de chamada/voz).
- **Decisão:**
  1. **Dimensão 1 — Afinidade automática via demos:** calcular deterministicamente o grau de proximidade entre **`AWPer`**, **`Rifler`** e **`Suporte`** com base em métricas reais das demos (uso de armas, suporte com utilitárias/flash, aberturas e trocas), conectando o perfil diretamente ao **Plano de Treino**.
  2. **Dimensão 2 — Flag manual opcional `IGL/Capitão`:** armazenar como preferência opcional do usuário em `app_settings` (independente e acumulável com `AWPer`/`Rifler`/`Suporte`), sem tentar inferir liderança automaticamente a partir da demo.
- **Consequências:** Recomendações de treino ficam mais aderentes ao estilo real do jogador sem gerar rótulos enganosos ou falsos positivos.

---

## DEC-037: Mapa de dano por região do corpo (`HitGroup`) em `Combate & Mira`
- **Data:** 2026-12-20
- **Status:** Aceita (implementada no Passo 3 — ver `DEC-039`)
- **Contexto:** Apenas `HS%` agregado não mostra com clareza se o jogador erra o *crosshair placement* acertando mais peito, estômago, braços ou pernas — e misturar dano de granada/molotov/queda distorce a leitura de mira.
- **Decisão:**
  1. Ampliar a leitura de `events.PlayerHurt` no parser nativo (`internal/parser/native.go`) para contabilizar **`Head`**, **`Chest`**, **`Stomach`**, **`Arms`** e **`Legs`**, filtrando **exclusivamente armas de fogo** (descartando granadas, molotov/incendiária, faca e dano de ambiente/queda).
  2. Renderizar em **Combate & Mira** uma **silhueta SVG autoral offline** com as porcentagens por região e suporte completo ao filtro de lado (**`Geral` | `CT` | `TR`**).
- **Consequências:** Diagnóstico visual imediato de altura de mira e consistência de spray, sem assets externos e sem poluição por dano não balístico.

---

## DEC-038: Evolução do motor de análise (impacto real de utilitárias/flash e fases do round)
- **Data:** 2026-12-20
- **Status:** Aceita (implementada no Passo 3 — ver `DEC-039`)
- **Contexto:** Contar apenas granadas perdidas na morte não diferencia quem realmente cria espaço com flashes/utilitárias de quem desperdiça recursos; igualmente, somar todas as mortes sem separar o relógio do round mistura erros de controle inicial com rotações ou pós-plant.
- **Decisão:**
  1. **Impacto real de utilitárias/flash:** expandir o motor nativo para medir **`enemies_flashed`**, **`team_flashed`** (incluindo duração/assistências de flash quando disponíveis) em conjunto com as sobras de utilitárias na morte.
  2. **Fases do round:** segmentar mortes e duelos por janela temporal do round — **Início (`1:55–1:35`)**, **Meio (`1:35–0:50`)** e **Final (`0:50–0:00`)** — para isolar erros de abertura, decisões de mid-round e disciplina de endgame/post-plant.
- **Consequências:** Análises mais profundas e acionáveis, separando claramente qualidade de utilitária e tomada de decisão em cada etapa do round.

---

## DEC-039: Conclusão do Passo 3 — Evolução do Motor de Métricas (`HitGroup`, Flash e Fases do Round)
- **Data:** 2026-12-20
- **Status:** Aceita (implementada em `internal/parser/native.go`, `internal/store/ingest.go`, `internal/store/sqlite.go` e `frontend/src/`)
- **Contexto:** Consolidar as evoluções planejadas em `DEC-037` e `DEC-038` no parser nativo `demoinfocs-golang/v5` (`v5.3.0`) sem quebrar JSONs já salvos em `%APPDATA%\CS2Evolution\parsed\` nem o índice SQLite `history.db`.
- **Decisão:**
  1. **Extração nativa no parser (`internal/parser/native.go`):**
     - `body_hitgroups` (`*SideBodyHitGroups`): 5 regiões agrupadas (`head`, `chest`, `stomach`, `arms`, `legs`), somando acertos e dano apenas de armas de fogo (`IsFirearmWeapon`: pistolas, SMGs, pesadas e rifles; ignora HE, molotov/incendiária, faca, zeus, equipamento e dano de mundo), separadas por `all` / `CT` / `TR`.
     - `flash_impact` (`*SideFlashMetrics`): `enemies_flashed` e `team_flashed` via `events.PlayerFlashed` (ignorando warmup, mortos e self-flash) e `flash_assists` via `events.Kill.AssistedFlash`, separados por lado.
     - `round_phases` (`*SideRoundPhases`): abates e mortes segmentados por `early` (`1:55–1:35`), `mid` (`1:35–0:50`) e `late` (`0:50–0:00` e pós-plant) medidos a partir de `events.RoundFreezetimeEnd`, separados por lado.
  2. **Compatibilidade segura com JSONs legados:** todos os novos campos usam `omitempty` em `ParsedPlayer` e ponteiros opcionais em `rawBundle` (`internal/store/sqlite.go`). Registros antigos sem esses blocos carregam sem erro com `HasData: false` e slices sempre inicializadas (`5` regiões / `3` fases).
  3. **Integração no backend (`internal/store/ingest.go` e `internal/store/sqlite.go`):** `buildNativeBundle` grava `body_hitgroups` e `round_phases` em `combat_signals` e `flash_impact` em `demo_signals`. `CoachOverview` expõe `hitgroupStats`, `flashSummary` e `roundPhases` respeitando os filtros de mapa e lado (`Geral | CT | TR`). Em `ComputeRoleAffinity`, o arquétipo **Suporte** passa a usar `enemiesFlashed` e `flashAssists` quando disponíveis (mantendo fallback `0` para demos antigas).
  4. **Novos cards no frontend (`frontend/src/`):**
     - `HitGroupBodyCard` (`frontend/src/components/HitGroupBodyCard.tsx`): silhueta SVG minimalista offline na paleta carvão/bronze colorida por intensidade, barras com `% de acertos` e `% de dano` e insight curto de altura de mira (em **Combate & Mira**).
     - `RoundPhasesCard` (`frontend/src/components/RoundPhasesCard.tsx`): abates, mortes, saldo e resumo entre `Início`, `Meio` e `Fim` (em **Combate & Mira**).
     - Card compacto **Flash & Utilitárias** em **Economia & Granadas** exibindo inimigos cegos, aliados cegos, assistências de flash e sobras na morte.
  5. **Limpeza de histórico e importação em lote de pasta (`internal/store/sqlite.go`, `internal/store/ingest.go`, `app.go`, `frontend/src/App.tsx`):**
     - `ClearMatchHistory(keepPreferences bool)`: apaga os registros de `matches` e os arquivos JSON em `parsed/`, respeitando `dbInitMu` (`sync.Mutex`) e `WAL` para evitar `SQLITE_BUSY`. Com `keepPreferences == true` (padrão da UI com confirmação em 2 cliques), preserva integralmente `tactics` (seed + personalizadas) e `app_settings` (`preferred_focus_steamid`, `is_igl`, etc.).
     - Importação em lote (`IngestDemoDirectory` + botões **Importar pasta inteira** / **Importar todos da pasta**): varre `.dem`, `.bz2`, `.gz` e `.zip` com isolamento de falhas por arquivo (`safeIngestDemoFile`) e exibe resumo ao final (importados, ignorados/duplicados e falhas com motivo curto sem stacktrace).
  6. **Validação:** `go test -v ./...` (`TestClassifyHitGroupAndFirearmFilter`, `TestClassifyRoundPhase`, `TestLegacyJSONFallbackSafe`, `TestHitGroupFlashAndRoundPhasesAggregation`, `TestClearMatchHistoryPreservesPreferencesAndTactics` e `TestIngestDemoDirectoryIsolatesFailures` cobrindo 5 formatos inválidos isolados) e `npm --prefix frontend run build` (`tsc --noEmit && vite build`) executados e aprovados.
- **Consequências:** Diagnóstico visual mais preciso de altura de mira, impacto real de utilitárias e desempenho por fase do round, além de reimportação limpa e ingestão em lote seguras sem perder táticas nem preferências.

---

## DEC-040: Passo 4 — Remoção da aba antiga de Movimentação e Quadro Tático 2D na aba Táticas
- **Data:** 2026-12-20
- **Status:** Concluída
- **Contexto:** A navegação principal ainda expõe uma aba antiga de **Movimentação** com utilidade limitada no momento, enquanto o estudo pré-jogo ganha muito mais clareza com um quadro tático visual integrado diretamente ao playbook offline da aba **Táticas**.
- **Decisão:**
  1. **Remoção da aba antiga de Movimentação:** retirar a aba da navegação principal para simplificar a experiência e evitar telas redundantes.
  2. **Registro do futuro módulo de alertas de rotação e melhores posições (reuso posterior):** preservar no roadmap a concepção de um módulo futuro focado em:
     - detecção determinística de atraso ou antecipação de rotação por mapa/lado;
     - recomendação de melhores posições e ângulos mais eficientes cruzados com zonas de risco e taxa de sobrevivência;
     - integração opcional futura sobre dados posicionais/ticks já extraídos pelo parser nativo.
  3. **Evolução da aba Táticas com sub-aba de Quadro Tático (Mapa / Posicionamento):**
     - radar 2D 100% offline (sem assets externos/CDN);
     - tokens arrastáveis representando jogadores **`1–5`** e **utilitárias** (smoke, flash, molotov, HE);
     - suporte a **passos / *keyframes*** persistidos em **JSON dentro do `history.db`** (vinculados à tática no SQLite);
     - **reprodução animada (`Play`)** interpolando os movimentos entre os passos gravados.
- **Consequências:** Navegação mais enxuta e focada no que entrega valor imediato, mantendo o escopo de rotações/posições documentado para retomada futura e elevando a aba **Táticas** a um quadro tático interativo 100% offline.

---

## DEC-041: Evolução do motor de métricas e `payload_json` sem migração de colunas SQLite
- **Data:** 2026-12-21
- **Status:** Concluída
- **Contexto:** Ampliar o diagnóstico individual (armas, economia, incentivos positivos e diversidade de achados) preservando compatibilidade total com `history.db` e `parsed/<sha256>.json` já existentes.
- **Decisão:**
  1. **Novos campos opcionais (`omitempty`) no `payload_json` e nos JSONs de `parsed/` (zero alteração de colunas em `matches`):**
     - `weapon_stats` com 7 categorias e mapa detalhado `by_weapon` (`CanonicalWeaponName`), alimentando **Armas & Dano** e **Melhor Arma por Mapa** (`BestByMap`, apenas quando o filtro de mapa está em *Todos*).
     - `buy_tiers` (`eco`, `force`, `full` por lado via `ClassifyBuyTier`) e `trade_summary` (`untraded_deaths`, `deaths`) gravados em `buildNativeBundle`.
     - `steamid64` opcional em `ParsedPositionEvent` para diferenciar mortes do jogador foco de demos legadas.
  2. **Sinais positivos e economia/granadas enriquecida (`internal/store/metrics_signals.go`):**
     - `PositiveSignals` (`MetricSignal`) exige limiares mínimos de amostra (sem elogios falsos), limita a 6 sinais (máximo 2 por categoria) e é exibido em `PositiveSignalsCard.tsx`.
     - `EconomyUtilitySummary` expõe `utilLostDeathRate`, `flashAssistsPerRound`, `ctKitRate`/`zeroTeamKitRounds` e `buyTiers` (com `lowSample`), exibido em `EconomyUtilityCard.tsx`.
  3. **Diversidade de padrões negativos:** `DiversifyCombatMoments` e `DiversifyCallouts` aplicam distribuição round-robin por categoria (`ruleId`/`category`) com teto `maxPerCategory` para impedir que um único gatilho (ex.: mortes sem troca) ocupe todos os slots.
  4. **Plano de Treino:** adicionada a trilha **Plano Geral** (fundamentos de qualquer função) ao lado das trilhas `AWPer`, `Rifler` e `Suporte`.
- **Consequências:** Maior riqueza analítica com fallback seguro para demos antigas (`HasData: false` / slices não-nulas) e zero migração destrutiva no SQLite.

---

## DEC-042: Separação entre `TacticalBoard.tsx` e `MovementHeatmapView.tsx` (Pontos de Morte)
- **Data:** 2026-12-21
- **Status:** Concluída
- **Contexto:** Misturar overlays de pontos reais de demos dentro do quadro de planejamento tático poluía a interface e gerava acoplamento desnecessário.
- **Decisão:**
  1. Manter `TacticalBoard.tsx` exclusivo para planejamento manual offline (tokens `1–5`, utilitárias, *keyframes*, `board_json` e `Play/Pause`).
  2. Reativar a visão analítica dedicada em `MovementHeatmapView.tsx` (renomeada na UI para **Pontos de Morte**, preservando a chave interna `"movimentacao"`), usando projeção oficial `WorldToRadar` (`1024×1024`) sobre os 5 PNGs em `frontend/public/radars/`.
  3. Ativar filtro estrito **Só minhas** por padrão quando houver `steamId` nas mortes, exibir contador exato e aviso discreto quando demos legadas sem `steamId` forem excluídas (`LegacyDemosWithoutSteamID`), e mostrar recorte `CT`/`TR` + andar (`Lower`/`Upper` no `de_nuke`) nos clusters.
- **Consequências:** Fluxos de planejamento tático e análise de quedas reais permanecem desacoplados e mais legíveis.

---

## DEC-043: Onda 1 — Índices SQLite, fim da dupla leitura de `payload_json`, cache de radar e limpeza
- **Data:** 2026-12-21
- **Status:** Concluída
- **Contexto:** Auditoria técnica identificou dupla leitura de `payload_json` em `GetCoachOverview`, varredura em memória em `GetMatchDetail`, ausência de índices secundários em `matches`, re-unmarshal total de `parsed/*.json` em `GetMapMovementPoints` e código morto acumulado.
- **Decisão:**
  1. Criar índices secundários sem alterar colunas: `idx_matches_player_map ON matches(focus_steamid, map)` e `idx_matches_map_lower ON matches(LOWER(map))`.
  2. Substituir `fetchRows(db, "", "")` em `GetCoachOverview` por `fetchPlayerIdentities` (sem ler `payload_json`) e buscar `GetMatchDetail` diretamente por `fetchMatchRow` (`demo_sha256`, `focus_steamid`, `ruleset_version`).
  3. Em `map_overviews.go`, usar `parsedPositionsOnly` (ignora `players`) com cache em memória invalidado por `modTimeNano`/`size`; ao filtrar 1 `demoSHA256`, projetar apenas a partida alvo.
  4. Em `app.go`, centralizar `resolveDBPath()`; em `App.tsx`, isolar `fetchDatabaseStatus()` em `useEffect` próprio (`[prefsReady, reloadToken]`).
  5. Remover código morto confirmado: `primaryWeaponCategory`, `CrosshairTickIcon`, `MapStatRow`/`MapComparisons`/`MapSideBars`/`MapTeamNotes`/`TickExplanation`/`DemoInspection`, `GetMapRadarPoints` e `InspectDemoPath`.
- **Consequências:** `BenchmarkGetCoachOverview` caiu de **8,26 ms / 1,90 MB / 4.436 allocs** para **6,65 ms / 0,59 MB / 2.887 allocs** (**−68,9% de memória alocada**).

---

## DEC-044: Onda 2 — Pool `*sql.DB` persistente e fatiamento de `sqlite.go` e `App.tsx`
- **Data:** 2026-12-21
- **Status:** Concluída
- **Contexto:** Mesmo após a Onda 1, `OpenAndInitDB` ainda abria, configurava `PRAGMA`s e fechava o SQLite a cada chamada, enquanto `sqlite.go` (`3.203` linhas) e `App.tsx` (`2.113` linhas) concentravam responsabilidades demais.
- **Decisão:**
  1. Introduzir pool thread-safe por caminho absoluto em `internal/store/db.go` (`getSharedDB`, `CloseDB`, `CloseAllDBs`), mantendo `OpenAndInitDB` standalone para chamadores que fecham manualmente o handle. Conectar `CloseAllDBs()` ao `OnShutdown` do Wails em `app.go`/`main.go`.
  2. Fatiar `internal/store/sqlite.go` em 6 módulos coesos (sem alterar símbolos exportados nem contratos JSON): `types.go`, `db.go`, `overview.go`, `match_detail.go`, `role_profile.go` e `weapons_report.go`.
  3. Fatiar `frontend/src/App.tsx` (`2.113` → `727` linhas) extraindo `frontend/src/components/views/`: `shared.tsx`, `OverviewSection.tsx`, `TrainingSection.tsx`, `CombatSection.tsx`, `EconomySection.tsx`, `MatchesSection.tsx` e `MatchDetailView.tsx`, sem mudar visual nem alterar `TacticalBoard.tsx`, `MovementHeatmapView.tsx` ou `internal/parser/native.go`.
  4. Registrar `t.Cleanup(CloseAllDBs)` / `b.Cleanup(CloseAllDBs)` **após** `t.TempDir()`/`b.TempDir()` nos testes Go para evitar lock de arquivo no Windows.
- **Consequências:** `BenchmarkGetCoachOverview` caiu de **6,65 ms / 0,59 MB / 2.887 allocs** para **2,22 ms / 0,58 MB / 2.657 allocs** (**3,7× mais rápido** que a linha de base de `8,26 ms`).
