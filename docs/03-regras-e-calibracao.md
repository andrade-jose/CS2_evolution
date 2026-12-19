# Regras Determinísticas e Calibração

> **Status:** Sprint 2 implementada (`ruleset_version: "0.1.0"`) — portões conservadores, agregações L4 e 5 regras determinísticas ativas.

## Princípios do Motor Conservador
1. **Conservadorismo acima de cobertura:** é preferível omitir um diagnóstico duvidoso do que gerar um falso positivo que reduza a confiança do jogador.
2. **Contexto de round e economia:** toda regra deve considerar a situação do round antes de pontuar ou sinalizar um gargalo:
   - `pistol`: rounds de pistola com dinâmica própria.
   - `eco`: rounds sem investimento significativo, onde duelos desfavoráveis podem ser esperados.
   - `force`: compras forçadas ou semi-buy.
   - `full_buy`: rounds armados completos, base principal para comparações consistentes.
3. **Filtros de elegibilidade:** excluir rounds inválidos, desconexões, pausas técnicas, rounds já decididos (ex.: caça pós-plant sem impacto) ou amostras insuficientes.
4. **Evidências auditáveis:** nenhum diagnóstico pode ser emitido sem apontar ao menos uma ocorrência concreta com `round` e `tick`.
5. **Política de prioridade:** limitar a saída final aos gargalos mais claros e recorrentes, evitando sobrecarga de alertas ao jogador.

## Portões Estatísticos e Fórmula de Impacto (L4–L6)
- **Taxa com encolhimento Beta-Binomial (L4):** `shrunk_rate = (hits + alpha0) / (eligible + prior_strength)`, onde `alpha0 = reference_rate * prior_strength` e `prior_strength = 10.0`.
- **Intervalo de Confiança de Wilson (95%, `z = 1.96`):** evita disparos com amostras pequenas ou extremas.
- **Disparo simultâneo (L5):** uma regra só entra em `findings` se cumprir os 4 critérios ao mesmo tempo:
  1. `eligible >= min_samples` (caso contrário vai para `insufficient_data`);
  2. `ci_low > reference_rate`;
  3. `shrunk_rate - reference_rate >= min_effect_size`;
  4. `len(evidence) >= 1` com `(round, tick)` auditáveis.
- **Win Probability Tabular (L2) e Impacto (L6):** tabela base 5v5 por `(focus_alive, opp_alive)` ajustada por bomba plantada (`±0.10`) e faixa econômica (`anti_eco +0.10`, `eco -0.10`). O ranqueamento usa `impact_score = mean_wp_swing_lost * (hits / rounds_valid) * confidence * trainability`, exibindo no máximo 3 prioridades (`priorities`).

## Registro de Regras e Limiares (`ruleset_version: "0.1.0"`)
| ID da Regra | Fundamento | Elegibilidade | `min_samples` | `reference_rate` | `min_effect_size` | Evidência (`round`, `tick`) | Status |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :--- |
| `RULE-MOV-001` | `counter_strafe` | Rifles (`ak47`, `m4a1`, `m4a1_silencer`, `famas`, `galilar`, `aug`, `sg553`), `!duck`, `!air`, `enemy_in_fov`, `!round_decided`, round válido; erro se `spd_min / spd_max_wpn > 0.37` (`0.34 + 0.03`) | 20 | 22% | +10 p.p. | Sim | Ativa (`0.1.0`) |
| `RULE-TRD-001` | `trading` | Mortes do foco em `[freeze_end, end]`, round válido, `!round_decided`, `!clutch_1vx`, não `eco`; erro se killer não morrer para aliado em `<= 5.0s` | 8 | 55% | +12 p.p. | Sim | Ativa (`0.1.0`) |
| `RULE-OPN-001` | `opening_duels` | Primeira morte do round (`[freeze_end, end]`) envolvendo o foco em `full_buy`, `force` ou `pistol`, round válido; erro se foco perdeu | 6 | 50% | +15 p.p. | Sim | Ativa (`0.1.0`) |
| `RULE-UTL-001` | `utility_flash` | Flashes do foco em round válido e `!round_decided`; erro se `team_blind_s >= 1.0s` | 6 | 12% | +10 p.p. | Sim | Ativa (`0.1.0`) |
| `RULE-ECO-001` | `economy_discipline` | Rounds válidos onde foco está em `eco`/`force` contra `full_buy`/`anti_eco`; erro se morte precoce (`<= 25s` pós-`freeze_end`), `!clutch_1vx`, sem kill/assist prévio e sem troca | 5 | 25% | +15 p.p. | Sim | Ativa (`0.1.0`) |

## Notas de Calibração e Elegibilidade de Rounds (Demos Reais)
Observações obtidas diretamente na inspeção de demos oficiais da Valve (`samples/demo1.dem`, `de_cache`, `patch_version: 14201`, `valve_demo_2`) com `demoparser2==0.42.2`:
- **Eventos sintéticos fora de `list_game_events()`:** `round_start` e `round_end` são reconstruídos internamente pelo `demoparser2` e não aparecem na lista retornada por `list_game_events()` (que lista apenas eventos brutos como `round_prestart`, `round_poststart`, `round_freeze_end`, `round_officially_ended`). O coletor L0 deve consultar explicitamente esses eventos sintéticos.
- **Marcador `round_announce_match_start` no `freeze_end` do Round 1:** em demos oficiais da Valve, o Round 1 inicia em `round_start` (`tick 65`) e `begin_new_match` (`tick 66`), enquanto `round_announce_match_start` dispara somente no `round_freeze_end` (`tick 1761`). O filtro de pré-partida (warmup e knife round) deve descartar apenas rounds cujo encerramento (`round.end`) seja menor ou igual a `match_start_tick`, preservando integralmente o Round 1.
- **Velocidade `NaN` em ticks esparsos:** ao consultar `parse_ticks(..., ticks=...)` em conjunto esparso de ticks, `velocity_X` e `velocity_Y` em `t-1` podem retornar `NaN`. Esses valores não podem virar `0.0` silenciosamente (o que distorceria `spd_min` para counter-strafe); deve-se usar velocidade derivada de `(X, Y)` entre `t-2` e `t-1` ou omitir `t-1` quando não houver dado finito.
- **Enum `PlayerConnectedState` em `is_connected`:** no `demoparser2==0.42.2`, `is_connected` vem como inteiro `uint32` onde `0` significa `PlayerConnected` (conectado) e valores `!= 0` representam estados não conectados/em transição. Converter `0` via `bool(0)` marca falsamente todos os rounds como `focus_disconnected=true`.
- **Bombsite numérico em `bomb_planted`:** no Source 2, o campo `site` de `bomb_planted` traz o índice numérico da entidade (ex.: `337` / `336`), não `"A"` / `"B"`. O bombsite pode ser resolvido com segurança a partir de `user_last_place_name` (`BombsiteA` / `BombsiteB`) do plantador, combinado a um mapa de `site_id -> "A" | "B"` construído por partida (e fallback `null` quando desconhecido).
- **Salvaguarda L2 para payloads JSON legados (`focus_disconnected` em 100% dos rounds):** payloads gerados antes da correção `DEC-011` (como `samples/demo1.json`) podem trazer `focus_disconnected: true` em todos os rounds mesmo com o jogador ativo durante a partida. A camada L2 (`context.py`) recupera os rounds como válidos apenas quando **todos** os rounds estão marcados como desconectados **e** há atividade ativa (`shots`, abates/assistências, `utility` ou abertura em `engagements`) em pelo menos 50% dos rounds (`>= 2`), emitindo aviso explícito em `status_note`.



