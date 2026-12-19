"""Camadas L3 e L4: observações atômicas com elegibilidade e agregações estatísticas."""

from __future__ import annotations

import math
from dataclasses import dataclass

from cs2_agent.context import KillContext, MatchContext
from cs2_agent.diagnostic_schema import (
    EconomyBucketSummary,
    MatchAggregationSummary,
    RateSummary,
    RoundType,
    SideSummary,
)
from cs2_agent.schema import MatchPayload, Side

RIFLE_WEAPONS: frozenset[str] = frozenset(
    {"ak47", "m4a1", "m4a1_silencer", "famas", "galilar", "aug", "sg553"}
)

_ECONOMY_BUCKET_ORDER: tuple[RoundType, ...] = (
    "pistol",
    "eco",
    "force",
    "full_buy",
    "anti_eco",
)


def wilson_interval(hits: int, n: int, *, z: float = 1.96) -> tuple[float, float]:
    """Calcula o intervalo de confiança de Wilson para uma proporção binomial."""
    if n <= 0:
        return (0.0, 1.0)
    k = max(0, min(n, hits))
    p = k / n
    z2 = z * z
    denom = 1.0 + z2 / n
    center = (p + z2 / (2.0 * n)) / denom
    half_width = (z / denom) * math.sqrt((p * (1.0 - p) / n) + (z2 / (4.0 * n * n)))
    low = max(0.0, center - half_width)
    high = min(1.0, center + half_width)
    return (round(low, 4), round(high, 4))


def beta_binomial_shrinkage(
    hits: int,
    n: int,
    *,
    prior_mean: float,
    prior_strength: float = 10.0,
) -> float:
    """Encolhimento empírico Beta-Binomial em direção ao prior da regra."""
    alpha0 = max(0.01, prior_mean * prior_strength)
    beta0 = max(0.01, (1.0 - prior_mean) * prior_strength)
    if n <= 0:
        return round(alpha0 / (alpha0 + beta0), 4)
    k = max(0, min(n, hits))
    return round((k + alpha0) / (n + alpha0 + beta0), 4)


def summarize_rate(
    hits: int,
    eligible: int,
    *,
    prior_mean: float,
    prior_strength: float = 10.0,
    z: float = 1.96,
) -> RateSummary:
    """Constrói RateSummary completo com taxa bruta, encolhida e IC de Wilson."""
    if eligible <= 0:
        return RateSummary(
            hits=0,
            eligible=0,
            raw_rate=0.0,
            shrunk_rate=beta_binomial_shrinkage(0, 0, prior_mean=prior_mean, prior_strength=prior_strength),
            ci_low=0.0,
            ci_high=1.0,
        )
    k = max(0, min(eligible, hits))
    ci_low, ci_high = wilson_interval(k, eligible, z=z)
    shrunk = beta_binomial_shrinkage(k, eligible, prior_mean=prior_mean, prior_strength=prior_strength)
    return RateSummary(
        hits=k,
        eligible=eligible,
        raw_rate=round(k / eligible, 4),
        shrunk_rate=shrunk,
        ci_low=ci_low,
        ci_high=ci_high,
    )


@dataclass(frozen=True)
class MovementShotObs:
    """Observação atômica L3 de disciplina de movimento em tiro de rifle."""

    round: int
    tick: int
    wpn: str
    spd_min: float
    spd_max_wpn: float
    speed_ratio: float
    eligible: bool
    is_moving_error: bool
    wp_swing: float | None = None


@dataclass(frozen=True)
class DeathTradeObs:
    """Observação atômica L3 de morte do jogador foco e ocorrência de trade."""

    round: int
    tick: int
    attacker: str
    traded: bool
    eligible: bool
    wp_swing: float
    zone: str


@dataclass(frozen=True)
class OpeningDuelObs:
    """Observação atômica L3 de duelo de abertura do round envolvendo o jogador foco."""

    round: int
    tick: int
    opponent: str
    won: bool
    eligible: bool
    wp_swing: float
    zone: str
    round_type: RoundType


@dataclass(frozen=True)
class FlashObs:
    """Observação atômica L3 de flash lançada pelo jogador foco."""

    round: int
    tick: int
    det_tick: int
    enemies_blind_s: float
    team_blind_s: float
    eligible: bool
    is_team_flash: bool


@dataclass(frozen=True)
class EcoDisciplineObs:
    """Observação atômica L3 de disciplina em rounds econômicos/forçados desfavoráveis."""

    round: int
    tick: int
    focus_round_type: RoundType
    opp_round_type: RoundType
    eligible: bool
    early_dry_death: bool
    wp_swing: float | None = None
    zone: str = ""


@dataclass
class ObservationBundle:
    """Conjunto de observações atômicas L3 e agregações L4 para o motor L5."""

    aggregations: MatchAggregationSummary
    movement_shots: list[MovementShotObs]
    death_trades: list[DeathTradeObs]
    opening_duels: list[OpeningDuelObs]
    flashes: list[FlashObs]
    eco_rounds: list[EcoDisciplineObs]


def extract_observations(
    payload: MatchPayload,
    ctx: MatchContext,
    *,
    trade_window_s: float = 5.0,
    cs_cutoff_ratio: float = 0.37,
    team_flash_min_s: float = 1.0,
    early_eco_death_s: float = 25.0,
    wp_decided_low: float = 0.05,
    wp_decided_high: float = 0.95,
) -> ObservationBundle:
    """Extrai observações atômicas L3 com flags de elegibilidade e agregações L4."""
    focus_sid = payload.meta.focus_steamid
    tickrate = max(1, payload.meta.tickrate)
    trade_window_ticks = int(round(trade_window_s * tickrate))
    early_death_ticks = int(round(early_eco_death_s * tickrate))

    # 1. Movimento / counter-strafe em tiros
    movement_shots: list[MovementShotObs] = []
    for shot in payload.shots:
        rnd_ctx = ctx.rounds.get(shot.r)
        if rnd_ctx is None:
            continue
        decided = ctx.is_decided_at_tick(
            shot.r, shot.t, low=wp_decided_low, high=wp_decided_high
        )
        eligible = (
            rnd_ctx.is_valid
            and shot.wpn in RIFLE_WEAPONS
            and (not shot.duck)
            and (not shot.air)
            and shot.enemy_in_fov
            and (not decided)
        )
        ratio = round(shot.spd_min / shot.spd_max_wpn, 4) if shot.spd_max_wpn > 0 else 0.0
        movement_shots.append(
            MovementShotObs(
                round=shot.r,
                tick=shot.t,
                wpn=shot.wpn,
                spd_min=shot.spd_min,
                spd_max_wpn=shot.spd_max_wpn,
                speed_ratio=ratio,
                eligible=eligible,
                is_moving_error=(eligible and ratio > cs_cutoff_ratio),
                wp_swing=None,
            )
        )

    # 2. Mortes sem troca + Duelos de abertura
    death_trades: list[DeathTradeObs] = []
    opening_duels: list[OpeningDuelObs] = []

    for rnd_n in sorted(ctx.rounds):
        rnd_ctx = ctx.rounds[rnd_n]
        rnd_kctxs = ctx.kills_by_round.get(rnd_n, [])
        for idx, kctx in enumerate(rnd_kctxs):
            kill = kctx.kill

            # Duelo de abertura
            if kctx.is_opening_kill and kill.att is not None and (
                kill.att == focus_sid or kill.vic == focus_sid
            ):
                won = kill.att == focus_sid
                opp = kill.vic if won else kill.att
                eligible_open = rnd_ctx.is_valid and rnd_ctx.focus_round_type in (
                    "full_buy",
                    "force",
                    "pistol",
                )
                opening_duels.append(
                    OpeningDuelObs(
                        round=rnd_n,
                        tick=kill.t,
                        opponent=opp,
                        won=won,
                        eligible=eligible_open,
                        wp_swing=kctx.wp_swing,
                        zone=(kill.att_zone or "") if won else kill.vic_zone,
                        round_type=rnd_ctx.focus_round_type,
                    )
                )

            # Morte do jogador foco para análise de trade
            if kill.vic == focus_sid and kill.att is not None and (not kctx.is_post_round):
                traded = _was_killer_traded(
                    rnd_kctxs=rnd_kctxs,
                    death_index=idx,
                    killer_sid=kill.att,
                    death_tick=kill.t,
                    focus_side=rnd_ctx.focus_side,
                    trade_window_ticks=trade_window_ticks,
                )
                eligible_trade = (
                    rnd_ctx.is_valid
                    and (not kctx.round_decided)
                    and (not kctx.is_clutch_1vx)
                    and rnd_ctx.focus_round_type != "eco"
                )
                death_trades.append(
                    DeathTradeObs(
                        round=rnd_n,
                        tick=kill.t,
                        attacker=kill.att,
                        traded=traded,
                        eligible=eligible_trade,
                        wp_swing=kctx.wp_swing,
                        zone=kill.vic_zone,
                    )
                )

    # 3. Disciplina de flash
    flashes: list[FlashObs] = []
    for util in payload.utility:
        if util.by != focus_sid or util.type != "flash":
            continue
        rnd_ctx = ctx.rounds.get(util.r)
        if rnd_ctx is None:
            continue
        decided = ctx.is_decided_at_tick(
            util.r, util.t, low=wp_decided_low, high=wp_decided_high
        )
        eligible = rnd_ctx.is_valid and (not decided)
        flashes.append(
            FlashObs(
                round=util.r,
                tick=util.t,
                det_tick=util.det_t,
                enemies_blind_s=util.enemies_blind_s,
                team_blind_s=util.team_blind_s,
                eligible=eligible,
                is_team_flash=(eligible and util.team_blind_s >= team_flash_min_s),
            )
        )

    # 4. Disciplina em rounds eco / force contra compra completa
    eco_rounds: list[EcoDisciplineObs] = []
    trade_lookup = {(d.round, d.tick): d.traded for d in death_trades}
    for rnd_n in sorted(ctx.rounds):
        rnd_ctx = ctx.rounds[rnd_n]
        eligible_eco = (
            rnd_ctx.is_valid
            and rnd_ctx.focus_round_type in ("eco", "force")
            and rnd_ctx.opp_round_type in ("full_buy", "anti_eco")
        )
        if not eligible_eco:
            continue

        rnd_kctxs = ctx.kills_by_round.get(rnd_n, [])
        focus_killed_or_assisted_before_death = False
        early_death_kctx: KillContext | None = None

        for kctx in rnd_kctxs:
            kill = kctx.kill
            if kill.vic == focus_sid:
                elapsed = kill.t - rnd_ctx.round_info.freeze_end
                was_traded = trade_lookup.get((rnd_n, kill.t), False)
                if (
                    elapsed <= early_death_ticks
                    and (not kctx.is_post_round)
                    and (not kctx.is_clutch_1vx)
                    and (not focus_killed_or_assisted_before_death)
                    and (not was_traded)
                ):
                    early_death_kctx = kctx
                break
            if kill.att == focus_sid or kill.ast == focus_sid or kill.flash_ast == focus_sid:
                focus_killed_or_assisted_before_death = True

        eco_rounds.append(
            EcoDisciplineObs(
                round=rnd_n,
                tick=early_death_kctx.kill.t if early_death_kctx else rnd_ctx.round_info.freeze_end,
                focus_round_type=rnd_ctx.focus_round_type,
                opp_round_type=rnd_ctx.opp_round_type,
                eligible=True,
                early_dry_death=early_death_kctx is not None,
                wp_swing=early_death_kctx.wp_swing if early_death_kctx else None,
                zone=early_death_kctx.kill.vic_zone if early_death_kctx else "",
            )
        )

    aggregations = _build_aggregations(
        payload=payload,
        ctx=ctx,
        movement_shots=movement_shots,
        death_trades=death_trades,
        opening_duels=opening_duels,
        flashes=flashes,
        eco_rounds=eco_rounds,
    )

    return ObservationBundle(
        aggregations=aggregations,
        movement_shots=movement_shots,
        death_trades=death_trades,
        opening_duels=opening_duels,
        flashes=flashes,
        eco_rounds=eco_rounds,
    )


def _was_killer_traded(
    *,
    rnd_kctxs: list[KillContext],
    death_index: int,
    killer_sid: str,
    death_tick: int,
    focus_side: Side,
    trade_window_ticks: int,
) -> bool:
    max_tick = death_tick + trade_window_ticks
    for later in rnd_kctxs[death_index + 1 :]:
        if later.kill.t > max_tick:
            break
        if later.kill.vic == killer_sid and later.victim_side != focus_side:
            return True
    return False


def _build_aggregations(
    *,
    payload: MatchPayload,
    ctx: MatchContext,
    movement_shots: list[MovementShotObs],
    death_trades: list[DeathTradeObs],
    opening_duels: list[OpeningDuelObs],
    flashes: list[FlashObs],
    eco_rounds: list[EcoDisciplineObs],
) -> MatchAggregationSummary:
    focus_sid = payload.meta.focus_steamid

    side_stats: dict[Side, dict[str, int]] = {
        "CT": {
            "rounds_played": 0,
            "rounds_valid": 0,
            "rounds_won": 0,
            "kills": 0,
            "deaths": 0,
            "assists": 0,
            "opening_kills": 0,
            "opening_deaths": 0,
        },
        "T": {
            "rounds_played": 0,
            "rounds_valid": 0,
            "rounds_won": 0,
            "kills": 0,
            "deaths": 0,
            "assists": 0,
            "opening_kills": 0,
            "opening_deaths": 0,
        },
    }
    econ_stats: dict[RoundType, dict[str, int]] = {
        bucket: {"rounds": 0, "wins": 0, "kills": 0, "deaths": 0}
        for bucket in _ECONOMY_BUCKET_ORDER
    }

    rounds_valid = 0
    for rnd_n in sorted(ctx.rounds):
        rnd_ctx = ctx.rounds[rnd_n]
        s_row = side_stats[rnd_ctx.focus_side]
        s_row["rounds_played"] += 1
        if rnd_ctx.is_valid:
            rounds_valid += 1
            s_row["rounds_valid"] += 1
        if rnd_ctx.focus_won:
            s_row["rounds_won"] += 1

        e_row = econ_stats[rnd_ctx.focus_round_type]
        e_row["rounds"] += 1
        if rnd_ctx.focus_won:
            e_row["wins"] += 1

    for kctx in ctx.kills:
        kill = kctx.kill
        rnd_ctx = kctx.round_ctx
        s_row = side_stats[rnd_ctx.focus_side]
        e_row = econ_stats[rnd_ctx.focus_round_type]

        if kill.att == focus_sid:
            s_row["kills"] += 1
            e_row["kills"] += 1
            if kctx.is_opening_kill:
                s_row["opening_kills"] += 1
        if kill.vic == focus_sid:
            s_row["deaths"] += 1
            e_row["deaths"] += 1
            if kctx.is_opening_kill:
                s_row["opening_deaths"] += 1
        if kill.ast == focus_sid or kill.flash_ast == focus_sid:
            s_row["assists"] += 1

    by_side = {
        side: SideSummary(**vals)
        for side, vals in side_stats.items()
    }
    by_economy = [
        EconomyBucketSummary(bucket=bucket, **econ_stats[bucket])
        for bucket in _ECONOMY_BUCKET_ORDER
        if econ_stats[bucket]["rounds"] > 0
    ]

    rounds_total = len(ctx.rounds)
    return MatchAggregationSummary(
        rounds_total=rounds_total,
        rounds_valid=rounds_valid,
        rounds_excluded=rounds_total - rounds_valid,
        by_side=by_side,
        by_economy=by_economy,
        eligible_shots_cs=sum(1 for s in movement_shots if s.eligible),
        eligible_trade_deaths=sum(1 for d in death_trades if d.eligible),
        eligible_opening_duels=sum(1 for o in opening_duels if o.eligible),
        eligible_flashes=sum(1 for f in flashes if f.eligible),
        eligible_eco_force_rounds=sum(1 for e in eco_rounds if e.eligible),
    )
