# Regras Determinísticas e Calibração

> **Versão ativa (v2 Go, `ruleset_version: "2.0.0-native"`):** implementada em `internal/parser/native.go`, `internal/store/ingest.go` e `internal/store/metrics_signals.go`.
>
> A seção da **v1 Python (`0.1.0` / `demoparser2`)** foi movida para o final deste documento como **Arquivo Histórico (tag `v1.0.0-python`)** para não conflitar com os limiares reais do motor Go atual.

---

## Motor Ativo — v2 Go (`ruleset_version: "2.0.0-native"`)

### Regras de alerta (padrões negativos) em `internal/store/ingest.go`
| ID | Categoria | Gatilho e amostra mínima |
| :--- | :--- | :--- |
| `RULE-TRD-001` | `trocas` | `deaths >= 6` e `untraded_deaths / deaths >= 0.55` (`high` se `>= 0.72`; janela de troca `4s`). |
| `RULE-OPN-001` | `abertura` | `openK + openD >= 4` e `openD - openK >= 2`. |
| `RULE-ECO-001` | `economia` | `econ_rounds >= 6` e `misaligned_buys / econ_rounds >= 0.30`. |

- **Diversificação (`internal/store/metrics_signals.go`):** `DiversifyCombatMoments` limita a `12` ocorrências com no máximo `3` por categoria em round-robin determinístico; `DiversifyCallouts` aplica teto `maxPerCategory = 2`.

### Sinais positivos (`BuildPositiveSignals` — `internal/store/metrics_signals.go`)
Limite de **6 sinais** e **máximo de 2 por categoria**, bloqueando amostras abaixo de `minSample`:
| ID | Categoria | Limiar e amostra mínima |
| :--- | :--- | :--- |
| `POS-OPN-001` | `abertura` | `openK + openD >= 6`, `openK - openD >= 2`, taxa `>= 58%`. |
| `POS-WPN-001` | `arma` | `kills >= 6` e (`HS% >= 45%` com `K/D >= 1.0`, ou `K/D >= 1.35`). |
| `POS-TRD-001` | `trocas` | `trade_deaths >= 8` e taxa trocada `>= 55%`. |
| `POS-UTL-001` | `utilitarias` | `eligible_deaths >= 8` e morte com utilitária sobrando `<= 25%`. |
| `POS-FLS-001` | `flash` | `valid_rounds >= 10` e (`flash_assists >= 3` com `>= 0.12/rd` e baixo fogo amigo, ou `enemies_flashed >= 10` com `>= 0.45/rd`). |
| `POS-KIT-001` | `economia` | Lado CT/Geral, `ct_buy_rounds >= 6`, posse `>= 70%` e `zero_team_kit_rounds == 0`. |
| `POS-ECO-001` | `economia` | `eco + force >= 4` rounds e (`ADR >= 65` com `K/D >= 0.85`, ou `winRate >= 45%`). |
| `POS-PHS-001` | `fases` | Fase (`early`/`mid`/`late`) com `kills + deaths >= 6`, saldo `>= +3` e taxa `>= 62%`. |

### Classificações do parser (`internal/parser/native.go`)
- **`buy_tiers` (`ClassifyBuyTier`):** `eco` `< $1.700`; `full` CT `>= $3.800` / TR `>= $3.400`; intermediário `force`. Em `BuyTierRow`, `lowSample = true` quando `roundsPlayed > 0 && roundsPlayed < 3`.
- **`body_hitgroups` (`IsFirearmWeapon` + `ClassifyHitGroup`):** apenas armas de fogo (ignora HE, molotov/incendiária, faca, zeus e dano de mundo) agrupadas em `head`, `chest`, `stomach`, `arms` e `legs`.
- **`round_phases` (`ClassifyRoundPhase`):** `early` (`0–20s` / `1:55–1:35`), `mid` (`20–65s` / `1:35–0:50`), `late` (`>= 65s` / `0:50–0:00`).
- **Higiene de eventos:** `IsValidEnemyKill` descarta team kills e suicídios antes de contabilizar kills/assists; `events.MatchStart` reinicia acumuladores quando `RoundsTotal <= 2` (knife round / restart inicial); `MaxPositionEvents = 600` com flag `positions_truncated` e `is_truncated` quando aplicável.
- **Perfil de estilo (`ComputeRoleAffinity`):** estimativa heurística normalizada (`AWPer`/`Rifler`/`Suporte`, soma 100%) — na UI exibe aviso de **amostra curta** quando `< 3` partidas.

---

## [Arquivo Histórico — v1 Python (tag `v1.0.0-python`)] `ruleset_version: "0.1.0"`

> As notas abaixo pertencem exclusivamente ao pipeline legado em Python (`demoparser2==0.42.2`, `src/cs2_agent/`), preservado apenas na tag Git `v1.0.0-python`.

### Portões Estatísticos Legados (L4–L6)
- **Taxa com encolhimento Beta-Binomial (L4):** `shrunk_rate = (hits + alpha0) / (eligible + prior_strength)`, onde `alpha0 = reference_rate * prior_strength` e `prior_strength = 10.0`.
- **Intervalo de Confiança de Wilson (95%, `z = 1.96`):** evita disparos com amostras pequenas ou extremas.
- **Disparo simultâneo (L5):** `eligible >= min_samples`, `ci_low > reference_rate`, `shrunk_rate - reference_rate >= min_effect_size`, e `len(evidence) >= 1`.

### Registro de Regras Legadas (`ruleset_version: "0.1.0"`)
| ID da Regra | Fundamento | Elegibilidade | `min_samples` | `reference_rate` | `min_effect_size` | Evidência (`round`, `tick`) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: |
| `RULE-MOV-001` | `counter_strafe` | Rifles, `!duck`, `!air`, `enemy_in_fov`, `!round_decided`; erro se `spd_min / spd_max_wpn > 0.37` | 20 | 22% | +10 p.p. | Sim |
| `RULE-TRD-001` | `trading` | Mortes em `[freeze_end, end]`, `!round_decided`, `!clutch_1vx`, não `eco`; erro se sem trade em `<= 5.0s` | 8 | 55% | +12 p.p. | Sim |
| `RULE-OPN-001` | `opening_duels` | Primeira morte do round em `full_buy`, `force` ou `pistol`; erro se foco perdeu | 6 | 50% | +15 p.p. | Sim |
| `RULE-UTL-001` | `utility_flash` | Flashes em round válido; erro se `team_blind_s >= 1.0s` | 6 | 12% | +10 p.p. | Sim |
| `RULE-ECO-001` | `economy_discipline` | Foco em `eco`/`force` contra `full_buy`/`anti_eco`; erro se morte precoce (`<= 25s`) sem impacto | 5 | 25% | +15 p.p. | Sim |

### Notas de Calibração Legadas (`demoparser2==0.42.2`)
- `round_start` / `round_end` eram sintéticos fora de `list_game_events()`; `round_announce_match_start` ocorria no `freeze_end` do Round 1.
- `is_connected == 0` (`PlayerConnectedState`) indicava jogador conectado.
- `bomb_planted.site` vinha como índice numérico de entidade no Source 2, exigindo mapa via `user_last_place_name`.
