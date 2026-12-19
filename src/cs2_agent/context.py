"""Camada L2: contexto de round, classificação econômica e Win Probability tabular."""

from __future__ import annotations

import math
from dataclasses import dataclass

from cs2_agent.diagnostic_schema import RoundType
from cs2_agent.schema import KillEvent, MatchPayload, RoundInfo, Side

# Tabela base determinística P(vitória | focus_alive, opp_alive) para 5v5 simétrico em estado neutro.
_BASE_WP_TABLE: dict[tuple[int, int], float] = {
    (5, 5): 0.50,
    (5, 4): 0.72,
    (5, 3): 0.88,
    (5, 2): 0.96,
    (5, 1): 0.99,
    (4, 5): 0.28,
    (4, 4): 0.50,
    (4, 3): 0.69,
    (4, 2): 0.86,
    (4, 1): 0.97,
    (3, 5): 0.12,
    (3, 4): 0.31,
    (3, 3): 0.50,
    (3, 2): 0.67,
    (3, 1): 0.88,
    (2, 5): 0.04,
    (2, 4): 0.14,
    (2, 3): 0.33,
    (2, 2): 0.50,
    (2, 1): 0.72,
    (1, 5): 0.01,
    (1, 4): 0.03,
    (1, 3): 0.12,
    (1, 2): 0.28,
    (1, 1): 0.50,
}

_ECO_MAX_EQ = 7500
_FORCE_MAX_EQ = 18499
_PISTOL_MAX_EQ = 4500


def _raw_equip_bucket(eq: int) -> RoundType:
    if eq <= _ECO_MAX_EQ:
        return "eco"
    if eq <= _FORCE_MAX_EQ:
        return "force"
    return "full_buy"


def classify_round_type(round_n: int, focus_eq: int, opp_eq: int) -> tuple[RoundType, RoundType]:
    """Classifica o tipo de round (pistol, eco, force, full_buy, anti_eco) para foco e oponente."""
    if round_n in (1, 13) or (focus_eq <= _PISTOL_MAX_EQ and opp_eq <= _PISTOL_MAX_EQ and round_n in (1, 13, 25)):
        return ("pistol", "pistol")

    focus_base = _raw_equip_bucket(focus_eq)
    opp_base = _raw_equip_bucket(opp_eq)

    focus_type: RoundType = (
        "anti_eco" if focus_base == "full_buy" and opp_base == "eco" else focus_base
    )
    opp_type: RoundType = (
        "anti_eco" if opp_base == "full_buy" and focus_base == "eco" else opp_base
    )
    return (focus_type, opp_type)


def estimate_win_probability(
    focus_alive: int,
    opp_alive: int,
    *,
    bomb_planted: bool,
    focus_side: Side,
    focus_round_type: RoundType,
) -> float:
    """Estima Win Probability tabular do lado do jogador foco em [0.0, 1.0]."""
    fa = max(0, min(5, int(focus_alive)))
    oa = max(0, min(5, int(opp_alive)))

    if fa == 0 and oa == 0:
        return 0.50
    if oa == 0:
        # Todos os oponentes eliminados: se foco é T e bomba já estava plantada ou não, T vence;
        # se foco é CT e bomba está plantada, ainda precisa defusar.
        if bomb_planted and focus_side == "CT":
            return 0.92
        return 1.0
    if fa == 0:
        if bomb_planted and focus_side == "T":
            return 0.08
        return 0.0

    wp = _BASE_WP_TABLE.get((fa, oa), 0.50)

    if bomb_planted:
        wp += 0.10 if focus_side == "T" else -0.10

    if focus_round_type == "anti_eco":
        wp += 0.10
    elif focus_round_type == "eco":
        wp -= 0.10

    return round(max(0.005, min(0.995, wp)), 4)


def is_round_decided(wp: float, *, low: float = 0.05, high: float = 0.95) -> bool:
    """Indica se o round já estava praticamente decidido antes da ação."""
    return wp <= low or wp >= high


@dataclass(frozen=True)
class RoundContext:
    """Retrato contextual L2 de um round."""

    round_info: RoundInfo
    focus_side: Side
    opp_side: Side
    focus_eq: int
    opp_eq: int
    focus_round_type: RoundType
    opp_round_type: RoundType
    is_valid: bool
    plant_tick: int | None
    focus_won: bool


@dataclass(frozen=True)
class KillContext:
    """Abate enriquecido com contexto L2 (vivos, clutch, WP antes/depois, round_decided)."""

    kill: KillEvent
    round_ctx: RoundContext
    is_post_round: bool
    focus_alive_before: int
    opp_alive_before: int
    focus_alive_after: int
    opp_alive_after: int
    victim_side: Side
    is_clutch_1vx: bool
    bomb_planted_at_t: bool
    wp_before: float
    wp_after: float
    wp_swing: float
    round_decided: bool
    is_opening_kill: bool


@dataclass
class MatchContext:
    """Contexto completo L2 da partida para uso das camadas L3–L6."""

    rounds: dict[int, RoundContext]
    kills: list[KillContext]
    kills_by_round: dict[int, list[KillContext]]
    disconnect_flag_overridden: bool = False

    def alive_counts_at_tick(self, round_n: int, tick: int) -> tuple[int, int]:
        """Retorna (focus_alive, opp_alive) imediatamente antes de qualquer morte no tick."""
        rnd_ctx = self.rounds.get(round_n)
        if rnd_ctx is None:
            return (5, 5)
        rnd_kills = self.kills_by_round.get(round_n, [])
        if not rnd_kills:
            return (5, 5)

        focus_alive = rnd_kills[0].focus_alive_before
        opp_alive = rnd_kills[0].opp_alive_before
        for kctx in rnd_kills:
            if kctx.kill.t >= tick:
                break
            focus_alive = kctx.focus_alive_after
            opp_alive = kctx.opp_alive_after
        return (focus_alive, opp_alive)

    def is_decided_at_tick(
        self,
        round_n: int,
        tick: int,
        *,
        low: float = 0.05,
        high: float = 0.95,
    ) -> bool:
        """Avalia se o round já estava decidido no tick informado."""
        rnd_ctx = self.rounds.get(round_n)
        if rnd_ctx is None:
            return True
        if tick > rnd_ctx.round_info.end:
            return True
        focus_alive, opp_alive = self.alive_counts_at_tick(round_n, tick)
        planted = rnd_ctx.plant_tick is not None and tick >= rnd_ctx.plant_tick
        wp = estimate_win_probability(
            focus_alive,
            opp_alive,
            bomb_planted=planted,
            focus_side=rnd_ctx.focus_side,
            focus_round_type=rnd_ctx.focus_round_type,
        )
        return is_round_decided(wp, low=low, high=high)


def _active_focus_rounds(payload: MatchPayload) -> set[int]:
    """Identifica rounds em que o jogador foco teve participação ativa (tiros, abates, utilitárias ou duelos)."""
    focus_sid = payload.meta.focus_steamid
    active: set[int] = {shot.r for shot in payload.shots}
    for kill in payload.kills:
        if kill.att == focus_sid or kill.ast == focus_sid or kill.flash_ast == focus_sid:
            active.add(kill.r)
    for util in payload.utility:
        if util.by == focus_sid:
            active.add(util.r)
    for eng in payload.engagements:
        if eng.first_dmg_by == "focus" or eng.outcome == "win":
            active.add(eng.r)
    return active


def _is_disconnect_flag_unreliable(payload: MatchPayload) -> bool:
    """Detecta payload legado em que focus_disconnected=True em 100% dos rounds apesar de jogo ativo."""
    if len(payload.rounds) < 2:
        return False
    if not all(rnd.focus_disconnected for rnd in payload.rounds):
        return False
    active_rounds = _active_focus_rounds(payload)
    min_active = max(2, math.ceil(len(payload.rounds) * 0.5))
    return len(active_rounds) >= min_active


def build_match_context(
    payload: MatchPayload,
    *,
    wp_decided_low: float = 0.05,
    wp_decided_high: float = 0.95,
) -> MatchContext:
    """Executa a camada L2 de forma pura e determinística sobre um MatchPayload validado."""
    disconnect_flag_overridden = _is_disconnect_flag_unreliable(payload)
    rounds_map: dict[int, RoundContext] = {}
    for rnd in payload.rounds:
        focus_side: Side = rnd.focus_side
        opp_side: Side = "T" if focus_side == "CT" else "CT"
        focus_eq = rnd.eq.CT if focus_side == "CT" else rnd.eq.T
        opp_eq = rnd.eq.T if focus_side == "CT" else rnd.eq.CT
        focus_rt, opp_rt = classify_round_type(rnd.n, focus_eq, opp_eq)
        rounds_map[rnd.n] = RoundContext(
            round_info=rnd,
            focus_side=focus_side,
            opp_side=opp_side,
            focus_eq=focus_eq,
            opp_eq=opp_eq,
            focus_round_type=focus_rt,
            opp_round_type=opp_rt,
            is_valid=True if disconnect_flag_overridden else (not rnd.focus_disconnected),
            plant_tick=rnd.bomb.plant_tick,
            focus_won=(rnd.winner == focus_side),
        )

    raw_kills_by_round: dict[int, list[KillEvent]] = {}
    for kill in payload.kills:
        raw_kills_by_round.setdefault(kill.r, []).append(kill)

    kills_out: list[KillContext] = []
    kills_by_round: dict[int, list[KillContext]] = {}

    for rnd_n in sorted(rounds_map):
        rnd_ctx = rounds_map[rnd_n]
        rnd_kills = raw_kills_by_round.get(rnd_n, [])
        if not rnd_kills:
            kills_by_round[rnd_n] = []
            continue

        # Determina o lado da vítima olhando o delta de alive entre mortes consecutivas ou fallback.
        ct_after_last = 0
        t_after_last = 0
        rnd_contexts: list[KillContext] = []
        opening_assigned = False

        for idx, kill in enumerate(rnd_kills):
            if idx + 1 < len(rnd_kills):
                next_k = rnd_kills[idx + 1]
                if next_k.alive.CT < kill.alive.CT:
                    vic_side: Side = "CT"
                elif next_k.alive.T < kill.alive.T:
                    vic_side = "T"
                else:
                    vic_side = _fallback_victim_side(kill, rnd_ctx, payload)
            else:
                # Última morte registrada no round: inferir pelo vencedor/att/fallback
                vic_side = _infer_last_kill_victim_side(kill, rnd_ctx, payload)

            ct_before = kill.alive.CT
            t_before = kill.alive.T
            ct_after = max(0, ct_before - (1 if vic_side == "CT" else 0))
            t_after = max(0, t_before - (1 if vic_side == "T" else 0))
            ct_after_last = ct_after
            t_after_last = t_after

            focus_alive_before = ct_before if rnd_ctx.focus_side == "CT" else t_before
            opp_alive_before = t_before if rnd_ctx.focus_side == "CT" else ct_before
            focus_alive_after = ct_after if rnd_ctx.focus_side == "CT" else t_after
            opp_alive_after = t_after if rnd_ctx.focus_side == "CT" else ct_after

            is_post_round = kill.t > rnd_ctx.round_info.end
            planted_at_t = rnd_ctx.plant_tick is not None and kill.t >= rnd_ctx.plant_tick

            wp_before = estimate_win_probability(
                focus_alive_before,
                opp_alive_before,
                bomb_planted=planted_at_t,
                focus_side=rnd_ctx.focus_side,
                focus_round_type=rnd_ctx.focus_round_type,
            )
            wp_after = estimate_win_probability(
                focus_alive_after,
                opp_alive_after,
                bomb_planted=planted_at_t,
                focus_side=rnd_ctx.focus_side,
                focus_round_type=rnd_ctx.focus_round_type,
            )
            wp_swing = round(wp_after - wp_before, 4)

            is_opening = (not opening_assigned) and (not is_post_round)
            if is_opening:
                opening_assigned = True

            kctx = KillContext(
                kill=kill,
                round_ctx=rnd_ctx,
                is_post_round=is_post_round,
                focus_alive_before=focus_alive_before,
                opp_alive_before=opp_alive_before,
                focus_alive_after=focus_alive_after,
                opp_alive_after=opp_alive_after,
                victim_side=vic_side,
                is_clutch_1vx=(focus_alive_before == 1 and opp_alive_before >= 1),
                bomb_planted_at_t=planted_at_t,
                wp_before=wp_before,
                wp_after=wp_after,
                wp_swing=wp_swing,
                round_decided=is_post_round
                or is_round_decided(wp_before, low=wp_decided_low, high=wp_decided_high),
                is_opening_kill=is_opening,
            )
            rnd_contexts.append(kctx)
            kills_out.append(kctx)

        _ = (ct_after_last, t_after_last)
        kills_by_round[rnd_n] = rnd_contexts

    return MatchContext(
        rounds=rounds_map,
        kills=kills_out,
        kills_by_round=kills_by_round,
        disconnect_flag_overridden=disconnect_flag_overridden,
    )


def _fallback_victim_side(kill: KillEvent, rnd_ctx: RoundContext, payload: MatchPayload) -> Side:
    focus_sid = payload.meta.focus_steamid
    if kill.vic == focus_sid:
        return rnd_ctx.focus_side
    if kill.att == focus_sid:
        return rnd_ctx.opp_side
    return "T" if rnd_ctx.round_info.winner == "CT" else "CT"


def _infer_last_kill_victim_side(
    kill: KillEvent, rnd_ctx: RoundContext, payload: MatchPayload
) -> Side:
    focus_sid = payload.meta.focus_steamid
    if kill.vic == focus_sid:
        return rnd_ctx.focus_side
    if kill.att == focus_sid:
        return rnd_ctx.opp_side
    reason = rnd_ctx.round_info.reason.lower()
    if "ct_killed" in reason or "cts_win" in reason:
        # ct_killed -> vítima é CT; se reason for t_killed -> vítima é T
        if "ct_killed" in reason:
            return "CT"
    if "t_killed" in reason or "terrorists_win" in reason:
        if "t_killed" in reason:
            return "T"
    # Se só um lado tinha apenas 1 vivo ou pelo vencedor quando eliminação:
    if kill.alive.CT == 1 and kill.alive.T > 1 and rnd_ctx.round_info.winner == "T":
        return "CT"
    if kill.alive.T == 1 and kill.alive.CT > 1 and rnd_ctx.round_info.winner == "CT":
        return "T"
    return "T" if rnd_ctx.round_info.winner == "CT" else "CT"
