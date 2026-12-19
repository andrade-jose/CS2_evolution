"""Análise determinística de economia individual, loss bonus e gestão de kit de defuse."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Literal

from pydantic import Field, field_validator

from cs2_agent.diagnostic_schema import EvidenceItem
from cs2_agent.normalizer import (
    CanonicalEvent,
    _extract_raw_rounds,
    _find_match_start_tick,
    _find_round_for_tick,
    _is_player_connected,
    _to_bool,
    _to_side,
    normalize_steamid,
    sort_tick_events,
)
from cs2_agent.parser import (
    IntegrityError,
    _SYNTHETIC_EVENT_NAMES,
    _clean_record_str,
    _import_demoparser2,
    _parse_event_resilient,
    _parse_ticks_resilient,
    _to_records,
    compute_sha256,
    detect_source,
    extract_tickrate,
)
from cs2_agent.schema import Side, SourceType, StrictModel

ECONOMY_SIGNALS_SCHEMA_VERSION = "1.0.0"

EconomySignalStatus = Literal["notable", "ok", "insufficient_data"]
MisalignmentKind = Literal["solo_force", "underbuy_with_cash", "unspent_half_end"]

_MISALIGNED_LABELS: dict[MisalignmentKind, str] = {
    "solo_force": "Force isolado contra eco do time",
    "underbuy_with_cash": "Sub-compra com dinheiro em caixa",
    "unspent_half_end": "Dinheiro não gasto no fim do half",
}

_STATUS_LABELS: dict[EconomySignalStatus, str] = {
    "notable": "NOTÁVEL",
    "ok": "OK",
    "insufficient_data": "AMOSTRA INSUFICIENTE",
}

_ECONOMY_EVENTS: tuple[str, ...] = (
    "round_announce_match_start",
    "begin_new_match",
    "round_start",
    "round_freeze_end",
    "round_end",
    "buytime_ended",
    "bomb_planted",
    "bomb_defused",
    "bomb_exploded",
    "bomb_begindefuse",
    "player_disconnect",
)


def compute_loss_bonus(consecutive_losses: int) -> int:
    """Calcula o loss bonus MR12 em dólares ($1400 base + $500 por derrota, teto $3400)."""
    streak = min(4, max(0, int(consecutive_losses)))
    return 1400 + 500 * streak


class EconomySignalsConfig(StrictModel):
    """Parâmetros conservadores de amostra mínima e limiares econômicos/kit."""

    min_non_pistol_rounds: int = Field(default=8, ge=1)
    min_ct_buy_rounds_for_kit: int = Field(default=6, ge=1)
    solo_force_focus_min_spend: int = Field(default=2000, ge=0)
    solo_force_focus_min_equip: int = Field(default=2800, ge=0)
    solo_force_teammates_max_avg_equip: int = Field(default=1500, ge=0)
    underbuy_min_balance: int = Field(default=2000, ge=0)
    underbuy_focus_max_equip: int = Field(default=2000, ge=0)
    underbuy_teammates_min_avg_equip: int = Field(default=3600, ge=0)
    unspent_half_end_min_balance: int = Field(default=1500, ge=0)
    unspent_half_end_max_equip: int = Field(default=4200, ge=0)
    misaligned_rate_threshold: float = Field(default=0.15, ge=0.0, le=1.0)
    min_misaligned_rounds_for_notable: int = Field(default=2, ge=1)
    ct_buy_min_team_equip: int = Field(default=12000, ge=0)
    low_kit_rate_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    min_critical_no_kit_for_notable: int = Field(default=2, ge=1)
    max_evidence: int = Field(default=5, ge=1)


class RawRoundEconomy(StrictModel):
    """Retrato econômico individual e do time após fim da janela de compra."""

    round: int = Field(ge=1)
    eval_tick: int = Field(ge=0)
    focus_side: Side
    winner: Side
    is_pistol: bool = False
    is_half_end: bool = False
    round_valid: bool = True
    focus_balance: int = Field(ge=0)
    focus_spent: int = Field(ge=0)
    focus_equip: int = Field(ge=0)
    focus_armor: int = Field(default=0, ge=0)
    focus_has_helmet: bool = False
    focus_has_defuser: bool = False
    teammate_equips: list[int] = Field(default_factory=list)
    teammate_spends: list[int] = Field(default_factory=list)
    team_kits_total: int = Field(default=0, ge=0)
    team_equip_total: int = Field(default=0, ge=0)
    consecutive_losses: int = Field(default=0, ge=0)
    bomb_planted: bool = False
    bomb_defused: bool = False
    bomb_exploded: bool = False


class RawDefuseAttempt(StrictModel):
    """Tentativa de defuse (bomb_begindefuse) registrada em round CT."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    by_focus: bool
    player_name: str = ""
    has_kit: bool
    round_valid: bool = True


class RawEconomySignals(StrictModel):
    """Entrada bruta desacoplada para análise determinística de economia e defuse kit."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)
    rounds: list[RawRoundEconomy] = Field(default_factory=list)
    defuse_attempts: list[RawDefuseAttempt] = Field(default_factory=list)

    @field_validator("demo_sha256")
    @classmethod
    def _validate_sha256(cls, value: str) -> str:
        text = value.strip().lower()
        if len(text) != 64 or any(c not in "0123456789abcdef" for c in text):
            raise ValueError("demo_sha256 deve conter 64 caracteres hexadecimais minúsculos")
        return text


class EconomySignalsMeta(StrictModel):
    """Metadados de rastreabilidade dos sinais de economia e kit."""

    demo_sha256: str = Field(min_length=64, max_length=64)
    map: str = Field(min_length=1)
    source: SourceType
    tickrate: int = Field(gt=0)
    focus_steamid: str = Field(min_length=1)
    rounds_valid: int = Field(ge=0)


class MisalignedBuyEvent(StrictModel):
    """Round com compra individual desalinhada em relação à economia da equipe."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    focus_side: Side
    kind: MisalignmentKind
    focus_balance: int = Field(ge=0)
    focus_spent: int = Field(ge=0)
    focus_equip: int = Field(ge=0)
    teammates_avg_equip: float = Field(ge=0.0)
    loss_bonus: int = Field(ge=1400)
    reason: str = Field(min_length=1)


class IndividualEconomySummary(StrictModel):
    """Consolidado da economia individual, loss bonus e alinhamento com o time."""

    status: EconomySignalStatus
    eligible_rounds: int = Field(ge=0)
    min_rounds: int = Field(ge=1)
    avg_balance_after_buy: float = Field(ge=0.0)
    avg_spent_per_round: float = Field(ge=0.0)
    avg_equip_value: float = Field(ge=0.0)
    max_consecutive_losses: int = Field(ge=0)
    avg_loss_bonus: float = Field(ge=0.0)
    misaligned_rounds: int = Field(ge=0)
    misaligned_rate: float = Field(ge=0.0, le=1.0)
    solo_force_count: int = Field(ge=0)
    underbuy_with_cash_count: int = Field(ge=0)
    unspent_half_end_count: int = Field(ge=0)
    summary: str = Field(min_length=1)
    events: list[MisalignedBuyEvent]
    evidence: list[EvidenceItem]


class CriticalNoKitEvent(StrictModel):
    """Round de compra CT sem defuse kit em situação relevante ou crítica."""

    round: int = Field(ge=1)
    tick: int = Field(ge=0)
    focus_balance: int = Field(ge=0)
    focus_equip: int = Field(ge=0)
    team_kits_total: int = Field(ge=0)
    bomb_planted: bool
    bomb_exploded: bool
    reason: str = Field(min_length=1)


class DefuseKitSummary(StrictModel):
    """Consolidado de gestão de defuse kit no lado CT."""

    status: EconomySignalStatus
    ct_rounds_valid: int = Field(ge=0)
    ct_kit_eligible_rounds: int = Field(ge=0)
    min_ct_rounds: int = Field(ge=1)
    focus_kit_rounds: int = Field(ge=0)
    focus_kit_rate: float = Field(ge=0.0, le=1.0)
    zero_team_kit_buy_rounds: int = Field(ge=0)
    focus_defuse_attempts: int = Field(ge=0)
    focus_defuse_without_kit: int = Field(ge=0)
    team_defuse_attempts_without_kit: int = Field(ge=0)
    summary: str = Field(min_length=1)
    critical_rounds: list[CriticalNoKitEvent]
    evidence: list[EvidenceItem]


class EconomySignalsReport(StrictModel):
    """Contrato JSON estrito da camada de economia individual e defuse kit."""

    economy_signals_schema_version: Literal["1.0.0"] = ECONOMY_SIGNALS_SCHEMA_VERSION
    meta: EconomySignalsMeta
    individual_economy: IndividualEconomySummary
    defuse_kit_discipline: DefuseKitSummary
    insufficient_data_notes: list[str]


def analyze_economy_signals(
    raw: RawEconomySignals,
    *,
    config: EconomySignalsConfig | None = None,
) -> EconomySignalsReport:
    """Executa análise determinística e conservadora de economia individual e defuse kit."""
    cfg = config or EconomySignalsConfig()
    insufficient_notes: list[str] = []

    valid_rounds = sorted(
        (r for r in raw.rounds if r.round_valid),
        key=lambda r: (r.round, r.eval_tick),
    )

    # 1. Economia individual e alinhamento de compra (exclui pistols por regra econômica)
    non_pistol_rounds = [r for r in valid_rounds if not r.is_pistol]
    eligible_econ_n = len(non_pistol_rounds)

    if eligible_econ_n > 0:
        avg_balance = round(
            sum(r.focus_balance for r in non_pistol_rounds) / eligible_econ_n, 1
        )
        avg_spent = round(
            sum(r.focus_spent for r in non_pistol_rounds) / eligible_econ_n, 1
        )
        avg_equip = round(
            sum(r.focus_equip for r in non_pistol_rounds) / eligible_econ_n, 1
        )
        max_consec_losses = max(r.consecutive_losses for r in non_pistol_rounds)
        avg_loss_bonus = round(
            sum(compute_loss_bonus(r.consecutive_losses) for r in non_pistol_rounds)
            / eligible_econ_n,
            1,
        )
    else:
        avg_balance = 0.0
        avg_spent = 0.0
        avg_equip = 0.0
        max_consec_losses = 0
        avg_loss_bonus = 0.0

    misaligned_events: list[MisalignedBuyEvent] = []
    solo_force_count = 0
    underbuy_count = 0
    unspent_half_end_count = 0

    for r in non_pistol_rounds:
        mates_count = len(r.teammate_equips)
        mates_avg_eq = (
            round(sum(r.teammate_equips) / mates_count, 1) if mates_count > 0 else 0.0
        )
        mates_low_spend = sum(1 for sp in r.teammate_spends if sp <= 1000)
        loss_bonus = compute_loss_bonus(r.consecutive_losses)

        kind: MisalignmentKind | None = None
        reason = ""

        if (
            mates_count >= 3
            and r.focus_spent >= cfg.solo_force_focus_min_spend
            and r.focus_equip >= cfg.solo_force_focus_min_equip
            and mates_avg_eq <= cfg.solo_force_teammates_max_avg_equip
            and mates_low_spend >= 3
        ):
            kind = "solo_force"
            solo_force_count += 1
            reason = (
                f"Gastou ${r.focus_spent} (equip=${r.focus_equip}) enquanto aliados "
                f"seguraram economia (média equip aliados=${mates_avg_eq:.0f}; "
                f"{mates_low_spend}/{mates_count} gastaram <=$1000)."
            )
        elif (
            mates_count >= 3
            and r.focus_balance >= cfg.underbuy_min_balance
            and r.focus_equip <= cfg.underbuy_focus_max_equip
            and mates_avg_eq >= cfg.underbuy_teammates_min_avg_equip
        ):
            kind = "underbuy_with_cash"
            underbuy_count += 1
            reason = (
                f"Ficou com equip=${r.focus_equip} e ${r.focus_balance} sobrando em caixa "
                f"enquanto aliados compraram forte (média=${mates_avg_eq:.0f})."
            )
        elif (
            r.is_half_end
            and r.focus_balance >= cfg.unspent_half_end_min_balance
            and r.focus_equip < cfg.unspent_half_end_max_equip
        ):
            kind = "unspent_half_end"
            unspent_half_end_count += 1
            reason = (
                f"Último round do half com ${r.focus_balance} não gastos em caixa "
                f"e equip=${r.focus_equip}."
            )

        if kind is not None:
            misaligned_events.append(
                MisalignedBuyEvent(
                    round=r.round,
                    tick=r.eval_tick,
                    focus_side=r.focus_side,
                    kind=kind,
                    focus_balance=r.focus_balance,
                    focus_spent=r.focus_spent,
                    focus_equip=r.focus_equip,
                    teammates_avg_equip=mates_avg_eq,
                    loss_bonus=loss_bonus,
                    reason=reason,
                )
            )

    misaligned_count = len(misaligned_events)
    misaligned_rate = (
        round(misaligned_count / eligible_econ_n, 4) if eligible_econ_n > 0 else 0.0
    )

    if eligible_econ_n < cfg.min_non_pistol_rounds:
        econ_status: EconomySignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Economia individual: amostra ({eligible_econ_n} round(s) não-pistol) "
            f"abaixo do mínimo conservador ({cfg.min_non_pistol_rounds})."
        )
    elif (
        misaligned_count >= cfg.min_misaligned_rounds_for_notable
        and misaligned_rate >= cfg.misaligned_rate_threshold
    ):
        econ_status = "notable"
    else:
        econ_status = "ok"

    econ_evidence = [
        EvidenceItem(
            round=ev.round,
            tick=ev.tick,
            context=f"[{_MISALIGNED_LABELS[ev.kind]}] {ev.reason}",
            wp_swing=None,
        )
        for ev in misaligned_events[: cfg.max_evidence]
    ]

    econ_summary_text = (
        f"{misaligned_count}/{eligible_econ_n} round(s) não-pistol desalinhado(s) "
        f"({misaligned_rate:.1%}) | médias: caixa pós-compra=${avg_balance:.0f}, "
        f"gasto=${avg_spent:.0f}, equip=${avg_equip:.0f}, loss bonus=${avg_loss_bonus:.0f}."
    )

    # 2. Gestão de defuse kit no lado CT
    ct_rounds = [r for r in valid_rounds if r.focus_side == "CT"]
    ct_round_nums = {r.round for r in ct_rounds}
    ct_kit_eligible = [
        r
        for r in ct_rounds
        if (not r.is_pistol)
        and r.team_equip_total >= cfg.ct_buy_min_team_equip
        and (r.focus_has_defuser or r.focus_balance >= 400)
    ]
    ct_kit_eligible_n = len(ct_kit_eligible)
    focus_kit_rounds = sum(1 for r in ct_kit_eligible if r.focus_has_defuser)
    focus_kit_rate = (
        round(focus_kit_rounds / ct_kit_eligible_n, 4) if ct_kit_eligible_n > 0 else 0.0
    )

    zero_team_kit_buy_rounds = sum(
        1
        for r in ct_rounds
        if (not r.is_pistol)
        and r.team_equip_total >= cfg.ct_buy_min_team_equip
        and r.team_kits_total == 0
    )

    critical_rounds: list[CriticalNoKitEvent] = []
    for r in ct_kit_eligible:
        if r.focus_has_defuser:
            continue
        if r.team_kits_total == 0:
            reason = (
                f"Time CT inteiro sem defuse kit em round armado "
                f"(equip time=${r.team_equip_total}, caixa foco=${r.focus_balance})."
            )
        elif r.bomb_planted and r.bomb_exploded:
            reason = (
                f"Foco sem kit (caixa=${r.focus_balance}, time com {r.team_kits_total} kit(s)) "
                "em round em que a C4 explodiu."
            )
        elif r.is_half_end and r.focus_balance >= 400:
            reason = (
                f"Último round do half CT sem defuse kit com ${r.focus_balance} sobrando."
            )
        else:
            continue

        critical_rounds.append(
            CriticalNoKitEvent(
                round=r.round,
                tick=r.eval_tick,
                focus_balance=r.focus_balance,
                focus_equip=r.focus_equip,
                team_kits_total=r.team_kits_total,
                bomb_planted=r.bomb_planted,
                bomb_exploded=r.bomb_exploded,
                reason=reason,
            )
        )

    # Deduplica fake-defuse taps no mesmo round por jogador para não inflar contagens
    focus_defuse_by_round: dict[int, RawDefuseAttempt] = {}
    team_no_kit_by_round_player: dict[tuple[int, bool, str], RawDefuseAttempt] = {}
    for att in sorted(
        (
            a
            for a in raw.defuse_attempts
            if a.round_valid and a.round in ct_round_nums
        ),
        key=lambda a: (a.round, a.tick, a.player_name),
    ):
        if att.by_focus:
            prev = focus_defuse_by_round.get(att.round)
            if prev is None:
                focus_defuse_by_round[att.round] = att
        if not att.has_kit:
            key = (att.round, att.by_focus, att.player_name.strip().casefold())
            if key not in team_no_kit_by_round_player:
                team_no_kit_by_round_player[key] = att

    focus_defuse_attempts = len(focus_defuse_by_round)
    focus_defuse_without_kit = sum(
        1 for att in focus_defuse_by_round.values() if not att.has_kit
    )
    team_defuse_without_kit = len(team_no_kit_by_round_player)

    if ct_kit_eligible_n < cfg.min_ct_buy_rounds_for_kit:
        kit_status: EconomySignalStatus = "insufficient_data"
        insufficient_notes.append(
            f"Gestão de kit de defuse (CT): amostra ({ct_kit_eligible_n} round(s) de compra elegível(is)) "
            f"abaixo do mínimo conservador ({cfg.min_ct_buy_rounds_for_kit})."
        )
    elif (
        focus_defuse_without_kit >= 1
        or zero_team_kit_buy_rounds >= 2
        or (
            focus_kit_rate < cfg.low_kit_rate_threshold
            and len(critical_rounds) >= cfg.min_critical_no_kit_for_notable
        )
    ):
        kit_status = "notable"
    else:
        kit_status = "ok"

    kit_evidence: list[EvidenceItem] = []
    for rnd_n in sorted(focus_defuse_by_round):
        att = focus_defuse_by_round[rnd_n]
        if not att.has_kit:
            kit_evidence.append(
                EvidenceItem(
                    round=att.round,
                    tick=att.tick,
                    context="Tentativa de defuse do jogador foco SEM defuse kit.",
                    wp_swing=None,
                )
            )
    critical_ranked = sorted(
        critical_rounds,
        key=lambda c: (
            0 if c.team_kits_total == 0 else 1,
            0 if c.bomb_exploded else 1,
            c.round,
            c.tick,
        ),
    )
    for crit in critical_ranked:
        if len(kit_evidence) >= cfg.max_evidence:
            break
        kit_evidence.append(
            EvidenceItem(
                round=crit.round,
                tick=crit.tick,
                context=crit.reason,
                wp_swing=None,
            )
        )
    if len(kit_evidence) < cfg.max_evidence:
        for _, att in sorted(team_no_kit_by_round_player.items()):
            if att.by_focus:
                continue
            kit_evidence.append(
                EvidenceItem(
                    round=att.round,
                    tick=att.tick,
                    context=f"Aliado ({att.player_name or 'CT'}) iniciou defuse SEM kit.",
                    wp_swing=None,
                )
            )
            if len(kit_evidence) >= cfg.max_evidence:
                break

    kit_summary_text = (
        f"Kit próprio em {focus_kit_rounds}/{ct_kit_eligible_n} compra(s) CT elegível(is) "
        f"({focus_kit_rate:.1%}) | {zero_team_kit_buy_rounds} round(s) armado(s) com 0 kits no time | "
        f"defuse sem kit: foco={focus_defuse_without_kit}/{focus_defuse_attempts}, "
        f"time={team_defuse_without_kit}."
    )

    return EconomySignalsReport(
        economy_signals_schema_version=ECONOMY_SIGNALS_SCHEMA_VERSION,
        meta=EconomySignalsMeta(
            demo_sha256=raw.demo_sha256,
            map=raw.map,
            source=raw.source,
            tickrate=raw.tickrate,
            focus_steamid=raw.focus_steamid,
            rounds_valid=raw.rounds_valid,
        ),
        individual_economy=IndividualEconomySummary(
            status=econ_status,
            eligible_rounds=eligible_econ_n,
            min_rounds=cfg.min_non_pistol_rounds,
            avg_balance_after_buy=avg_balance,
            avg_spent_per_round=avg_spent,
            avg_equip_value=avg_equip,
            max_consecutive_losses=max_consec_losses,
            avg_loss_bonus=avg_loss_bonus,
            misaligned_rounds=misaligned_count,
            misaligned_rate=misaligned_rate,
            solo_force_count=solo_force_count,
            underbuy_with_cash_count=underbuy_count,
            unspent_half_end_count=unspent_half_end_count,
            summary=econ_summary_text,
            events=misaligned_events,
            evidence=econ_evidence,
        ),
        defuse_kit_discipline=DefuseKitSummary(
            status=kit_status,
            ct_rounds_valid=len(ct_rounds),
            ct_kit_eligible_rounds=ct_kit_eligible_n,
            min_ct_rounds=cfg.min_ct_buy_rounds_for_kit,
            focus_kit_rounds=focus_kit_rounds,
            focus_kit_rate=focus_kit_rate,
            zero_team_kit_buy_rounds=zero_team_kit_buy_rounds,
            focus_defuse_attempts=focus_defuse_attempts,
            focus_defuse_without_kit=focus_defuse_without_kit,
            team_defuse_attempts_without_kit=team_defuse_without_kit,
            summary=kit_summary_text,
            critical_rounds=critical_rounds,
            evidence=kit_evidence,
        ),
        insufficient_data_notes=insufficient_notes,
    )


def _safe_nonneg_int(value: Any, default: int = 0) -> int:
    if value is None:
        return default
    if isinstance(value, float) and math.isnan(value):
        return default
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _parse_economy_events(parser: Any, available_events: set[str]) -> list[CanonicalEvent]:
    target_names = [
        name
        for name in _ECONOMY_EVENTS
        if (not available_events) or (name in available_events) or (name in _SYNTHETIC_EVENT_NAMES)
    ]

    raw_pairs: list[tuple[str, list[dict[str, Any]]]] = []
    parsed_single = False
    for extra_kwargs in ({"other": ["is_warmup_period", "total_rounds_played"]}, {}):
        try:
            pairs = parser.parse_events(target_names, **extra_kwargs)
            raw_pairs = [(name, _to_records(df)) for name, df in pairs]
            parsed_single = True
            break
        except (KeyboardInterrupt, SystemExit):
            raise
        except BaseException:
            continue

    if not parsed_single:
        raw_pairs = [(name, _parse_event_resilient(parser, name)) for name in target_names]

    canonical: list[CanonicalEvent] = []
    for name, records in raw_pairs:
        for row in records:
            tick = row.get("tick")
            if tick is None:
                continue
            try:
                tick_int = int(tick)
            except (TypeError, ValueError):
                continue
            if tick_int < 0:
                continue
            canonical.append(CanonicalEvent(name=name, tick=tick_int, data=row))
    return sort_tick_events(canonical)


def extract_raw_economy_signals(
    demo_path: str | Path,
    *,
    focus_steamid: str,
) -> RawEconomySignals:
    """Extrai diretamente de uma .dem snapshots de compra/caixa, loss bonus e kits de defuse."""
    path = Path(demo_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise IntegrityError(f"Arquivo .dem ausente ou vazio: {path}")

    focus_sid, _ = normalize_steamid(focus_steamid)
    if focus_sid is None:
        raise ValueError("focus_steamid inválido ou vazio")

    demo_sha256 = compute_sha256(path)
    DemoParser = _import_demoparser2()
    try:
        parser = DemoParser(str(path))
        header = dict(parser.parse_header() or {})
        available_events = set(parser.list_game_events() or [])
    except (KeyboardInterrupt, SystemExit):
        raise
    except BaseException as exc:
        raise IntegrityError(f"Falha ao ler cabeçalho/eventos da demo '{path}': {exc}") from exc

    map_name = str(header.get("map_name") or "").strip()
    if not map_name:
        raise IntegrityError(f"Demo sem map_name no cabeçalho (possivelmente truncada): {path}")

    tickrate = extract_tickrate(header)
    source = detect_source(header)

    sorted_events = _parse_economy_events(parser, available_events)
    match_start_tick = _find_match_start_tick(sorted_events)
    raw_rounds = _extract_raw_rounds(sorted_events, match_start_tick)
    if not raw_rounds:
        raise IntegrityError(
            f"Demo '{demo_path}' não contém rounds válidos após descarte de warmup/knife."
        )

    rounds_meta: list[dict[str, Any]] = []
    round_by_n: dict[int, dict[str, Any]] = {}
    eval_tick_by_round: dict[int, int] = {}
    needed_ticks: set[int] = set()

    for idx, rnd in enumerate(raw_rounds, start=1):
        rc = dict(rnd)
        rc["n"] = idx
        rounds_meta.append(rc)
        round_by_n[idx] = rc
        fe = int(rc["freeze_end"])
        end_t = int(rc["end"])
        buy_end = [
            ev.tick
            for ev in sorted_events
            if ev.name == "buytime_ended" and fe <= ev.tick <= end_t
        ]
        eval_t = buy_end[0] if buy_end else fe
        eval_tick_by_round[idx] = eval_t
        needed_ticks.add(fe)
        needed_ticks.add(eval_t)

    focus_disconnect_ticks: list[int] = []
    planted_rounds: set[int] = set()
    defused_rounds: set[int] = set()
    exploded_rounds: set[int] = set()
    raw_defuse_events: list[CanonicalEvent] = []

    for ev in sorted_events:
        if ev.name == "player_disconnect":
            u_name = _clean_record_str(ev.data.get("user_name"))
            u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
            if u_sid == focus_sid:
                focus_disconnect_ticks.append(ev.tick)
        elif ev.name == "bomb_planted":
            rn = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=False)
            if rn is not None:
                planted_rounds.add(rn)
        elif ev.name == "bomb_defused":
            rn = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
            if rn is not None:
                defused_rounds.add(rn)
        elif ev.name == "bomb_exploded":
            rn = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
            if rn is not None:
                exploded_rounds.add(rn)
        elif ev.name == "bomb_begindefuse":
            raw_defuse_events.append(ev)

    tick_rows = _parse_ticks_resilient(
        parser,
        sorted(needed_ticks),
        base_props=[
            "team_num",
            "balance",
            "cash_spent_this_round",
            "current_equip_value",
            "armor_value",
            "has_helmet",
            "has_defuser",
            "is_connected",
            "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveCTLoses",
            "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveTerroristLoses",
        ],
    )

    states_by_tick: dict[int, dict[str, dict[str, Any]]] = {}
    for row in tick_rows:
        t_val = row.get("tick")
        if t_val is None:
            continue
        try:
            t_int = int(t_val)
        except (TypeError, ValueError):
            continue
        r_name = _clean_record_str(row.get("name"))
        r_sid, _ = normalize_steamid(row.get("steamid"), name=r_name or None)
        if not r_sid:
            continue
        states_by_tick.setdefault(t_int, {})[r_sid] = row

    rounds_out: list[RawRoundEconomy] = []
    round_valid_map: dict[int, bool] = {}
    focus_side_map: dict[int, Side] = {}

    for rnd in rounds_meta:
        n = int(rnd["n"])
        fe = int(rnd["freeze_end"])
        end_t = int(rnd["end"])
        eval_t = eval_tick_by_round[n]

        fe_map = states_by_tick.get(fe, {})
        eval_map = states_by_tick.get(eval_t, {}) or fe_map

        fe_focus = fe_map.get(focus_sid)
        eval_focus = eval_map.get(focus_sid) or fe_focus
        if eval_focus is None:
            continue

        focus_side: Side | None = (
            _to_side((fe_focus or eval_focus).get("team_num"))
        )
        if focus_side is None:
            continue

        connected = (
            fe_focus is not None
            and _is_player_connected(fe_focus.get("is_connected"), default=True)
            and _to_side(fe_focus.get("team_num")) is not None
        )
        disconnected_during = any(fe <= dt <= end_t for dt in focus_disconnect_ticks)
        is_valid = connected and (not disconnected_during)
        round_valid_map[n] = is_valid
        focus_side_map[n] = focus_side

        teammate_equips: list[int] = []
        teammate_spends: list[int] = []
        team_kits_total = 0
        team_equip_total = 0

        for sid, st in eval_map.items():
            if _to_side(st.get("team_num")) != focus_side:
                continue
            eq_val = _safe_nonneg_int(st.get("current_equip_value"), 0)
            sp_val = _safe_nonneg_int(st.get("cash_spent_this_round"), 0)
            has_kit = _to_bool(st.get("has_defuser"), False)
            team_equip_total += eq_val
            if has_kit:
                team_kits_total += 1
            if sid != focus_sid:
                teammate_equips.append(eq_val)
                teammate_spends.append(sp_val)

        consec_key = (
            "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveCTLoses"
            if focus_side == "CT"
            else "CCSGameRulesProxy.CCSGameRules.m_iNumConsecutiveTerroristLoses"
        )
        consec_losses = _safe_nonneg_int(
            eval_focus.get(consec_key, (fe_focus or {}).get(consec_key)), 0
        )

        rounds_out.append(
            RawRoundEconomy(
                round=n,
                eval_tick=eval_t,
                focus_side=focus_side,
                winner=rnd["winner"],
                is_pistol=(n in (1, 13)),
                is_half_end=(n in (12, 24)),
                round_valid=is_valid,
                focus_balance=_safe_nonneg_int(eval_focus.get("balance"), 0),
                focus_spent=_safe_nonneg_int(eval_focus.get("cash_spent_this_round"), 0),
                focus_equip=_safe_nonneg_int(eval_focus.get("current_equip_value"), 0),
                focus_armor=_safe_nonneg_int(eval_focus.get("armor_value"), 0),
                focus_has_helmet=_to_bool(eval_focus.get("has_helmet"), False),
                focus_has_defuser=_to_bool(eval_focus.get("has_defuser"), False),
                teammate_equips=teammate_equips,
                teammate_spends=teammate_spends,
                team_kits_total=team_kits_total,
                team_equip_total=team_equip_total,
                consecutive_losses=consec_losses,
                bomb_planted=(n in planted_rounds),
                bomb_defused=(n in defused_rounds),
                bomb_exploded=(n in exploded_rounds),
            )
        )

    defuse_attempts_out: list[RawDefuseAttempt] = []
    for ev in raw_defuse_events:
        rn = _find_round_for_tick(ev.tick, rounds_meta, include_post_round_until_next_start=True)
        if rn is None or focus_side_map.get(rn) != "CT":
            continue
        u_name = _clean_record_str(ev.data.get("user_name"))
        u_sid, _ = normalize_steamid(ev.data.get("user_steamid"), name=u_name or None)
        if not u_sid:
            continue
        defuse_attempts_out.append(
            RawDefuseAttempt(
                round=rn,
                tick=ev.tick,
                by_focus=(u_sid == focus_sid),
                player_name=u_name or u_sid,
                has_kit=_to_bool(ev.data.get("haskit"), False),
                round_valid=round_valid_map.get(rn, True),
            )
        )

    rounds_valid_count = sum(1 for v in round_valid_map.values() if v)

    return RawEconomySignals(
        demo_sha256=demo_sha256,
        map=map_name,
        source=source,
        tickrate=tickrate,
        focus_steamid=focus_sid,
        rounds_valid=rounds_valid_count,
        rounds=rounds_out,
        defuse_attempts=defuse_attempts_out,
    )


def analyze_economy_signals_from_file(
    demo_path: str | Path,
    focus_steamid: str,
    *,
    config: EconomySignalsConfig | None = None,
) -> EconomySignalsReport:
    """Extrai economia individual/kits da .dem e retorna EconomySignalsReport validado."""
    raw = extract_raw_economy_signals(demo_path, focus_steamid=focus_steamid)
    return analyze_economy_signals(raw, config=config)


def format_economy_signals(report: EconomySignalsReport) -> str:
    """Formata o EconomySignalsReport em texto legível para conferência no terminal."""
    e = report.individual_economy
    k = report.defuse_kit_discipline
    lines: list[str] = [
        "=== Economia Individual e Kit de Defuse ===",
        f"Economia Individual [{_STATUS_LABELS[e.status]}]: {e.summary}",
        (
            f"  Desalinhamentos: force isolado={e.solo_force_count} | "
            f"sub-compra c/ caixa={e.underbuy_with_cash_count} | "
            f"sobra fim de half={e.unspent_half_end_count} | "
            f"máx. derrotas seguidas={e.max_consecutive_losses}"
        ),
    ]
    if e.evidence:
        lines.append("  Evidências econômicas:")
        for ev in e.evidence:
            lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    lines.append("")
    lines.append(f"Kit de Defuse (CT) [{_STATUS_LABELS[k.status]}]: {k.summary}")
    if k.evidence:
        lines.append("  Evidências de kit/defuse:")
        for ev in k.evidence:
            lines.append(f"    - R{ev.round} @ tick {ev.tick}: {ev.context}")

    if report.insufficient_data_notes:
        lines.append("")
        lines.append("Notas de Amostra (Economia/Kit):")
        for note in report.insufficient_data_notes:
            lines.append(f"  - {note}")

    return "\n".join(lines)


def export_economy_signals_json_schema() -> dict[str, Any]:
    """Exporta o JSON Schema estrito (additionalProperties: false) de EconomySignalsReport."""
    return EconomySignalsReport.model_json_schema()
